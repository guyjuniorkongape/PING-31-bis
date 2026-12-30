"""Local-only adapter for the synthetic Commerce workspace."""
from contextlib import contextmanager
from typing import Literal
from xml.etree.ElementTree import ParseError
from zipfile import BadZipFile

from contextvars import ContextVar
from fastapi import Response
from fastapi.exceptions import RequestValidationError
from starlette.concurrency import run_in_threadpool
import identity as auth
from zipfile import ZipFile
from io import BytesIO
from datetime import date
from fastapi import Query

import sync_service as sync
import psycopg
from fastapi import FastAPI, Form, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware

from probita_commerce.db_config import local_host, required
from probita_commerce.repository import open_repository

principal = ContextVar("principal")
app = FastAPI(title="PROBITA Commerce", version="0.5", docs_url=None, redoc_url=None, openapi_url=None, lifespan=sync.lifespan)
origins = ["http://127.0.0.1:5173", "http://127.0.0.1:8000"]
app.include_router(auth.router)


@app.exception_handler(RequestValidationError)
async def invalid(request, exc):
    return JSONResponse({"detail":"Données invalides."},422)


limit = 15 * 1024**2
base = "/commerce/analyses"
item = base + "/{aid}/opportunites/{sid}"


@app.middleware("http")
async def local_only(request: Request, call_next):
    if request.headers.get("origin") not in [None, *origins]:
        return JSONResponse({"detail": "Origine refusée."}, 403)
    if request.method == "POST":
        if request.headers.get("x-probita") != "1" or request.headers.get("origin") not in origins:
            return JSONResponse({"detail":"Requête refusée."},403)
        size = request.headers.get("content-length", "")
        if not size.isdecimal() or int(size) > limit + 65536:
            return JSONResponse({"detail": "Taille refusée (15 Mo maximum)."}, 413)
    try:
        if request.method != "OPTIONS" and request.url.path not in {
            "/health","/health/local","/health/db","/health/cloud","/auth/login"
        }:
            session = await run_in_threadpool(auth.authenticate,request)
            if request.headers.get("x-account",str(session[1])) != str(session[1]):
                raise HTTPException(401,auth.expired)
            principal.set(session)
        response = await call_next(request)
    except HTTPException as e:
        return JSONResponse({"detail":e.detail},e.status_code)
    except psycopg.OperationalError:
        return JSONResponse({"detail":"Base locale indisponible."},503)
    except Exception:
        return JSONResponse({"detail": "Erreur interne du service Commerce."}, 500)
    response.headers["Cache-Control"] = "no-store"
    return response


app.add_middleware(CORSMiddleware, allow_origins=origins, allow_methods=["GET", "POST"],
                   allow_credentials=True, allow_headers=["Content-Type","X-Probita","X-Account"])
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1"])


@contextmanager
def database(full=True):
    try:
        if local_host() != "127.0.0.1" or required("POSTGRES_DB") != "probita":
            raise ValueError()
        t,u,digest = principal.get()
    except ValueError:
        raise HTTPException(503, "Configuration locale PostgreSQL incomplète ou refusée.")
    try:
        with open_repository(t,u) as repo:
            repo.c.execute("SELECT set_config('app.user_id',%s,true)",(str(u),))
            if not repo.c.execute("SELECT 1 FROM local_sessions WHERE digest=%s AND user_id=%s AND expires>now()", (digest,u)).fetchone():
                raise HTTPException(401,auth.expired)
            if full:
                repo._permit()
            yield repo
    except (PermissionError, psycopg.errors.InsufficientPrivilege):
        raise HTTPException(403, "Accès refusé. Vérifiez le compte local et les droits RLS.")
    except psycopg.OperationalError:
        raise HTTPException(503, "PostgreSQL indisponible. Vérifiez le service et la connexion locale.")
    except psycopg.Error:
        raise HTTPException(500, "Erreur de traitement PostgreSQL.")


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/health/local")
@app.get("/health/db")
def db_health():
    try:
        with auth.scoped(1) as c:
            c.execute("SELECT 1")
    except psycopg.Error:
        raise HTTPException(503,"Base locale indisponible.")
    return {"ok": True}


