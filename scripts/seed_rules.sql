-- ================================================================
-- Seed Rules Data
-- ================================================================
-- This script populates all scheduling rules for tenant schemas
-- Based on rule definitions from scheduling_service/rules/rule_definitions.py
-- ================================================================
-- 
-- IMPORTANT: 
-- 1. Replace {tenant_id} and {department_id} with actual values
-- 2. The rules table exists in tenant schemas (e.g., tenant_1.rules)
-- ================================================================
--
-- COMMON ERROR: "relation rules does not exist"
-- ================================================================
-- This error occurs because the rules table is in a tenant schema,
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
        AND table_name = 'rules'
    ) THEN
        RAISE EXCEPTION 'Rules table does not exist in schema %. Please ensure tenant schema was created properly.', 
            v_schema_name;
    END IF;
    
    RAISE NOTICE 'Using tenant schema: %', v_schema_name;
END;
$$;

-- ================================================================
-- SECTION 1: HARD CONSTRAINTS - CORE RULES
-- ================================================================

-- R001: No consecutive ICU or Night blocks
INSERT INTO rules (
    tenant_id, department_id, rule_code, rule_type, description, severity,
    parameters, active, created_at
) VALUES (
    1, 1, 'R001', 'Hard',
    'No consecutive ICU or Night blocks',
    'Critical',
    '{
        "max_consecutive": 1,
        "affected_codes": ["ICU", "ICUN", "HOSPN", "TELEN", "GMFN"]
    }'::jsonb,
    true,
    CURRENT_TIMESTAMP
);

-- R002: Maximum ICU blocks per year
INSERT INTO rules (
    tenant_id, department_id, rule_code, rule_type, description, severity,
    parameters, active, created_at
) VALUES (
    1, 1, 'R002', 'Hard',
    'Maximum ICU blocks per year',
    'Critical',
    '{
        "max_blocks": 3,
        "icu_codes": ["ICU", "ICUN"]
    }'::jsonb,
    true,
    CURRENT_TIMESTAMP
);

-- R003: ACGME duty hour compliance
INSERT INTO rules (
    tenant_id, department_id, rule_code, rule_type, description, severity,
    parameters, active, created_at
) VALUES (
    1, 1, 'R003', 'Hard',
    'ACGME duty hour compliance (≤80 hours/week)',
    'Critical',
    '{
        "max_hours_per_week": 80
    }'::jsonb,
    true,
    CURRENT_TIMESTAMP
);

-- R004: Minimum gap between vacation blocks
INSERT INTO rules (
    tenant_id, department_id, rule_code, rule_type, description, severity,
    parameters, active, created_at
) VALUES (
    1, 1, 'R004', 'Hard',
    'Minimum gap between vacation blocks',
    'Major',
    '{
        "min_gap_weeks": 12,
        "vacation_codes": ["VAC", "VACATION"]
    }'::jsonb,
    true,
    CURRENT_TIMESTAMP
);

-- R007: Rotation capacity limits
INSERT INTO rules (
    tenant_id, department_id, rule_code, rule_type, description, severity,
    parameters, active, created_at
) VALUES (
    1, 1, 'R007', 'Hard',
    'Rotation capacity limits (min/max residents)',
    'Critical',
    '{}'::jsonb,
    true,
    CURRENT_TIMESTAMP
);

-- R008: PGY-level eligibility for rotations
INSERT INTO rules (
    tenant_id, department_id, rule_code, rule_type, description, severity,
    parameters, active, created_at
) VALUES (
    1, 1, 'R008', 'Hard',
    'PGY-level eligibility for rotations',
    'Critical',
    '{}'::jsonb,
    true,
    CURRENT_TIMESTAMP
);

-- R009: No night shifts before/after clinic blocks
INSERT INTO rules (
    tenant_id, department_id, rule_code, rule_type, description, severity,
    parameters, active, created_at
) VALUES (
    1, 1, 'R009', 'Hard',
    'No night shifts before/after clinic blocks',
    'Major',
    '{
        "enabled": true,
        "clinic_codes": ["CLINIC", "AMB"],
        "night_codes": ["HOSPN", "TELEN", "GMFN", "ICUN"]
    }'::jsonb,
    true,
    CURRENT_TIMESTAMP
);

