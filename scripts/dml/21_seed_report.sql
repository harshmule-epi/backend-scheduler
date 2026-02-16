-- =====================================================
-- DML Script: Seed tenant_X.reports
-- Sample Report Data
-- =====================================================
-- Note: Replace {SCHEMA} with actual tenant schema (e.g., tenant_1)

INSERT INTO {SCHEMA}.reports (
    tenant_id, department_id, schedule_run_id, run_id, report_type,
    report_name, file_name, report_format, file_path, file_size_kb,
    status, generated_by, generated_at, download_count, parameters,
    created_at
)
SELECT 
    1,  -- Tenant ID
    (SELECT id FROM {SCHEMA}.departments WHERE code = 'IM' LIMIT 1),
    (SELECT id FROM {SCHEMA}.schedule_runs ORDER BY id DESC LIMIT 1),
    (SELECT id FROM {SCHEMA}.schedule_runs ORDER BY id DESC LIMIT 1),
    'SCHEDULE_SUMMARY',
    'Schedule Summary Report - 2024-2025',
    'schedule_summary_2024_2025.pdf',
    'PDF',
    '/reports/schedule_summary_2024_2025.pdf',
    1024,
    'COMPLETED',
    (SELECT id FROM core.mst_users WHERE username = 'program_director' LIMIT 1),
    CURRENT_TIMESTAMP,
    5,
    '{"include_violations": true, "include_preferences": true}'::jsonb,
    CURRENT_TIMESTAMP
WHERE EXISTS (SELECT 1 FROM {SCHEMA}.schedule_runs)
    AND EXISTS (SELECT 1 FROM core.mst_users WHERE username = 'program_director')
ON CONFLICT DO NOTHING;

