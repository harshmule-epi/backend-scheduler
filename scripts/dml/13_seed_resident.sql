-- ================================================================
-- Seed Residents Data (77 Residents)
-- ================================================================
-- This script populates 77 residents for tenant schemas
-- Distribution:
--   - PGY-1: 31 residents (Interns)
--   - PGY-2: 23 residents (Residents)
--   - PGY-3: 23 residents (Chief Residents)
--   - Cohorts: A, B, C, D
--     * Cohort A: 19 residents (8 PGY-1, 6 PGY-2, 5 PGY-3)
--     * Cohort B: 19 residents (8 PGY-1, 5 PGY-2, 6 PGY-3)
--     * Cohort C: 19 residents (7 PGY-1, 6 PGY-2, 6 PGY-3)
--     * Cohort D: 20 residents (8 PGY-1, 6 PGY-2, 6 PGY-3)
--   - Track: Categorical (most), Preliminary (some)
-- ================================================================
-- 
-- IMPORTANT: 
-- 1. Replace {tenant_id} and {department_id} with actual values
-- 2. The residents table exists in tenant schemas (e.g., tenant_1.residents)
-- ================================================================
--
-- COMMON ERROR: "relation residents does not exist"
-- ================================================================
-- This error occurs because the residents table is in a tenant schema,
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
        AND table_name = 'residents'
    ) THEN
        RAISE EXCEPTION 'Residents table does not exist in schema %. Please ensure tenant schema was created properly.', 
            v_schema_name;
    END IF;
    
    RAISE NOTICE 'Using tenant schema: %', v_schema_name;
END;
$$;

-- ================================================================
-- SECTION 1: PGY-1 RESIDENTS (Interns) - 31 residents
-- ================================================================

