-- =====================================================
-- DML Script: Seed tenant_X.departments
-- Department Data from Production Database
-- =====================================================
-- Note: Replace {SCHEMA} with actual tenant schema (e.g., tenant_1)

-- 1. Internal Medicine
INSERT INTO {SCHEMA}.departments (
    tenant_id, name, code, specialty, program_director_id, 
    configuration, status, created_at, updated_at, created_by
)
SELECT 
    1,
    'Internal Medicine',
    'IM',
    'General Internal Medicine',
    NULL,
    '{"limits": {"max_icu_blocks": 3, "min_vacation_gap_weeks": 12}, "cohorts": ["A", "B", "C", "D"], "weights": {"fairness_weight": 0.7, "preference_weight": 0.3}, "features": {"enable_auto_schedule": true, "enable_swap_requests": true}, "pgy_levels": [1, 2, 3], "max_icu_blocks": 2, "blocks_per_year": 13, "scheduling_rules": {"allow_nights": true, "clinic_pattern": "6+2", "no_consecutive_nights": true}, "academic_year_start": "2024-07-01", "min_vacation_gap_weeks": 2}'::jsonb,
    'ACTIVE',
    '2025-11-21 17:27:02.355185'::timestamp,
    '2025-12-10 12:27:42.687973'::timestamp,
    5
WHERE EXISTS (SELECT 1 FROM core.mst_tenants WHERE id = 1)
  AND NOT EXISTS (SELECT 1 FROM {SCHEMA}.departments WHERE code = 'IM' AND tenant_id = 1);

-- 2. Surgery
INSERT INTO {SCHEMA}.departments (
    tenant_id, name, code, specialty, program_director_id, 
    configuration, status, created_at, updated_at, created_by
)
SELECT 
    1,
    'Surgery',
    'SURG',
    'Surgery',
    NULL,
    '{"limits": {"max_call_shifts_per_month": 6}, "cohorts": ["A", "B"], "weights": {"fairness_weight": 1.0}, "features": {"enable_auto_schedule": true, "enable_manual_override": true}, "pgy_levels": [1, 2, 3], "max_icu_blocks": 2, "blocks_per_year": 13, "scheduling_rules": {"allow_nights": true, "max_consecutive_nights": 2}, "academic_year_start": "2024-07-01", "min_vacation_gap_weeks": 2}'::jsonb,
    'ACTIVE',
    '2025-12-10 12:02:20.032067'::timestamp,
    '2025-12-10 12:27:42.687973'::timestamp,
    NULL
WHERE EXISTS (SELECT 1 FROM core.mst_tenants WHERE id = 1)
  AND NOT EXISTS (SELECT 1 FROM {SCHEMA}.departments WHERE code = 'SURG' AND tenant_id = 1);

-- 3. Pediatrics
INSERT INTO {SCHEMA}.departments (
    tenant_id, name, code, specialty, program_director_id, 
    configuration, status, created_at, updated_at, created_by
)
SELECT 
    1,
    'Pediatrics',
    'PEDS',
    'Pediatrics',
    NULL,
    '{"limits": {"max_picu_blocks": 4, "max_weekend_shifts_per_month": 2}, "cohorts": ["A", "B", "C"], "weights": {"fairness_weight": 0.6, "preference_weight": 0.4}, "features": {"enable_parental_leave_tracking": true}, "pgy_levels": [1, 2, 3], "max_icu_blocks": 2, "blocks_per_year": 13, "scheduling_rules": {"allow_weekends": true, "no_post_call_clinic": true}, "academic_year_start": "2024-07-01", "min_vacation_gap_weeks": 2}'::jsonb,
    'ACTIVE',
    '2025-12-10 12:02:20.032067'::timestamp,
    '2025-12-10 12:27:42.687973'::timestamp,
    NULL
WHERE EXISTS (SELECT 1 FROM core.mst_tenants WHERE id = 1)
  AND NOT EXISTS (SELECT 1 FROM {SCHEMA}.departments WHERE code = 'PEDS' AND tenant_id = 1);

