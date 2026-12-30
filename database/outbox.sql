CREATE TABLE IF NOT EXISTS sync_outbox (
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
 event_id uuid NOT NULL DEFAULT gen_random_uuid() UNIQUE,
 tenant_id bigint NOT NULL,
 analysis_id bigint NOT NULL,
 feedback_id bigint REFERENCES status_history(id),
 state text NOT NULL DEFAULT 'pending' CHECK (state IN ('pending','failed','conflict','synced')),
 attempts integer NOT NULL DEFAULT 0,
 next_try timestamptz NOT NULL DEFAULT now(),
 committed_at timestamptz,
 reason text,
 UNIQUE NULLS NOT DISTINCT (tenant_id, analysis_id, feedback_id),
 UNIQUE (tenant_id, id),
 FOREIGN KEY (tenant_id,analysis_id) REFERENCES analysis_runs(tenant_id,id)
);
CREATE INDEX IF NOT EXISTS sync_queue ON sync_outbox(tenant_id,id) WHERE state <> 'synced';
CREATE TABLE IF NOT EXISTS sync_attempts (
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
 tenant_id bigint NOT NULL,
 task bigint NOT NULL,
 state text NOT NULL,
 reason text,
 attempted_at timestamptz NOT NULL DEFAULT clock_timestamp(),
 FOREIGN KEY (tenant_id,task) REFERENCES sync_outbox(tenant_id,id)
);
GRANT SELECT, INSERT ON sync_outbox, sync_attempts TO probita_backend;
GRANT UPDATE(state,attempts,next_try,committed_at,reason) ON sync_outbox TO probita_backend;
