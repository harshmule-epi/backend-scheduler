-- ================================================================
-- Seed Rotations Data
-- ================================================================
-- This script populates rotation data for tenant schemas
-- Usage: Run this script for each tenant schema (e.g., tenant_1, tenant_2)
-- ================================================================
-- 
-- IMPORTANT: 
-- 1. Replace {tenant_id} and {department_id} with actual values
-- 2. The rotations table exists in tenant schemas (e.g., tenant_1.rotations)
-- ================================================================
--
-- COMMON ERROR: "relation rotations does not exist"
-- ================================================================
-- This error occurs because the rotations table is in a tenant schema,
-- not in the public schema. To fix:
--
-- 1. Ensure tenant schema exists:
--    SELECT core.create_tenant_schema(1);  -- Replace 1 with your tenant_id
--
-- 2. Set search_path before running this script:
--    SET search_path TO tenant_1, core, public;  -- Replace 1 with your tenant_id
-- ================================================================

-- ================================================================
-- STEP 1: SET TENANT SCHEMA CONTEXT
-- ================================================================
-- CRITICAL: Set search_path to include the tenant schema
-- Replace {tenant_id} with your actual tenant ID (e.g., 1, 2, 3)
-- ================================================================

-- Example for tenant_id = 1:
SET search_path TO tenant_1, core, public;

-- For other tenants, use:
-- SET search_path TO tenant_2, core, public;  -- for tenant_id = 2
-- SET search_path TO tenant_3, core, public;  -- for tenant_id = 3

-- ================================================================
-- STEP 2: VERIFY TENANT SCHEMA EXISTS
-- ================================================================
-- This will raise an error if the tenant schema doesn't exist
-- ================================================================

DO $$
DECLARE
    v_schema_name VARCHAR;
    v_tenant_id INTEGER := 1;  -- REPLACE with your tenant_id
BEGIN
    v_schema_name := 'tenant_' || v_tenant_id::VARCHAR;
    
    IF NOT EXISTS (
        SELECT 1 
        FROM information_schema.schemata 
        WHERE schema_name = v_schema_name
    ) THEN
        RAISE EXCEPTION 'Tenant schema % does not exist. Please create it first using core.create_tenant_schema(%)', 
            v_schema_name, v_tenant_id;
    END IF;
    
    IF NOT EXISTS (
        SELECT 1 
        FROM information_schema.tables 
        WHERE table_schema = v_schema_name 
        AND table_name = 'rotations'
    ) THEN
        RAISE EXCEPTION 'Rotations table does not exist in schema %. Please ensure tenant schema was created properly.', 
            v_schema_name;
    END IF;
    
    RAISE NOTICE 'Using tenant schema: %', v_schema_name;
END;
$$;

-- ================================================================
-- SECTION 1: CORE REQUIRED ROTATIONS
-- ================================================================

-- ICU Rotations (R001, R002 rules)
INSERT INTO rotations (
    tenant_id, department_id, code, name,
    min_capacity, max_capacity, duration_weeks,
    eligible_pgy, duty_hours_per_week,
    is_elective, requires_weekend_coverage, status,
    rules, min_required, max_allowed,
    created_at
) VALUES
-- ICU Day
(1, 1, 'ICU', 'Intensive Care Unit', 
 2, 4, 4,
 '[1,2,3]'::jsonb, 80,
 false, true, 'Active',
 '{"rule_codes": ["R001", "R002"], "max_blocks_per_year": 3}'::jsonb,
 NULL, 3,
 CURRENT_TIMESTAMP),

-- ICU Night
(1, 1, 'ICUN', 'Intensive Care Unit - Night', 
 1, 2, 4,
 '[1,2,3]'::jsonb, 80,
 false, true, 'Active',
 '{"rule_codes": ["R001", "R002"], "max_blocks_per_year": 3}'::jsonb,
 NULL, 3,
 CURRENT_TIMESTAMP);

-- ================================================================
-- SECTION 2: NIGHT ROTATIONS (R001, R009 rules)
-- ================================================================

INSERT INTO rotations (
    tenant_id, department_id, code, name,
    min_capacity, max_capacity, duration_weeks,
    eligible_pgy, duty_hours_per_week,
    is_elective, requires_weekend_coverage, status,
    rules, min_required, max_allowed,
    created_at
) VALUES
-- Hospital Night Float
(1, 1, 'HOSPN', 'Hospital Night Float', 
 2, 4, 4,
 '[1,2,3]'::jsonb, 80,
 false, true, 'Active',
 '{"rule_codes": ["R001", "R009"]}'::jsonb,
 NULL, NULL,
 CURRENT_TIMESTAMP),

