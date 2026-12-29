"""PROBITA G2. Une transaction par appel à open_repository, identité fournie par le backend."""

import hashlib
from contextlib import contextmanager
from pathlib import Path
from dataclasses import asdict
import psycopg
from psycopg import sql
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from .db_config import api_params
import csv, io, json, zipfile
from decimal import Decimal
from dataclasses import replace
from openpyxl import load_workbook
from . import importer
from .model import ImportReport
from .quality import run_quality, check_line
from .rules import ALL_RULES, Context, P


# Connexion et opérations du dépôt
@contextmanager
def open_repository(tenant_id: int, user_id: int):
    with psycopg.connect(**api_params(), row_factory=dict_row) as conn:
        with session(conn, tenant_id, user_id) as repo:
            yield repo


@contextmanager
def session(conn, tenant_id, user_id):
    """Réserver la connexion à une seule identité pendant la transaction."""
    if any(type(x) is not int or x <= 0 for x in (tenant_id, user_id)):
        raise PermissionError("Identité invalide")
    with conn.transaction():
        conn.execute("SET LOCAL ROLE probita_backend")
        conn.execute("SET LOCAL search_path=pg_catalog,public,pg_temp")
        conn.execute("SELECT set_config('app.tenant_id',%s,true)", (str(tenant_id),))
        user = conn.execute(
            """SELECT u.role,u.can_import FROM users u JOIN tenants t ON t.id=u.tenant_id
         WHERE u.id=%s AND t.id=%s AND u.is_active AND t.is_active
           AND row_security_active('public.invoice_lines') AND row_security_active('public.users')""",
            (user_id, tenant_id),
        ).fetchone()
        if not user:
            raise PermissionError(
                "Compte inactif, entreprise incorrecte ou RLS indisponible"
            )
        yield Repository(conn, tenant_id, user_id, user)


def insert(c, table, row):
    q = sql.SQL("INSERT INTO {} ({}) VALUES ({}) RETURNING id").format(
        sql.Identifier(table),
        sql.SQL(",").join(map(sql.Identifier, row)),
        sql.SQL(",").join(sql.Placeholder() for _ in row),
    )
    return c.execute(q, tuple(row.values())).fetchone()["id"]


