"""Transactional local outbox and isolated, single-writer PostgreSQL replica."""
import asyncio
import hashlib
import os
import threading
from contextlib import contextmanager, asynccontextmanager
from pathlib import Path

import psycopg
from dotenv import dotenv_values
from psycopg.rows import dict_row
from probita_commerce.db_config import required, local_host
from probita_commerce.repository import session, digest, open_repository, KEYS

ROOT = Path(__file__).resolve().parent
MOCK = ROOT / ".local/mock.env"
FIXTURES = {
    "f322381ab55920c36e25337fbb3f7a0bf856bb7201154e384a9854815c0de794",
    "9eaefa5a10f305f09d6b33d8e4aef38fe078badcb65fe5f1f7da937aaf0e76e0",
    "fdbaf5d700883fc572ebe9f4d5210cc50512bc30d89d46da93f1583434ca9ae2",
    "c501e7b0e23d51925e522d15321ed3ae57b96e31990584feaba365cbf9031937",
    "47a869c41236a31a2d0500e25fe6359719a2a2a0b3d8c3abfbd9b91cfdc44841",
}
running = threading.Lock()


class Conflict(Exception):
    pass


def enabled():
    return os.getenv("SYNC_MODE", "off") == "mock" and MOCK.exists()


def local():
    if local_host() != "127.0.0.1" or required("POSTGRES_DB") != "probita":
        raise PermissionError()
    return open_repository(int(required("LOCAL_TENANT_ID")), int(required("LOCAL_USER_ID")))


@contextmanager
def _mock_session():
    if not enabled():
        raise PermissionError()
    cfg = dotenv_values(MOCK, interpolate=False)
    if cfg["POSTGRES_PORT"] != "55433" or cfg["POSTGRES_HOST"] != "127.0.0.1":
        raise PermissionError()
    identity = {"email": "admin@probita.test"}
    with psycopg.connect(host="127.0.0.1", port=55433, dbname="probita", user="probita_api",
                         password=cfg["PROBITA_API_PASSWORD"], row_factory=dict_row,
                         connect_timeout=2, options="-c statement_timeout=15000 -c lock_timeout=3000") as c:
        with session(c, int(cfg["LOCAL_TENANT_ID"]), int(cfg["LOCAL_USER_ID"])) as remote:
            remote._permit(upload=True)
            if c.execute("SELECT email FROM users WHERE id=%s", (remote.u,)).fetchone() != identity:
                raise PermissionError()
            c.execute("SELECT 1 FROM sync_receipts LIMIT 0")
            yield remote


@contextmanager
def target(repo):
    identity = repo.c.execute("SELECT email FROM users WHERE id=%s", (repo.u,)).fetchone()
    if not identity or identity["email"] != "admin@probita.test":
        raise PermissionError()
    with _mock_session() as remote:
        yield remote


def cloud_health():
    if not enabled():
        return None
    try:
        with _mock_session():
            return True
    except Exception:
        return False


def enqueue(repo, aid, feedback=None):
    if not aid or repo.t != int(required("LOCAL_TENANT_ID")):
        return
    repo.c.execute("SELECT pg_advisory_xact_lock(%s::bigint)", (repo.t,))
    repo.c.execute("""INSERT INTO sync_outbox(tenant_id,analysis_id,feedback_id)
        SELECT tenant_id,id,%s FROM analysis_runs WHERE tenant_id=%s AND id=%s
        AND status='COMPLETED' AND parameters->>'scope'='FILE'
        AND input_manifest->>'sha256'=ANY(%s) AND input_manifest->>'source'='LOCAL_XLSX'
        ON CONFLICT DO NOTHING""", (feedback, repo.t, int(aid), list(FIXTURES)))


def bootstrap():
    """Explicit one-time V0.3 import, only approved synthetic batches and their reviews."""
    with local() as repo:
        repo._permit(upload=True)
        repo.c.execute("SELECT pg_advisory_xact_lock(%s::bigint)", (repo.t,))
        for row in repo.c.execute("""SELECT id FROM analysis_runs WHERE tenant_id=%s
                AND input_manifest->>'sha256'=ANY(%s) ORDER BY snapshot_seq,id""",
                (repo.t, list(FIXTURES))):
            enqueue(repo, row["id"])
        for row in repo.c.execute("""SELECT h.id,min(s.analysis_id) AS aid FROM status_history h
              JOIN signals s USING(tenant_id,business_key)
              JOIN sync_outbox o ON o.tenant_id=s.tenant_id AND o.analysis_id=s.analysis_id
              WHERE h.tenant_id=%s AND h.module_type='COMMERCE'
              AND NOT EXISTS(SELECT 1 FROM sync_outbox x WHERE x.feedback_id=h.id)
              GROUP BY h.id ORDER BY h.id""", (repo.t,)):
            enqueue(repo, row["aid"], row["id"])