-- Telemetry Night
(1, 1, 'TELEN', 'Telemetry Night', 
 1, 2, 4,
 '[1,2,3]'::jsonb, 80,
 false, true, 'Active',
 '{"rule_codes": ["R001", "R009"]}'::jsonb,
 NULL, NULL,
 CURRENT_TIMESTAMP),

-- General Medicine Night
(1, 1, 'GMFN', 'General Medicine Night Float', 
 1, 3, 4,
 '[1,2,3]'::jsonb, 80,
 false, true, 'Active',
 '{"rule_codes": ["R001", "R009"]}'::jsonb,
 NULL, NULL,
 CURRENT_TIMESTAMP);

-- ================================================================
-- SECTION 3: CLINIC/AMBULATORY ROTATIONS (R009 rule)
-- ================================================================

INSERT INTO rotations (
    tenant_id, department_id, code, name,
    min_capacity, max_capacity, duration_weeks,
    eligible_pgy, duty_hours_per_week,
    is_elective, requires_weekend_coverage, status,
    rules, min_required, max_allowed,
    created_at
) VALUES
-- Ambulatory Clinic
(1, 1, 'CLINIC', 'Ambulatory Clinic', 
 3, 8, 4,
 '[1,2,3]'::jsonb, 40,
 false, false, 'Active',
 '{"rule_codes": ["R009"]}'::jsonb,
 NULL, NULL,
 CURRENT_TIMESTAMP),

-- Ambulatory Medicine
(1, 1, 'AMB', 'Ambulatory Medicine', 
 2, 6, 4,
 '[1,2,3]'::jsonb, 40,
 false, false, 'Active',
 '{"rule_codes": ["R009"]}'::jsonb,
 NULL, NULL,
 CURRENT_TIMESTAMP);

-- ================================================================
-- SECTION 4: JEOPARDY/COVERAGE (R010 rule)
-- ================================================================

INSERT INTO rotations (
    tenant_id, department_id, code, name,
    min_capacity, max_capacity, duration_weeks,
    eligible_pgy, duty_hours_per_week,
    is_elective, requires_weekend_coverage, status,
    rules, min_required, max_allowed,
    created_at
) VALUES
-- Jeopardy Coverage
(1, 1, 'JEOP', 'Jeopardy Coverage', 
 3, 5, 4,
 '[1,2,3]'::jsonb, 80,
 false, true, 'Active',
 '{"rule_codes": ["R010"], "min_seniors": 3, "min_interns": 2}'::jsonb,
 NULL, NULL,
 CURRENT_TIMESTAMP);

-- ================================================================
-- SECTION 5: VACATION (R004 rule)
-- ================================================================

INSERT INTO rotations (
    tenant_id, department_id, code, name,
    min_capacity, max_capacity, duration_weeks,
    eligible_pgy, duty_hours_per_week,
    is_elective, requires_weekend_coverage, status,
    rules, min_required, max_allowed,
    created_at
) VALUES
-- Vacation
(1, 1, 'VAC', 'Vacation', 
 0, 999, 2,
 '[1,2,3]'::jsonb, 0,
 false, false, 'Active',
 '{"rule_codes": ["R004"], "min_gap_weeks": 12}'::jsonb,
 NULL, NULL,
 CURRENT_TIMESTAMP);

-- ================================================================
-- SECTION 6: GENERAL MEDICINE ROTATIONS
-- ================================================================

INSERT INTO rotations (
    tenant_id, department_id, code, name,
    min_capacity, max_capacity, duration_weeks,
    eligible_pgy, duty_hours_per_week,
    is_elective, requires_weekend_coverage, status,
    rules, min_required, max_allowed,
    created_at
) VALUES
-- General Medicine Ward
(1, 1, 'GMW', 'General Medicine Ward', 
 4, 8, 4,
 '[1,2,3]'::jsonb, 70,
 false, true, 'Active',
 NULL,
 NULL, NULL,
 CURRENT_TIMESTAMP),

-- Cardiology
(1, 1, 'CARD', 'Cardiology', 
 2, 4, 4,
 '[1,2,3]'::jsonb, 70,
 false, false, 'Active',
 NULL,
 NULL, NULL,
 CURRENT_TIMESTAMP),

