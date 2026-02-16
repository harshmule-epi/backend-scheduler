-- =====================================================
-- SEED DATA FOR DEPARTMENTS TABLE
-- TQ-Montifiore Multi-Tenant Scheduling System
-- =====================================================
-- 
-- This script inserts default departments into tenant_1.departments table.
-- Run this after creating the database structure and tenant schema.
--
-- Usage:
--   psql -U postgres -d database_name -f seed_departments.sql
--
-- Prerequisites:
--   - Tenant schema (tenant_1) must exist
--   - Tenant with id=1 must exist in core.mst_tenants
--   - Users must exist in core.mst_users (specifically TenantAdmin with id=6)
--
-- Note: This script resets the sequence to start from 1 and uses
-- explicit IDs to ensure consistent numbering.
-- All departments are created by TenantAdmin (user_id=6).
-- =====================================================

-- Set the schema search path
SET search_path = tenant_1, core, public;

-- Reset the sequence to start from 1
SELECT setval('tenant_1.departments_id_seq', 1, false);

-- Verify TenantAdmin exists
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM core.mst_users WHERE id = 2 AND role_id = 2) THEN
        RAISE EXCEPTION 'TenantAdmin (user_id=2) must exist in core.mst_users before creating departments. Please run seed_mst_users.sql first.';
    END IF;
END $$;

-- =====================================================
-- INTERNAL MEDICINE
-- =====================================================
INSERT INTO tenant_1.departments (
    id, tenant_id, name, code, specialty, configuration, 
    status, created_at, updated_at, created_by
) VALUES (
    1, 1, 'Internal Medicine', 'IM', 'General Internal Medicine',
    '{"limits": {"max_icu_blocks": 3, "min_vacation_gap_weeks": 12}, "cohorts": ["A", "B", "C", "D"], "weights": {"fairness_weight": 0.7, "preference_weight": 0.3}, "features": {"enable_auto_schedule": true, "enable_swap_requests": true}, "pgy_levels": [1, 2, 3], "max_icu_blocks": 2, "blocks_per_year": 13, "scheduling_rules": {"allow_nights": true, "clinic_pattern": "6+2", "no_consecutive_nights": true}, "academic_year_start": "2024-07-01", "min_vacation_gap_weeks": 2}'::jsonb,
    'ACTIVE', '2025-11-21 17:27:02.355185', '2025-12-10 12:27:42.687973', 2
)
ON CONFLICT (id) DO UPDATE SET
    tenant_id = EXCLUDED.tenant_id,
    name = EXCLUDED.name,
    code = EXCLUDED.code,
    specialty = EXCLUDED.specialty,
    configuration = EXCLUDED.configuration,
    status = EXCLUDED.status,
    updated_at = EXCLUDED.updated_at,
    created_by = EXCLUDED.created_by;

-- =====================================================
-- SURGERY
-- =====================================================
INSERT INTO tenant_1.departments (
    id, tenant_id, name, code, specialty, configuration, 
    status, created_at, updated_at, created_by
) VALUES (
    2, 1, 'Surgery', 'SURG', 'Surgery',
    '{"limits": {"max_call_shifts_per_month": 6}, "cohorts": ["A", "B"], "weights": {"fairness_weight": 1.0}, "features": {"enable_auto_schedule": true, "enable_manual_override": true}, "pgy_levels": [1, 2, 3], "max_icu_blocks": 2, "blocks_per_year": 13, "scheduling_rules": {"allow_nights": true, "max_consecutive_nights": 2}, "academic_year_start": "2024-07-01", "min_vacation_gap_weeks": 2}'::jsonb,
    'ACTIVE', '2025-12-10 12:02:20.032067', '2025-12-10 12:27:42.687973', NULL
)
ON CONFLICT (id) DO UPDATE SET
    tenant_id = EXCLUDED.tenant_id,
    name = EXCLUDED.name,
    code = EXCLUDED.code,
    specialty = EXCLUDED.specialty,
    configuration = EXCLUDED.configuration,
    status = EXCLUDED.status,
    updated_at = EXCLUDED.updated_at,
    created_by = EXCLUDED.created_by;

