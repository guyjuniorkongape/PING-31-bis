"""Destructive fault simulation is confined to local service interruptions.
Run with no other worker. No rows deleted. Injected conflicts roll back.
"""
import os
from check05 import create, headers
import local_db as db
os.environ['SYNC_MODE']='mock'
import subprocess
import sys
import time
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch
import psycopg
from fastapi.testclient import TestClient
import sync_service as sync
from api import app, base

# Only the two restored test clusters. Even subprocess crash tests use this routing.
connect = psycopg.connect


def isolated_connect(*args, **kwargs):
    if kwargs.get('host')!='127.0.0.1' or kwargs.get('port') not in (55435,55433):
        raise RuntimeError('Test hors périmètre')
    if kwargs['port']==55433:
        kwargs['port']=55436
    return connect(*args,**kwargs)


def isolate():
    psycopg.connect=isolated_connect


client = TestClient(app, headers=headers, base_url="http://127.0.0.1:8000")
files = sorted(Path("jeux_test").glob("*.xlsx"))


def status():
    return client.get("/sync/status").json()


def upload(index):
    path = files[index]
    return client.post(base, files={"file": (path.name, path.read_bytes())},
                       data={"approve_changes": "true"})


def cluster(script, action):
    name, port = ('mock05',55436) if script=='sandbox_db.py' else ('verify05',55435)
    db.data=db.local/name
    if action=='stop':
        db.run('pg_ctl','-w','stop')
    else:
        db.run('pg_ctl','-o',f'-p {port}','-l',db.local/(name+'.log'),'-w','start')


def counts():
    with sync.local() as repo, sync.target(repo) as remote:
        return [remote.c.execute(f"SELECT count(*) AS n FROM {table}").fetchone()["n"]
                for table in ("analysis_runs", "invoice_lines", "signals", "status_history", "sync_receipts")]


def test_atomic(index):
    before = client.get(base).json()
    summary = status()
    original = sync.enqueue

    def fail_after_enqueue(repo, aid):
        original(repo, aid)
        repo.c.execute("SELECT 1/0")

    with patch.object(sync, "enqueue", fail_after_enqueue):
        assert upload(index).status_code == 500
    assert client.get(base).json() == before and status() == summary
    print("Local write failure + transaction rollback OK")


def test_offline(index):
    cluster("sandbox_db.py", "stop")
    try:
        assert client.get("/health/cloud").json()["ok"] is False
        report = upload(index).json()
        aid = report["analysis_id"]
        assert status()["reports"][aid]["state"] == "pending"
        assert sync.drain() == 0
        row = status()["reports"][aid]
        assert row["local_saved"] and not row["cloud_saved"] and row["state"] == "failed"
        assert not sync.process_one(), "backoff missing"
        assert client.get(base + "/" + aid).json() == report
    finally:
        cluster("sandbox_db.py", "start")
    assert client.post('/auth/logout').is_success
    assert client.get(base).status_code==401
    with TestClient(app, headers=headers, base_url="http://127.0.0.1:8000") as live:
        assert live.post('/auth/login',json=credentials).is_success
        assert client.post('/auth/login',json=credentials).is_success
        for _ in range(25):
            if live.get("/sync/status").json()["reports"][aid]["state"] == "synced":
                break
            time.sleep(1)
        else:
            raise AssertionError("automatic retry")
    print("Offline commit + automatic recovery OK")
    return report


def test_crash(report):
    sid = report["signaux"][0]["id"]
    aid = report["analysis_id"]
    url = f"{base}/{aid}/opportunites/{sid}"
    assert client.post(url, json={"statut": "En cours", "avis": "Pertinent"}).is_success
    assert status()["reports"][aid]["cloud_saved"]
    assert status()["reports"][aid]["state"] == "pending"
    before = counts()
    code = "import check_sync; check_sync.isolate(); import os,sync_service as s; s.acknowledge=lambda *a: os._exit(42); s.process_one(True)"
    assert subprocess.run([sys.executable, "-c", code], timeout=30).returncode == 42
    after = counts()
    assert after[:3] == before[:3] and after[3] == before[3]+1 and after[4] == before[4]+1
    assert sync.process_one(True) and counts() == after
    assert client.post("/sync/run").json()["processed"] == 0 and counts() == after
    print("Crash after commit, durable replay + duplicate prevention OK")