INSERT INTO residents (
    tenant_id, department_id, first_name, last_name, email,
    pgy_level, cohort, track, status, preferences,
    created_at, updated_at
) VALUES
-- Cohort A - PGY-1 (8 residents)
(1, 1, 'John', 'Anderson', 'john.anderson@example.com', 1, 'A', 'Categorical', 'Active', NULL, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
(1, 1, 'Sarah', 'Brown', 'sarah.brown@example.com', 1, 'A', 'Categorical', 'Active', NULL, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
(1, 1, 'Michael', 'Chen', 'michael.chen@example.com', 1, 'A', 'Categorical', 'Active', NULL, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
(1, 1, 'Emily', 'Davis', 'emily.davis@example.com', 1, 'A', 'Categorical', 'Active', NULL, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
(1, 1, 'David', 'Evans', 'david.evans@example.com', 1, 'A', 'Categorical', 'Active', NULL, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
(1, 1, 'Jessica', 'Foster', 'jessica.foster@example.com', 1, 'A', 'Categorical', 'Active', NULL, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
(1, 1, 'Robert', 'Garcia', 'robert.garcia@example.com', 1, 'A', 'Categorical', 'Active', NULL, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
(1, 1, 'Amanda', 'Hernandez', 'amanda.hernandez@example.com', 1, 'A', 'Preliminary', 'Active', NULL, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),

-- Cohort B - PGY-1 (8 residents)
(1, 1, 'Amanda', 'Harris', 'amanda.harris@example.com', 1, 'B', 'Categorical', 'Active', NULL, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
(1, 1, 'James', 'Jackson', 'james.jackson@example.com', 1, 'B', 'Categorical', 'Active', NULL, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
(1, 1, 'Lauren', 'Kim', 'lauren.kim@example.com', 1, 'B', 'Categorical', 'Active', NULL, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
(1, 1, 'Christopher', 'Lee', 'christopher.lee@example.com', 1, 'B', 'Categorical', 'Active', NULL, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
(1, 1, 'Nicole', 'Martinez', 'nicole.martinez@example.com', 1, 'B', 'Categorical', 'Active', NULL, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
(1, 1, 'Daniel', 'Nguyen', 'daniel.nguyen@example.com', 1, 'B', 'Categorical', 'Active', NULL, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
(1, 1, 'Michelle', 'Patel', 'michelle.patel@example.com', 1, 'B', 'Categorical', 'Active', NULL, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
(1, 1, 'Brandon', 'Rivera', 'brandon.rivera@example.com', 1, 'B', 'Preliminary', 'Active', NULL, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),

-- Cohort C - PGY-1 (7 residents)
(1, 1, 'Andrew', 'Robinson', 'andrew.robinson@example.com', 1, 'C', 'Categorical', 'Active', NULL, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
(1, 1, 'Stephanie', 'Singh', 'stephanie.singh@example.com', 1, 'C', 'Categorical', 'Active', NULL, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
(1, 1, 'Kevin', 'Taylor', 'kevin.taylor@example.com', 1, 'C', 'Categorical', 'Active', NULL, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
(1, 1, 'Rachel', 'Thompson', 'rachel.thompson@example.com', 1, 'C', 'Categorical', 'Active', NULL, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
(1, 1, 'Brian', 'White', 'brian.white@example.com', 1, 'C', 'Categorical', 'Active', NULL, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
(1, 1, 'Lisa', 'Wilson', 'lisa.wilson@example.com', 1, 'C', 'Categorical', 'Active', NULL, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
(1, 1, 'Tyler', 'Martinez', 'tyler.martinez@example.com', 1, 'C', 'Preliminary', 'Active', NULL, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),

-- Cohort D - PGY-1 (8 residents)
(1, 1, 'Matthew', 'Young', 'matthew.young@example.com', 1, 'D', 'Categorical', 'Active', NULL, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
(1, 1, 'Ashley', 'Zhang', 'ashley.zhang@example.com', 1, 'D', 'Categorical', 'Active', NULL, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
(1, 1, 'Ryan', 'Adams', 'ryan.adams@example.com', 1, 'D', 'Categorical', 'Active', NULL, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
(1, 1, 'Jennifer', 'Baker', 'jennifer.baker@example.com', 1, 'D', 'Categorical', 'Active', NULL, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
(1, 1, 'Justin', 'Campbell', 'justin.campbell@example.com', 1, 'D', 'Categorical', 'Active', NULL, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
(1, 1, 'Melissa', 'Carter', 'melissa.carter@example.com', 1, 'D', 'Categorical', 'Active', NULL, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
(1, 1, 'Nathan', 'Cooper', 'nathan.cooper@example.com', 1, 'D', 'Categorical', 'Active', NULL, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
(1, 1, 'Samantha', 'Fisher', 'samantha.fisher@example.com', 1, 'D', 'Preliminary', 'Active', NULL, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP);

-- ================================================================
-- SECTION 2: PGY-2 RESIDENTS (Residents) - 23 residents
-- ================================================================

INSERT INTO residents (
    tenant_id, department_id, first_name, last_name, email,
    pgy_level, cohort, track, status, preferences,
    created_at, updated_at
) VALUES
-- Cohort A - PGY-2 (6 residents)
(1, 1, 'Alexandra', 'Clark', 'alexandra.clark@example.com', 2, 'A', 'Categorical', 'Active', NULL, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
(1, 1, 'Benjamin', 'Collins', 'benjamin.collins@example.com', 2, 'A', 'Categorical', 'Active', NULL, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
(1, 1, 'Caroline', 'Edwards', 'caroline.edwards@example.com', 2, 'A', 'Categorical', 'Active', NULL, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
(1, 1, 'Derek', 'Fisher', 'derek.fisher@example.com', 2, 'A', 'Categorical', 'Active', NULL, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
(1, 1, 'Elizabeth', 'Green', 'elizabeth.green@example.com', 2, 'A', 'Categorical', 'Active', NULL, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
(1, 1, 'Frank', 'Hall', 'frank.hall@example.com', 2, 'A', 'Categorical', 'Active', NULL, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),

-- Cohort B - PGY-2 (5 residents)
(1, 1, 'Henry', 'Hughes', 'henry.hughes@example.com', 2, 'B', 'Categorical', 'Active', NULL, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
(1, 1, 'Isabella', 'Johnson', 'isabella.johnson@example.com', 2, 'B', 'Categorical', 'Active', NULL, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
(1, 1, 'Jacob', 'Jones', 'jacob.jones@example.com', 2, 'B', 'Categorical', 'Active', NULL, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
(1, 1, 'Katherine', 'King', 'katherine.king@example.com', 2, 'B', 'Categorical', 'Active', NULL, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
(1, 1, 'Lucas', 'Lewis', 'lucas.lewis@example.com', 2, 'B', 'Categorical', 'Active', NULL, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),

-- Cohort C - PGY-2 (6 residents)
(1, 1, 'Olivia', 'Nelson', 'olivia.nelson@example.com', 2, 'C', 'Categorical', 'Active', NULL, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
(1, 1, 'Patrick', 'O''Connor', 'patrick.oconnor@example.com', 2, 'C', 'Categorical', 'Active', NULL, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
(1, 1, 'Quinn', 'Parker', 'quinn.parker@example.com', 2, 'C', 'Categorical', 'Active', NULL, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
(1, 1, 'Rebecca', 'Price', 'rebecca.price@example.com', 2, 'C', 'Categorical', 'Active', NULL, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
(1, 1, 'Samuel', 'Reed', 'samuel.reed@example.com', 2, 'C', 'Categorical', 'Active', NULL, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
(1, 1, 'Tara', 'Richardson', 'tara.richardson@example.com', 2, 'C', 'Categorical', 'Active', NULL, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),

-- Cohort D - PGY-2 (6 residents)
(1, 1, 'Tyler', 'Roberts', 'tyler.roberts@example.com', 2, 'D', 'Categorical', 'Active', NULL, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
(1, 1, 'Victoria', 'Scott', 'victoria.scott@example.com', 2, 'D', 'Categorical', 'Active', NULL, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
(1, 1, 'William', 'Stewart', 'william.stewart@example.com', 2, 'D', 'Categorical', 'Active', NULL, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
(1, 1, 'Zoe', 'Turner', 'zoe.turner@example.com', 2, 'D', 'Categorical', 'Active', NULL, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
(1, 1, 'Aaron', 'Walker', 'aaron.walker@example.com', 2, 'D', 'Categorical', 'Active', NULL, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
(1, 1, 'Brittany', 'Ward', 'brittany.ward@example.com', 2, 'D', 'Categorical', 'Active', NULL, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP);

-- ================================================================
-- SECTION 3: PGY-3 RESIDENTS (Chief Residents) - 23 residents
-- ================================================================

INSERT INTO residents (
    tenant_id, department_id, first_name, last_name, email,
    pgy_level, cohort, track, status, preferences,
    created_at, updated_at
) VALUES
-- Cohort A - PGY-3 (5 residents)
(1, 1, 'Cameron', 'Watson', 'cameron.watson@example.com', 3, 'A', 'Categorical', 'Active', NULL, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
(1, 1, 'Danielle', 'Wright', 'danielle.wright@example.com', 3, 'A', 'Categorical', 'Active', NULL, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
(1, 1, 'Ethan', 'Yang', 'ethan.yang@example.com', 3, 'A', 'Categorical', 'Active', NULL, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
(1, 1, 'Fiona', 'Allen', 'fiona.allen@example.com', 3, 'A', 'Categorical', 'Active', NULL, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
(1, 1, 'Gabriel', 'Bailey', 'gabriel.bailey@example.com', 3, 'A', 'Categorical', 'Active', NULL, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),

-- Cohort B - PGY-3 (6 residents)
(1, 1, 'Julia', 'Flores', 'julia.flores@example.com', 3, 'B', 'Categorical', 'Active', NULL, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
(1, 1, 'Kyle', 'Gonzalez', 'kyle.gonzalez@example.com', 3, 'B', 'Categorical', 'Active', NULL, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
(1, 1, 'Lily', 'Howard', 'lily.howard@example.com', 3, 'B', 'Categorical', 'Active', NULL, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
(1, 1, 'Marcus', 'James', 'marcus.james@example.com', 3, 'B', 'Categorical', 'Active', NULL, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
(1, 1, 'Natalie', 'Kelly', 'natalie.kelly@example.com', 3, 'B', 'Categorical', 'Active', NULL, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
(1, 1, 'Owen', 'Lopez', 'owen.lopez@example.com', 3, 'B', 'Categorical', 'Active', NULL, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),

-- Cohort C - PGY-3 (6 residents)
(1, 1, 'Paige', 'Mitchell', 'paige.mitchell@example.com', 3, 'C', 'Categorical', 'Active', NULL, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
(1, 1, 'Quentin', 'Perez', 'quentin.perez@example.com', 3, 'C', 'Categorical', 'Active', NULL, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
(1, 1, 'Riley', 'Phillips', 'riley.phillips@example.com', 3, 'C', 'Categorical', 'Active', NULL, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
(1, 1, 'Sophia', 'Rogers', 'sophia.rogers@example.com', 3, 'C', 'Categorical', 'Active', NULL, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
(1, 1, 'Thomas', 'Sanchez', 'thomas.sanchez@example.com', 3, 'C', 'Categorical', 'Active', NULL, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
(1, 1, 'Uma', 'Torres', 'uma.torres@example.com', 3, 'C', 'Categorical', 'Active', NULL, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),

-- Cohort D - PGY-3 (6 residents)
(1, 1, 'Vincent', 'Vasquez', 'vincent.vasquez@example.com', 3, 'D', 'Categorical', 'Active', NULL, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
(1, 1, 'Wendy', 'Washington', 'wendy.washington@example.com', 3, 'D', 'Categorical', 'Active', NULL, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
(1, 1, 'Xavier', 'Wood', 'xavier.wood@example.com', 3, 'D', 'Categorical', 'Active', NULL, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
(1, 1, 'Yasmine', 'Wright', 'yasmine.wright@example.com', 3, 'D', 'Categorical', 'Active', NULL, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
(1, 1, 'Zachary', 'Young', 'zachary.young@example.com', 3, 'D', 'Categorical', 'Active', NULL, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
(1, 1, 'Amber', 'Adams', 'amber.adams@example.com', 3, 'D', 'Categorical', 'Active', NULL, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP);

-- ================================================================
-- VERIFICATION QUERIES
-- ================================================================

-- Count residents by PGY level
SELECT 
    pgy_level,
    COUNT(*) as count
FROM residents
WHERE tenant_id = 1 AND department_id = 1 AND status = 'Active'
GROUP BY pgy_level
ORDER BY pgy_level;

-- Count residents by cohort
SELECT 
    cohort,
    COUNT(*) as count
FROM residents
WHERE tenant_id = 1 AND department_id = 1 AND status = 'Active'
GROUP BY cohort
ORDER BY cohort;

-- Count residents by track
SELECT 
    track,
    COUNT(*) as count
FROM residents
WHERE tenant_id = 1 AND department_id = 1 AND status = 'Active'
GROUP BY track
ORDER BY track;

-- Total count
SELECT COUNT(*) as total_residents
FROM residents
WHERE tenant_id = 1 AND department_id = 1 AND status = 'Active';

-- List all residents
SELECT 
    id,
    first_name,
    last_name,
    email,
    pgy_level,
    cohort,
    track,
    status
FROM residents
WHERE tenant_id = 1 AND department_id = 1 AND status = 'Active'
ORDER BY pgy_level, cohort, last_name, first_name;

-- ================================================================
-- NOTES
-- ================================================================
-- 
-- 1. Total Residents: 77
--    - PGY-1: 31 residents (Interns)
--    - PGY-2: 23 residents (Residents)
--    - PGY-3: 23 residents (Chief Residents)
--
-- 2. Cohort Distribution:
--    - Cohort A: 19 residents (8 PGY-1, 6 PGY-2, 5 PGY-3)
--    - Cohort B: 19 residents (8 PGY-1, 5 PGY-2, 6 PGY-3)
--    - Cohort C: 19 residents (7 PGY-1, 6 PGY-2, 6 PGY-3)
--    - Cohort D: 20 residents (8 PGY-1, 6 PGY-2, 6 PGY-3)
--
-- 3. Track Distribution:
--    - Categorical: 73 residents
--    - Preliminary: 4 residents (1 per PGY-1 cohort)
--
-- 4. Email Format:
--    - All emails follow pattern: firstname.lastname@example.com
--    - Emails are unique (enforced by unique constraint)
--
-- 5. Status:
--    - All residents are set to 'Active' status
--    - Only 'Active' residents are included in schedule generation
--
-- 6. Preferences:
--    - All set to NULL initially
--    - Can be updated later via API or direct SQL
--
-- ================================================================

