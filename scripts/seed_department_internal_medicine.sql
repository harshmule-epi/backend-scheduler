-- ================================================================
-- Insert Department: Internal Medicine
-- ================================================================
-- This script inserts a department named "Internal Medicine"
-- 
-- IMPORTANT: 
-- 1. Replace {tenant_id} with your actual tenant ID
-- 2. The departments table exists in tenant schemas (e.g., tenant_1.departments)
-- 3. Replace {program_director_id} with actual user ID (optional)
-- 4. Replace {created_by} with actual user ID (optional)
-- ================================================================
--
-- COMMON ERROR: "relation departments does not exist"
-- ================================================================
-- This error occurs because the departments table is in a tenant schema,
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
        AND table_name = 'departments'
    ) THEN
        RAISE EXCEPTION 'Departments table does not exist in schema %. Please ensure tenant schema was created properly.', 
            v_schema_name;
    END IF;
    
    RAISE NOTICE 'Using tenant schema: %', v_schema_name;
END;
$$;

-- ================================================================
-- Option 1: Basic Insert (Minimum Required Fields)
-- ================================================================

INSERT INTO departments (
    tenant_id,
    name,
    code,
    specialty,
    configuration,
    status,
    created_at,
    updated_at
) VALUES (
    1,                              -- tenant_id (REPLACE with your tenant_id)
    'Internal Medicine',            -- name
    'IM',                           -- code (unique per tenant)
    'Internal Medicine',            -- specialty
    '{}'::jsonb,                     -- configuration (empty JSON object)
    'ACTIVE',                       -- status
    CURRENT_TIMESTAMP,             -- created_at
    CURRENT_TIMESTAMP              -- updated_at
);

-- ================================================================
-- Option 2: Full Insert (With Configuration)
-- ================================================================

INSERT INTO departments (
    tenant_id,
    name,
    code,
    specialty,
    program_director_id,            -- Optional: Program director user ID
    created_by,                     -- Optional: User who created this
    configuration,
    status,
    created_at,
    updated_at
) VALUES (
    1,                              -- tenant_id (REPLACE with your tenant_id)
    'Internal Medicine',            -- name
    'IM',                           -- code (unique per tenant)
    'Internal Medicine',            -- specialty
    NULL,                           -- program_director_id (set if you have one)
    NULL,                           -- created_by (set if you have one)
    '{
        "pgy_levels": [1, 2, 3],
        "cohorts": ["A", "B", "C", "D"],
        "blocks_per_year": 13,
        "academic_year_start": "2024-07-01",
        "max_icu_blocks": 3,
        "min_vacation_gap_weeks": 12,
        "weights": {
            "preference_weight": 0.3,
            "fairness_weight": 0.7
        }
    }'::jsonb,                      -- configuration (JSONB)
    'ACTIVE',                       -- status
    CURRENT_TIMESTAMP,             -- created_at
    CURRENT_TIMESTAMP              -- updated_at
);

-- ================================================================
-- Option 3: Conditional Insert (Skip if exists)
-- ================================================================
-- NOTE: This uses a conditional check instead of ON CONFLICT
-- because the departments table may not have a UNIQUE constraint on code
-- ================================================================

DO $$
DECLARE
    v_tenant_id INTEGER := 1;  -- REPLACE with your tenant_id
    v_code VARCHAR(20) := 'IM';  -- Department code
    v_dept_exists BOOLEAN;
BEGIN
    -- Check if department with this code already exists
    SELECT EXISTS (
        SELECT 1 
        FROM departments 
        WHERE tenant_id = v_tenant_id 
        AND code = v_code
    ) INTO v_dept_exists;
    
    -- Only insert if it doesn't exist
    IF NOT v_dept_exists THEN
        INSERT INTO departments (
            tenant_id,
            name,
            code,
            specialty,
            configuration,
            status,
            created_at,
            updated_at
        ) VALUES (
            v_tenant_id,                      -- tenant_id
            'Internal Medicine',              -- name
            v_code,                           -- code
            'Internal Medicine',              -- specialty
            '{}'::jsonb,                      -- configuration
            'ACTIVE',                         -- status
            CURRENT_TIMESTAMP,                -- created_at
            CURRENT_TIMESTAMP                 -- updated_at
        );
        RAISE NOTICE 'Department with code % inserted successfully', v_code;
    ELSE
        RAISE NOTICE 'Department with code % already exists, skipping insert', v_code;
    END IF;
END;
$$;

-- ================================================================
-- Verification Queries
-- ================================================================