-- 4. Neurology
INSERT INTO {SCHEMA}.departments (
    tenant_id, name, code, specialty, program_director_id, 
    configuration, status, created_at, updated_at, created_by
)
SELECT 
    1,
    'Neurology',
    'NEURO',
    'Neurology',
    NULL,
    '{"limits": {"max_icu_blocks": 2}, "cohorts": ["A", "B"], "weights": {"fairness_weight": 0.8, "preference_weight": 0.2}, "features": {"enable_cross_coverage": true}, "pgy_levels": [1, 2, 3], "max_icu_blocks": 2, "blocks_per_year": 13, "scheduling_rules": {"allow_nights": true, "max_consecutive_nights": 3}, "academic_year_start": "2024-07-01", "min_vacation_gap_weeks": 2}'::jsonb,
    'ACTIVE',
    '2025-12-10 12:02:20.032067'::timestamp,
    '2025-12-10 12:27:42.687973'::timestamp,
    NULL
WHERE EXISTS (SELECT 1 FROM core.mst_tenants WHERE id = 1)
  AND NOT EXISTS (SELECT 1 FROM {SCHEMA}.departments WHERE code = 'NEURO' AND tenant_id = 1);

-- 5. Emergency Medicine
INSERT INTO {SCHEMA}.departments (
    tenant_id, name, code, specialty, program_director_id, 
    configuration, status, created_at, updated_at, created_by
)
SELECT 
    1,
    'Emergency Medicine',
    'EM',
    'Emergency Medicine',
    NULL,
    '{"limits": {"max_night_shifts_per_block": 5}, "cohorts": ["A", "B", "C"], "weights": {"fairness_weight": 1.0}, "features": {"enable_shift_trading": true}, "pgy_levels": [1, 2, 3], "max_icu_blocks": 2, "blocks_per_year": 13, "scheduling_rules": {"shift_based": true, "allow_back_to_back_shifts": false}, "academic_year_start": "2024-07-01", "min_vacation_gap_weeks": 2}'::jsonb,
    'ACTIVE',
    '2025-12-10 12:02:20.032067'::timestamp,
    '2025-12-10 12:27:42.687973'::timestamp,
    NULL
WHERE EXISTS (SELECT 1 FROM core.mst_tenants WHERE id = 1)
  AND NOT EXISTS (SELECT 1 FROM {SCHEMA}.departments WHERE code = 'EM' AND tenant_id = 1);

-- 6. Family Medicine
INSERT INTO {SCHEMA}.departments (
    tenant_id, name, code, specialty, program_director_id, 
    configuration, status, created_at, updated_at, created_by
)
SELECT 
    1,
    'Family Medicine',
    'FM',
    'Family Medicine',
    NULL,
    '{"limits": {"max_call_blocks": 2}, "cohorts": ["A", "B"], "weights": {"fairness_weight": 0.5, "preference_weight": 0.5}, "features": {"enable_longitudinal_clinic": true}, "pgy_levels": [1, 2, 3], "max_icu_blocks": 2, "blocks_per_year": 13, "scheduling_rules": {"no_nights": true, "clinic_heavy": true}, "academic_year_start": "2024-07-01", "min_vacation_gap_weeks": 2}'::jsonb,
    'ACTIVE',
    '2025-12-10 12:02:20.032067'::timestamp,
    '2025-12-10 12:27:42.687973'::timestamp,
    NULL
WHERE EXISTS (SELECT 1 FROM core.mst_tenants WHERE id = 1)
  AND NOT EXISTS (SELECT 1 FROM {SCHEMA}.departments WHERE code = 'FM' AND tenant_id = 1);

