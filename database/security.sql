-- PROBITA G2 | PostgreSQL 16 | Prototype local, données synthétiques uniquement.
BEGIN;
SET LOCAL search_path = public, pg_catalog;
DO $$ BEGIN
    IF current_database() <> 'probita' THEN RAISE EXCEPTION 'Base attendue : probita'; END IF;
END $$;

-- Rôle technique de groupe sans connexion. Réservé au backend de confiance.
-- L'API doit vérifier le compte et ses droits avant SET LOCAL app.tenant_id.
-- Ne jamais attribuer ce rôle aux utilisateurs finaux.
DO $$ BEGIN
    IF to_regrole('probita_backend') IS NULL THEN
        CREATE ROLE probita_backend NOLOGIN NOSUPERUSER NOBYPASSRLS;
    ELSIF EXISTS (SELECT FROM pg_roles WHERE rolname='probita_backend'
        AND (rolsuper OR rolbypassrls OR rolcanlogin OR rolcreaterole OR rolcreatedb)) THEN
        RAISE EXCEPTION 'Rôle backend incompatible';
    END IF;
END $$;
GRANT USAGE ON SCHEMA public TO probita_backend;

ALTER TABLE tenants ENABLE ROW LEVEL SECURITY;
ALTER TABLE tenants FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_scope ON tenants;
CREATE POLICY tenant_scope ON tenants TO probita_backend
    USING (id = NULLIF(current_setting('app.tenant_id', true), '')::bigint)
    WITH CHECK (id = NULLIF(current_setting('app.tenant_id', true), '')::bigint);

ALTER TABLE users ENABLE ROW LEVEL SECURITY;
ALTER TABLE users FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_scope ON users;
CREATE POLICY tenant_scope ON users TO probita_backend
    USING (tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::bigint)
    WITH CHECK (tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::bigint);

ALTER TABLE import_batches ENABLE ROW LEVEL SECURITY;
ALTER TABLE import_batches FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_scope ON import_batches;
CREATE POLICY tenant_scope ON import_batches TO probita_backend
    USING (tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::bigint)
    WITH CHECK (tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::bigint);

ALTER TABLE products ENABLE ROW LEVEL SECURITY;
ALTER TABLE products FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_scope ON products;
CREATE POLICY tenant_scope ON products TO probita_backend
    USING (tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::bigint)
    WITH CHECK (tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::bigint);

ALTER TABLE customers ENABLE ROW LEVEL SECURITY;
ALTER TABLE customers FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_scope ON customers;
CREATE POLICY tenant_scope ON customers TO probita_backend
    USING (tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::bigint)
    WITH CHECK (tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::bigint);

ALTER TABLE invoice_lines ENABLE ROW LEVEL SECURITY;
ALTER TABLE invoice_lines FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_scope ON invoice_lines;
CREATE POLICY tenant_scope ON invoice_lines TO probita_backend
    USING (tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::bigint)
    WITH CHECK (tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::bigint);

ALTER TABLE price_grids ENABLE ROW LEVEL SECURITY;
ALTER TABLE price_grids FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_scope ON price_grids;
CREATE POLICY tenant_scope ON price_grids TO probita_backend
    USING (tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::bigint)
    WITH CHECK (tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::bigint);

ALTER TABLE sales_assignments ENABLE ROW LEVEL SECURITY;
ALTER TABLE sales_assignments FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_scope ON sales_assignments;
CREATE POLICY tenant_scope ON sales_assignments TO probita_backend
    USING (tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::bigint)
    WITH CHECK (tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::bigint);

ALTER TABLE analysis_runs ENABLE ROW LEVEL SECURITY;
ALTER TABLE analysis_runs FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_scope ON analysis_runs;
CREATE POLICY tenant_scope ON analysis_runs TO probita_backend
    USING (tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::bigint)
    WITH CHECK (tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::bigint);

ALTER TABLE indicators ENABLE ROW LEVEL SECURITY;
ALTER TABLE indicators FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_scope ON indicators;
CREATE POLICY tenant_scope ON indicators TO probita_backend
    USING (tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::bigint)
    WITH CHECK (tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::bigint);

ALTER TABLE signals ENABLE ROW LEVEL SECURITY;
ALTER TABLE signals FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_scope ON signals;
CREATE POLICY tenant_scope ON signals TO probita_backend
    USING (tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::bigint)
    WITH CHECK (tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::bigint);

ALTER TABLE strategies ENABLE ROW LEVEL SECURITY;
ALTER TABLE strategies FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_scope ON strategies;
CREATE POLICY tenant_scope ON strategies TO probita_backend
    USING (tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::bigint)
    WITH CHECK (tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::bigint);

ALTER TABLE status_history ENABLE ROW LEVEL SECURITY;
ALTER TABLE status_history FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_scope ON status_history;
CREATE POLICY tenant_scope ON status_history TO probita_backend
    USING (tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::bigint)
    WITH CHECK (tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::bigint);

ALTER TABLE audit_logs ENABLE ROW LEVEL SECURITY;
ALTER TABLE audit_logs FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_scope ON audit_logs;
CREATE POLICY tenant_scope ON audit_logs TO probita_backend
    USING (tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::bigint)
    WITH CHECK (tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::bigint);

