"""Recette en transaction annulée. Base de développement uniquement."""

import os, json, uuid
from pathlib import Path
from datetime import date
import psycopg
from psycopg.rows import dict_row
from probita_commerce.db_config import api_params, db_mode, local_host
from probita_commerce.repository import session
from probita_commerce.engine import run_file

ROOT = Path(__file__).resolve().parent



def fixture(c):
    t = c.execute(
        "INSERT INTO tenants(name) VALUES ('TEST G2') RETURNING id"
    ).fetchone()["id"]
    u = c.execute(
        """INSERT INTO users(tenant_id,email,name,password_hash,role)
     VALUES (%s,%s,'Fixture','!','ADMIN_CLIENT') RETURNING id""",
        (t, str(uuid.uuid4()) + "@example.invalid"),
    ).fetchone()["id"]
    return t, u


def test_repository():
    if not __debug__:
        raise RuntimeError("Relancer sans -O")
    with psycopg.connect(
        host=local_host(),
        port=int(os.getenv("POSTGRES_PORT", "5432")),
        dbname="probita",
        user=os.environ["POSTGRES_USER"],
        password=os.environ["POSTGRES_PASSWORD"],
        row_factory=dict_row,
    ) as c:
        with c.transaction(force_rollback=True):
            fixtures = [fixture(c) for _ in range(8)]
            c.execute("UPDATE users SET role='STANDARD' WHERE id=%s", (fixtures[2][1],))
            assert len(list((ROOT / "jeux_test").glob("jeu_[1-5]_*.xlsx"))) == 5
            for file in sorted((ROOT / "jeux_test").glob("jeu_[1-5]_*.xlsx")):
                t, u = fixtures.pop()
                with session(c, t, u) as repo:
                    original = run_file(str(file))
                    res = repo.import_file(file.name, file.read_bytes(), source="TEST")
                    report = res["report"]
                    json.dumps(report, allow_nan=False)
                    for key in [
                        "fichier",
                        "rejet",
                        "motifs",
                        "dq",
                        "lignes",
                        "lignes_valides",
                        "exclusions",
                        "par_regle",
                        "confiance_globale",
                        "signaux",
                        "non_analysables",
                    ]:
                        if key in original:
                            val = report[key]
                            if key in ("signaux", "non_analysables"):
                                val = [
                                    {k: v for k, v in x.items() if k != "id"}
                                    for x in val
                                ]
                            assert val == original[key], (file, key)
                    print(file.name, res["status"], report["dq"], "OK")
            a, b, restricted = fixtures
            header = "invoice_number;line_number;invoice_date;customer_id;sku;quantity;unit_price_net;line_amount;discount_pct\n"

            def csv(value, month=1):
                return (
                    header + f"F1;001;2026-{month:02}-01;C;P;1;{value};{value};0,02\n"
                ).encode()

            with session(c, *a) as repo:

                def publish(data, **kw):
                    return repo.import_file("test.csv", data, source="ERP", **kw)

                v1 = publish(csv(100))
                assert publish(csv(100))["status"] == "UNCHANGED"
                assert len(repo.history()) == 1
                try:
                    publish(csv(95, 2), mode="MONTHLY")
                except ValueError as exc:
                    assert "Correction" in str(exc)
                else:
                    raise AssertionError("Correction non validée acceptée")
                assert len(repo.history()) == 1
                v2 = publish(csv(95, 2), mode="MONTHLY", approve_changes=True)
                assert repo.snapshot(seq=1)[0]["line_amount"] == 100
                latest = repo.snapshot()
                assert len(latest) == 1 and latest[0]["line_amount"] == 95
                assert (
                    latest[0]["line_number"] == "001" and latest[0]["discount_pct"] == 2
                )
                assert not repo.snapshot(end=date(2026, 1, 31))
                assert repo.get_analysis(v1["analysis_id"]) == v1["report"]
                assert len(repo.history()) == 2
                assert repo.get_company_profile()["name"] == "TEST G2"
                try:
                    publish(csv(99) + csv(98).splitlines(keepends=True)[1])
                except ValueError:
                    pass
                else:
                    raise AssertionError("Conflit de clé")
                print("CSV, FULL/MONTHLY, historique, correction, doublons OK")
                ids = [latest[0]["id"]]
                st = dict(
                    code="ST001",
                    key="test-st",
                    scope={},
                    source_line_ids=ids,
                    analysis_status="OK",
                )
                strategy = dict(
                    st,
                    code="S-STRAT-01",
                    key="test-strat",
                    confidence_score=35,
                    signal_keys=["test-st"],
                )
                kwargs = dict(
                    version="fixture",
                    indicators=[
                        dict(code="ISC-01", scope={}, analysis_status="OK", value=10)
                    ],
                    signals=[st],
                )
                try:
                    repo.save_strategies(
                        v2["analysis_id"],
                        **kwargs,
                        strategies=[dict(strategy, source_line_ids=[-1])],
                    )
                except ValueError:
                    pass
                else:
                    raise AssertionError("Source inconnue")
                assert (
                    c.execute("SELECT count(*) AS n FROM indicators").fetchone()["n"]
                    == 0
                )
                sid = repo.save_strategies(
                    v2["analysis_id"], **kwargs, strategies=[strategy]
                )
                assert (
                    repo.get_strategies(sid)["strategies"][0]["requires_human_review"]
                    is True
                )
                print("ISC/ST/S-STRAT, rollback et revue humaine OK")
            with session(c, *b) as repo:
                assert not repo.history() and not repo.snapshot()
                try:
                    repo.get_analysis(v1["analysis_id"])
                except LookupError:
                    pass
                else:
                    raise AssertionError("Fuite inter-entreprises")
                assert (
                    repo.import_file("test.csv", csv(100), source="ERP")["status"]
                    == "PUBLISHED"
                )
                try:
                    with c.transaction():
                        c.execute(
                            """INSERT INTO audit_logs(tenant_id,actor_id,action,resource_type,resource_key)
                         VALUES(%s,%s,'TEST','TEST','TEST')""",
                            (a[0], a[1]),
                        )
                except psycopg.errors.InsufficientPrivilege:
                    pass
                else:
                    raise AssertionError("Ecriture inter-entreprises")
            try:
                with session(c, a[0], b[1]):
                    pass
            except PermissionError:
                pass
            else:
                raise AssertionError("Identité invalide")
            with session(c, *restricted) as repo:
                try:
                    repo.history()
                except PermissionError:
                    pass
                else:
                    raise AssertionError("Accès STANDARD au rapport complet")
            print("RLS lecture/écriture et contrôle des accès OK")
    print("ROLLBACK OK - aucune donnée de recette conservée")


def check_api_db():
    params = api_params()
    print(f"DB_MODE={db_mode()} | {params['host']} | {params['dbname']} | {params['user']}")
    with psycopg.connect(**params) as conn:
        conn.execute("SET TRANSACTION READ ONLY")
        conn.execute("SET LOCAL ROLE probita_backend")
        ok = conn.execute(
            """SELECT current_database()='probita' AND row_security_active('public.invoice_lines')
            AND NOT EXISTS(SELECT FROM public.tenants)"""
        ).fetchone()[0]
        if not ok:
            raise RuntimeError("Vérifier RLS et le contexte d'entreprise")
    print("Connexion API OK - RLS active, aucun tenant par défaut")


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--api", action="store_true", help="Tester uniquement le compte technique")
    if parser.parse_args().api:
        check_api_db()
    else:
        test_repository()