def enrich(repo, report):
    if report["rejet"]:
        return report
    signals = {s["id"]: s for s in report["signaux"]}
    for row in repo.c.execute(
        """SELECT s.id::text AS sid,h.status,h.comment,h.changed_at,u.name
           FROM signals s JOIN status_history h USING (tenant_id,business_key)
           LEFT JOIN users u ON u.id=h.changed_by AND u.tenant_id=h.tenant_id
           WHERE s.tenant_id=%s AND s.analysis_id=%s AND s.signal_type='SR'
           AND s.analysis_status='OK' AND h.module_type='COMMERCE' ORDER BY h.id""",
        (repo.t, int(report["analysis_id"])),
    ):
        signal = signals[row["sid"]]
        signal["statut"] = row["status"]
        entry = row["changed_at"].isoformat(timespec="seconds") + " · " + (row["name"] or "Non renseigné") + " · " + row["status"]
        if row["comment"]:
            entry += " · " + row["comment"]
            signal["avis"] = row["comment"]
        signal.setdefault("historique", []).append(entry)
    return report


@app.post(base)
def upload(file: UploadFile, approve_changes: bool = Form(False)):
    name = file.filename or ""
    if len(name)>240 or any(ord(x)<32 or x in "/\\" for x in name):
        raise HTTPException(422,"Nom de fichier invalide.")
    if not name.lower().endswith(".xlsx"):
        raise HTTPException(415, "Classeur .xlsx requis.")
    content = file.file.read(limit + 1)
    if len(content) > limit:
        raise HTTPException(413, "Classeur trop volumineux (15 Mo maximum).")
    with database() as repo:
        repo._permit(upload=True)
        try:
            with ZipFile(BytesIO(content)) as z:
                if len(z.filelist)>2000 or sum(i.file_size for i in z.filelist)>80000000 or "xl/workbook.xml" not in z.namelist():
                    raise HTTPException(422,"Structure Excel refusée.")
            result = repo.import_file(name, content, source="LOCAL_XLSX",
                                      approve_changes=approve_changes)
        except ValueError as exc:
            if str(exc).startswith("Correction à valider"):
                raise HTTPException(409, "Des données existantes diffèrent. Validez la nouvelle version.")
            raise HTTPException(422, "Classeur refusé. Vérifiez les colonnes, les clés ERP et les doublons.")
        except (BadZipFile, ParseError, KeyError, IndexError, OSError):
            raise HTTPException(422, "Classeur Excel illisible ou incomplet.")
        sync.enqueue(repo, result["analysis_id"])
        report = enrich(repo, result["report"])
        if result["status"]=="UNCHANGED":
            report["unchanged"]=True
        return report


@app.get(base)
def history(q: str="", start: date|None=None, end: date|None=None,
            dq: float=Query(0,ge=0,le=100), state: str="", asc: bool=False,
            page: int=Query(1,ge=1,le=1000000)):
    ids = [int(k) for k,v in sync_status()["reports"].items() if v["state"]==state] if state else []
    with database() as r:
        return r.c.execute("""SELECT b.id::text AS batch_id,b.files->0->>'name' AS fichier,
            b.status,b.publish_seq,b.dq_score::float8 AS dq,b.created_at,a.id::text AS analysis_id
            FROM import_batches b LEFT JOIN analysis_runs a ON a.tenant_id=b.tenant_id
            AND a.input_manifest->>'batch_id'=b.id::text AND a.status='COMPLETED'
            WHERE b.tenant_id=%s AND (b.quality_details->>'demo') IS DISTINCT FROM 'true'
            AND (strpos(lower(b.files->0->>'name'),lower(%s))>0 OR a.id::text=%s)
            AND b.created_at::date BETWEEN coalesce(%s::date,'-infinity') AND coalesce(%s::date,'infinity')
            AND coalesce(b.dq_score,0)>=%s AND (%s OR a.id=ANY(%s))
            ORDER BY CASE WHEN %s THEN b.created_at END ASC,b.created_at DESC,b.id DESC LIMIT 11 OFFSET %s""",
            (r.t,q,q.lstrip('#'),start,end,dq,not state,ids,asc,(page-1)*10)).fetchall()