-- Emergency Medicine
(1, 1, 'ED', 'Emergency Department', 
 2, 4, 4,
 '[1,2,3]'::jsonb, 70,
 false, true, 'Active',
 NULL,
 NULL, NULL,
 CURRENT_TIMESTAMP),

-- Nephrology
(1, 1, 'NEPH', 'Nephrology', 
 1, 3, 4,
 '[1,2,3]'::jsonb, 60,
 false, false, 'Active',
 NULL,
 NULL, NULL,
 CURRENT_TIMESTAMP),

-- Gastroenterology
(1, 1, 'GI', 'Gastroenterology', 
 1, 3, 4,
 '[1,2,3]'::jsonb, 60,
 false, false, 'Active',
 NULL,
 NULL, NULL,
 CURRENT_TIMESTAMP),

-- Hematology/Oncology
(1, 1, 'HEMONC', 'Hematology/Oncology', 
 1, 3, 4,
 '[1,2,3]'::jsonb, 60,
 false, false, 'Active',
 NULL,
 NULL, NULL,
 CURRENT_TIMESTAMP),

-- Infectious Disease
(1, 1, 'ID', 'Infectious Disease', 
 1, 2, 4,
 '[2,3]'::jsonb, 50,
 true, true, 'Active',
 '{"rule_codes": ["E001", "E002"], "requires_weekend_coverage": true}'::jsonb,
 NULL, NULL,
 CURRENT_TIMESTAMP),

-- Pulmonary
(1, 1, 'PULM', 'Pulmonary Medicine', 
 1, 2, 4,
 '[2,3]'::jsonb, 50,
 true, true, 'Active',
 '{"rule_codes": ["E001", "E002"], "requires_weekend_coverage": true}'::jsonb,
 NULL, NULL,
 CURRENT_TIMESTAMP);

-- ================================================================
-- SECTION 7: ELECTIVE ROTATIONS (E001, E002, E003 rules)
-- ================================================================

INSERT INTO rotations (
    tenant_id, department_id, code, name,
    min_capacity, max_capacity, duration_weeks,
    eligible_pgy, duty_hours_per_week,
    is_elective, requires_weekend_coverage, exclusive_rule, status,
    rules, min_required, max_allowed,
    created_at
) VALUES
-- Critical Care Medicine (Exclusive - E003)
(1, 1, 'CCM', 'Critical Care Medicine', 
 0, 1, 4,
 '[2,3]'::jsonb, 80,
 true, false, 'EXCLUSIVE', 'Active',
 '{"rule_codes": ["E001", "E003"], "max_residents_per_block": 1}'::jsonb,
 NULL, NULL,
 CURRENT_TIMESTAMP),

-- Endocrinology
(1, 1, 'ENDO', 'Endocrinology', 
 0, 2, 4,
 '[2,3]'::jsonb, 50,
 true, false, NULL, 'Active',
 '{"rule_codes": ["E001"]}'::jsonb,
 NULL, NULL,
 CURRENT_TIMESTAMP),

-- Rheumatology
(1, 1, 'RHEUM', 'Rheumatology', 
 0, 2, 4,
 '[2,3]'::jsonb, 50,
 true, false, NULL, 'Active',
 '{"rule_codes": ["E001"]}'::jsonb,
 NULL, NULL,
 CURRENT_TIMESTAMP),

-- Dermatology
(1, 1, 'DERM', 'Dermatology', 
 0, 2, 4,
 '[2,3]'::jsonb, 40,
 true, false, NULL, 'Active',
 '{"rule_codes": ["E001"]}'::jsonb,
 NULL, NULL,
 CURRENT_TIMESTAMP),

-- Neurology
(1, 1, 'NEURO', 'Neurology', 
 0, 2, 4,
 '[2,3]'::jsonb, 60,
 true, false, NULL, 'Active',
 '{"rule_codes": ["E001"]}'::jsonb,
 NULL, NULL,
 CURRENT_TIMESTAMP),

-- Research
(1, 1, 'RESEARCH', 'Research', 
 0, 5, 4,
 '[2,3]'::jsonb, 40,
 true, false, NULL, 'Active',
 '{"rule_codes": ["E001"]}'::jsonb,
 NULL, NULL,
 CURRENT_TIMESTAMP);

-- ================================================================
-- SECTION 8: PGY-SPECIFIC ROTATIONS
-- ================================================================

