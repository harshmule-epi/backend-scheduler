-- =====================================================
-- SEED DATA FOR RESIDENTS (V3 - Cohort-Based Scheduling)
-- Based on client's cohort distribution
-- =====================================================
-- 
-- This script creates residents following the database structure:
-- 1. Creates core.mst_users entries (auth + basic profile)
-- 2. Creates tenant_users entries (tenant-specific: pgy_level, cohort, track)
-- 3. Creates residents entries (full profile + core_user_id reference)
--
-- Distribution (77 residents total):
-- | Cohort | PGY1-Cat | PGY1-Pre | PGY2 | PGY3 | Total |
-- |--------|----------|----------|------|------|-------|
-- | A      | 6        | 2        | 6    | 5    | 19    |
-- | B      | 6        | 2        | 5    | 6    | 19    |
-- | C      | 5        | 2        | 6    | 6    | 19    |
-- | D      | 6        | 2        | 6    | 6    | 20    |
-- | Total  | 23       | 8        | 23   | 23   | 77    |
--
-- Usage:
--   psql -U postgres -d database_name -f seed_residents_v3_cohort.sql
--
-- Prerequisites:
--   - Tenant schema (tenant_1) must exist
--   - Departments must exist in tenant_1.departments
--   - Roles must exist in core.mst_roles (RESIDENT role)
-- =====================================================

-- Set the schema search path
SET search_path = tenant_1, core, public;

-- Get RESIDENT role_id
DO $$
DECLARE
    v_resident_role_id INTEGER;
BEGIN
    SELECT id INTO v_resident_role_id 
    FROM core.mst_roles 
    WHERE role_level = 'RESIDENT' 
    LIMIT 1;
    
    IF v_resident_role_id IS NULL THEN
        RAISE EXCEPTION 'RESIDENT role must exist in core.mst_roles. Please run seed_mst_roles_v2.sql first.';
    END IF;
    
    RAISE NOTICE 'Using RESIDENT role_id: %', v_resident_role_id;
END $$;

-- =====================================================
-- CREATE RESIDENTS (77 total)
-- =====================================================

DO $$
DECLARE
    v_count INTEGER;
    v_resident_role_id INTEGER;
    v_resident_data RECORD;
    v_core_user_id INTEGER;