def snapshot(repo, aid):
    """Compare portable values and ordered row fingerprints, not generated IDs."""
    run = repo.c.execute("""SELECT input_manifest,engine_versions,parameters,quality_details,
            period_start,period_end,dq_score,global_confidence FROM analysis_runs
            WHERE tenant_id=%s AND id=%s AND status='COMPLETED'""", (repo.t, aid)).fetchone()
    if not run:
        raise Conflict()
    manifest = run.pop("input_manifest")
    if manifest["sha256"] not in FIXTURES or manifest["source"] != "LOCAL_XLSX":
        raise Conflict()
    batch = repo.c.execute("""SELECT files,quality_details,raw_data,mode,total_rows,valid_rows,excluded_rows
          FROM import_batches WHERE tenant_id=%s AND id=%s AND status='PUBLISHED'""",
          (repo.t, manifest["batch_id"])).fetchone()
    if not batch:
        raise Conflict()
    hashes = {}
    for table in KEYS:
        records = repo.c.execute(f"SELECT id,row_hash FROM {table} WHERE tenant_id=%s AND id=ANY(%s)",
                                 (repo.t, manifest[table]))
        mapping = {r["id"]: r["row_hash"] for r in records}
        hashes[table] = [mapping[i] for i in manifest[table]]
    invoices = dict(zip(manifest["invoice_lines"], hashes["invoice_lines"]))
    signals = repo.c.execute("""SELECT business_key,rule_code,rule_version,scope,potential_max,
        confidence_score,analysis_status,source_line_ids,details FROM signals
        WHERE tenant_id=%s AND analysis_id=%s ORDER BY id""", (repo.t, aid)).fetchall()
    for signal in signals:
        signal["source_line_ids"] = [invoices[i] for i in signal["source_line_ids"]]
    return manifest["sha256"], run["quality_details"]["fichier"], digest([run, batch, hashes, signals])


def review(repo, fid):
    row = repo.c.execute("""SELECT business_key,status,comment,changed_at FROM status_history
        WHERE tenant_id=%s AND id=%s AND module_type='COMMERCE'""", (repo.t, fid)).fetchone()
    if not row:
        raise Conflict()
    return row


def verify_head(remote):
    # The isolated tenant must have no independent writer. Never approve divergent versions.
    if remote.c.execute("""SELECT EXISTS(
        SELECT 1 FROM import_batches b WHERE b.tenant_id=%s AND b.status='PUBLISHED'
        AND b.quality_details->>'demo' IS DISTINCT FROM 'true'
        AND NOT EXISTS(SELECT FROM analysis_runs a JOIN sync_receipts r
          ON r.analysis_id=a.id AND r.tenant_id=a.tenant_id AND r.feedback_id IS NULL
          WHERE a.tenant_id=b.tenant_id AND a.input_manifest->>'batch_id'=b.id::text)
        UNION ALL SELECT 1 FROM status_history h WHERE h.tenant_id=%s AND h.module_type='COMMERCE'
        AND NOT EXISTS(SELECT FROM sync_receipts r WHERE r.tenant_id=h.tenant_id AND r.feedback_id=h.id)
        ) AS divergence""", (remote.t, remote.t)).fetchone()["divergence"]:
        raise Conflict()


