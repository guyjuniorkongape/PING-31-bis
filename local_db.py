"""Private Windows development cluster. Never provision an existing database."""
import secrets
import subprocess
import sys
from pathlib import Path
import psycopg
from psycopg import sql

root = Path(__file__).resolve().parent
local = root / ".local"
bin_dir = local / "node_modules/@embedded-postgres/windows-x64/native/bin"
data = local / "probita"
env = root / ".env"
port = 55432


def run(program, *args):
    subprocess.run([bin_dir / (program + ".exe"), "-D", data, *args],
                   check=True, stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT, creationflags=subprocess.CREATE_NO_WINDOW)


def start():
    run("pg_ctl", "-l", local / (data.name + ".log"), "-w", "start")


def init():
    if data.exists() or env.exists():
        sys.exit("Initialisation refusée : données ou configuration existantes.")
    admin, api = secrets.token_hex(32), secrets.token_hex(32)
    key = local / "init.key"
    with key.open("x") as f:
        f.write(admin)
    try:
        run("initdb", "-U", "probita_admin", "-A", "scram-sha-256",
            "--pwfile", key, "-E", "UTF8", "--locale=C")
    finally:
        key.unlink()
    with (data / "postgresql.conf").open("a") as f:
        f.write(f"\nlisten_addresses='127.0.0.1'\nport={port}\nlog_min_error_statement=panic\n")
    start()
    params = dict(host="127.0.0.1", port=port, user="probita_admin",
                  password=admin, autocommit=True)
    with psycopg.connect(dbname="postgres", **params) as c:
        c.execute("CREATE DATABASE probita")
    with psycopg.connect(dbname="probita", **params) as c:
        for name in ("tables", "indexes", "security", "seed"):
            c.execute((root / "database" / (name + ".sql")).read_text(encoding="utf-8-sig"))
        c.execute(sql.SQL("ALTER ROLE probita_api PASSWORD {}").format(sql.Literal(api)))
        tenant, user = c.execute(
            "SELECT tenant_id,id FROM users WHERE email='admin@probita.test'"
        ).fetchone()
    with env.open("x") as f:
        f.write(f"""DB_MODE=local
POSTGRES_HOST=127.0.0.1
POSTGRES_PORT={port}
POSTGRES_DB=probita
POSTGRES_USER=probita_admin
POSTGRES_PASSWORD={admin}
PROBITA_API_PASSWORD={api}
LOCAL_TENANT_ID={tenant}
LOCAL_USER_ID={user}
""")


if __name__ == "__main__":
    commands = {"init": init, "start": start, "stop": lambda: run("pg_ctl", "-w", "stop")}
    commands[sys.argv[1]]()
