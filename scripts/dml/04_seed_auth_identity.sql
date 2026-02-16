-- =====================================================
-- DML Script: Seed core.auth_identity
-- Sample Auth Identity Data
-- =====================================================
-- Note: This should be populated automatically when users are created
-- This is example data showing the structure

-- Insert auth identity for platform admin
INSERT INTO core.auth_identity (
    login_type, reference_id, username, password_hash, tenant_id, 
    is_active, created_at, updated_at
)
SELECT 
    'ADMIN'::core.login_type_enum,
    (SELECT id FROM core.mst_users WHERE username = 'platform_admin' LIMIT 1),
    'platform_admin',
    '$2b$12$LQv3c1yqBWVHxkd0LHAkCOYz6TtxMQJqhN8/LewY5GyYqJqJqJqJq',  -- Example hash
    1,  -- Tenant ID
    true,
    CURRENT_TIMESTAMP,
    CURRENT_TIMESTAMP
WHERE EXISTS (SELECT 1 FROM core.mst_users WHERE username = 'platform_admin')
ON CONFLICT (login_type, username, tenant_id) DO NOTHING;

-- Insert auth identity for tenant admin
INSERT INTO core.auth_identity (
    login_type, reference_id, username, password_hash, tenant_id, 
    is_active, created_at, updated_at
)
SELECT 
    'ADMIN'::core.login_type_enum,
    (SELECT id FROM core.mst_users WHERE username = 'montefiore_admin' LIMIT 1),
    'montefiore_admin',
    '$2b$12$LQv3c1yqBWVHxkd0LHAkCOYz6TtxMQJqhN8/LewY5GyYqJqJqJqJq',  -- Example hash
    1,  -- Tenant ID
    true,
    CURRENT_TIMESTAMP,
    CURRENT_TIMESTAMP
WHERE EXISTS (SELECT 1 FROM core.mst_users WHERE username = 'montefiore_admin')
ON CONFLICT (login_type, username, tenant_id) DO NOTHING;

-- Note: CHIEF_RESIDENT and RESIDENT auth identities should be created
-- when chief residents and residents are created in tenant schemas