INSERT INTO rotations (
    tenant_id, department_id, code, name,
    min_capacity, max_capacity, duration_weeks,
    eligible_pgy, duty_hours_per_week,
    is_elective, requires_weekend_coverage, status,
    rules, min_required, max_allowed,
    created_at
) VALUES
-- PGY-1 Only: Intern Ward
(1, 1, 'INTW', 'Intern Ward', 
 4, 8, 4,
 '[1]'::jsonb, 70,
 false, true, 'Active',
 '{"rule_codes": ["R008"]}'::jsonb,
 NULL, NULL,
 CURRENT_TIMESTAMP),

-- PGY-2/3 Only: Senior Ward
(1, 1, 'SENW', 'Senior Ward', 
 2, 4, 4,
 '[2,3]'::jsonb, 70,
 false, true, 'Active',
 '{"rule_codes": ["R008"]}'::jsonb,
 NULL, NULL,
 CURRENT_TIMESTAMP),

-- PGY-2/3 Only: Consult Service
(1, 1, 'CONSULT', 'Consult Service', 
 1, 3, 4,
 '[2,3]'::jsonb, 60,
 false, false, 'Active',
 '{"rule_codes": ["R008"]}'::jsonb,
 NULL, NULL,
 CURRENT_TIMESTAMP);

-- ================================================================
-- VERIFICATION QUERIES
-- ================================================================

-- Count rotations by type
SELECT 
    CASE 
        WHEN code IN ('ICU', 'ICUN') THEN 'ICU'
        WHEN code IN ('HOSPN', 'TELEN', 'GMFN') THEN 'Night'
        WHEN code IN ('CLINIC', 'AMB') THEN 'Clinic'
        WHEN code IN ('JEOP', 'JEOPARDY') THEN 'Jeopardy'
        WHEN code IN ('VAC', 'VACATION') THEN 'Vacation'
        WHEN is_elective = true THEN 'Elective'
        ELSE 'Other'
    END as rotation_type,
    COUNT(*) as count
FROM rotations
WHERE tenant_id = 1 AND department_id = 1 AND status = 'Active'
GROUP BY rotation_type
ORDER BY rotation_type;

-- List all active rotations
SELECT 
    code,
    name,
    min_capacity,
    max_capacity,
    eligible_pgy,
    duty_hours_per_week,
    is_elective,
    rules,
    min_required,
    max_allowed,
    status
FROM rotations
WHERE tenant_id = 1 AND department_id = 1 AND status = 'Active'
ORDER BY code;

-- ================================================================
-- NOTES
-- ================================================================
-- 
-- 1. Tenant Schema Setup:
--    Before running, set the search path:
--    SET search_path TO tenant_1, core, public;
--
-- 2. Update tenant_id and department_id:
--    Replace all instances of (1, 1) with your actual tenant_id and department_id
--
-- 3. Rotation Codes Used by Rules:
--    - ICU: ICU, ICUN (R001, R002)
--    - Night: HOSPN, TELEN, GMFN (R001, R009)
--    - Clinic: CLINIC, AMB (R009)
--    - Jeopardy: JEOP, JEOPARDY (R010)
--    - Vacation: VAC, VACATION (R004)
--    - Electives: ID, PULM (E002), CCM (E003)
--
-- 4. Capacity Guidelines:
--    - ICU: 2-4 residents (high acuity)
--    - Night: 1-4 residents (coverage)
--    - Clinic: 3-8 residents (high volume)
--    - Jeopardy: 3-5 residents (coverage requirement)
--    - Electives: 0-2 residents (flexible)
--
-- 5. Duty Hours:
--    - ICU/Night: 80 hours/week (max ACGME limit)
--    - Ward: 70 hours/week
--    - Clinic: 40-50 hours/week
--    - Electives: 40-60 hours/week
--
-- 6. PGY Eligibility:
--    - Most rotations: [1,2,3] (all levels)
--    - Electives: [2,3] (senior residents)
--    - Some rotations: [1] or [2,3] (level-specific)
--
-- 7. Rules Field (JSONB):
--    - Contains rule codes that apply to this rotation
--    - Example: '{"rule_codes": ["R001", "R002"], "max_blocks_per_year": 3}'::jsonb
--    - Used for rule validation and constraint building
--
-- 8. Min Required:
--    - Minimum number of times a resident must be assigned to this rotation per year
--    - NULL = no minimum requirement
--    - Example: 1 = resident must have at least 1 block of this rotation
--
-- 9. Max Allowed:
--    - Maximum number of times a resident can be assigned to this rotation per year
--    - NULL = no maximum limit
--    - Example: 3 = resident can have at most 3 blocks of this rotation (e.g., ICU)
--
-- ================================================================