-- R010: Jeopardy coverage requirements per block
INSERT INTO rules (
    tenant_id, department_id, rule_code, rule_type, description, severity,
    parameters, active, created_at
) VALUES (
    1, 1, 'R010', 'Hard',
    'Jeopardy coverage requirements per block',
    'Critical',
    '{
        "min_seniors": 3,
        "min_interns": 2,
        "jeopardy_codes": ["JEOP", "JEOPARDY"]
    }'::jsonb,
    true,
    CURRENT_TIMESTAMP
);

-- ================================================================
-- SECTION 2: HARD CONSTRAINTS - ELECTIVE RULES
-- ================================================================

-- E001: Elective PGY eligibility
INSERT INTO rules (
    tenant_id, department_id, rule_code, rule_type, description, severity,
    parameters, active, created_at
) VALUES (
    1, 1, 'E001', 'Hard',
    'Elective PGY eligibility',
    'Critical',
    '{}'::jsonb,
    true,
    CURRENT_TIMESTAMP
);

-- E002: Elective weekend coverage requirements
INSERT INTO rules (
    tenant_id, department_id, rule_code, rule_type, description, severity,
    parameters, active, created_at
) VALUES (
    1, 1, 'E002', 'Hard',
    'Elective weekend coverage requirements',
    'Major',
    '{
        "weekend_required_codes": ["ID", "PULM"]
    }'::jsonb,
    true,
    CURRENT_TIMESTAMP
);

-- E003: Exclusive elective assignments (max 1 resident)
INSERT INTO rules (
    tenant_id, department_id, rule_code, rule_type, description, severity,
    parameters, active, created_at
) VALUES (
    1, 1, 'E003', 'Hard',
    'Exclusive elective assignments (max 1 resident)',
    'Critical',
    '{
        "max_residents": 1,
        "exclusive_codes": ["CCM"]
    }'::jsonb,
    true,
    CURRENT_TIMESTAMP
);

-- ================================================================
-- VERIFICATION QUERIES
-- ================================================================

-- Count rules by type
SELECT 
    rule_type,
    COUNT(*) as count
FROM rules
WHERE tenant_id = 1 AND department_id = 1 AND active = true
GROUP BY rule_type
ORDER BY rule_type;

-- Count rules by severity
SELECT 
    severity,
    COUNT(*) as count
FROM rules
WHERE tenant_id = 1 AND department_id = 1 AND active = true
GROUP BY severity
ORDER BY severity;

-- List all active rules
SELECT 
    id,
    rule_code,
    rule_type,
    description,
    severity,
    parameters,
    active
FROM rules
WHERE tenant_id = 1 AND department_id = 1 AND active = true
ORDER BY rule_code;

-- Total count
SELECT COUNT(*) as total_rules
FROM rules
WHERE tenant_id = 1 AND department_id = 1 AND active = true;

-- ================================================================
-- NOTES
-- ================================================================
-- 
-- 1. Total Rules: 11
--    - Hard Constraints: 11 rules
--    - Soft Constraints: 0 rules (can be added later)
--
-- 2. Rule Categories:
--    - Core Rules (R001-R010): 8 rules
--    - Elective Rules (E001-E003): 3 rules
--
-- 3. Severity Distribution:
--    - Critical: 8 rules (must be satisfied)
--    - Major: 3 rules (should be satisfied)
--    - Minor: 0 rules
--
-- 4. Rule Codes:
--    - R001: No consecutive ICU/Night
--    - R002: Max ICU blocks per year
--    - R003: ACGME duty hour compliance
--    - R004: Minimum vacation gap
--    - R007: Rotation capacity limits
--    - R008: PGY-level eligibility
--    - R009: No night around clinic
--    - R010: Jeopardy coverage requirements
--    - E001: Elective PGY eligibility
--    - E002: Elective weekend coverage
--    - E003: Exclusive elective assignments
--
-- 5. Parameters:
--    - Stored as JSONB for flexibility
--    - Can be customized per department/tenant
--    - Default values match rule_definitions.py
--
-- 6. Active Status:
--    - All rules are set to active = true
--    - Inactive rules are ignored during schedule generation
--
-- 7. Rule Type:
--    - All rules are 'Hard' constraints (must be satisfied)
--    - 'Soft' constraints can be added for optimization preferences
--
-- ================================================================

