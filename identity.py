"""Local authentication. Tenant numbers only select an RLS partition."""
from collections import deque
from contextlib import contextmanager
from decimal import Decimal
import getpass
import hashlib
import secrets
import threading
import time
from typing import Literal

from fastapi import APIRouter, HTTPException, Request, Response
import psycopg
from psycopg.rows import dict_row
from pydantic import BaseModel, ConfigDict, Field
from probita_commerce.db_config import api_params, required

router = APIRouter()
attempts = deque()
lock = threading.Lock()
cookie = 'probita05'
expired = 'Votre session a expiré. Veuillez vous reconnecter.'
columns = 'id,tenant_id,name,email,role,can_import,is_active'


memory_limit = threading.BoundedSemaphore(2)


def derive(password,salt):
    with memory_limit:
        return _derive(password,salt)


def _derive(password, salt):
    return hashlib.scrypt(password.encode(), salt=salt, n=131072, r=8, p=1,
                          maxmem=256*1024**2, dklen=32).hex()


def encode(password):
    if not 12 <= len(password) <= 128:
        raise HTTPException(422, 'Choisissez entre 12 et 128 caractères.')
    salt = secrets.token_bytes(16)
    return 'scrypt05$'+salt.hex()+'$'+derive(password, salt)


def matches(raw, password):
    if not raw.startswith('scrypt05$'):
        derive(password, bytes(16))
        return False
    _, salt, expected = raw.split('$')
    return secrets.compare_digest(expected, derive(password, bytes.fromhex(salt)))


@contextmanager
def scoped(t):
    cfg = api_params()
    if (cfg['host'], cfg['dbname'], cfg['port']) not in [
            ('127.0.0.1','probita',p) for p in (55432,55435)]:
        raise HTTPException(503, 'Configuration locale refusée.')
    with psycopg.connect(**cfg, row_factory=dict_row) as c:
        c.execute('SET LOCAL ROLE probita_backend')
        c.execute('SET LOCAL search_path=pg_catalog,public,pg_temp')
        c.execute("SELECT set_config('app.tenant_id',%s,true)", (str(t),))
        yield c


def digest(token):
    return hashlib.sha256(token.encode()).digest()


def authenticate(request):
    token = request.cookies.get(cookie,'')
    t, _, key = token.partition('.')
    if not t.isascii() or not t.isdigit() or len(t)>18 or len(key)!=43:
        raise HTTPException(401, expired)
    with scoped(int(t)) as c:
        row = c.execute("""SELECT s.tenant_id,s.user_id FROM local_sessions s
            JOIN users u ON (u.tenant_id,u.id)=(s.tenant_id,s.user_id)
            JOIN tenants t ON t.id=s.tenant_id WHERE digest=%s AND expires>now()
            AND u.is_active AND t.is_active""", (digest(token),)).fetchone()
        if not row:
            raise HTTPException(401, expired)
        return row['tenant_id'],row['user_id'],digest(token)


def admin(repo):
    if repo.user['role'] != 'ADMIN_CLIENT':
        raise HTTPException(403,'Accès réservé à l’administration.')


class Strict(BaseModel):
    model_config = ConfigDict(extra='forbid',str_max_length=160)


class Login(Strict):
    tenant: int = Field(gt=0,lt=10**18)
    email: str
    password: str = Field(max_length=128)


@router.post('/auth/login')
def login(data: Login, response: Response):
    with lock:
        now = time.monotonic()
        while attempts and attempts[0]<now-60:
            attempts.popleft()
        if len(attempts)>=10:
            raise HTTPException(429,'Trop de tentatives de connexion. Réessayez dans une minute.')
        attempts.append(now)
        with scoped(data.tenant) as c:
            user = c.execute("""SELECT u.id,password_hash FROM users u JOIN tenants t ON t.id=u.tenant_id
              WHERE email=%s AND u.is_active AND t.is_active FOR SHARE OF u""",
              (data.email.strip().lower(),)).fetchone()
            if not matches(user['password_hash'] if user else '',data.password):
                raise HTTPException(401,'Identifiants incorrects.')
            token = str(data.tenant)+'.'+secrets.token_urlsafe(32)
            c.execute('DELETE FROM local_sessions WHERE expires<=now()')
            c.execute('INSERT INTO local_sessions(digest,tenant_id,user_id) VALUES(%s,%s,%s)',
                      (digest(token),data.tenant,user['id']))
    response.set_cookie(cookie,token,max_age=28800,httponly=True,samesite='strict')
    return {'ok':True}


