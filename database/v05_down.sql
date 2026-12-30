REVOKE SELECT ON audit_logs FROM probita_backend;
REVOKE UPDATE(name,sector,employee_count,annual_revenue) ON tenants FROM probita_backend;
REVOKE SELECT(password_hash), INSERT(tenant_id,email,name,password_hash,role,can_import,is_active),
 UPDATE(email,name,password_hash,role,can_import,is_active) ON users FROM probita_backend;
DROP TABLE local_sessions;