def deliver(repo, job):
    aid, fid = job["analysis_id"], job["feedback_id"]
    sha, name, fingerprint = snapshot(repo, aid)
    if fid:
        values = review(repo, fid)
        fingerprint = digest([fingerprint, values])
    with target(repo) as remote:
        c = remote.c
        c.execute("SELECT pg_advisory_xact_lock(%s::bigint)", (remote.t,))
        receipt = c.execute("SELECT * FROM sync_receipts WHERE tenant_id=%s AND event_id=%s",
                            (remote.t, job["event_id"])).fetchone()
        if receipt:
            actual = snapshot(remote, receipt["analysis_id"])[2]
            if fid:
                actual = digest([actual, review(remote, receipt["feedback_id"])])
            if actual != fingerprint or receipt["fingerprint"] != fingerprint:
                raise Conflict()
            return
        verify_head(remote)
        # Compare the exact predecessor set, including receipts from other replicas.
        expected = {r["event_id"] for r in repo.c.execute(
            "SELECT event_id FROM sync_outbox WHERE tenant_id=%s AND id<%s AND state='synced'",
            (repo.t, job["id"]))}
        present = {r["event_id"] for r in c.execute(
            "SELECT event_id FROM sync_receipts WHERE tenant_id=%s", (remote.t,))}
        if expected != present:
            raise Conflict()
        remote_fid = None
        if fid:
            parent = repo.c.execute("""SELECT event_id FROM sync_outbox WHERE tenant_id=%s
                  AND analysis_id=%s AND feedback_id IS NULL""", (repo.t, aid)).fetchone()
            match = c.execute("""SELECT analysis_id FROM sync_receipts WHERE tenant_id=%s AND event_id=%s""",
                              (remote.t, parent["event_id"])).fetchone()
            if not match:
                raise Conflict()
            remote_aid = match["analysis_id"]
            remote_fid = c.execute("""INSERT INTO status_history
                (tenant_id,changed_by,module_type,business_key,status,comment,changed_at)
                SELECT %s,%s,'COMMERCE',%s,%s,%s,%s WHERE EXISTS(
                  SELECT FROM signals WHERE tenant_id=%s AND analysis_id=%s AND business_key=%s)
                RETURNING id""", (remote.t, remote.u, values["business_key"], values["status"],
                                  values["comment"], values["changed_at"], remote.t, remote_aid,
                                  values["business_key"])).fetchone()
            if not remote_fid:
                raise Conflict()
            remote_fid = remote_fid["id"]
            remote._audit("SAVE", "status_history", remote_fid)
        else:
            for path in (ROOT / "jeux_test").glob("*.xlsx"):
                content = path.read_bytes()
                if hashlib.sha256(content).hexdigest() == sha:
                    break
            else:
                raise Conflict()
            result = remote.import_file(name, content, source="LOCAL_XLSX", approve_changes=True)
            if result["status"] != "PUBLISHED":
                raise Conflict()
            remote_aid = int(result["analysis_id"])
        actual = snapshot(remote, remote_aid)[2]
        if fid:
            actual = digest([actual, review(remote, remote_fid)])
        if actual != fingerprint:
            raise Conflict()
        c.execute("""INSERT INTO sync_receipts(tenant_id,event_id,analysis_id,feedback_id,fingerprint)
                     VALUES (%s,%s,%s,%s,%s)""", (remote.t, job["event_id"], remote_aid,
                                                 remote_fid, fingerprint))


def acknowledge(repo, job, state, reason):
    delay = min(300, 5 * 2 ** min(job["attempts"], 6))
    repo.c.execute("""UPDATE sync_outbox SET attempts=attempts+1,state=%s,reason=%s,
         next_try=clock_timestamp()+make_interval(secs=>%s),
         committed_at=CASE WHEN %s='synced' THEN clock_timestamp() END
         WHERE tenant_id=%s AND id=%s""", (state, reason, delay, state, repo.t, job["id"]))
    repo.c.execute("""INSERT INTO sync_attempts(tenant_id,task,state,reason)
                   VALUES (%s,%s,%s,%s)""", (repo.t, job["id"], state, reason))


def process_one(force=False):
    with local() as repo:
        repo._permit(upload=True)
        if not repo.c.execute("SELECT pg_try_advisory_xact_lock(%s::bigint) AS ok", (-repo.t,)).fetchone()["ok"]:
            return False
        job = repo.c.execute("""SELECT *,next_try<=now() AS due FROM sync_outbox
           WHERE tenant_id=%s AND state!='synced' ORDER BY id LIMIT 1""", (repo.t,)).fetchone()
        if not job or job["state"] == "conflict" or (not force and not job["due"]):
            return False
        try:
            deliver(repo, job)
            state, reason = "synced", None
        except (Conflict, psycopg.errors.UniqueViolation):
            state, reason = "conflict", "Versions incompatibles ou source non autorisée. Vérification requise."
        except (PermissionError, psycopg.errors.InsufficientPrivilege):
            state, reason = "failed", "Accès au cloud de test refusé."
        except psycopg.OperationalError:
            state, reason = "failed", "Connexion au cloud de test interrompue."
        except Exception:
            state, reason = "failed", "Écriture ou vérification du cloud de test impossible."
        acknowledge(repo, job, state, reason)
        return state == "synced"


def drain(force=False):
    if not enabled() or not running.acquire(blocking=False):
        return 0
    count = 0
    try:
        while count < 25 and process_one(force):
            count += 1
        return count
    finally:
        running.release()


async def worker():
    while True:
        try:
            await asyncio.to_thread(drain)
        except (psycopg.Error, PermissionError, ValueError):
            pass  # Local database unavailable: no acknowledgement, resume on next poll.
        await asyncio.sleep(5)


@asynccontextmanager
async def lifespan(app):
    task = asyncio.create_task(worker())
    try:
        yield
    finally:
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