class Password(Strict):
    current: str
    password: str


class Profile(Strict):
    name: str = Field(pattern=r'\S')
    sector: str | None
    employee_count: int | None = Field(ge=0,le=2147483647)
    annual_revenue: Decimal | None = Field(ge=0,max_digits=18,decimal_places=2)


class Account(Strict):
    id: int | None = None
    name: str = Field(pattern=r'\S')
    email: str = Field(pattern=r'^[^\s@]+@[^\s@]+\.[^\s@]+$')
    role: Literal['ADMIN_CLIENT','HABILITE_MARGES','STANDARD']
    can_import: bool = False
    is_active: bool = True
    password: str = ''


def manage(r, data):
    admin(r)
    c = r.c
    c.execute('SELECT pg_advisory_xact_lock(%s::bigint)',(r.t,))
    # Recheck after serialization so two admins cannot disable one another concurrently.
    if not c.execute("""SELECT 1 FROM users WHERE id=%s AND role='ADMIN_CLIENT'
                        AND is_active AND password_hash LIKE 'scrypt05$%%'""",(r.u,)).fetchone():
        raise HTTPException(403,'Administrateur inactif.')
    args = (data.name.strip(),data.email.lower(),data.role,
            data.can_import and data.role=='HABILITE_MARGES',data.is_active)
    if data.id is None:
        uid = c.execute("""INSERT INTO users(name,email,role,can_import,is_active,tenant_id,password_hash)
               VALUES(%s,%s,%s,%s,%s,%s,%s) RETURNING id""",(*args,r.t,encode(data.password))).fetchone()['id']
    else:
        uid = data.id
        if uid==r.u:
            raise HTTPException(409,'Utilisez votre profil pour changer votre mot de passe.')
        old = c.execute('SELECT password_hash FROM users WHERE id=%s FOR UPDATE',(uid,)).fetchone()
        if not old:
            raise HTTPException(404,'Compte introuvable.')
        if not old['password_hash'].startswith('scrypt05$'):
            raise HTTPException(403,'Compte réservé.')
        c.execute("""UPDATE users SET name=%s,email=%s,role=%s,can_import=%s,is_active=%s,
            password_hash=coalesce(%s,password_hash) WHERE id=%s""",
            (*args,encode(data.password) if data.password else None,uid))
        c.execute('DELETE FROM local_sessions WHERE user_id=%s',(uid,))
    r._audit('SAVE','users',uid)
    return {'id':uid}


if __name__=='__main__':
    import sys

    if not sys.stdin.isatty():
        sys.exit('Terminal interactif requis.')
    email = input('Nouvelle adresse e-mail : ').strip()
    name = input('Nom : ').strip()
    secret = getpass.getpass('Mot de passe (12 à 128 caractères) : ')
    if secret != getpass.getpass('Confirmation : '):
        sys.exit('Confirmation incorrecte.')
    try:
        t = int(required('LOCAL_TENANT_ID'))
        with scoped(t) as c:
            c.execute("SELECT pg_advisory_xact_lock(%s::bigint)",(t,))
            if c.execute("""SELECT 1 FROM users WHERE role='ADMIN_CLIENT' AND is_active
                         AND password_hash LIKE 'scrypt05$%%'""").fetchone():
                sys.exit('Administrateur déjà créé.')
            data = Account(email=email,name=name,role='ADMIN_CLIENT',password=secret)
            uid = c.execute("""INSERT INTO users(tenant_id,email,name,password_hash,role)
              VALUES(%s,%s,%s,%s,'ADMIN_CLIENT') RETURNING id""",
              (t,email.lower(),name,encode(secret))).fetchone()['id']
            c.execute("""INSERT INTO audit_logs(tenant_id,actor_id,action,resource_type,resource_key,result)
                       VALUES(%s,%s,'CREATE','users',%s,'OK')""",(t,uid,str(uid)))
        print('Administrateur créé. Entreprise',t)
    except Exception:
        sys.exit('Création refusée. Vérifiez les informations et la migration.')
