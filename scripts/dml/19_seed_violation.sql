-- =====================================================
-- DML Script: Seed tenant_X.violations
-- Sample Violation Data
-- =====================================================
-- Note: Replace {SCHEMA} with actual tenant schema (e.g., tenant_1)

INSERT INTO {SCHEMA}.violations (
    tenant_id, department_id, schedule_run_id, assignment_id, rule_id,
    resident_id, block_id, message, severity, resolved, created_at
)
SELECT 
    1,  -- Tenant ID
    (SELECT id FROM {SCHEMA}.departments WHERE code = 'IM' LIMIT 1),
    (SELECT id FROM {SCHEMA}.schedule_runs ORDER BY id DESC LIMIT 1),
    (SELECT id FROM {SCHEMA}.assignments ORDER BY id DESC LIMIT 1),
    (SELECT id FROM {SCHEMA}.rules WHERE rule_code = 'R002' LIMIT 1),
    (SELECT id FROM {SCHEMA}.residents WHERE email = 'alice.johnson@montefiore.example.com' LIMIT 1),
    (SELECT id FROM {SCHEMA}.blocks WHERE academic_year = '2024-2025' AND block_number = 1 LIMIT 1),
    'Resident worked 85 hours this week, exceeding the 80-hour limit',
    'Major',
    false,
    CURRENT_TIMESTAMP
WHERE EXISTS (SELECT 1 FROM {SCHEMA}.assignments)
    AND EXISTS (SELECT 1 FROM {SCHEMA}.rules WHERE rule_code = 'R002')
ON CONFLICT DO NOTHING;