def read(repo, aid):
    try:
        return enrich(repo, repo.get_analysis(aid))
    except LookupError:
        raise HTTPException(404, "Analyse introuvable.")


@app.get(base + "/{aid}")
def report(aid: int):
    with database() as repo:
        return read(repo, aid)


@app.get(item)
def opportunity(aid: int, sid: int):
    with database() as repo:
        for signal in read(repo, aid)["signaux"]:
            if signal["id"] == str(sid):
                return signal
        raise HTTPException(404, "Opportunité introuvable.")


class Feedback(auth.Strict):
    statut: Literal["À traiter", "En cours", "Traitée", "Écartée"]
    avis: Literal["Pertinent", "Peu pertinent"] | None = None


@app.post(item)
def feedback(aid: int, sid: int, data: Feedback):
    with database() as repo:
        repo.c.execute("SELECT pg_advisory_xact_lock(%s::bigint)", (repo.t,))
        saved = repo.c.execute(
            """INSERT INTO status_history(tenant_id,changed_by,module_type,business_key,status,comment)
               SELECT tenant_id,%s,'COMMERCE',business_key,%s,%s FROM signals
               WHERE tenant_id=%s AND analysis_id=%s AND id=%s
               AND signal_type='SR' AND analysis_status='OK' RETURNING id""",
            (repo.u, data.statut, data.avis, repo.t, aid, sid),
        ).fetchone()
        if not saved:
            raise HTTPException(404, "Opportunité introuvable.")
        sync.enqueue(repo, aid)
        sync.enqueue(repo, aid, saved["id"])
        repo._audit("SAVE", "status_history", saved["id"])
        return read(repo, aid)


@app.get("/health/cloud")
def cloud():
    return {"ok": sync.cloud_health(), "mode": "mock" if sync.enabled() else "off"}


@app.get("/sync/history")
def sync_history():
    with database() as repo:
        return repo.c.execute("""SELECT a.id::text, o.analysis_id::text, o.feedback_id IS NOT NULL AS feedback,
               a.state, o.state AS current_state, a.reason, a.attempted_at FROM sync_attempts a
               JOIN sync_outbox o ON o.tenant_id=a.tenant_id AND o.id=a.task
               WHERE a.tenant_id=%s ORDER BY a.id DESC LIMIT 100""", (repo.t,)).fetchall()


@app.get("/sync/status")
def sync_status():
    with database() as repo:
        summary = repo.c.execute("""SELECT count(*) FILTER(WHERE state='pending') AS pending,
              count(*) FILTER(WHERE state='failed') AS failed,
              count(*) FILTER(WHERE state='conflict') AS conflicts,
              count(*) FILTER(WHERE state='synced') AS synced,
              max(committed_at) AS last_success,
              (SELECT reason FROM sync_attempts WHERE tenant_id=%s AND reason IS NOT NULL
               ORDER BY id DESC LIMIT 1) AS last_error
              FROM sync_outbox WHERE tenant_id=%s""", (repo.t, repo.t)).fetchone()
        reports = repo.c.execute("""WITH related AS (
            SELECT analysis_id,state,committed_at FROM sync_outbox WHERE tenant_id=%s
            UNION ALL
            SELECT s.analysis_id,o.state,o.committed_at FROM sync_outbox o
            JOIN status_history h ON h.tenant_id=o.tenant_id AND o.feedback_id=h.id
            JOIN signals s ON s.tenant_id=h.tenant_id AND s.business_key=h.business_key
            WHERE o.tenant_id=%s AND s.signal_type='SR'
        )
        SELECT a.id::text AS aid, true AS local_saved, coalesce(p.state='synced',false) AS cloud_saved,
          CASE WHEN p.id IS NULL THEN 'local'
               WHEN bool_or(r.state='conflict') THEN 'conflict'
               WHEN bool_or(r.state='failed') THEN 'failed'
               WHEN bool_or(r.state='pending') THEN 'pending'
               ELSE 'synced' END AS state, max(r.committed_at) AS last_success
        FROM analysis_runs a LEFT JOIN related r ON r.analysis_id=a.id
        LEFT JOIN sync_outbox p ON p.tenant_id=a.tenant_id AND p.analysis_id=a.id AND p.feedback_id IS NULL
        WHERE a.tenant_id=%s AND a.status='COMPLETED' AND a.parameters->>'scope'='FILE'
        GROUP BY a.id,p.id,p.state""", (repo.t, repo.t, repo.t)).fetchall()
        return dict(**summary, reports={r["aid"]: r for r in reports}, local=True,
                    running=sync.running.locked() and repo.t==int(required("LOCAL_TENANT_ID")), mode="mock" if sync.enabled() and repo.t==int(required("LOCAL_TENANT_ID")) else "off")