-- 7. Psychiatry
INSERT INTO {SCHEMA}.departments (
    tenant_id, name, code, specialty, program_director_id, 
    configuration, status, created_at, updated_at, created_by
)
SELECT 
    1,
    'Psychiatry',
    'PSYCH',
    'Psychiatry',
    NULL,
    '{"limits": {"max_call_blocks": 3}, "cohorts": ["A", "B"], "weights": {"fairness_weight": 0.4, "preference_weight": 0.6}, "features": {"enable_remote_coverage": true}, "pgy_levels": [1, 2, 3], "max_icu_blocks": 2, "blocks_per_year": 13, "scheduling_rules": {"allow_weekends": true, "no_consecutive_nights": true}, "academic_year_start": "2024-07-01", "min_vacation_gap_weeks": 2}'::jsonb,
    'ACTIVE',
    '2025-12-10 12:02:20.032067'::timestamp,
    '2025-12-10 12:27:42.687973'::timestamp,
    NULL
WHERE EXISTS (SELECT 1 FROM core.mst_tenants WHERE id = 1)
  AND NOT EXISTS (SELECT 1 FROM {SCHEMA}.departments WHERE code = 'PSYCH' AND tenant_id = 1);

-- 8. Obstetrics and Gynecology
INSERT INTO {SCHEMA}.departments (
    tenant_id, name, code, specialty, program_director_id, 
    configuration, status, created_at, updated_at, created_by
)
SELECT 
    1,
    'Obstetrics and Gynecology',
    'OBGYN',
    'Obstetrics and Gynecology',
    NULL,
    '{"limits": {"max_consecutive_nights": 2}, "cohorts": ["A", "B"], "weights": {"fairness_weight": 0.9}, "features": {"enable_call_pooling": true}, "pgy_levels": [1, 2, 3], "max_icu_blocks": 2, "blocks_per_year": 13, "scheduling_rules": {"allow_nights": true, "labor_and_delivery_coverage": true}, "academic_year_start": "2024-07-01", "min_vacation_gap_weeks": 2}'::jsonb,
    'ACTIVE',
    '2025-12-10 12:02:20.032067'::timestamp,
    '2025-12-10 12:27:42.687973'::timestamp,
    NULL
WHERE EXISTS (SELECT 1 FROM core.mst_tenants WHERE id = 1)
  AND NOT EXISTS (SELECT 1 FROM {SCHEMA}.departments WHERE code = 'OBGYN' AND tenant_id = 1);

-- 9. Anesthesiology
INSERT INTO {SCHEMA}.departments (
    tenant_id, name, code, specialty, program_director_id, 
    configuration, status, created_at, updated_at, created_by
)
SELECT 
    1,
    'Anesthesiology',
    'ANES',
    'Anesthesiology',
    NULL,
    '{"limits": {"max_overnight_calls_per_month": 4}, "cohorts": ["A", "B"], "weights": {"fairness_weight": 1.0}, "features": {"enable_case_type_balancing": true}, "pgy_levels": [1, 2, 3], "max_icu_blocks": 2, "blocks_per_year": 13, "scheduling_rules": {"shift_based": true, "early_start_required": true}, "academic_year_start": "2024-07-01", "min_vacation_gap_weeks": 2}'::jsonb,
    'ACTIVE',
    '2025-12-10 12:02:20.032067'::timestamp,
    '2025-12-10 12:27:42.687973'::timestamp,
    NULL
WHERE EXISTS (SELECT 1 FROM core.mst_tenants WHERE id = 1)
  AND NOT EXISTS (SELECT 1 FROM {SCHEMA}.departments WHERE code = 'ANES' AND tenant_id = 1);

-- 10. TEST (Inactive)
INSERT INTO {SCHEMA}.departments (
    tenant_id, name, code, specialty, program_director_id, 
    configuration, status, created_at, updated_at, created_by
)
SELECT 
    1,
    'TEST',
    'TST',
    'Testing',
    NULL,
    '{"cohorts": ["A", "B", "C"], "pgy_levels": [1, 2], "max_icu_blocks": 4, "blocks_per_year": 26, "academic_year_start": "2025-07-01", "min_vacation_gap_weeks": 2}'::jsonb,
    'INACTIVE',
    '2025-12-10 11:39:08.0671'::timestamp,
    '2025-12-12 11:07:08.838052'::timestamp,
    NULL