GRANT SELECT ON tenants TO probita_backend;
GRANT SELECT (id,tenant_id,email,name,role,can_import,is_active,created_at) ON users TO probita_backend;
GRANT SELECT, INSERT ON import_batches, products, customers, invoice_lines, price_grids,
    sales_assignments, analysis_runs, indicators, signals, strategies, status_history TO probita_backend;
GRANT UPDATE ON import_batches, analysis_runs TO probita_backend;
GRANT INSERT ON audit_logs TO probita_backend;

-- Les versions sont ajoutées avant la publication / clôture dans la même transaction.
CREATE OR REPLACE FUNCTION public.probita_guard() RETURNS trigger LANGUAGE plpgsql
SET search_path = pg_catalog, public AS $$
DECLARE state text;
BEGIN
    IF TG_TABLE_NAME IN ('audit_logs','status_history') THEN
        RAISE EXCEPTION 'Journal en ajout seul';
    ELSIF TG_TABLE_NAME IN ('import_batches','analysis_runs') THEN
        IF OLD.status NOT IN ('PENDING','RUNNING') THEN
            RAISE EXCEPTION 'Historique verrouillé';
        END IF;
        IF TG_OP = 'DELETE' THEN RETURN OLD; END IF;
        IF NEW.tenant_id <> OLD.tenant_id OR NEW.id <> OLD.id THEN
            RAISE EXCEPTION 'Identité immuable';
        END IF;
    ELSE
        IF TG_OP <> 'INSERT' THEN RAISE EXCEPTION 'Créer une nouvelle version'; END IF;
        IF TG_TABLE_NAME IN ('indicators','signals','strategies') THEN
            SELECT status INTO state FROM public.analysis_runs
                WHERE tenant_id=NEW.tenant_id AND id=NEW.analysis_id FOR UPDATE;
            IF state IS DISTINCT FROM 'RUNNING' THEN RAISE EXCEPTION 'Analyse non ouverte'; END IF;
        ELSE
            SELECT status INTO state FROM public.import_batches
                WHERE tenant_id=NEW.tenant_id AND id=NEW.batch_id FOR UPDATE;
            IF state IS DISTINCT FROM 'PENDING' THEN RAISE EXCEPTION 'Lot non ouvert'; END IF;
        END IF;
    END IF;
    RETURN NEW;
END $$;
CREATE OR REPLACE TRIGGER history_guard BEFORE UPDATE OR DELETE ON import_batches FOR EACH ROW EXECUTE FUNCTION public.probita_guard();
CREATE OR REPLACE TRIGGER history_guard BEFORE INSERT OR UPDATE OR DELETE ON products FOR EACH ROW EXECUTE FUNCTION public.probita_guard();
CREATE OR REPLACE TRIGGER history_guard BEFORE INSERT OR UPDATE OR DELETE ON customers FOR EACH ROW EXECUTE FUNCTION public.probita_guard();
CREATE OR REPLACE TRIGGER history_guard BEFORE INSERT OR UPDATE OR DELETE ON invoice_lines FOR EACH ROW EXECUTE FUNCTION public.probita_guard();
CREATE OR REPLACE TRIGGER history_guard BEFORE INSERT OR UPDATE OR DELETE ON price_grids FOR EACH ROW EXECUTE FUNCTION public.probita_guard();
CREATE OR REPLACE TRIGGER history_guard BEFORE INSERT OR UPDATE OR DELETE ON sales_assignments FOR EACH ROW EXECUTE FUNCTION public.probita_guard();
CREATE OR REPLACE TRIGGER history_guard BEFORE UPDATE OR DELETE ON analysis_runs FOR EACH ROW EXECUTE FUNCTION public.probita_guard();
CREATE OR REPLACE TRIGGER history_guard BEFORE INSERT OR UPDATE OR DELETE ON indicators FOR EACH ROW EXECUTE FUNCTION public.probita_guard();
CREATE OR REPLACE TRIGGER history_guard BEFORE INSERT OR UPDATE OR DELETE ON signals FOR EACH ROW EXECUTE FUNCTION public.probita_guard();
CREATE OR REPLACE TRIGGER history_guard BEFORE INSERT OR UPDATE OR DELETE ON strategies FOR EACH ROW EXECUTE FUNCTION public.probita_guard();
CREATE OR REPLACE TRIGGER history_guard BEFORE UPDATE OR DELETE ON status_history FOR EACH ROW EXECUTE FUNCTION public.probita_guard();
CREATE OR REPLACE TRIGGER history_guard BEFORE UPDATE OR DELETE ON audit_logs FOR EACH ROW EXECUTE FUNCTION public.probita_guard();

-- Extension G2, installation initiale ou mise à niveau sans effacer les données.
-- Aucun mot de passe dans le dépôt. Définir le mot de passe avec psql.
DO $$ BEGIN
 IF to_regrole('probita_api') IS NULL THEN
   CREATE ROLE probita_api LOGIN NOINHERIT NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS;
 ELSIF EXISTS(SELECT FROM pg_roles WHERE rolname='probita_api' AND
  (rolsuper OR rolbypassrls OR rolcreaterole OR rolcreatedb OR rolinherit OR NOT rolcanlogin)) THEN
   RAISE EXCEPTION 'Rôle existant incompatible';
 END IF;
END $$;
GRANT probita_backend TO probita_api;
GRANT CONNECT ON DATABASE probita TO probita_api;
COMMIT;
