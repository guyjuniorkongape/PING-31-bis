-- PROBITA G2 | PostgreSQL 16 | Prototype local, données synthétiques uniquement.
BEGIN;
SET LOCAL search_path = public, pg_catalog;
DO $$ BEGIN
    IF current_database() <> 'probita' THEN RAISE EXCEPTION 'Base attendue : probita'; END IF;
END $$;
CREATE INDEX IF NOT EXISTS ix_products ON products (tenant_id, sku);
CREATE INDEX IF NOT EXISTS ix_customers ON customers (tenant_id, customer_id);
CREATE INDEX IF NOT EXISTS ix_invoice_lines ON invoice_lines (tenant_id, source_system, line_key);
CREATE INDEX IF NOT EXISTS ix_price_grids ON price_grids (tenant_id, customer_id, sku, date_effet);
CREATE INDEX IF NOT EXISTS ix_sales_assignments ON sales_assignments (tenant_id, customer_id, reference_month);
CREATE INDEX IF NOT EXISTS ix_analysis_runs ON analysis_runs (tenant_id, snapshot_seq);
CREATE INDEX IF NOT EXISTS ix_indicators ON indicators (tenant_id, analysis_id, indicator_code);
CREATE INDEX IF NOT EXISTS ix_signals ON signals (tenant_id, analysis_id, rule_code);
CREATE INDEX IF NOT EXISTS ix_strategies ON strategies (tenant_id, analysis_id, strategy_code);
CREATE INDEX IF NOT EXISTS ix_status_history ON status_history (tenant_id, module_type, business_key, changed_at DESC);
CREATE INDEX IF NOT EXISTS ix_audit_logs ON audit_logs (tenant_id, created_at DESC);
CREATE INDEX IF NOT EXISTS ix_invoice_lines_date ON invoice_lines (tenant_id, invoice_date, customer_id);

-- Extension G2, installation initiale ou mise à niveau sans effacer les données.
CREATE INDEX IF NOT EXISTS ix_g2_batch_digest ON public.import_batches
 (tenant_id, ((files->0->>'sha256')), publish_seq DESC);
CREATE INDEX IF NOT EXISTS ix_g2_runs_history ON public.analysis_runs(tenant_id,id DESC);
COMMIT;
