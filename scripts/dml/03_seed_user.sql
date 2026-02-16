-- =====================================================
-- DML Script: Seed core.mst_users
-- Sample User Data
-- =====================================================
-- Note: password_hash should be generated using bcrypt
-- Example: bcrypt.hashpw('password123', bcrypt.gensalt())

-- Insert platform admin (no tenant_id constraint, but we'll set it)
INSERT INTO core.mst_users (
    tenant_id, username, email, password_hash, first_name, last_name, 
    auth_provider, role_id, status, email_verified, created_at, updated_at
)
SELECT 
    1,  -- First tenant
    'platform_admin',
    'platform.admin@example.com',
    '$2b$12$LQv3c1yqBWVHxkd0LHAkCOYz6TtxMQJqhN8/LewY5GyYqJqJqJqJq',  -- Example hash (replace with actual)
    'Platform',
    'Administrator',
    'LOCAL',
    (SELECT id FROM core.mst_roles WHERE role_code = 'PLATFORM_ADMIN' LIMIT 1),
    'ACTIVE',
    true,
    CURRENT_TIMESTAMP,
    CURRENT_TIMESTAMP
WHERE EXISTS (SELECT 1 FROM core.mst_tenants WHERE id = 1)
    AND EXISTS (SELECT 1 FROM core.mst_roles WHERE role_code = 'PLATFORM_ADMIN')
ON CONFLICT (username) DO NOTHING;

-- Insert tenant admin for Montefiore
INSERT INTO core.mst_users (
    tenant_id, username, email, password_hash, first_name, last_name, phone,
    auth_provider, role_id, status, email_verified, created_at, updated_at
)
SELECT 
    1,  -- Montefiore tenant
    'montefiore_admin',
    'admin@montefiore.example.com',
    '$2b$12$LQv3c1yqBWVHxkd0LHAkCOYz6TtxMQJqhN8/LewY5GyYqJqJqJqJq',  -- Example hash
    'John',
    'Doe',
    '+1-555-0100',
    'LOCAL',
    (SELECT id FROM core.mst_roles WHERE role_code = 'TENANT_ADMIN' LIMIT 1),
    'ACTIVE',
    true,
    CURRENT_TIMESTAMP,
    CURRENT_TIMESTAMP
WHERE EXISTS (SELECT 1 FROM core.mst_tenants WHERE id = 1)
    AND EXISTS (SELECT 1 FROM core.mst_roles WHERE role_code = 'TENANT_ADMIN')
ON CONFLICT (username) DO NOTHING;

-- Insert program director
INSERT INTO core.mst_users (
    tenant_id, username, email, password_hash, first_name, last_name, phone,
    auth_provider, role_id, status, email_verified, created_at, updated_at
)
SELECT 
    1,  -- Montefiore tenant
    'program_director',
    'program.director@montefiore.example.com',
    '$2b$12$LQv3c1yqBWVHxkd0LHAkCOYz6TtxMQJqhN8/LewY5GyYqJqJqJqJq',  -- Example hash
    'Jane',
    'Smith',
    '+1-555-0101',
    'LOCAL',
    (SELECT id FROM core.mst_roles WHERE role_code = 'PROGRAM_DIRECTOR' LIMIT 1),
    'ACTIVE',
    true,
    CURRENT_TIMESTAMP,
    CURRENT_TIMESTAMP
WHERE EXISTS (SELECT 1 FROM core.mst_tenants WHERE id = 1)
    AND EXISTS (SELECT 1 FROM core.mst_roles WHERE role_code = 'PROGRAM_DIRECTOR')
ON CONFLICT (username) DO NOTHING;

