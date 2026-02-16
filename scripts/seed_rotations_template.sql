-- ================================================================
-- Rotation Seed Data Template
-- ================================================================
-- This is a template script. Customize for your specific needs.
-- ================================================================
--
-- USAGE:
-- 1. Update v_tenant_id and v_department_id variables in the DO blocks below
-- 2. Adjust rotation codes, names, and capacities as needed
-- 3. Run the script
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
-- STEP 3: SET VARIABLES
-- ================================================================
-- REPLACE these values with your actual tenant_id and department_id
-- ================================================================

DO $$
DECLARE
    v_tenant_id INTEGER := 1;      -- REPLACE with your tenant_id
    v_department_id INTEGER := 1;  -- REPLACE with your department_id
BEGIN
    -- ================================================================
    -- MINIMUM REQUIRED ROTATIONS
    -- ================================================================
    -- At minimum, you need at least ONE rotation to generate schedules
    -- ================================================================

    INSERT INTO rotations (
        tenant_id, department_id, code, name,
        min_capacity, max_capacity, duration_weeks,
        eligible_pgy, duty_hours_per_week,
        is_elective, requires_weekend_coverage, status,
        created_at
    ) VALUES
    -- Minimum: One basic rotation
    (v_tenant_id, v_department_id, 'WARD', 'General Ward', 
     2, 6, 4,
     '[1,2,3]'::jsonb, 70,
     false, true, 'Active',
     CURRENT_TIMESTAMP);
    
    RAISE NOTICE 'Inserted minimum rotation: WARD';
END;
$$;

-- ================================================================
-- RECOMMENDED: Core Rotation Set
-- ================================================================
-- Uncomment the DO block below and customize as needed
-- ================================================================

/*
DO $$
DECLARE
    v_tenant_id INTEGER := 1;      -- REPLACE with your tenant_id
    v_department_id INTEGER := 1;  -- REPLACE with your department_id
BEGIN
    -- ICU Rotation
    INSERT INTO rotations (
        tenant_id, department_id, code, name,
        min_capacity, max_capacity, duration_weeks,
        eligible_pgy, duty_hours_per_week,
        is_elective, requires_weekend_coverage, status,
        created_at
    ) VALUES
    (v_tenant_id, v_department_id, 'ICU', 'Intensive Care Unit', 
     2, 4, 4,
     '[1,2,3]'::jsonb, 80,
     false, true, 'Active',
     CURRENT_TIMESTAMP);

    -- Clinic Rotation
    INSERT INTO rotations (
        tenant_id, department_id, code, name,
        min_capacity, max_capacity, duration_weeks,
        eligible_pgy, duty_hours_per_week,
        is_elective, requires_weekend_coverage, status,
        created_at
    ) VALUES
    (v_tenant_id, v_department_id, 'CLINIC', 'Ambulatory Clinic', 
     3, 8, 4,
     '[1,2,3]'::jsonb, 40,
     false, false, 'Active',
     CURRENT_TIMESTAMP);

    -- Night Float
    INSERT INTO rotations (
        tenant_id, department_id, code, name,
        min_capacity, max_capacity, duration_weeks,
        eligible_pgy, duty_hours_per_week,
        is_elective, requires_weekend_coverage, status,
        created_at
    ) VALUES
    (v_tenant_id, v_department_id, 'HOSPN', 'Hospital Night Float', 
     2, 4, 4,
     '[1,2,3]'::jsonb, 80,
     false, true, 'Active',
     CURRENT_TIMESTAMP);

    -- Jeopardy
    INSERT INTO rotations (
        tenant_id, department_id, code, name,
        min_capacity, max_capacity, duration_weeks,
        eligible_pgy, duty_hours_per_week,
        is_elective, requires_weekend_coverage, status,
        created_at
    ) VALUES
    (v_tenant_id, v_department_id, 'JEOP', 'Jeopardy Coverage', 
     3, 5, 4,
     '[1,2,3]'::jsonb, 80,
     false, true, 'Active',
     CURRENT_TIMESTAMP);

    -- Vacation
    INSERT INTO rotations (
        tenant_id, department_id, code, name,
        min_capacity, max_capacity, duration_weeks,
        eligible_pgy, duty_hours_per_week,
        is_elective, requires_weekend_coverage, status,
        created_at
    ) VALUES
    (v_tenant_id, v_department_id, 'VAC', 'Vacation', 
     0, 999, 2,
     '[1,2,3]'::jsonb, 0,
     false, false, 'Active',
     CURRENT_TIMESTAMP);
    
    RAISE NOTICE 'Inserted core rotation set';
END;
$$;
*/

