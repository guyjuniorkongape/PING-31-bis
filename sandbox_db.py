"""Provision local synthetic targets only. Never accepts remote connection parameters."""
import sys
import psycopg
from psycopg import sql
from dotenv import dotenv_values
import local_db as db


def configure_mock():
    db.data = db.local / "mock"
    db.env = db.local / "mock.env"
    db.port = 55433


def migrate(mock=False):
    cfg = dotenv_values(db.env, interpolate=False)
    if cfg["DB_MODE"] != "local" or int(cfg["POSTGRES_PORT"]) != db.port:
        raise RuntimeError("Configuration locale incompatible")
    tables = ["sync_receipts"] if mock else ["sync_outbox", "sync_attempts"]
    script = "receipts.sql" if mock else "outbox.sql"
    with psycopg.connect(host="127.0.0.1", port=db.port, dbname="probita",
                         user="probita_admin", password=cfg["POSTGRES_PASSWORD"]) as c:
        directory = c.execute("SHOW data_directory").fetchone()[0]
        if db.Path(directory).resolve() != db.data.resolve():
            raise RuntimeError("Cluster inattendu")
        c.execute((db.root / "database" / script).read_text("utf8"))
        for table in tables:
            name = sql.Identifier(table)
            c.execute(sql.SQL("ALTER TABLE {} ENABLE ROW LEVEL SECURITY").format(name))
            c.execute(sql.SQL("ALTER TABLE {} FORCE ROW LEVEL SECURITY").format(name))
            if not c.execute("""SELECT 1 FROM pg_policies WHERE schemaname='public'
                               AND tablename=%s AND policyname='tenant_scope'""", (table,)).fetchone():
                c.execute(sql.SQL("""CREATE POLICY tenant_scope ON {} TO probita_backend
                      USING (tenant_id=nullif(current_setting('app.tenant_id',true),'')::bigint)
                      WITH CHECK (tenant_id=nullif(current_setting('app.tenant_id',true),'')::bigint)""").format(name))
    print(script, "OK")


if __name__ == "__main__":
    action = sys.argv[1]
    if action == "migrate":
        migrate()
    else:
        configure_mock()
        if action == "init":
            if not db.data.exists():
                db.init()
            migrate(True)
        elif action == "start":
            db.start()
        elif action == "stop":
            db.run("pg_ctl", "-w", "stop")
        else:
            sys.exit("migrate | init | start | stop")
