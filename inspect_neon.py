"""Read-only catalog comparison, no tenant context or business queries."""
import re
import sys
from pathlib import Path
import certifi
import psycopg
from dotenv import dotenv_values
from probita_commerce.db_config import api_params

tables = re.findall(r"CREATE TABLE IF NOT EXISTS (\w+)", Path("database/tables.sql").read_text("utf8"))


def catalog(params):
    with psycopg.connect(**params, options="-c default_transaction_read_only=on", connect_timeout=10) as c:
        c.execute("SET TRANSACTION READ ONLY")
        c.execute("SET LOCAL ROLE probita_backend")
        assert c.execute("SHOW transaction_read_only").fetchone()[0] == "on"
        assert not c.execute("SELECT current_setting('app.tenant_id',true)").fetchone()[0]
        print("PostgreSQL", c.info.server_version, "TLS", c.pgconn.ssl_in_use)
        result = {}
        for label, query in {
            "tables/RLS/grants": """SELECT relname,relrowsecurity,relforcerowsecurity,row_security_active(oid),
              has_table_privilege(oid,'SELECT'),has_table_privilege(oid,'INSERT'),has_table_privilege(oid,'UPDATE')
              FROM pg_class WHERE relnamespace='public'::regnamespace AND relname=ANY(%s)""",
            "columns": """SELECT t.relname,a.attname,format_type(a.atttypid,a.atttypmod),a.attnotnull
              FROM pg_attribute a JOIN pg_class t ON t.oid=a.attrelid WHERE t.relnamespace='public'::regnamespace
              AND a.attnum>0 AND NOT a.attisdropped AND t.relname=ANY(%s)""",
            "policies": """SELECT tablename,policyname,roles::text,qual,with_check FROM pg_policies
              WHERE schemaname='public' AND tablename=ANY(%s)""",
            "indexes": "SELECT indexdef FROM pg_indexes WHERE schemaname='public' AND tablename=ANY(%s)",
            "constraints": """SELECT relname,pg_get_constraintdef(k.oid) FROM pg_constraint k JOIN pg_class t
              ON t.oid=k.conrelid WHERE t.relnamespace='public'::regnamespace AND relname=ANY(%s)""",
            "triggers": """SELECT relname,pg_get_triggerdef(g.oid),tgenabled FROM pg_trigger g JOIN pg_class t
              ON t.oid=g.tgrelid WHERE t.relnamespace='public'::regnamespace AND NOT tgisinternal AND relname=ANY(%s)""",
        }.items():
            result[label] = set(c.execute(query, (tables,)).fetchall())
        print("RLS active + forced", sum(all(x[1:4]) for x in result["tables/RLS/grants"]))
        return result


if __name__ == "__main__":
    try:
        cfg = dotenv_values(sys.argv[1], interpolate=False, encoding="utf-8-sig")
        host = cfg["NEON_HOST"]
        if cfg["DB_MODE"] != "cloud" or not re.fullmatch(r"[a-z0-9.-]+\.neon\.tech", host):
            raise ValueError()
        remote = catalog(dict(host=host, port=5432, dbname="probita", user="probita_api",
                              password=cfg["NEON_API_PASSWORD"], sslmode="verify-full",
                              sslrootcert=certifi.where(), channel_binding="require"))
        local = catalog({k: v for k, v in api_params().items() if k != "connect_timeout"})
        print("Additional NOT NULL", sum("NOT NULL" in x[1] for x in remote["constraints"]-local["constraints"]))
        for key in local:
            print(key, len(local[key]), "missing", len(local[key]-remote[key]), "extra", len(remote[key]-local[key]))
    except Exception as exc:
        print(type(exc).__name__, getattr(exc, "sqlstate", None),
              [s for s in ("timeout", "certificate", "authentication failed", "resolve", "refused",
                           "channel binding", "permission denied", "disabled") if s in str(exc).lower()])
        sys.exit(1)