@app.post("/sync/run")
def sync_run(retry: bool = False):
    with database() as repo:
        auth.admin(repo)
        if repo.t != int(required("LOCAL_TENANT_ID")):
            raise HTTPException(403,"Accès refusé.")
        if not sync.enabled():
            raise HTTPException(409, "Cloud de test désactivé.")
        if retry and not repo.c.execute("""SELECT 1 FROM sync_outbox
                    WHERE tenant_id=%s AND state='failed'""", (repo.t,)).fetchone():
            return {"processed": 0}
    return {"processed": sync.drain(force=True)}


@app.get('/auth/me')
def me():
    with database(False) as r:
        user = r.c.execute('SELECT '+auth.columns+' FROM users WHERE id=%s',(r.u,)).fetchone()
        is_admin = user['role']=='ADMIN_CLIENT'
        full = is_admin or user['role']=='HABILITE_MARGES'
        return dict(**user, company=r.get_company_profile()['name'], admin=is_admin, full=full,
                    upload=is_admin or (full and user['can_import']))


@app.post('/auth/logout')
def logout(response: Response):
    with database(False) as r:
        r.c.execute('DELETE FROM local_sessions WHERE digest=%s',(principal.get()[2],))
    response.delete_cookie(auth.cookie)
    return {'ok':True}


@app.post('/auth/change-password')
def change(data: auth.Password, response: Response):
    with database(False) as r:
        row = r.c.execute('SELECT password_hash FROM users WHERE id=%s FOR UPDATE',(r.u,)).fetchone()
        if not auth.matches(row['password_hash'],data.current):
            raise HTTPException(403,'Identifiants incorrects.')
        r.c.execute('UPDATE users SET password_hash=%s WHERE id=%s',(auth.encode(data.password),r.u))
        r.c.execute('DELETE FROM local_sessions WHERE user_id=%s',(r.u,))
        r._audit('PASSWORD','users',r.u)
    response.delete_cookie(auth.cookie)
    return {'ok':True}


@app.get('/profile')
def profile():
    with database(False) as r:
        return r.c.execute('SELECT name,sector,employee_count,annual_revenue FROM tenants WHERE id=%s',(r.t,)).fetchone()


@app.post('/profile')
def update(data: auth.Profile):
    with database(False) as r:
        auth.admin(r)
        r.c.execute("""UPDATE tenants SET name=%s,sector=%s,employee_count=%s,annual_revenue=%s
                     WHERE id=%s""",(data.name.strip(),(data.sector or '').strip() or None,
                                      data.employee_count,data.annual_revenue,r.t))
        r._audit('SAVE','tenants',r.t)
    return {'ok':True}


@app.get('/users')
def users():
    with database(False) as r:
        auth.admin(r)
        return r.c.execute('SELECT '+auth.columns+""" FROM users WHERE password_hash LIKE 'scrypt05$%'
                            ORDER BY name,id""").fetchall()


@app.post('/users')
def edit(data: auth.Account):
    with database(False) as r:
        auth.admin(r)
        try:
            return auth.manage(r,data)
        except psycopg.errors.UniqueViolation:
            raise HTTPException(409,'Adresse indisponible.')


@app.get('/audit')
def audit():
    with database(False) as r:
        auth.admin(r)
        return r.c.execute("""SELECT actor_id,action,resource_type,resource_key,result
                            FROM audit_logs ORDER BY id DESC LIMIT 100""").fetchall()