class Repository:
    def __init__(self, c, t, u, user):
        self.c, self.t, self.u, self.user = c, t, u, user

    def _permit(self, upload=False):
        if self.user["role"] == "ADMIN_CLIENT":
            return
        if self.user["role"] == "HABILITE_MARGES" and (
            not upload or self.user["can_import"]
        ):
            return
        raise PermissionError("Droits insuffisants pour le rapport complet")

    def _audit(self, action, resource, key):
        self.c.execute(
            """INSERT INTO audit_logs(tenant_id,actor_id,action,resource_type,resource_key,result)
        VALUES (%s,%s,%s,%s,%s,'OK')""",
            (self.t, self.u, action, resource, str(key)),
        )

    def get_company_profile(self):
        r = self.c.execute(
            """SELECT name,company_size AS size,sector,annual_revenue,employee_count AS employees
         FROM tenants WHERE id=%s""",
            (self.t,),
        ).fetchone()
        revenue = r.pop("annual_revenue")
        r["revenue"] = None if revenue is None else format(revenue, "f") + " €"
        return r

    def history(self, limit=50):
        self._permit()
        if not 1 <= limit <= 500:
            raise ValueError("Limite 1..500")
        return self.c.execute(
            """SELECT b.id::text AS batch_id,b.files->0->>'name' AS fichier,
                b.mode,b.status,b.publish_seq,b.dq_score::float8 AS dq,b.total_rows,b.valid_rows,b.excluded_rows,
                b.created_at::text AS created_at,a.id::text AS analysis_id
            FROM import_batches b 
            LEFT JOIN analysis_runs a 
                ON a.tenant_id=b.tenant_id
                AND a.input_manifest->>'batch_id'=b.id::text AND a.status='COMPLETED'
            WHERE b.tenant_id=%s
                AND (b.quality_details->>'demo') IS DISTINCT FROM 'true'
            ORDER BY b.id::bigint DESC LIMIT %s""",
            (self.t, limit),
        ).fetchall()

    def get_analysis(self, analysis_id):
        self._permit()
        report = read_report(self.c, self.t, int(analysis_id))
        self._audit("READ", "analysis_runs", analysis_id)
        return report

    def get_signals(self, analysis_id):
        r = self.get_analysis(analysis_id)
        return r["signaux"] + r["non_analysables"]

    def snapshot(self, table="invoice_lines", seq=None, start=None, end=None):
        """Dernière version publiée par clé, puis filtre de dates. Usage interne."""
        self._permit()
        if table not in KEYS:
            raise ValueError("Table non admise")
        if table != "invoice_lines" and (start or end):
            raise ValueError("Période réservée aux ventes")
        keys = sql.SQL(",").join(sql.Identifier("r", k) for k in KEYS[table])
        q = sql.SQL("""SELECT * FROM (SELECT DISTINCT ON ({0}) r.* FROM {1} r
          JOIN import_batches b ON b.tenant_id=r.tenant_id AND b.id=r.batch_id
          WHERE r.tenant_id=%s AND b.status='PUBLISHED' AND (%s::bigint IS NULL OR b.publish_seq<=%s)
          ORDER BY {0}, b.publish_seq DESC) v WHERE NOT is_deleted""").format(
            keys, sql.Identifier(table)
        )
        args = [self.t, seq, seq]
        if start:
            q += sql.SQL(" AND invoice_date >= %s")
            args.append(start)
        if end:
            q += sql.SQL(" AND invoice_date <= %s")
            args.append(end)
        return self.c.execute(q + sql.SQL(" ORDER BY id"), args).fetchall()

    def import_file(
        self,
        name,
        content,
        *,
        source,
        mode="FULL",
        start=None,
        end=None,
        approve_changes=False
    ):
        """Résultat interne. Retourner uniquement result['report'] au client V0.2."""
        self._permit(upload=True)
        if mode not in ("FULL", "MONTHLY") or not source.strip():
            raise ValueError("Mode ou ERP invalide")
        name = Path(name.replace(chr(92), "/")).name
        raw, r, groups = prepare(name, content)
        dates = (
            [x.invoice_date for x in groups["invoice_lines"] if x.valid]
            if groups
            else []
        )
        if bool(start) != bool(end):
            raise ValueError("Période incomplète")
        if not start and dates:
            start, end = min(dates), max(dates)
        if start and (start > end or any(not start <= d <= end for d in dates)):
            raise ValueError("Période incompatible")
        if (
            mode == "MONTHLY"
            and start
            and (start.year, start.month) != (end.year, end.month)
        ):
            raise ValueError("Un seul mois par import MONTHLY")
        if not start and not groups:
            # Aucun jour fictif : table existante avec bornes NOT NULL.
            self._audit("REJECT_NO_PERIOD", "file", hashlib.sha256(content).hexdigest())
            return dict(
                batch_id=None, analysis_id=None, report=rejection(r), status="REJECTED"
            )
        with self.c.transaction():
            self.c.execute("SELECT pg_advisory_xact_lock(%s::bigint)", (self.t,))
            sha = hashlib.sha256(content).hexdigest()
            meta = dict(name=name, sha256=sha, source=source)
            last = self.c.execute(
                """SELECT coalesce(max(publish_seq),0) AS n FROM import_batches WHERE tenant_id=%s""",
                (self.t,),
            ).fetchone()["n"]
            if groups:
                previous = self.c.execute(
                    """SELECT b.id,a.id AS aid FROM import_batches b JOIN analysis_runs a
                  ON a.tenant_id=b.tenant_id AND a.input_manifest->>'batch_id'=b.id::text
                  WHERE b.tenant_id=%s AND b.publish_seq=%s AND b.files->0->>'sha256'=%s
                  AND b.files->0->>'source'=%s AND b.mode=%s AND b.period_start=%s AND b.period_end=%s
                  AND a.status='COMPLETED' AND a.engine_versions->>'fingerprint'=%s""",
                    (self.t, last, sha, source, mode, start, end, analyze_version()),
                ).fetchone()
                if previous:
                    cached = self.get_analysis(previous["aid"])
                    cached["fichier"] = name
                    return dict(
                        status="UNCHANGED",
                        batch_id=str(previous["id"]),
                        analysis_id=str(previous["aid"]),
                        report=cached,
                    )
            batch = insert(
                self.c,
                "import_batches",
                dict(
                    tenant_id=self.t,
                    created_by=self.u,
                    mode=mode,
                    period_start=start,
                    period_end=end,
                    files=Jsonb([meta]),
                    raw_data=Jsonb(raw, dumps=dump),
                    quality_details=Jsonb(asdict(r), dumps=dump),
                    total_rows=r.total_lines,
                    valid_rows=r.valid_lines,
                    excluded_rows=r.total_lines - r.valid_lines,
                    dq_score=None if not groups else r.dq,
                    status="PENDING" if groups else "REJECTED",
                ),
            )
            if not groups:
                self._audit("REJECT", "import_batches", batch)
                return dict(
                    status="REJECTED",
                    batch_id=str(batch),
                    analysis_id=None,
                    report=rejection(r),
                )
            manifest = dict(batch_id=batch, sha256=sha, source=source)
            counts = {}
            for table, records in groups.items():
                ids, added = self._versions(
                    table, records, source, batch, approve_changes
                )
                manifest[table] = ids
                counts[table] = added
            self.c.execute(
                """UPDATE import_batches SET status='PUBLISHED',published_at=clock_timestamp(),publish_seq=%s
             WHERE tenant_id=%s AND id=%s""",
                (last + 1, self.t, batch),
            )
            aid = analyze(
                self.c,
                self.t,
                self.u,
                r,
                groups,
                manifest,
                last + 1,
                start,
                end,
                analyze_version(),
            )
            self._audit("PUBLISH", "import_batches", batch)
            return dict(
                status="PUBLISHED",
                batch_id=str(batch),
                analysis_id=str(aid),
                added=counts,
                report=self.get_analysis(aid),
            )

    def save_strategies(
        self, analysis_id, *, version, indicators, signals, strategies, focus=None
    ):
        """Enregistrement atomique d'un calcul Stratégie externe sur le même manifeste.
        Entrées provenant du moteur interne, jamais du navigateur."""
        self._permit()
        if not version or not strategies:
            raise ValueError("Version et résultats requis")
        with self.c.transaction():
            parent = self.c.execute(
                """SELECT * FROM analysis_runs WHERE id=%s AND tenant_id=%s
                AND status='COMPLETED' AND parameters->>'scope'='FILE'""",
                (int(analysis_id), self.t),
            ).fetchone()
            if not parent:
                raise LookupError("Analyse Commerce introuvable")
            manifest = dict(parent["input_manifest"])
            manifest.pop("batch_id", None)
            manifest["commerce_analysis_id"] = parent["id"]
            valid = set(manifest["invoice_lines"])

            def sources(item):
                ids = item["source_line_ids"]
                if not isinstance(ids, list) or any(
                    type(i) != int or i not in valid for i in ids
                ):
                    raise ValueError("Source hors manifeste")
                return Jsonb(ids)

            run = {
                k: parent[k]
                for k in (
                    "as_of_date",
                    "period_start",
                    "period_end",
                    "snapshot_seq",
                    "dq_score",
                )
            }
            aid = insert(
                self.c,
                "analysis_runs",
                dict(
                    **run,
                    tenant_id=self.t,
                    created_by=self.u,
                    input_manifest=Jsonb(manifest),
                    engine_versions=Jsonb({"strategy": version}),
                    parameters=Jsonb({"scope": "STRATEGIE", "focus": focus})
                ),
            )
            base = dict(tenant_id=self.t, analysis_id=aid)
            for x in indicators:
                insert(
                    self.c,
                    "indicators",
                    dict(
                        **base,
                        indicator_code=x["code"],
                        scope=Jsonb(x["scope"]),
                        value=x.get("value"),
                        unit=x.get("unit"),
                        analysis_status=x["analysis_status"],
                        details=Jsonb(x)
                    ),
                )
            signal_map = {}
            for x in signals:
                if x["key"] in signal_map:
                    raise ValueError("Clé ST dupliquée")
                signal_map[x["key"]] = insert(
                    self.c,
                    "signals",
                    dict(
                        **base,
                        signal_type="ST",
                        rule_code=x["code"],
                        rule_version=version,
                        scope=Jsonb(x["scope"]),
                        business_key=x["key"],
                        analysis_status=x["analysis_status"],
                        source_line_ids=sources(x),
                        details=Jsonb(x)
                    ),
                )
            for x in strategies:
                confidence = x.get("confidence_score")
                insert(
                    self.c,
                    "strategies",
                    dict(
                        **base,
                        strategy_code=x["code"],
                        business_key=x["key"],
                        scope=Jsonb(x["scope"]),
                        signal_ids=Jsonb([signal_map[k] for k in x["signal_keys"]]),
                        source_line_ids=sources(x),
                        confidence_score=confidence,
                        requires_human_review=bool(
                            x.get("requires_human_review")
                            or confidence is None
                            or confidence < 40
                        ),
                        potential_max=x.get("potential_max"),
                        currency=x.get("currency"),
                        recommended_action=x.get("recommended_action"),
                        analysis_status=x["analysis_status"],
                        details=Jsonb(x)
                    ),
                )
            self.c.execute(
                "UPDATE analysis_runs SET status='COMPLETED',finished_at=clock_timestamp() WHERE id=%s AND tenant_id=%s",
                (aid, self.t),
            )
            self._audit("SAVE", "strategies", aid)
            return str(aid)

    def get_strategies(self, analysis_id):
        self._permit()
        aid = int(analysis_id)
        row = self.c.execute(
            """SELECT parameters FROM analysis_runs WHERE id=%s AND tenant_id=%s
           AND status='COMPLETED' AND parameters->>'scope'='STRATEGIE'""",
            (aid, self.t),
        ).fetchone()
        if not row:
            raise LookupError("Analyse Stratégie introuvable")
        result = {"focus": row["parameters"]["focus"]}
        for table in ("indicators", "signals", "strategies"):
            fields = (
                sql.SQL("details,requires_human_review")
                if table == "strategies"
                else sql.SQL("details")
            )
            query = sql.SQL(
                "SELECT {} FROM {} WHERE tenant_id=%s AND analysis_id=%s ORDER BY id"
            ).format(fields, sql.Identifier(table))
            result[table] = [
                dict(r.pop("details"), **r)
                for r in self.c.execute(query, (self.t, aid))
            ]
        self._audit("READ", "strategies", aid)
        return result

    def _versions(self, table, records, source, batch, approve):
        key = lambda row: tuple(row[k] for k in KEYS[table])
        previous = {key(x): x for x in self.snapshot(table)}
        seen = set()
        ids = []
        pending = []
        for i, rec in enumerate(records, 1):
            if table == "invoice_lines" and not rec.valid:
                continue
            row = normalize(rec, table, source)
            k = key(row)
            if None in k or k in seen:
                raise ValueError("Clé incomplète ou multiple : " + table)
            seen.add(k)
            old = previous.get(k)
            h = digest(row)
            if old and old["row_hash"] == h:
                ids.append(old["id"])
                continue
            if old and not approve:
                raise ValueError("Correction à valider : " + table + " " + str(k))
            row.update(
                tenant_id=self.t,
                batch_id=batch,
                row_hash=h,
                source_ref=Jsonb(dict(section=table, record=i)),
            )
            ids.append(None)
            pending.append(row)
        if pending:
            columns = list(pending[0])
            q = sql.SQL("INSERT INTO {} ({}) VALUES ({}) RETURNING id").format(
                sql.Identifier(table),
                sql.SQL(",").join(map(sql.Identifier, columns)),
                sql.SQL(",").join(sql.Placeholder() for _ in columns),
            )
            with self.c.cursor() as cur:
                cur.executemany(q, [tuple(x.values()) for x in pending], returning=True)
                for i, item in enumerate(ids):
                    if item is None:
                        ids[i] = cur.fetchone()["id"]
                        cur.nextset()
        return ids, len(pending)