-- =====================================================
-- PEDIATRICS
-- =====================================================
INSERT INTO tenant_1.departments (
    id, tenant_id, name, code, specialty, configuration, 
    status, created_at, updated_at, created_by
) VALUES (
    3, 1, 'Pediatrics', 'PEDS', 'Pediatrics',
    '{"limits": {"max_picu_blocks": 4, "max_weekend_shifts_per_month": 2}, "cohorts": ["A", "B", "C"], "weights": {"fairness_weight": 0.6, "preference_weight": 0.4}, "features": {"enable_parental_leave_tracking": true}, "pgy_levels": [1, 2, 3], "max_icu_blocks": 2, "blocks_per_year": 13, "scheduling_rules": {"allow_weekends": true, "no_post_call_clinic": true}, "academic_year_start": "2024-07-01", "min_vacation_gap_weeks": 2}'::jsonb,
    'ACTIVE', '2025-12-10 12:02:20.032067', '2025-12-10 12:27:42.687973', NULL
)
ON CONFLICT (id) DO UPDATE SET
    tenant_id = EXCLUDED.tenant_id,
    name = EXCLUDED.name,
    code = EXCLUDED.code,
    specialty = EXCLUDED.specialty,
    configuration = EXCLUDED.configuration,
    status = EXCLUDED.status,
    updated_at = EXCLUDED.updated_at,
    created_by = EXCLUDED.created_by;

-- =====================================================
-- NEUROLOGY
-- =====================================================
INSERT INTO tenant_1.departments (
    id, tenant_id, name, code, specialty, configuration, 
    status, created_at, updated_at, created_by
) VALUES (
    4, 1, 'Neurology', 'NEURO', 'Neurology',
    '{"limits": {"max_icu_blocks": 2}, "cohorts": ["A", "B"], "weights": {"fairness_weight": 0.8, "preference_weight": 0.2}, "features": {"enable_cross_coverage": true}, "pgy_levels": [1, 2, 3], "max_icu_blocks": 2, "blocks_per_year": 13, "scheduling_rules": {"allow_nights": true, "max_consecutive_nights": 3}, "academic_year_start": "2024-07-01", "min_vacation_gap_weeks": 2}'::jsonb,
    'ACTIVE', '2025-12-10 12:02:20.032067', '2025-12-10 12:27:42.687973', NULL
)
ON CONFLICT (id) DO UPDATE SET
    tenant_id = EXCLUDED.tenant_id,
    name = EXCLUDED.name,
    code = EXCLUDED.code,
    specialty = EXCLUDED.specialty,
    configuration = EXCLUDED.configuration,
    status = EXCLUDED.status,
    updated_at = EXCLUDED.updated_at,
    created_by = EXCLUDED.created_by;

-- =====================================================
-- EMERGENCY MEDICINE
-- =====================================================
INSERT INTO tenant_1.departments (
    id, tenant_id, name, code, specialty, configuration, 
    status, created_at, updated_at, created_by
) VALUES (
    5, 1, 'Emergency Medicine', 'EM', 'Emergency Medicine',
    '{"limits": {"max_night_shifts_per_block": 5}, "cohorts": ["A", "B", "C"], "weights": {"fairness_weight": 1.0}, "features": {"enable_shift_trading": true}, "pgy_levels": [1, 2, 3], "max_icu_blocks": 2, "blocks_per_year": 13, "scheduling_rules": {"shift_based": true, "allow_back_to_back_shifts": false}, "academic_year_start": "2024-07-01", "min_vacation_gap_weeks": 2}'::jsonb,
    'ACTIVE', '2025-12-10 12:02:20.032067', '2025-12-10 12:27:42.687973', NULL
)
ON CONFLICT (id) DO UPDATE SET
    tenant_id = EXCLUDED.tenant_id,
    name = EXCLUDED.name,
    code = EXCLUDED.code,
    specialty = EXCLUDED.specialty,
    configuration = EXCLUDED.configuration,
    status = EXCLUDED.status,
    updated_at = EXCLUDED.updated_at,
    created_by = EXCLUDED.created_by;