WHERE EXISTS (SELECT 1 FROM core.mst_tenants WHERE id = 1)
  AND NOT EXISTS (SELECT 1 FROM {SCHEMA}.departments WHERE code = 'TST' AND tenant_id = 1);

-- 11. TST (Inactive)
INSERT INTO {SCHEMA}.departments (
    tenant_id, name, code, specialty, program_director_id, 
    configuration, status, created_at, updated_at, created_by
)
SELECT 
    1,
    'TST',
    'TSTN',
    'Testing',
    NULL,
    '{"cohorts": ["A", "B", "C", "D"], "pgy_levels": [1, 2, 3], "max_icu_blocks": 4, "blocks_per_year": 13, "academic_year_start": "2025-07-01", "min_vacation_gap_weeks": 2}'::jsonb,
    'INACTIVE',
    '2025-12-10 11:43:57.007765'::timestamp,
    '2025-12-12 11:07:08.838052'::timestamp,
    NULL
WHERE EXISTS (SELECT 1 FROM core.mst_tenants WHERE id = 1)
  AND NOT EXISTS (SELECT 1 FROM {SCHEMA}.departments WHERE code = 'TSTN' AND tenant_id = 1);

-- 12. Intensive Care Unit (Inactive)
INSERT INTO {SCHEMA}.departments (
    tenant_id, name, code, specialty, program_director_id, 
    configuration, status, created_at, updated_at, created_by
)
SELECT 
    1,
    'Intensive Care Unit',
    'ICU',
    'Intensive Care',
    1,
    '{"cohorts": ["C", "D", "A", "B"], "pgy_levels": [3], "max_icu_blocks": 4, "blocks_per_year": 26, "academic_year_start": "2025-07-01", "min_vacation_gap_weeks": 1}'::jsonb,
    'INACTIVE',
    '2025-12-19 08:29:24.770864'::timestamp,
    '2025-12-19 14:03:01.453266'::timestamp,
    7
WHERE EXISTS (SELECT 1 FROM core.mst_tenants WHERE id = 1)
  AND NOT EXISTS (SELECT 1 FROM {SCHEMA}.departments WHERE code = 'ICU' AND tenant_id = 1);

-- 13. ICCUU (Inactive)
INSERT INTO {SCHEMA}.departments (
    tenant_id, name, code, specialty, program_director_id, 
    configuration, status, created_at, updated_at, created_by
)
SELECT 
    1,
    'ICUU',
    'ICUU',
    'ICUU',
    1,
    '{"cohorts": ["A", "B"], "pgy_levels": [1, 2], "max_icu_blocks": 2, "blocks_per_year": 26, "academic_year_start": "2025-07-01", "min_vacation_gap_weeks": 2}'::jsonb,
    'INACTIVE',
    '2025-12-22 11:01:44.096913'::timestamp,
    '2025-12-22 16:40:02.094987'::timestamp,
    7
WHERE EXISTS (SELECT 1 FROM core.mst_tenants WHERE id = 1)
  AND NOT EXISTS (SELECT 1 FROM {SCHEMA}.departments WHERE code = 'ICUU' AND tenant_id = 1);

-- 14. ICU (Inactive)
INSERT INTO {SCHEMA}.departments (
    tenant_id, name, code, specialty, program_director_id, 
    configuration, status, created_at, updated_at, created_by
)
SELECT 
    1,
    'ICU',
    'ICOU',
    'ICUU',
    1,
    '{"cohorts": ["A", "B"], "pgy_levels": [1, 2], "max_icu_blocks": 2, "blocks_per_year": 26, "academic_year_start": "2025-07-01", "min_vacation_gap_weeks": 2}'::jsonb,
    'INACTIVE',
    '2025-12-22 11:20:51.14757'::timestamp,
    '2025-12-22 16:51:54.357243'::timestamp,
    7
WHERE EXISTS (SELECT 1 FROM core.mst_tenants WHERE id = 1)
  AND NOT EXISTS (SELECT 1 FROM {SCHEMA}.departments WHERE code = 'ICOU' AND tenant_id = 1);
