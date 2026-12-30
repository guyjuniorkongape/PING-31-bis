CREATE TABLE IF NOT EXISTS sync_receipts (
 tenant_id bigint NOT NULL,
 event_id uuid NOT NULL,
 fingerprint text NOT NULL,
 analysis_id bigint NOT NULL,
 feedback_id bigint REFERENCES status_history(id),
 committed_at timestamptz NOT NULL DEFAULT clock_timestamp(),
 PRIMARY KEY(tenant_id,event_id),
 UNIQUE NULLS NOT DISTINCT(tenant_id,analysis_id,feedback_id),
 FOREIGN KEY (tenant_id,analysis_id) REFERENCES analysis_runs(tenant_id,id)
);
GRANT SELECT,INSERT ON sync_receipts TO probita_backend;