BEGIN
    RAISE NOTICE '=====================================================';
    RAISE NOTICE 'Creating residents for cohort-based scheduling...';
    RAISE NOTICE '=====================================================';
    
    SELECT id INTO v_resident_role_id 
    FROM core.mst_roles 
    WHERE role_level = 'RESIDENT' 
    LIMIT 1;
    
    -- Resident data matching client's distribution:
    -- Cohort A: 6 PGY1-Cat, 2 PGY1-Pre, 6 PGY2, 5 PGY3 = 19
    -- Cohort B: 6 PGY1-Cat, 2 PGY1-Pre, 5 PGY2, 6 PGY3 = 19
    -- Cohort C: 5 PGY1-Cat, 2 PGY1-Pre, 6 PGY2, 6 PGY3 = 19
    -- Cohort D: 6 PGY1-Cat, 2 PGY1-Pre, 6 PGY2, 6 PGY3 = 20
    
    FOR v_resident_data IN 
        WITH resident_data AS (
            SELECT * FROM (VALUES
            -- =====================================================
            -- COHORT A - 19 Residents
            -- =====================================================
            -- Cohort A - PGY-1 Categorical (6)
            ('John', 'Anderson', 'john.anderson@montefiore.edu', 1, 'A', 'CATEGORICAL', 1),
            ('Sarah', 'Brown', 'sarah.brown@montefiore.edu', 1, 'A', 'CATEGORICAL', 1),
            ('Michael', 'Chen', 'michael.chen@montefiore.edu', 1, 'A', 'CATEGORICAL', 1),
            ('Emily', 'Davis', 'emily.davis@montefiore.edu', 1, 'A', 'CATEGORICAL', 1),
            ('David', 'Evans', 'david.evans@montefiore.edu', 1, 'A', 'CATEGORICAL', 1),
            ('Jessica', 'Foster', 'jessica.foster@montefiore.edu', 1, 'A', 'CATEGORICAL', 1),
            -- Cohort A - PGY-1 Prelim (2)
            ('Robert', 'Garcia', 'robert.garcia@montefiore.edu', 1, 'A', 'PRELIM', 1),
            ('Amanda', 'Hernandez', 'amanda.hernandez@montefiore.edu', 1, 'A', 'PRELIM', 1),
            -- Cohort A - PGY-2 (6)
            ('Alexandra', 'Clark', 'alexandra.clark@montefiore.edu', 2, 'A', 'CATEGORICAL', 1),
            ('Benjamin', 'Collins', 'benjamin.collins@montefiore.edu', 2, 'A', 'CATEGORICAL', 1),
            ('Caroline', 'Edwards', 'caroline.edwards@montefiore.edu', 2, 'A', 'CATEGORICAL', 1),
            ('Derek', 'Fisher', 'derek.fisher@montefiore.edu', 2, 'A', 'CATEGORICAL', 1),
            ('Elizabeth', 'Green', 'elizabeth.green@montefiore.edu', 2, 'A', 'CATEGORICAL', 1),
            ('Frank', 'Hall', 'frank.hall@montefiore.edu', 2, 'A', 'CATEGORICAL', 1),
            -- Cohort A - PGY-3 (5)
            ('Grace', 'Hill', 'grace.hill@montefiore.edu', 3, 'A', 'CATEGORICAL', 1),
            ('Henry', 'Hughes', 'henry.hughes@montefiore.edu', 3, 'A', 'CATEGORICAL', 1),
            ('Isabella', 'Johnson', 'isabella.johnson@montefiore.edu', 3, 'A', 'CATEGORICAL', 1),
            ('Jacob', 'Jones', 'jacob.jones@montefiore.edu', 3, 'A', 'CATEGORICAL', 1),
            ('Katherine', 'King', 'katherine.king@montefiore.edu', 3, 'A', 'CATEGORICAL', 1),
            
            -- =====================================================
            -- COHORT B - 19 Residents
            -- =====================================================
            -- Cohort B - PGY-1 Categorical (6)
            ('Liam', 'Harris', 'liam.harris@montefiore.edu', 1, 'B', 'CATEGORICAL', 1),
            ('James', 'Jackson', 'james.jackson@montefiore.edu', 1, 'B', 'CATEGORICAL', 1),
            ('Lauren', 'Kim', 'lauren.kim@montefiore.edu', 1, 'B', 'CATEGORICAL', 1),
            ('Christopher', 'Lee', 'christopher.lee@montefiore.edu', 1, 'B', 'CATEGORICAL', 1),
            ('Nicole', 'Martinez', 'nicole.martinez@montefiore.edu', 1, 'B', 'CATEGORICAL', 1),
            ('Daniel', 'Nguyen', 'daniel.nguyen@montefiore.edu', 1, 'B', 'CATEGORICAL', 1),
            -- Cohort B - PGY-1 Prelim (2)
            ('Michelle', 'Patel', 'michelle.patel@montefiore.edu', 1, 'B', 'PRELIM', 1),
            ('Brandon', 'Rivera', 'brandon.rivera@montefiore.edu', 1, 'B', 'PRELIM', 1),
            -- Cohort B - PGY-2 (5)
            ('Lucas', 'Lewis', 'lucas.lewis@montefiore.edu', 2, 'B', 'CATEGORICAL', 1),
            ('Madison', 'Moore', 'madison.moore@montefiore.edu', 2, 'B', 'CATEGORICAL', 1),
            ('Nathan', 'Murphy', 'nathan.murphy@montefiore.edu', 2, 'B', 'CATEGORICAL', 1),
            ('Olivia', 'Nelson', 'olivia.nelson@montefiore.edu', 2, 'B', 'CATEGORICAL', 1),
            ('Patrick', 'OConnor', 'patrick.oconnor@montefiore.edu', 2, 'B', 'CATEGORICAL', 1),
            -- Cohort B - PGY-3 (6)
            ('Quinn', 'Parker', 'quinn.parker@montefiore.edu', 3, 'B', 'CATEGORICAL', 1),
            ('Rebecca', 'Price', 'rebecca.price@montefiore.edu', 3, 'B', 'CATEGORICAL', 1),
            ('Samuel', 'Reed', 'samuel.reed@montefiore.edu', 3, 'B', 'CATEGORICAL', 1),
            ('Tara', 'Richardson', 'tara.richardson@montefiore.edu', 3, 'B', 'CATEGORICAL', 1),
            ('Tyler', 'Roberts', 'tyler.roberts@montefiore.edu', 3, 'B', 'CATEGORICAL', 1),
            ('Victoria', 'Scott', 'victoria.scott@montefiore.edu', 3, 'B', 'CATEGORICAL', 1),
            
            -- =====================================================
            -- COHORT C - 19 Residents
            -- =====================================================
            -- Cohort C - PGY-1 Categorical (5)
            ('Andrew', 'Robinson', 'andrew.robinson@montefiore.edu', 1, 'C', 'CATEGORICAL', 1),
            ('Stephanie', 'Singh', 'stephanie.singh@montefiore.edu', 1, 'C', 'CATEGORICAL', 1),
            ('Kevin', 'Taylor', 'kevin.taylor@montefiore.edu', 1, 'C', 'CATEGORICAL', 1),
            ('Rachel', 'Thompson', 'rachel.thompson@montefiore.edu', 1, 'C', 'CATEGORICAL', 1),
            ('Brian', 'White', 'brian.white@montefiore.edu', 1, 'C', 'CATEGORICAL', 1),
            -- Cohort C - PGY-1 Prelim (2)
            ('Lisa', 'Wilson', 'lisa.wilson@montefiore.edu', 1, 'C', 'PRELIM', 1),
            ('Tyler', 'Martinez', 'tyler.martinez@montefiore.edu', 1, 'C', 'PRELIM', 1),
            -- Cohort C - PGY-2 (6)
            ('William', 'Stewart', 'william.stewart@montefiore.edu', 2, 'C', 'CATEGORICAL', 1),
            ('Zoe', 'Turner', 'zoe.turner@montefiore.edu', 2, 'C', 'CATEGORICAL', 1),
            ('Aaron', 'Walker', 'aaron.walker@montefiore.edu', 2, 'C', 'CATEGORICAL', 1),
            ('Brittany', 'Ward', 'brittany.ward@montefiore.edu', 2, 'C', 'CATEGORICAL', 1),
            ('Cameron', 'Watson', 'cameron.watson@montefiore.edu', 2, 'C', 'CATEGORICAL', 1),
            ('Danielle', 'Wright', 'danielle.wright@montefiore.edu', 2, 'C', 'CATEGORICAL', 1),
            -- Cohort C - PGY-3 (6)
            ('Ethan', 'Yang', 'ethan.yang@montefiore.edu', 3, 'C', 'CATEGORICAL', 1),
            ('Fiona', 'Allen', 'fiona.allen@montefiore.edu', 3, 'C', 'CATEGORICAL', 1),
            ('Gabriel', 'Bailey', 'gabriel.bailey@montefiore.edu', 3, 'C', 'CATEGORICAL', 1),
            ('Hannah', 'Cooper', 'hannah.cooper@montefiore.edu', 3, 'C', 'CATEGORICAL', 1),
            ('Ian', 'Diaz', 'ian.diaz@montefiore.edu', 3, 'C', 'CATEGORICAL', 1),
            ('Julia', 'Flores', 'julia.flores@montefiore.edu', 3, 'C', 'CATEGORICAL', 1),
            
            -- =====================================================
            -- COHORT D - 20 Residents
            -- =====================================================
            -- Cohort D - PGY-1 Categorical (6)
            ('Matthew', 'Young', 'matthew.young@montefiore.edu', 1, 'D', 'CATEGORICAL', 1),
            ('Ashley', 'Zhang', 'ashley.zhang@montefiore.edu', 1, 'D', 'CATEGORICAL', 1),
            ('Ryan', 'Adams', 'ryan.adams@montefiore.edu', 1, 'D', 'CATEGORICAL', 1),
            ('Jennifer', 'Baker', 'jennifer.baker@montefiore.edu', 1, 'D', 'CATEGORICAL', 1),
            ('Justin', 'Campbell', 'justin.campbell@montefiore.edu', 1, 'D', 'CATEGORICAL', 1),
            ('Melissa', 'Carter', 'melissa.carter@montefiore.edu', 1, 'D', 'CATEGORICAL', 1),
            -- Cohort D - PGY-1 Prelim (2)
            ('Nathan', 'Dixon', 'nathan.dixon@montefiore.edu', 1, 'D', 'PRELIM', 1),
            ('Samantha', 'Ellis', 'samantha.ellis@montefiore.edu', 1, 'D', 'PRELIM', 1),
            -- Cohort D - PGY-2 (6)
            ('Kyle', 'Gonzalez', 'kyle.gonzalez@montefiore.edu', 2, 'D', 'CATEGORICAL', 1),
            ('Lily', 'Howard', 'lily.howard@montefiore.edu', 2, 'D', 'CATEGORICAL', 1),
            ('Marcus', 'James', 'marcus.james@montefiore.edu', 2, 'D', 'CATEGORICAL', 1),
            ('Natalie', 'Kelly', 'natalie.kelly@montefiore.edu', 2, 'D', 'CATEGORICAL', 1),
            ('Owen', 'Lopez', 'owen.lopez@montefiore.edu', 2, 'D', 'CATEGORICAL', 1),
            ('Paige', 'Mitchell', 'paige.mitchell@montefiore.edu', 2, 'D', 'CATEGORICAL', 1),
            -- Cohort D - PGY-3 (6)
            ('Quentin', 'Perez', 'quentin.perez@montefiore.edu', 3, 'D', 'CATEGORICAL', 1),
            ('Riley', 'Phillips', 'riley.phillips@montefiore.edu', 3, 'D', 'CATEGORICAL', 1),
            ('Sophia', 'Rogers', 'sophia.rogers@montefiore.edu', 3, 'D', 'CATEGORICAL', 1),
            ('Thomas', 'Sanchez', 'thomas.sanchez@montefiore.edu', 3, 'D', 'CATEGORICAL', 1),
            ('Uma', 'Torres', 'uma.torres@montefiore.edu', 3, 'D', 'CATEGORICAL', 1),
            ('Vincent', 'Vasquez', 'vincent.vasquez@montefiore.edu', 3, 'D', 'CATEGORICAL', 1)
            ) AS t(first_name, last_name, email, pgy_level, cohort, track, dept_id)
        )
        SELECT first_name, last_name, email, pgy_level, cohort, track, dept_id
        FROM resident_data
    LOOP
        -- =====================================================
        -- STEP 1: Create/Update core.mst_users entry
        -- =====================================================
        INSERT INTO core.mst_users (
            tenant_id, username, email, password_hash, first_name, last_name,
            phone, avatar, preferences, metadata, status, role_id,
            auth_provider, email_verified, two_factor_enabled, created_at, updated_at
        )
        VALUES (
            1,  -- tenant_id
            v_resident_data.email,  -- username (use email)
            v_resident_data.email,
            NULL,  -- password_hash (set later)
            v_resident_data.first_name,
            v_resident_data.last_name,
            NULL,  -- phone
            NULL,  -- avatar
            '{}'::jsonb,  -- preferences
            '{}'::jsonb,  -- metadata
            'ACTIVE',
            v_resident_role_id,
            'LOCAL',
            false,
            false,
            NOW(),
            NOW()
        )
        ON CONFLICT (username) DO UPDATE SET
            email = EXCLUDED.email,
            first_name = EXCLUDED.first_name,
            last_name = EXCLUDED.last_name,
            updated_at = NOW()
        RETURNING id INTO v_core_user_id;
        
        -- Get the user_id if it already existed
        IF v_core_user_id IS NULL THEN
            SELECT id INTO v_core_user_id
            FROM core.mst_users
            WHERE username = v_resident_data.email;
        END IF;
        
        -- =====================================================
        -- STEP 2: Create/Update tenant_users entry
        -- =====================================================
        INSERT INTO tenant_1.tenant_users (
            core_user_id, tenant_id, department_ids, primary_department_id, 
            pgy_level, cohort, track, status,
            created_at, updated_at
        )
        VALUES (
            v_core_user_id,
            1,  -- tenant_id
            ARRAY[v_resident_data.dept_id],  -- department_ids
            v_resident_data.dept_id,  -- primary_department_id
            v_resident_data.pgy_level,
            v_resident_data.cohort,
            v_resident_data.track,
            'ACTIVE',
            NOW(),
            NOW()
        )
        ON CONFLICT (core_user_id, tenant_id) DO UPDATE SET
            department_ids = EXCLUDED.department_ids,
            primary_department_id = EXCLUDED.primary_department_id,
            pgy_level = EXCLUDED.pgy_level,
            cohort = EXCLUDED.cohort,
            track = EXCLUDED.track,
            updated_at = NOW();
        
        -- =====================================================
        -- STEP 3: Create/Update residents entry
        -- resident_master_id: stable identity across academic years (for rollover linkage)
        -- =====================================================
        INSERT INTO tenant_1.residents (
            resident_master_id, core_user_id, tenant_id, department_id,
            first_name, last_name, email, phone, avatar,
            password_hash, auth_provider, cognito_user_id,
            pgy_level, cohort, track, academic_year, status,
            preferences, metadata,
            last_login, failed_login_attempts, account_locked_until,
            password_reset_token, password_reset_expires,
            email_verified, two_factor_enabled, two_factor_secret,
            created_at, updated_at
        )
        VALUES (
            gen_random_uuid(),  -- resident_master_id (one per person; same across years after rollover)
            v_core_user_id,
            1,  -- tenant_id
            v_resident_data.dept_id,
            v_resident_data.first_name,
            v_resident_data.last_name,
            v_resident_data.email,
            NULL,  -- phone
            NULL,  -- avatar
            NULL,  -- password_hash (set later)
            'LOCAL',  -- auth_provider
            NULL,  -- cognito_user_id
            v_resident_data.pgy_level,
            v_resident_data.cohort,
            v_resident_data.track,
            '2025-2026',  -- academic_year
            'Active',  -- status
            '{}'::jsonb,  -- preferences
            '{}'::jsonb,  -- metadata
            NULL,  -- last_login
            0,  -- failed_login_attempts
            NULL,  -- account_locked_until
            NULL,  -- password_reset_token
            NULL,  -- password_reset_expires
            false,  -- email_verified
            false,  -- two_factor_enabled
            NULL,  -- two_factor_secret
            NOW(),
            NOW()
        )
        ON CONFLICT (tenant_id, department_id, academic_year, email) DO UPDATE SET
            resident_master_id = COALESCE(tenant_1.residents.resident_master_id, EXCLUDED.resident_master_id),
            core_user_id = EXCLUDED.core_user_id,
            first_name = EXCLUDED.first_name,
            last_name = EXCLUDED.last_name,
            pgy_level = EXCLUDED.pgy_level,
            cohort = EXCLUDED.cohort,
            track = EXCLUDED.track,
            status = EXCLUDED.status,
            updated_at = NOW();

    END LOOP;
    
    GET DIAGNOSTICS v_count = ROW_COUNT;
    RAISE NOTICE 'Created/updated % residents', v_count;