-- =====================================================
-- FAMILY MEDICINE
-- =====================================================
INSERT INTO tenant_1.departments (
    id, tenant_id, name, code, specialty, configuration, 
    status, created_at, updated_at, created_by
) VALUES (
    6, 1, 'Family Medicine', 'FM', 'Family Medicine',
    '{"limits": {"max_call_blocks": 2}, "cohorts": ["A", "B"], "weights": {"fairness_weight": 0.5, "preference_weight": 0.5}, "features": {"enable_longitudinal_clinic": true}, "pgy_levels": [1, 2, 3], "max_icu_blocks": 2, "blocks_per_year": 13, "scheduling_rules": {"no_nights": true, "clinic_heavy": true}, "academic_year_start": "2024-07-01", "min_vacation_gap_weeks": 2}'::jsonb,
    'ACTIVE', '2025-12-10 12:02:20.032067', '2025-12-10 12:27:42.687973', NULL
)
ON CONFLICT (id) DO UPDATE SET
    tenant_id = EXCLUDED.tenant_id,
    name = EXCLUDED.name,
    code = EXCLUDED.code,
    specialty = EXCLUDED.specialty,
    configuration = EXCLUDED.configuration,
    status = EXCLUDED.status,
    updated_at = EXCLUDED.updated_at,
    created_by = EXCLUDED.created_by;

-- =====================================================
-- PSYCHIATRY
-- =====================================================
INSERT INTO tenant_1.departments (
    id, tenant_id, name, code, specialty, configuration, 
    status, created_at, updated_at, created_by
) VALUES (
    7, 1, 'Psychiatry', 'PSYCH', 'Psychiatry',
    '{"limits": {"max_call_blocks": 3}, "cohorts": ["A", "B"], "weights": {"fairness_weight": 0.4, "preference_weight": 0.6}, "features": {"enable_remote_coverage": true}, "pgy_levels": [1, 2, 3], "max_icu_blocks": 2, "blocks_per_year": 13, "scheduling_rules": {"allow_weekends": true, "no_consecutive_nights": true}, "academic_year_start": "2024-07-01", "min_vacation_gap_weeks": 2}'::jsonb,
    'ACTIVE', '2025-12-10 12:02:20.032067', '2025-12-10 12:27:42.687973', NULL
)
ON CONFLICT (id) DO UPDATE SET
    tenant_id = EXCLUDED.tenant_id,
    name = EXCLUDED.name,
    code = EXCLUDED.code,
    specialty = EXCLUDED.specialty,
    configuration = EXCLUDED.configuration,
    status = EXCLUDED.status,
    updated_at = EXCLUDED.updated_at,
    created_by = EXCLUDED.created_by;

-- =====================================================
-- OBSTETRICS AND GYNECOLOGY
-- =====================================================
INSERT INTO tenant_1.departments (
    id, tenant_id, name, code, specialty, configuration, 
    status, created_at, updated_at, created_by
) VALUES (
    8, 1, 'Obstetrics and Gynecology', 'OBGYN', 'Obstetrics and Gynecology',
    '{"limits": {"max_consecutive_nights": 2}, "cohorts": ["A", "B"], "weights": {"fairness_weight": 0.9}, "features": {"enable_call_pooling": true}, "pgy_levels": [1, 2, 3], "max_icu_blocks": 2, "blocks_per_year": 13, "scheduling_rules": {"allow_nights": true, "labor_and_delivery_coverage": true}, "academic_year_start": "2024-07-01", "min_vacation_gap_weeks": 2}'::jsonb,
    'ACTIVE', '2025-12-10 12:02:20.032067', '2025-12-10 12:27:42.687973', NULL
)
ON CONFLICT (id) DO UPDATE SET
    tenant_id = EXCLUDED.tenant_id,
    name = EXCLUDED.name,
    code = EXCLUDED.code,
    specialty = EXCLUDED.specialty,
    configuration = EXCLUDED.configuration,
    status = EXCLUDED.status,
    updated_at = EXCLUDED.updated_at,
    created_by = EXCLUDED.created_by;

