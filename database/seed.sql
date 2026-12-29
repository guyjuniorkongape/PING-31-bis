-- PROBITA G2 | PostgreSQL 16 | Prototype local, données synthétiques uniquement.
BEGIN;
SET LOCAL search_path = public, pg_catalog;
DO $$ BEGIN
    IF current_database() <> 'probita' THEN RAISE EXCEPTION 'Base attendue : probita'; END IF;
END $$;

-- Facultatif. Deux entreprises fictives, comptes désactivés, aucun mot de passe utilisable.
DO $$
DECLARE t bigint; u bigint; b bigint; code text;
BEGIN
    FOREACH code IN ARRAY ARRAY['a','b'] LOOP
        IF EXISTS (SELECT 1 FROM users WHERE email='demo-' || code || '@probita.invalid') THEN CONTINUE; END IF;
        INSERT INTO tenants(name) VALUES ('DEMO G2 ' || upper(code)) RETURNING id INTO t;
        INSERT INTO users(tenant_id,email,name,password_hash,role,is_active)
        VALUES (t,'demo-' || code || '@probita.invalid','Demo','!','ADMIN_CLIENT',false) RETURNING id INTO u;
        INSERT INTO import_batches(tenant_id,created_by,mode,period_start,period_end,files,raw_data,quality_details,total_rows,valid_rows,excluded_rows)
        VALUES (t,u,'FULL','2026-01-01','2026-12-31','[]','[]','{"demo":true}',0,0,0) RETURNING id INTO b;
        INSERT INTO customers(tenant_id,batch_id,source_ref,row_hash,customer_id,customer_name)
        VALUES (t,b,'{"demo":true}',encode(sha256(convert_to('demo-' || code,'UTF8')),'hex'),'001','Client ' || upper(code));
        UPDATE import_batches SET status='PUBLISHED',published_at=now(),publish_seq=1 WHERE id=b;
    END LOOP;
END $$;

-- Création des administrateurs de test
-- Un administrateur par entreprise

INSERT INTO users (
    tenant_id,
    email,
    name,
    password_hash,
    role,
    can_import,
    is_active
)
SELECT
    u.tenant_id,
    v.email,
    v.label,
    '!',
    'ADMIN_CLIENT',
    true,
    true
FROM (
    VALUES
        ('demo-a@probita.invalid', 'admin@probita.test', 'Demo A'),
        ('demo-b@probita.invalid', 'admin-b@probita.test', 'Demo B')
) AS v(reference, email, label)

JOIN users u ON u.email = v.reference

WHERE NOT EXISTS (
    SELECT 1
    FROM users a
    WHERE a.email = v.email
)

ON CONFLICT (email) DO NOTHING;

COMMIT;
