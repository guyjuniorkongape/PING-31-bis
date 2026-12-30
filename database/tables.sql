-- PROBITA G2 | PostgreSQL 16 | Prototype local, données synthétiques uniquement.
BEGIN;
SET LOCAL search_path = public, pg_catalog;
DO $$ BEGIN
    IF current_database() <> 'probita' THEN RAISE EXCEPTION 'Base attendue : probita'; END IF;
END $$;

CREATE TABLE IF NOT EXISTS tenants (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name text NOT NULL,
    is_active boolean NOT NULL DEFAULT true,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS users (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id bigint REFERENCES tenants(id),
    email text NOT NULL UNIQUE CHECK (email = lower(btrim(email)) AND email <> ''),
    name text NOT NULL,
    password_hash text NOT NULL,
    role text NOT NULL CHECK (role IN ('ADMIN_CLIENT','HABILITE_MARGES','STANDARD','ADMIN_PLATEFORME')),
    can_import boolean NOT NULL DEFAULT false,
    is_active boolean NOT NULL DEFAULT true,
    created_at timestamptz NOT NULL DEFAULT now(),
    CHECK ((role = 'ADMIN_PLATEFORME') = (tenant_id IS NULL)),
    CHECK (NOT can_import OR role IN ('ADMIN_CLIENT','HABILITE_MARGES')),
    UNIQUE (tenant_id, id)
);

CREATE TABLE IF NOT EXISTS import_batches (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id bigint NOT NULL REFERENCES tenants(id),
    created_by bigint NOT NULL,
    mode text NOT NULL CHECK (mode IN ('FULL','MONTHLY')),
    status text NOT NULL DEFAULT 'PENDING' CHECK (status IN ('PENDING','REJECTED','FAILED','PUBLISHED')),
    period_start date NOT NULL,
    period_end date NOT NULL CHECK (period_end >= period_start),
    publish_seq bigint CHECK (publish_seq > 0),
    files jsonb NOT NULL,
    raw_data jsonb NOT NULL,
    quality_details jsonb NOT NULL,
    total_rows integer NOT NULL CHECK (total_rows >= 0),
    valid_rows integer NOT NULL CHECK (valid_rows >= 0),
    excluded_rows integer NOT NULL CHECK (excluded_rows >= 0),
    dq_score numeric(5,2) CHECK (dq_score BETWEEN 0 AND 100),
    created_at timestamptz NOT NULL DEFAULT now(),
    published_at timestamptz,
    CHECK (status <> 'REJECTED' OR dq_score IS NULL),
    CHECK ((status = 'PUBLISHED') = (publish_seq IS NOT NULL)),
    CHECK ((status = 'PUBLISHED') = (published_at IS NOT NULL)),
    CHECK (status <> 'PUBLISHED' OR total_rows = valid_rows + excluded_rows),
    UNIQUE (tenant_id, publish_seq),
    UNIQUE (tenant_id, id),
    FOREIGN KEY (tenant_id, created_by) REFERENCES users(tenant_id, id)
);

CREATE TABLE IF NOT EXISTS products (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id bigint NOT NULL REFERENCES tenants(id),
    batch_id bigint NOT NULL,
    source_ref jsonb NOT NULL,
    row_hash text NOT NULL,
    is_deleted boolean NOT NULL DEFAULT false,
    sku text NOT NULL,
    designation text,
    unit text,
    cout_cump_12m numeric(18,6),
    cout_6m_recent numeric(18,6),
    cout_6m_ant numeric(18,6),
    last_invoice_cost numeric(18,6),
    cost_mode text,
    cost_currency text,
    cout_dispo boolean NOT NULL,
    cost_reference_date date,
    grid_price numeric(18,6),
    remise_contractuelle numeric(12,6),
    UNIQUE (tenant_id, batch_id, sku),
    FOREIGN KEY (tenant_id, batch_id) REFERENCES import_batches(tenant_id, id)
);

CREATE TABLE IF NOT EXISTS customers (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id bigint NOT NULL REFERENCES tenants(id),
    batch_id bigint NOT NULL,
    source_ref jsonb NOT NULL,
    row_hash text NOT NULL,
    is_deleted boolean NOT NULL DEFAULT false,
    customer_id text NOT NULL CHECK (btrim(customer_id) <> ''),
    customer_name text,
    segment text,
    actif boolean,
    UNIQUE (tenant_id, batch_id, customer_id),
    FOREIGN KEY (tenant_id, batch_id) REFERENCES import_batches(tenant_id, id)
);

CREATE TABLE IF NOT EXISTS invoice_lines (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id bigint NOT NULL REFERENCES tenants(id),
    batch_id bigint NOT NULL,
    source_ref jsonb NOT NULL,
    row_hash text NOT NULL,
    is_deleted boolean NOT NULL DEFAULT false,
    invoice_number text NOT NULL CHECK (btrim(invoice_number) <> ''),
    line_number text,
    invoice_date date NOT NULL,
    customer_id text NOT NULL CHECK (btrim(customer_id) <> ''),
    sku text NOT NULL CHECK (btrim(sku) <> ''),
    quantity numeric(18,6) NOT NULL,
    unit_price_net numeric(18,6) NOT NULL,
    line_amount numeric(18,6) NOT NULL,
    customer_name text,
    description text,
    unit text,
    unit_price_list numeric(18,6),
    discount_pct numeric(12,6),
    currency char(3),
    credit_note boolean,
    contract_id text,
    sales_site text,
    segment text,
    sales_rep text,
    source_system text NOT NULL CHECK (btrim(source_system) <> ''),
    line_key text NOT NULL CHECK (btrim(line_key) <> ''),
    UNIQUE (tenant_id, batch_id, source_system, line_key),
    FOREIGN KEY (tenant_id, batch_id) REFERENCES import_batches(tenant_id, id)
);

CREATE TABLE IF NOT EXISTS price_grids (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id bigint NOT NULL REFERENCES tenants(id),
    batch_id bigint NOT NULL,
    source_ref jsonb NOT NULL,
    row_hash text NOT NULL,
    is_deleted boolean NOT NULL DEFAULT false,
    customer_id text NOT NULL CHECK (btrim(customer_id) <> ''),
    sku text NOT NULL,
    grid_price numeric(18,6),
    remise_contractuelle numeric(12,6),
    date_effet date NOT NULL,
    contract_id text,
    currency char(3),
    UNIQUE (tenant_id, batch_id, customer_id, sku, date_effet),
    FOREIGN KEY (tenant_id, batch_id) REFERENCES import_batches(tenant_id, id)
);

CREATE TABLE IF NOT EXISTS sales_assignments (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id bigint NOT NULL REFERENCES tenants(id),
    batch_id bigint NOT NULL,
    source_ref jsonb NOT NULL,
    row_hash text NOT NULL,
    is_deleted boolean NOT NULL DEFAULT false,
    customer_id text NOT NULL CHECK (btrim(customer_id) <> ''),
    sales_rep text,
    sales_rep_name text,
    team text,
    annual_discount_target numeric(12,6),
    reference_month date NOT NULL CHECK (extract(day FROM reference_month) = 1),
    UNIQUE (tenant_id, batch_id, customer_id, reference_month),
    FOREIGN KEY (tenant_id, batch_id) REFERENCES import_batches(tenant_id, id)
);

CREATE TABLE IF NOT EXISTS analysis_runs (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id bigint NOT NULL REFERENCES tenants(id),
    created_by bigint NOT NULL,
    as_of_date date NOT NULL,
    period_start date NOT NULL,
    period_end date NOT NULL CHECK (period_end >= period_start),
    snapshot_seq bigint NOT NULL CHECK (snapshot_seq >= 0),
    input_manifest jsonb NOT NULL,
    engine_versions jsonb NOT NULL,
    parameters jsonb NOT NULL,
    dq_score numeric(5,2) CHECK (dq_score BETWEEN 0 AND 100),
    quality_details jsonb,
    status text NOT NULL DEFAULT 'RUNNING' CHECK (status IN ('RUNNING','COMPLETED','FAILED')),
    started_at timestamptz NOT NULL DEFAULT now(),
    finished_at timestamptz,
    CHECK ((status = 'RUNNING') = (finished_at IS NULL)),
    CHECK (finished_at >= started_at),
    UNIQUE (tenant_id, id),
    FOREIGN KEY (tenant_id, created_by) REFERENCES users(tenant_id, id)
);

CREATE TABLE IF NOT EXISTS indicators (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id bigint NOT NULL REFERENCES tenants(id),
    analysis_id bigint NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    indicator_code text NOT NULL,
    scope jsonb NOT NULL,
    value numeric(24,8),
    unit text,
    details jsonb NOT NULL,
    analysis_status text CHECK (analysis_status IN ('OK','NON_ANALYSABLE')),
    missing_fields jsonb,
    FOREIGN KEY (tenant_id, analysis_id) REFERENCES analysis_runs(tenant_id, id)
);

CREATE TABLE IF NOT EXISTS signals (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id bigint NOT NULL REFERENCES tenants(id),
    analysis_id bigint NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    signal_type text NOT NULL CHECK (signal_type IN ('SR','ST')),
    rule_code text NOT NULL,
    rule_version text NOT NULL,
    scope jsonb NOT NULL,
    business_key text NOT NULL,
    observed_value numeric(24,8),
    observed_unit text,
    potential_max numeric(18,2),
    currency char(3),
    confidence_level text,
    confidence_score numeric(5,2) CHECK (confidence_score BETWEEN 0 AND 100),
    analysis_status text CHECK (analysis_status IN ('OK','NON_ANALYSABLE')),
    missing_fields jsonb,
    source_line_ids jsonb NOT NULL,
    details jsonb NOT NULL,
    FOREIGN KEY (tenant_id, analysis_id) REFERENCES analysis_runs(tenant_id, id)
);

CREATE TABLE IF NOT EXISTS strategies (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id bigint NOT NULL REFERENCES tenants(id),
    analysis_id bigint NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    strategy_code text NOT NULL,
    business_key text NOT NULL,
    scope jsonb NOT NULL,
    signal_ids jsonb NOT NULL,
    source_line_ids jsonb NOT NULL,
    potential_max numeric(18,2),
    currency char(3),
    confidence_score numeric(5,2) CHECK (confidence_score BETWEEN 0 AND 100),
    confidence_details jsonb,
    requires_human_review boolean,
    recommended_action text,
    prerequisites jsonb,
    analysis_status text CHECK (analysis_status IN ('OK','NON_ANALYSABLE')),
    missing_fields jsonb,
    details jsonb,
    CHECK (confidence_score >= 40 OR requires_human_review IS TRUE),
    FOREIGN KEY (tenant_id, analysis_id) REFERENCES analysis_runs(tenant_id, id)
);

CREATE TABLE IF NOT EXISTS status_history (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id bigint NOT NULL REFERENCES tenants(id),
    changed_by bigint NOT NULL,
    module_type text NOT NULL CHECK (module_type IN ('COMMERCE','STRATEGIE')),
    business_key text NOT NULL,
    status text NOT NULL,
    comment text,
    changed_at timestamptz NOT NULL DEFAULT now(),
    FOREIGN KEY (tenant_id, changed_by) REFERENCES users(tenant_id, id)
);

CREATE TABLE IF NOT EXISTS audit_logs (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id bigint NOT NULL REFERENCES tenants(id),
    actor_id bigint NOT NULL REFERENCES users(id),
    action text NOT NULL,
    resource_type text NOT NULL,
    resource_key text NOT NULL,
    result text,
    details jsonb,
    created_at timestamptz NOT NULL DEFAULT now()
);

-- Extension G2, installation initiale ou mise à niveau sans effacer les données.
ALTER TABLE public.tenants
 ADD COLUMN IF NOT EXISTS company_size text,
 ADD COLUMN IF NOT EXISTS sector text,
 ADD COLUMN IF NOT EXISTS annual_revenue numeric(18,2),
 ADD COLUMN IF NOT EXISTS employee_count integer CHECK (employee_count >= 0);
ALTER TABLE public.analysis_runs
 ADD COLUMN IF NOT EXISTS global_confidence numeric(5,2) CHECK(global_confidence BETWEEN 0 AND 100);
COMMIT;