def rejection(r):
    return dict(
        fichier=r.file_name, rejet=True, dq=None, motifs=r.rejection_reasons, signaux=[]
    )


def analyze_version():
    root = Path(__file__).parent
    return digest(
        [
            (n, hashlib.sha256((root / n).read_bytes().replace(b"\r\n", b"\n")).hexdigest())
            for n in (
                "rules.py",
                "quality.py",
                "importer.py",
                "model.py",
                "repository.py",
            )
        ]
    )


# Lecture et normalisation des fichiers ERP
def dump(v):
    return json.dumps(
        v, ensure_ascii=False, sort_keys=True, default=str, allow_nan=False
    )


def digest(v):
    return hashlib.sha256(dump(v).encode()).hexdigest()


def read_sections(name, content):
    if not content or len(content) > 15 * 1024**2:
        raise ValueError("Taille de fichier non admise")
    if name.lower().endswith(".csv"):
        stream = io.StringIO(content.decode("utf-8-sig"), newline="")
        reader = csv.reader(
            stream, delimiter=";" if ";" in stream.readline() else ",", strict=True
        )
        stream.seek(0)
        head = next(reader, [])
        rows = [r for r in reader if r]
        if any(len(r) != len(head) for r in rows):
            raise ValueError("Nombre de colonnes CSV incohérent")
        return {"ventes": (head, rows)}
    if not name.lower().endswith(".xlsx"):
        raise ValueError("Format XLSX ou CSV attendu")
    with zipfile.ZipFile(io.BytesIO(content)) as z:
        if sum(f.file_size for f in z.infolist()) > 80 * 1024**2:
            raise ValueError("Classeur trop volumineux")
    wb = load_workbook(io.BytesIO(content), data_only=True, read_only=True)
    try:
        ws = wb.worksheets[0]
        if (ws.max_column or 0) > 256 or (ws.max_row or 0) > 100000:
            raise ValueError("Dimensions XLSX excessives")
        return importer._read_tables(ws)
    finally:
        wb.close()