END $$;

-- Reset sequences
SELECT setval('tenant_1.residents_id_seq', (SELECT COALESCE(MAX(id), 1) FROM tenant_1.residents), true);

-- =====================================================
-- VERIFICATION
-- =====================================================

DO $$
DECLARE
    v_resident_count INTEGER;
    v_cohort_summary RECORD;
BEGIN
    SELECT COUNT(*) INTO v_resident_count FROM tenant_1.residents WHERE status = 'Active';
    
    RAISE NOTICE '';
    RAISE NOTICE '=====================================================';
    RAISE NOTICE 'RESIDENT SEED DATA LOADED SUCCESSFULLY!';
    RAISE NOTICE '=====================================================';
    RAISE NOTICE 'Total active residents: %', v_resident_count;
    RAISE NOTICE '';
    RAISE NOTICE 'Distribution by Cohort and PGY:';
    RAISE NOTICE '';
    
    FOR v_cohort_summary IN 
        SELECT 
            cohort,
            SUM(CASE WHEN pgy_level = 1 AND track = 'CATEGORICAL' THEN 1 ELSE 0 END) as pgy1_cat,
            SUM(CASE WHEN pgy_level = 1 AND track = 'PRELIM' THEN 1 ELSE 0 END) as pgy1_pre,
            SUM(CASE WHEN pgy_level = 2 THEN 1 ELSE 0 END) as pgy2,
            SUM(CASE WHEN pgy_level = 3 THEN 1 ELSE 0 END) as pgy3,
            COUNT(*) as total
        FROM tenant_1.residents
        WHERE status = 'Active'
        GROUP BY cohort
        ORDER BY cohort
    LOOP
        RAISE NOTICE 'Cohort %: PGY1-Cat=%, PGY1-Pre=%, PGY2=%, PGY3=% | Total=%', 
            v_cohort_summary.cohort,
            v_cohort_summary.pgy1_cat,
            v_cohort_summary.pgy1_pre,
            v_cohort_summary.pgy2,
            v_cohort_summary.pgy3,
            v_cohort_summary.total;
    END LOOP;
    
    RAISE NOTICE '';
    RAISE NOTICE 'Totals by PGY/Track:';
    RAISE NOTICE '  PGY1 Categorical: %', (SELECT COUNT(*) FROM tenant_1.residents WHERE pgy_level = 1 AND track = 'CATEGORICAL' AND status = 'Active');
    RAISE NOTICE '  PGY1 Prelim: %', (SELECT COUNT(*) FROM tenant_1.residents WHERE pgy_level = 1 AND track = 'PRELIM' AND status = 'Active');
    RAISE NOTICE '  PGY2: %', (SELECT COUNT(*) FROM tenant_1.residents WHERE pgy_level = 2 AND status = 'Active');
    RAISE NOTICE '  PGY3: %', (SELECT COUNT(*) FROM tenant_1.residents WHERE pgy_level = 3 AND status = 'Active');
    RAISE NOTICE '=====================================================';
END $$;

-- =====================================================
-- EXPECTED OUTPUT:
-- =====================================================
-- Total active residents: 77
--
-- Cohort A: PGY1-Cat=6, PGY1-Pre=2, PGY2=6, PGY3=5 | Total=19
-- Cohort B: PGY1-Cat=6, PGY1-Pre=2, PGY2=5, PGY3=6 | Total=19
-- Cohort C: PGY1-Cat=5, PGY1-Pre=2, PGY2=6, PGY3=6 | Total=19
-- Cohort D: PGY1-Cat=6, PGY1-Pre=2, PGY2=6, PGY3=6 | Total=20
--
-- Totals by PGY/Track:
--   PGY1 Categorical: 23
--   PGY1 Prelim: 8
--   PGY2: 23
--   PGY3: 23
-- =====================================================
