-- =====================================================
-- DML Script: Seed tenant_X.preferences
-- Sample Preference Data
-- =====================================================
-- Note: Replace {SCHEMA} with actual tenant schema (e.g., tenant_1)

INSERT INTO {SCHEMA}.preferences (
    tenant_id, department_id, resident_id, rotation_id, academic_year,
    rank, weight, notes, created_at, updated_at
)
SELECT 
    1,  -- Tenant ID
    (SELECT id FROM {SCHEMA}.departments WHERE code = 'IM' LIMIT 1),
    (SELECT id FROM {SCHEMA}.residents WHERE email = 'alice.johnson@montefiore.example.com' LIMIT 1),
    (SELECT id FROM {SCHEMA}.rotations WHERE code = 'IM-ICU' LIMIT 1),
    '2024-2025',
    1,  -- Highest preference
    1.0,
    'Strong interest in critical care',
    CURRENT_TIMESTAMP,
    CURRENT_TIMESTAMP
WHERE EXISTS (SELECT 1 FROM {SCHEMA}.residents WHERE email = 'alice.johnson@montefiore.example.com')
    AND EXISTS (SELECT 1 FROM {SCHEMA}.rotations WHERE code = 'IM-ICU')
ON CONFLICT (tenant_id, department_id, resident_id, rotation_id, academic_year) DO NOTHING;

INSERT INTO {SCHEMA}.preferences (
    tenant_id, department_id, resident_id, rotation_id, academic_year,
    rank, weight, notes, created_at, updated_at
)
SELECT 
    1,  -- Tenant ID
    (SELECT id FROM {SCHEMA}.departments WHERE code = 'IM' LIMIT 1),
    (SELECT id FROM {SCHEMA}.residents WHERE email = 'alice.johnson@montefiore.example.com' LIMIT 1),
    (SELECT id FROM {SCHEMA}.rotations WHERE code = 'IM-WARD' LIMIT 1),
    '2024-2025',
    2,  -- Second preference
    0.8,
    'Good learning opportunity',
    CURRENT_TIMESTAMP,
    CURRENT_TIMESTAMP
WHERE EXISTS (SELECT 1 FROM {SCHEMA}.residents WHERE email = 'alice.johnson@montefiore.example.com')
    AND EXISTS (SELECT 1 FROM {SCHEMA}.rotations WHERE code = 'IM-WARD')
ON CONFLICT (tenant_id, department_id, resident_id, rotation_id, academic_year) DO NOTHING;