def prepare(name, content):
    raw = read_sections(name, content)
    sections = {}
    for section, (headers, values) in raw.items():
        headers = [str(h).strip().lower() for h in headers]
        if len(set(headers) - {""}) != sum(bool(h) for h in headers):
            raise ValueError("Colonnes en double")
        sections[section] = (headers, [list(r) for r in values])
    head, rows = sections.get("ventes", ([], []))
    report = ImportReport(file_name=name)
    required = {
        "invoice_number",
        "invoice_date",
        "customer_id",
        "sku",
        "quantity",
        "unit_price_net",
        "line_amount",
    }

    def reject(msg):
        report.rejected = True
        report.rejection_reasons.append(msg)
        return raw, report, None

    if not rows:
        return reject("Section ventes vide ou absente")
    if not {"customer_id", "unit_price_net"} <= set(head):
        _, report = importer.parse_sales(head, rows, name)
        return raw, report, None
    if not required <= set(head):
        raise ValueError("En-têtes à vérifier : " + str(sorted(required - set(head))))
    if "line_number" not in head:
        raise ValueError("Clé ERP absente : validation requise")
    # Identifiants ERP textuels : parse_sales attend un entier. Utiliser un jeton
    # seulement en mémoire, puis rétablir les clés exactes avant toute écriture.
    idx = head.index("line_number")
    tokens = {}
    original = []
    seen = {}
    conflicts = []
    for r in rows:
        number = str(r[idx] if r[idx] is not None else "").strip()
        if not number:
            raise ValueError("Ligne sans identifiant ERP : validation requise")
        original.append(number)
        if name.lower().endswith(".csv"):
            for field in (
                "quantity",
                "unit_price_list",
                "discount_pct",
                "unit_price_net",
                "line_amount",
            ):
                if field in head:
                    j = head.index(field)
                    r[j] = r[j].strip().replace(",", ".")
        key = (str(r[head.index("invoice_number")]), number)
        if key in seen and seen[key] != r:
            conflicts.append(len(original) - 1)
        seen[key] = r.copy()
        r[idx] = tokens.setdefault(number, len(tokens) + 1)
    lines, report = importer.parse_sales(head, rows, name)
    for x, num in zip(lines, original):
        x.line_number = num
        if x.customer_id is not None:
            x.customer_id = str(x.customer_id)
        if x.credit_note not in ("oui", "non"):
            raise ValueError("credit_note : oui/non attendu")

    def refs(key, parser):
        h, v = sections.get(key, ([], []))
        parsed = parser(h, v)
        if len(parsed) != len(v):
            raise ValueError("Clé manquante ou doublon : " + key)
        return parsed

    products = refs("produits", importer.parse_products)
    customers = refs("clients", importer.parse_clients)
    grids = refs("grille", importer.parse_grille)
    for index in conflicts:
        candidate = replace(lines[index], errors=[])
        check_line(candidate, products, customers, grids)
        if candidate.valid:
            raise ValueError("Deux valeurs pour une même clé ERP")
    run_quality(lines, products, customers, grids, report)
    if not report.valid_lines:
        return reject("Aucune ligne valide")
    return (
        raw,
        report,
        dict(
            products=list(products.values()),
            customers=list(customers.values()),
            price_grids=grids,
            invoice_lines=lines,
        ),
    )