-- Check if department was created
SELECT 
    id,
    tenant_id,
    name,
    code,
    specialty,
    status,
    configuration,
    created_at
FROM departments
WHERE code = 'IM'
  AND tenant_id = 1;                -- Replace with your tenant_id

-- List all departments for tenant
SELECT 
    id,
    name,
    code,
    specialty,
    status
FROM departments
WHERE tenant_id = 1                 -- Replace with your tenant_id
ORDER BY name;

-- ================================================================
-- Field Descriptions
-- ================================================================
--
-- tenant_id: INTEGER (REQUIRED)
--   - Your tenant ID
--   - Must match the tenant schema you're using
--
-- name: VARCHAR(100) (REQUIRED)
--   - Department display name
--   - Example: 'Internal Medicine'
--
-- code: VARCHAR(20) (REQUIRED, UNIQUE per tenant)
--   - Short department code
--   - Must be unique within tenant schema
--   - Example: 'IM', 'SURG', 'PEDS'
--
-- specialty: VARCHAR(100) (OPTIONAL)
--   - Department specialty
--   - Example: 'Internal Medicine', 'Surgery', 'Pediatrics'
--
-- program_director_id: INTEGER (OPTIONAL)
--   - User ID of the program director
--   - References core.mst_users.id
--   - Can be NULL
--
-- created_by: INTEGER (OPTIONAL)
--   - User ID who created this department
--   - References core.mst_users.id
--   - Can be NULL
--
-- configuration: JSONB (REQUIRED, default: {})
--   - Department-specific configuration
--   - Common fields:
--     * pgy_levels: [1, 2, 3]
--     * cohorts: ["A", "B", "C"]
--     * blocks_per_year: 13
--     * academic_year_start: "YYYY-MM-DD"
--     * max_icu_blocks: 3
--     * min_vacation_gap_weeks: 12
--     * weights: { preference_weight: 0.3, fairness_weight: 0.7 }
--
-- status: VARCHAR(20) (REQUIRED, default: 'ACTIVE')
--   - Department status
--   - Must be 'ACTIVE' or 'INACTIVE'
--   - Only 'ACTIVE' departments can be used in scheduling
--
-- created_at: TIMESTAMP (AUTO)
--   - Creation timestamp
--   - Default: CURRENT_TIMESTAMP
--
-- updated_at: TIMESTAMP (AUTO)
--   - Last update timestamp
--   - Default: CURRENT_TIMESTAMP
--
-- ================================================================
-- Example Configuration JSONB
-- ================================================================
--
-- Minimal:
--   '{}'::jsonb
--
-- Standard:
--   '{
--     "pgy_levels": [1, 2, 3],
--     "cohorts": ["A", "B", "C", "D"],
--     "blocks_per_year": 13,
--     "academic_year_start": "2024-07-01"
--   }'::jsonb
--
-- Full:
--   '{
--     "pgy_levels": [1, 2, 3],
--     "cohorts": ["A", "B", "C", "D"],
--     "blocks_per_year": 13,
--     "academic_year_start": "2024-07-01",
--     "max_icu_blocks": 3,
--     "min_vacation_gap_weeks": 12,
--     "weights": {
--       "preference_weight": 0.3,
--       "fairness_weight": 0.7
--     },
--     "rules": {
--       "enable_r001": true,
--       "enable_r002": true
--     }
--   }'::jsonb
--
-- ================================================================
-- Common Department Codes
-- ================================================================
--
-- Internal Medicine: IM
-- Surgery: SURG
-- Pediatrics: PEDS
-- Emergency Medicine: EM
-- Family Medicine: FM
-- Psychiatry: PSYCH
-- Obstetrics/Gynecology: OBGYN
-- Anesthesiology: ANES
--
-- ================================================================
-- Notes
-- ================================================================
--
-- 1. Schema Context:
--    Always set search_path before inserting:
--    SET search_path TO tenant_{id}, core, public;
--
-- 2. Unique Constraint:
--    Code should be unique within tenant schema
--    Option 3 uses conditional logic to check if code exists before inserting
--    Note: If you want to use ON CONFLICT, add UNIQUE constraint to code column:
--    ALTER TABLE departments ADD CONSTRAINT uq_department_code UNIQUE (code);
--
-- 3. Status:
--    Only 'ACTIVE' departments can be used in scheduling
--
-- 4. Configuration:
--    Configuration is stored as JSONB
--    Can be updated later via API or SQL
--
-- 5. Foreign Keys:
--    program_director_id and created_by reference core.mst_users.id
--    No FK constraint (to avoid schema resolution issues)
--    Ensure user IDs exist in core schema
--
-- ================================================================