-- ================================================================
-- FIELD DESCRIPTIONS
-- ================================================================
--
-- tenant_id: Integer - Your tenant ID
-- department_id: Integer - Your department ID
-- code: VARCHAR(20) - Unique rotation code (used by rules)
-- name: VARCHAR(100) - Display name
-- min_capacity: SMALLINT - Minimum residents per block (0+)
-- max_capacity: SMALLINT - Maximum residents per block (must >= min_capacity)
-- duration_weeks: SMALLINT - Rotation duration in weeks (typically 2 or 4)
-- eligible_pgy: JSONB - Array of allowed PGY levels, e.g., '[1,2,3]'::jsonb
-- duty_hours_per_week: SMALLINT - Hours per week (max 80 for ACGME compliance)
-- is_elective: BOOLEAN - true for electives, false for required rotations
-- requires_weekend_coverage: BOOLEAN - true if weekend coverage needed
-- exclusive_rule: VARCHAR(50) - Set to 'EXCLUSIVE' for max 1 resident (E003)
-- status: VARCHAR(20) - Must be 'Active' for schedule generation
--
-- ================================================================
-- ROTATION CODE CONVENTIONS
-- ================================================================
--
-- ICU Rotations: ICU, ICUN
-- Night Rotations: HOSPN, TELEN, GMFN
-- Clinic Rotations: CLINIC, AMB
-- Jeopardy: JEOP, JEOPARDY
-- Vacation: VAC, VACATION
-- Electives: Use descriptive codes (ID, PULM, CCM, etc.)
--
-- ================================================================
-- CAPACITY GUIDELINES
-- ================================================================
--
-- High Acuity (ICU, Night): 1-4 residents
-- High Volume (Clinic): 3-8 residents
-- Coverage (Jeopardy): 3-5 residents
-- Standard Ward: 4-8 residents
-- Electives: 0-2 residents (flexible)
-- Vacation: 0-999 (unlimited)
--
-- ================================================================
-- DUTY HOURS GUIDELINES
-- ================================================================
--
-- ICU/Night: 80 hours/week (ACGME maximum)
-- Ward: 70 hours/week
-- Clinic: 40-50 hours/week
-- Electives: 40-60 hours/week
-- Vacation: 0 hours/week
--
-- ================================================================
-- PGY ELIGIBILITY PATTERNS
-- ================================================================
--
-- All Levels: '[1,2,3]'::jsonb
-- Senior Only: '[2,3]'::jsonb
-- Intern Only: '[1]'::jsonb
-- PGY-2 Only: '[2]'::jsonb
-- PGY-3 Only: '[3]'::jsonb
--
-- ================================================================
-- VERIFICATION
-- ================================================================

-- ================================================================
-- VERIFICATION QUERIES
-- ================================================================
-- Note: Replace 1, 1 with your actual tenant_id and department_id
-- ================================================================

-- Check active rotations
SELECT 
    code,
    name,
    min_capacity,
    max_capacity,
    eligible_pgy,
    duty_hours_per_week,
    is_elective,
    status
FROM rotations
WHERE tenant_id = 1   -- REPLACE with your tenant_id
  AND department_id = 1  -- REPLACE with your department_id
  AND status = 'Active'
ORDER BY code;

-- Count by type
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
WHERE tenant_id = 1   -- REPLACE with your tenant_id
  AND department_id = 1  -- REPLACE with your department_id
  AND status = 'Active'
GROUP BY rotation_type
ORDER BY rotation_type;