KEYS = {
    "products": ("sku",),
    "customers": ("customer_id",),
    "price_grids": ("customer_id", "sku", "date_effet"),
    "invoice_lines": ("source_system", "line_key"),
}


def normalize(record, table, source):
    row = asdict(record)
    if table == "invoice_lines":
        row.pop("valid")
        row.pop("errors")
        row.update(
            source_system=source,
            line_key=dump([row["invoice_number"], row["line_number"]]),
            credit_note=row["credit_note"] == "oui",
        )
    for field, v in row.items():
        if isinstance(v, float):
            value = Decimal(str(v))
            if not value.is_finite():
                raise ValueError("Nombre non fini")
            if field in ("discount_pct", "remise_contractuelle"):
                value *= 100
            row[field] = value.quantize(Decimal("0.000001"))
    return row


# Adaptateur pour le moteur Commerce V2
def analyze(c, tenant, user, r, g, manifest, seq, start, end, version):
    valid = [x for x in g["invoice_lines"] if x.valid]
    # Les règles V2 ne font que recopier invoice_number. Utiliser temporairement
    # l'ID de version pour distinguer deux lignes de la même facture.
    names = {
        str(i): x.invoice_number
        for i, x in zip(manifest["invoice_lines"], valid, strict=True)
    }
    lines = [replace(x, invoice_number=k) for x, k in zip(valid, names, strict=True)]
    products = {p.sku: p for p in g["products"]}
    ctx = Context(
        lines, products, {x.customer_id: x for x in g["customers"]}, g["price_grids"]
    )
    n = len(valid)
    skus = {x.sku for x in valid}
    costs = sum(k in products and products[k].cout_dispo for k in skus)
    discounts = sum(x.discount_pct is not None for x in valid)
    # Même calcul que engine.run_file (vérifié par test de parité).
    confidence = min(
        100,
        int(
            100
            * (
                0.5 * n / max(n, 30)
                + 0.3 * costs / max(len(skus), 1)
                + 0.2 * discounts / n
            )
        ),
    )
    summary = dict(
        fichier=r.file_name,
        rejet=False,
        motifs=r.rejection_reasons,
        dq=r.dq,
        lignes=r.total_lines,
        lignes_valides=r.valid_lines,
        exclusions=r.exclusions,
        confiance_globale=confidence,
        periode=dict(debut=start.isoformat(), fin=end.isoformat()),
        par_regle={},
    )
    signals = []
    for code, fn in ALL_RULES:
        for s in fn(ctx) or []:
            ids = [int(k) for k in s["lignes"]]
            s["lignes"] = [names[k] for k in s["lignes"]]
            s.setdefault("regle", code)
            status = (
                "NON_ANALYSABLE" if s["analyse"].startswith("Non analysable") else "OK"
            )
            if status == "OK":
                stats = summary["par_regle"].setdefault(
                    s["regle"], dict(nb=0, potentiel_max=0.0)
                )
                stats["nb"] += 1
                # Compatibilité engine.py V2 : agrégat de la règle seulement.
                if s["potentiel"] is not None:
                    stats["potentiel_max"] = round(
                        max(stats["potentiel_max"], 0) + s["potentiel"], 2
                    )
            signals.append((s, ids, status))
    aid = c.execute(
        """INSERT INTO analysis_runs(tenant_id,created_by,as_of_date,period_start,period_end,
        snapshot_seq,input_manifest,engine_versions,parameters,dq_score,quality_details,global_confidence)
        VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id""",
        (
            tenant,
            user,
            end,
            start,
            end,
            seq,
            Jsonb(manifest),
            Jsonb(dict(fingerprint=version)),
            Jsonb(dict(scope="FILE", thresholds=P)),
            r.dq,
            Jsonb(summary),
            confidence,
        ),
    ).fetchone()["id"]
    for s, ids, status in signals:
        scope = s["perimetre"]
        business = digest(
            [
                manifest["source"],
                s["regle"],
                "global" if s["regle"] == "SR007" else scope,
            ]
        )
        c.execute(
            """INSERT INTO signals(tenant_id,analysis_id,signal_type,rule_code,rule_version,
            scope,business_key,potential_max,currency,confidence_score,analysis_status,source_line_ids,details)
            VALUES(%s,%s,'SR',%s,%s,%s,%s,%s,'EUR',%s,%s,%s,%s)""",
            (
                tenant,
                aid,
                s["regle"],
                version,
                Jsonb({"label": scope}),
                business,
                s["potentiel"],
                s["confiance"],
                status,
                Jsonb(ids),
                Jsonb(s),
            ),
        )
    c.execute(
        """UPDATE analysis_runs SET status='COMPLETED',finished_at=clock_timestamp()
        WHERE tenant_id=%s AND id=%s""",
        (tenant, aid),
    )
    return aid


def read_report(c, t, aid):
    row = c.execute(
        """SELECT quality_details FROM analysis_runs WHERE tenant_id=%s AND id=%s
        AND status='COMPLETED' AND parameters->>'scope'='FILE'""",
        (t, aid),
    ).fetchone()
    if not row:
        raise LookupError("Analyse introuvable")
    report = row["quality_details"]
    report.update(signaux=[], non_analysables=[], analysis_id=str(aid))
    for s in c.execute(
        """SELECT id,analysis_status,details FROM signals
        WHERE tenant_id=%s AND analysis_id=%s AND signal_type='SR' ORDER BY id""",
        (t, aid),
    ):
        group = "signaux" if s["analysis_status"] == "OK" else "non_analysables"
        report[group].append(dict(s["details"], id=str(s["id"])))
    return report
