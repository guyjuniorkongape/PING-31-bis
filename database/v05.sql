CREATE TABLE public.local_sessions (
 digest bytea PRIMARY KEY, tenant_id bigint NOT NULL, user_id bigint NOT NULL,
 expires timestamptz NOT NULL DEFAULT now()+interval '8 hours',
 FOREIGN KEY(tenant_id,user_id) REFERENCES public.users(tenant_id,id)
);
ALTER TABLE local_sessions ENABLE ROW LEVEL SECURITY;
ALTER TABLE local_sessions FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_scope ON local_sessions TO probita_backend
 USING (tenant_id=nullif(current_setting('app.tenant_id',true),'')::bigint);
GRANT SELECT, INSERT, DELETE ON local_sessions TO probita_backend;
GRANT SELECT(password_hash), INSERT(tenant_id,email,name,password_hash,role,can_import,is_active),
 UPDATE(email,name,password_hash,role,can_import,is_active) ON users TO probita_backend;
GRANT UPDATE(name,sector,employee_count,annual_revenue) ON tenants TO probita_backend;
GRANT SELECT ON audit_logs TO probita_backend;
COMMENT ON TABLE local_sessions IS 'PROBITA V0.5 local';