-- =====================================================
-- ANESTHESIOLOGY
-- =====================================================
INSERT INTO tenant_1.departments (
    id, tenant_id, name, code, specialty, configuration, 
    status, created_at, updated_at, created_by
) VALUES (
    9, 1, 'Anesthesiology', 'ANES', 'Anesthesiology',
    '{"limits": {"max_overnight_calls_per_month": 4}, "cohorts": ["A", "B"], "weights": {"fairness_weight": 1.0}, "features": {"enable_case_type_balancing": true}, "pgy_levels": [1, 2, 3], "max_icu_blocks": 2, "blocks_per_year": 13, "scheduling_rules": {"shift_based": true, "early_start_required": true}, "academic_year_start": "2024-07-01", "min_vacation_gap_weeks": 2}'::jsonb,
    'ACTIVE', '2025-12-10 12:02:20.032067', '2025-12-10 12:27:42.687973', NULL
)
ON CONFLICT (id) DO UPDATE SET
    tenant_id = EXCLUDED.tenant_id,
    name = EXCLUDED.name,
    code = EXCLUDED.code,
    specialty = EXCLUDED.specialty,
    configuration = EXCLUDED.configuration,
    status = EXCLUDED.status,
    updated_at = EXCLUDED.updated_at,
    created_by = EXCLUDED.created_by;

-- =====================================================
-- TEST (INACTIVE)
-- =====================================================
INSERT INTO tenant_1.departments (
    id, tenant_id, name, code, specialty, configuration, 
    status, created_at, updated_at, created_by
) VALUES (
    10, 1, 'TEST', 'TST', 'Testing',
    '{"cohorts": ["A", "B", "C"], "pgy_levels": [1, 2], "max_icu_blocks": 4, "blocks_per_year": 26, "academic_year_start": "2025-07-01", "min_vacation_gap_weeks": 2}'::jsonb,
    'INACTIVE', '2025-12-10 11:39:08.0671', '2025-12-12 11:07:08.838052', NULL
)
ON CONFLICT (id) DO UPDATE SET
    tenant_id = EXCLUDED.tenant_id,
    name = EXCLUDED.name,
    code = EXCLUDED.code,
    specialty = EXCLUDED.specialty,
    configuration = EXCLUDED.configuration,
    status = EXCLUDED.status,
    updated_at = EXCLUDED.updated_at,
    created_by = EXCLUDED.created_by;

-- =====================================================
-- TST (INACTIVE)
-- =====================================================
INSERT INTO tenant_1.departments (
    id, tenant_id, name, code, specialty, configuration, 
    status, created_at, updated_at, created_by
) VALUES (
    11, 1, 'TST', 'TSTN', 'Testing',
    '{"cohorts": ["A", "B", "C", "D"], "pgy_levels": [1, 2, 3], "max_icu_blocks": 4, "blocks_per_year": 13, "academic_year_start": "2025-07-01", "min_vacation_gap_weeks": 2}'::jsonb,
    'INACTIVE', '2025-12-10 11:43:57.007765', '2025-12-12 11:07:08.838052', NULL
)
ON CONFLICT (id) DO UPDATE SET
    tenant_id = EXCLUDED.tenant_id,
    name = EXCLUDED.name,
    code = EXCLUDED.code,
    specialty = EXCLUDED.specialty,
    configuration = EXCLUDED.configuration,
    status = EXCLUDED.status,
    updated_at = EXCLUDED.updated_at,
    created_by = EXCLUDED.created_by;

-- =====================================================
-- INTENSIVE CARE UNIT (INACTIVE)
-- =====================================================
INSERT INTO tenant_1.departments (
    id, tenant_id, name, code, specialty, configuration, 
    status, created_at, updated_at, created_by
) VALUES (
    12, 1, 'Intensive Care Unit', 'ICU', 'Intensive Care',
    '{"cohorts": ["C", "D", "A", "B"], "pgy_levels": [3], "max_icu_blocks": 4, "blocks_per_year": 26, "academic_year_start": "2025-07-01", "min_vacation_gap_weeks": 1}'::jsonb,
    'INACTIVE', '2025-12-19 08:29:24.770864', '2025-12-19 14:03:01.453266', 2
)
ON CONFLICT (id) DO UPDATE SET
    tenant_id = EXCLUDED.tenant_id,
    name = EXCLUDED.name,
    code = EXCLUDED.code,
    specialty = EXCLUDED.specialty,
    configuration = EXCLUDED.configuration,
    status = EXCLUDED.status,
    updated_at = EXCLUDED.updated_at,
    created_by = EXCLUDED.created_by;