def test_conflict(index):
    original = sync.target
    before = counts()

    @contextmanager
    def divergent(repo):
        with original(repo) as other, other.c.transaction(force_rollback=True):
            path = files[index]
            other.import_file(path.name, path.read_bytes(), source="LOCAL_XLSX", approve_changes=True)
            yield other

    with sync.local() as repo, repo.c.transaction(force_rollback=True):
        path = files[index]
        report = repo.import_file(path.name, path.read_bytes(), source="LOCAL_XLSX", approve_changes=True)
        sync.enqueue(repo, report["analysis_id"])
        with patch.object(sync, "local", lambda: reuse(repo)), patch.object(sync, "target", divergent):
            assert not sync.process_one(True)
            assert repo.c.execute("SELECT state FROM sync_outbox ORDER BY id DESC LIMIT 1").fetchone()["state"] == "conflict"
    assert counts() == before
    print("Independent version conflict, neither side overwritten OK")


@contextmanager
def reuse(repo):
    yield repo


def test_write_failure(index):
    original = sync.target

    @contextmanager
    def abort(repo):
        with original(repo) as other:
            yield other
            other.c.execute("SELECT 1/0")

    before = counts()
    aid = upload(index).json()["analysis_id"]
    with patch.object(sync, "target", abort):
        assert not sync.process_one(True)
    row = status()["reports"][aid]
    assert row["state"] == "failed" and not row["cloud_saved"] and counts() == before
    # Interrupt the process after the entire report is committed, before the local ACK.
    code = "import check_sync; check_sync.isolate(); import os,sync_service as s; s.acknowledge=lambda *a: os._exit(42); s.process_one(True)"
    assert subprocess.run([sys.executable, "-c", code], timeout=30).returncode == 42
    committed = counts()
    assert committed[0] == before[0]+1 and committed[2] > before[2]
    assert client.post("/sync/run?retry=true").json()["processed"] == 1
    assert counts() == committed
    assert status()["reports"][aid]["cloud_saved"]
    assert client.get("/sync/history").json()[1]["reason"]
    print("Cloud rollback, manual retry and per-report status OK")


def test_rls():
    with sync.local() as repo, sync.target(repo) as remote:
        for r, tables in ((repo, ["sync_outbox", "sync_attempts"]), (remote, ["sync_receipts"])):
            for table in tables:
                assert r.c.execute("SELECT row_security_active(%s::regclass) AS ok", (table,)).fetchone()["ok"]
        with repo.c.transaction(force_rollback=True):
            repo.c.execute("SELECT set_config('app.tenant_id','9999999',true)")
            assert not repo.c.execute("SELECT 1 FROM sync_outbox").fetchone()
            assert not repo.c.execute("SELECT 1 FROM sync_attempts").fetchone()
        with remote.c.transaction(force_rollback=True):
            remote.c.execute("SELECT set_config('app.tenant_id','9999999',true)")
            assert not remote.c.execute("SELECT 1 FROM sync_receipts").fetchone()
    with patch.dict(os.environ, LOCAL_TENANT_ID="9999999"):
        assert client.post("/sync/run").status_code == 403
    print("Tenant isolation OK")


if __name__ == "__main__":
    assert __debug__ and sync.enabled() and os.environ["POSTGRES_PORT"] == "55435"
    isolate()
    credentials=create(1)
    assert client.post('/auth/login',json=credentials).is_success
    assert sync.cloud_health()
    sync.drain(True)
    previous = client.get(base).json()
    index = 1 if previous and previous[0]["fichier"] == files[0].name else 0
    test_atomic(index)
    report = test_offline(index)
    test_crash(report)
    test_conflict(1-index)
    test_write_failure(1-index)
    test_rls()
    before = status()
    cluster("local_db.py", "stop")
    try:
        assert client.get("/health/local").status_code == 503
        assert client.get("/health/cloud").json()["ok"] is True
        assert upload(index).status_code == 503
    finally:
        cluster("local_db.py", "start")
    assert status() == before
    print("Restart and persistence OK")
