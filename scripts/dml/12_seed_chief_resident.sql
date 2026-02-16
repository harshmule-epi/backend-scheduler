-- =====================================================
-- DML Script: Seed tenant_X.mst_chief_resident
-- Sample Chief Resident Data
-- =====================================================
-- Note: Replace {SCHEMA} with actual tenant schema (e.g., tenant_1)

INSERT INTO {SCHEMA}.mst_chief_resident (
    tenant_id, dept_id, username, email, password_hash,
    first_name, last_name, phone, status, is_active,
    assigned_from, assigned_to, email_verified, 
    created_by_username, created_at, updated_at
)
SELECT 
    1,  -- Tenant ID
    (SELECT id FROM {SCHEMA}.departments WHERE code = 'IM' LIMIT 1),
    'chief_resident_im',
    'chief.resident.im@montefiore.example.com',
    '$2b$12$LQv3c1yqBWVHxkd0LHAkCOYz6TtxMQJqhN8/LewY5GyYqJqJqJqJq',  -- Example hash
    'Chief',
    'Resident',
    '+1-555-0200',
    'ACTIVE',
    true,
    '2024-07-01 00:00:00'::TIMESTAMP,
    '2025-06-30 23:59:59'::TIMESTAMP,
    true,
    'montefiore_admin',
    CURRENT_TIMESTAMP,
    CURRENT_TIMESTAMP
WHERE EXISTS (SELECT 1 FROM {SCHEMA}.departments WHERE code = 'IM')
ON CONFLICT (username, tenant_id) DO NOTHING;