-- =====================================================
-- ICUU (INACTIVE)
-- =====================================================
INSERT INTO tenant_1.departments (
    id, tenant_id, name, code, specialty, configuration, 
    status, created_at, updated_at, created_by
) VALUES (
    13, 1, 'ICUU', 'ICUU', 'ICUU',
    '{"cohorts": ["A", "B"], "pgy_levels": [1, 2], "max_icu_blocks": 2, "blocks_per_year": 26, "academic_year_start": "2025-07-01", "min_vacation_gap_weeks": 2}'::jsonb,
    'INACTIVE', '2025-12-22 11:01:44.096913', '2025-12-22 16:40:02.094987', 2
)
ON CONFLICT (id) DO UPDATE SET
    tenant_id = EXCLUDED.tenant_id,
    name = EXCLUDED.name,
    code = EXCLUDED.code,
    specialty = EXCLUDED.specialty,
    configuration = EXCLUDED.configuration,
    status = EXCLUDED.status,
    updated_at = EXCLUDED.updated_at,
    created_by = EXCLUDED.created_by;

-- =====================================================
-- ICU (INACTIVE)
-- =====================================================
INSERT INTO tenant_1.departments (
    id, tenant_id, name, code, specialty, configuration, 
    status, created_at, updated_at, created_by
) VALUES (
    14, 1, 'ICU', 'ICOU', 'ICUU',
    '{"cohorts": ["A", "B"], "pgy_levels": [1, 2], "max_icu_blocks": 2, "blocks_per_year": 26, "academic_year_start": "2025-07-01", "min_vacation_gap_weeks": 2}'::jsonb,
    'INACTIVE', '2025-12-22 11:20:51.14757', '2025-12-22 16:51:54.357243', 2
)
ON CONFLICT (id) DO UPDATE SET
    tenant_id = EXCLUDED.tenant_id,
    name = EXCLUDED.name,
    code = EXCLUDED.code,
    specialty = EXCLUDED.specialty,
    configuration = EXCLUDED.configuration,
    status = EXCLUDED.status,
    updated_at = EXCLUDED.updated_at,
    created_by = EXCLUDED.created_by;

-- Update sequence to continue from the highest ID
SELECT setval('tenant_1.departments_id_seq', (SELECT COALESCE(MAX(id), 1) FROM tenant_1.departments), true);

-- =====================================================
-- VERIFICATION
-- =====================================================

DO $$
DECLARE
    v_dept_count INTEGER;
    v_active_count INTEGER;
    v_dept_record RECORD;
BEGIN
    SELECT COUNT(*) INTO v_dept_count FROM tenant_1.departments;
    SELECT COUNT(*) INTO v_active_count FROM tenant_1.departments WHERE status = 'ACTIVE';
    
    RAISE NOTICE '=====================================================';
    RAISE NOTICE 'DEPARTMENT SEED DATA LOADED SUCCESSFULLY!';
    RAISE NOTICE '=====================================================';
    RAISE NOTICE 'Total departments: %', v_dept_count;
    RAISE NOTICE 'Active departments: %', v_active_count;
    RAISE NOTICE '';
    RAISE NOTICE 'Departments loaded:';
    
    FOR v_dept_record IN 
        SELECT id, code, name, status 
        FROM tenant_1.departments 
        ORDER BY id
    LOOP
        RAISE NOTICE '  [%] % (%) - %', 
            v_dept_record.id,
            v_dept_record.code, 
            v_dept_record.name, 
            v_dept_record.status;
    END LOOP;
    
    RAISE NOTICE '';
    RAISE NOTICE 'Sequence reset to start from 1';
    RAISE NOTICE 'Current sequence value: %', currval('tenant_1.departments_id_seq');
    RAISE NOTICE '=====================================================';
END $$;

