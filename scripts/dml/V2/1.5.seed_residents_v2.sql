-- =====================================================
-- SEED DATA FOR RESIDENTS (Updated for New Structure)
-- TQ-Montifiore Multi-Tenant Scheduling System
-- =====================================================
-- 
-- This script creates residents following the new database structure:
-- 1. Creates core.mst_users entries (auth + basic profile)
-- 2. Creates tenant_users entries (tenant-specific details: pgy_level, cohort, track)
-- 3. Creates residents entries (full profile + auth data + core_user_id reference)
--
-- Usage:
--   psql -U postgres -d database_name -f 1.5.seed_residents_v2.sql
--
-- Prerequisites:
--   - Tenant schema (tenant_1) must exist
--   - Departments must exist in tenant_1.departments
--   - Roles must exist in core.mst_roles (RESIDENT role)
--
-- Note: This script is idempotent and will skip existing entries.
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
-- STEP 1: CREATE CORE.MST_USERS ENTRIES FOR RESIDENTS
-- =====================================================

DO $$
DECLARE
    v_count INTEGER;
    v_resident_role_id INTEGER;
    v_resident_data RECORD;
    v_core_user_id INTEGER;
BEGIN
    RAISE NOTICE '=====================================================';
    RAISE NOTICE 'Step 1: Creating core.mst_users entries for residents...';
    RAISE NOTICE '=====================================================';
    
    SELECT id INTO v_resident_role_id 
    FROM core.mst_roles 
    WHERE role_level = 'RESIDENT' 
    LIMIT 1;
    
    -- Resident data array
    -- Distribution:
    --   - PGY-1: 31 residents (Interns)
    --   - PGY-2: 23 residents (Residents)
    --   - PGY-3: 23 residents (Chief Residents)
    --   - Cohorts: A, B, C, D
    --     * Cohort A: 19 residents (8 PGY-1, 6 PGY-2, 5 PGY-3)
    --     * Cohort B: 19 residents (8 PGY-1, 5 PGY-2, 6 PGY-3)
    --     * Cohort C: 19 residents (7 PGY-1, 6 PGY-2, 6 PGY-3)
    --     * Cohort D: 20 residents (8 PGY-1, 6 PGY-2, 6 PGY-3)
    --   - All residents have department_id = 1
    FOR v_resident_data IN 
        WITH resident_data AS (
            SELECT * FROM (VALUES
            -- Cohort A - PGY-1 (8 residents)
            ('John', 'Anderson', 'john.anderson@example.com', NULL, NULL, 1, 'A', 'Categorical', 1, '2025-11-27 15:07:40.570716'::timestamp),
            ('Sarah', 'Brown', 'sarah.brown@example.com', NULL, NULL, 1, 'A', 'Categorical', 1, '2025-11-27 15:07:40.570716'::timestamp),
            ('Michael', 'Chen', 'michael.chen@example.com', NULL, NULL, 1, 'A', 'Categorical', 1, '2025-11-27 15:07:40.570716'::timestamp),
            ('Emily', 'Davis', 'emily.davis@example.com', NULL, NULL, 1, 'A', 'Categorical', 1, '2025-11-27 15:07:40.570716'::timestamp),
            ('David', 'Evans', 'david.evans@example.com', NULL, NULL, 1, 'A', 'Categorical', 1, '2025-11-27 15:07:40.570716'::timestamp),
            ('Jessica', 'Foster', 'jessica.foster@example.com', NULL, NULL, 1, 'A', 'Categorical', 1, '2025-11-27 15:07:40.570716'::timestamp),
            ('Robert', 'Garcia', 'robert.garcia@example.com', NULL, NULL, 1, 'A', 'Categorical', 1, '2025-11-27 15:07:40.570716'::timestamp),
            ('Amanda', 'Hernandez', 'amanda.hernandez@example.com', NULL, NULL, 1, 'A', 'Preliminary', 1, '2025-11-27 15:07:40.570716'::timestamp),
            -- Cohort A - PGY-2 (6 residents)
            ('Alexandra', 'Clark', 'alexandra.clark@example.com', NULL, NULL, 1, 'A', 'Categorical', 2, '2025-11-27 15:07:40.570716'::timestamp),
            ('Benjamin', 'Collins', 'benjamin.collins@example.com', NULL, NULL, 1, 'A', 'Categorical', 2, '2025-11-27 15:07:40.570716'::timestamp),
            ('Caroline', 'Edwards', 'caroline.edwards@example.com', NULL, NULL, 1, 'A', 'Categorical', 2, '2025-11-27 15:07:40.570716'::timestamp),
            ('Derek', 'Fisher', 'derek.fisher@example.com', NULL, NULL, 1, 'A', 'Categorical', 2, '2025-11-27 15:07:40.570716'::timestamp),
            ('Elizabeth', 'Green', 'elizabeth.green@example.com', NULL, NULL, 1, 'A', 'Categorical', 2, '2025-11-27 15:07:40.570716'::timestamp),
            ('Frank', 'Hall', 'frank.hall@example.com', NULL, NULL, 1, 'A', 'Categorical', 2, '2025-11-27 15:07:40.570716'::timestamp),
            -- Cohort A - PGY-3 (5 residents)
            ('Grace', 'Hill', 'grace.hill@example.com', NULL, NULL, 1, 'A', 'Categorical', 3, '2025-11-27 15:07:40.570716'::timestamp),
            ('Henry', 'Hughes', 'henry.hughes@example.com', NULL, NULL, 1, 'A', 'Categorical', 3, '2025-11-27 15:07:40.570716'::timestamp),
            ('Isabella', 'Johnson', 'isabella.johnson@example.com', NULL, NULL, 1, 'A', 'Categorical', 3, '2025-11-27 15:07:40.570716'::timestamp),
            ('Jacob', 'Jones', 'jacob.jones@example.com', NULL, NULL, 1, 'A', 'Categorical', 3, '2025-11-27 15:07:40.570716'::timestamp),
            ('Katherine', 'King', 'katherine.king@example.com', NULL, NULL, 1, 'A', 'Categorical', 3, '2025-11-27 15:07:40.570716'::timestamp),
            -- Cohort B - PGY-1 (8 residents)
            ('Amanda', 'Harris', 'amanda.harris@example.com', NULL, NULL, 1, 'B', 'Categorical', 1, '2025-11-27 15:07:40.570716'::timestamp),
            ('James', 'Jackson', 'james.jackson@example.com', NULL, NULL, 1, 'B', 'Categorical', 1, '2025-11-27 15:07:40.570716'::timestamp),
            ('Lauren', 'Kim', 'lauren.kim@example.com', NULL, NULL, 1, 'B', 'Categorical', 1, '2025-11-27 15:07:40.570716'::timestamp),
            ('Christopher', 'Lee', 'christopher.lee@example.com', NULL, NULL, 1, 'B', 'Categorical', 1, '2025-11-27 15:07:40.570716'::timestamp),
            ('Nicole', 'Martinez', 'nicole.martinez@example.com', NULL, NULL, 1, 'B', 'Categorical', 1, '2025-11-27 15:07:40.570716'::timestamp),
            ('Daniel', 'Nguyen', 'daniel.nguyen@example.com', NULL, NULL, 1, 'B', 'Categorical', 1, '2025-11-27 15:07:40.570716'::timestamp),
            ('Michelle', 'Patel', 'michelle.patel@example.com', NULL, NULL, 1, 'B', 'Categorical', 1, '2025-11-27 15:07:40.570716'::timestamp),
            ('Brandon', 'Rivera', 'brandon.rivera@example.com', NULL, NULL, 1, 'B', 'Preliminary', 1, '2025-11-27 15:07:40.570716'::timestamp),
            -- Cohort B - PGY-2 (5 residents)
            ('Lucas', 'Lewis', 'lucas.lewis@example.com', NULL, NULL, 1, 'B', 'Categorical', 2, '2025-11-27 15:07:40.570716'::timestamp),
            ('Madison', 'Moore', 'madison.moore@example.com', NULL, NULL, 1, 'B', 'Categorical', 2, '2025-11-27 15:07:40.570716'::timestamp),
            ('Nathan', 'Murphy', 'nathan.murphy@example.com', NULL, NULL, 1, 'B', 'Categorical', 2, '2025-11-27 15:07:40.570716'::timestamp),
            ('Olivia', 'Nelson', 'olivia.nelson@example.com', NULL, NULL, 1, 'B', 'Categorical', 2, '2025-11-27 15:07:40.570716'::timestamp),
            ('Patrick', 'O''Connor', 'patrick.oconnor@example.com', NULL, NULL, 1, 'B', 'Categorical', 2, '2025-11-27 15:07:40.570716'::timestamp),
            -- Cohort B - PGY-3 (6 residents)
            ('Quinn', 'Parker', 'quinn.parker@example.com', NULL, NULL, 1, 'B', 'Categorical', 3, '2025-11-27 15:07:40.570716'::timestamp),
            ('Rebecca', 'Price', 'rebecca.price@example.com', NULL, NULL, 1, 'B', 'Categorical', 3, '2025-11-27 15:07:40.570716'::timestamp),
            ('Samuel', 'Reed', 'samuel.reed@example.com', NULL, NULL, 1, 'B', 'Categorical', 3, '2025-11-27 15:07:40.570716'::timestamp),
            ('Tara', 'Richardson', 'tara.richardson@example.com', NULL, NULL, 1, 'B', 'Categorical', 3, '2025-11-27 15:07:40.570716'::timestamp),
            ('Tyler', 'Roberts', 'tyler.roberts@example.com', NULL, NULL, 1, 'B', 'Categorical', 3, '2025-11-27 15:07:40.570716'::timestamp),
            ('Victoria', 'Scott', 'victoria.scott@example.com', NULL, NULL, 1, 'B', 'Categorical', 3, '2025-11-27 15:07:40.570716'::timestamp),
            -- Cohort C - PGY-1 (7 residents)
            ('Andrew', 'Robinson', 'andrew.robinson@example.com', NULL, NULL, 1, 'C', 'Categorical', 1, '2025-11-27 15:07:40.570716'::timestamp),
            ('Stephanie', 'Singh', 'stephanie.singh@example.com', NULL, NULL, 1, 'C', 'Categorical', 1, '2025-11-27 15:07:40.570716'::timestamp),
            ('Kevin', 'Taylor', 'kevin.taylor@example.com', NULL, NULL, 1, 'C', 'Categorical', 1, '2025-11-27 15:07:40.570716'::timestamp),
            ('Rachel', 'Thompson', 'rachel.thompson@example.com', NULL, NULL, 1, 'C', 'Categorical', 1, '2025-11-27 15:07:40.570716'::timestamp),
            ('Brian', 'White', 'brian.white@example.com', NULL, NULL, 1, 'C', 'Categorical', 1, '2025-11-27 15:07:40.570716'::timestamp),
            ('Lisa', 'Wilson', 'lisa.wilson@example.com', NULL, NULL, 1, 'C', 'Categorical', 1, '2025-11-27 15:07:40.570716'::timestamp),
            ('Tyler', 'Martinez', 'tyler.martinez@example.com', NULL, NULL, 1, 'C', 'Preliminary', 1, '2025-11-27 15:07:40.570716'::timestamp),
            -- Cohort C - PGY-2 (6 residents)
            ('William', 'Stewart', 'william.stewart@example.com', NULL, NULL, 1, 'C', 'Categorical', 2, '2025-11-27 15:07:40.570716'::timestamp),
            ('Zoe', 'Turner', 'zoe.turner@example.com', NULL, NULL, 1, 'C', 'Categorical', 2, '2025-11-27 15:07:40.570716'::timestamp),
            ('Aaron', 'Walker', 'aaron.walker@example.com', NULL, NULL, 1, 'C', 'Categorical', 2, '2025-11-27 15:07:40.570716'::timestamp),
            ('Brittany', 'Ward', 'brittany.ward@example.com', NULL, NULL, 1, 'C', 'Categorical', 2, '2025-11-27 15:07:40.570716'::timestamp),
            ('Cameron', 'Watson', 'cameron.watson@example.com', NULL, NULL, 1, 'C', 'Categorical', 2, '2025-11-27 15:07:40.570716'::timestamp),
            ('Danielle', 'Wright', 'danielle.wright@example.com', NULL, NULL, 1, 'C', 'Categorical', 2, '2025-11-27 15:07:40.570716'::timestamp),
            -- Cohort C - PGY-3 (6 residents)
            ('Ethan', 'Yang', 'ethan.yang@example.com', NULL, NULL, 1, 'C', 'Categorical', 3, '2025-11-27 15:07:40.570716'::timestamp),
            ('Fiona', 'Allen', 'fiona.allen@example.com', NULL, NULL, 1, 'C', 'Categorical', 3, '2025-11-27 15:07:40.570716'::timestamp),
            ('Gabriel', 'Bailey', 'gabriel.bailey@example.com', NULL, NULL, 1, 'C', 'Categorical', 3, '2025-11-27 15:07:40.570716'::timestamp),
            ('Hannah', 'Cooper', 'hannah.cooper@example.com', NULL, NULL, 1, 'C', 'Categorical', 3, '2025-11-27 15:07:40.570716'::timestamp),
            ('Ian', 'Diaz', 'ian.diaz@example.com', NULL, NULL, 1, 'C', 'Categorical', 3, '2025-11-27 15:07:40.570716'::timestamp),
            ('Julia', 'Flores', 'julia.flores@example.com', NULL, NULL, 1, 'C', 'Categorical', 3, '2025-11-27 15:07:40.570716'::timestamp),
            -- Cohort D - PGY-1 (8 residents)
            ('Matthew', 'Young', 'matthew.young@example.com', NULL, NULL, 1, 'D', 'Categorical', 1, '2025-11-27 15:07:40.570716'::timestamp),
            ('Ashley', 'Zhang', 'ashley.zhang@example.com', NULL, NULL, 1, 'D', 'Categorical', 1, '2025-11-27 15:07:40.570716'::timestamp),
            ('Ryan', 'Adams', 'ryan.adams@example.com', NULL, NULL, 1, 'D', 'Categorical', 1, '2025-11-27 15:07:40.570716'::timestamp),
            ('Jennifer', 'Baker', 'jennifer.baker@example.com', NULL, NULL, 1, 'D', 'Categorical', 1, '2025-11-27 15:07:40.570716'::timestamp),
            ('Justin', 'Campbell', 'justin.campbell@example.com', NULL, NULL, 1, 'D', 'Categorical', 1, '2025-11-27 15:07:40.570716'::timestamp),
            ('Melissa', 'Carter', 'melissa.carter@example.com', NULL, NULL, 1, 'D', 'Categorical', 1, '2025-11-27 15:07:40.570716'::timestamp),
            ('Nathan', 'Cooper', 'nathan.cooper@example.com', NULL, NULL, 1, 'D', 'Categorical', 1, '2025-11-27 15:07:40.570716'::timestamp),
            ('Samantha', 'Fisher', 'samantha.fisher@example.com', NULL, NULL, 1, 'D', 'Preliminary', 1, '2025-11-27 15:07:40.570716'::timestamp),
            -- Cohort D - PGY-2 (6 residents)
            ('Kyle', 'Gonzalez', 'kyle.gonzalez@example.com', NULL, NULL, 1, 'D', 'Categorical', 2, '2025-11-27 15:07:40.570716'::timestamp),
            ('Lily', 'Howard', 'lily.howard@example.com', NULL, NULL, 1, 'D', 'Categorical', 2, '2025-11-27 15:07:40.570716'::timestamp),
            ('Marcus', 'James', 'marcus.james@example.com', NULL, NULL, 1, 'D', 'Categorical', 2, '2025-11-27 15:07:40.570716'::timestamp),
            ('Natalie', 'Kelly', 'natalie.kelly@example.com', NULL, NULL, 1, 'D', 'Categorical', 2, '2025-11-27 15:07:40.570716'::timestamp),
            ('Owen', 'Lopez', 'owen.lopez@example.com', NULL, NULL, 1, 'D', 'Categorical', 2, '2025-11-27 15:07:40.570716'::timestamp),
            ('Paige', 'Mitchell', 'paige.mitchell@example.com', NULL, NULL, 1, 'D', 'Categorical', 2, '2025-11-27 15:07:40.570716'::timestamp),
            -- Cohort D - PGY-3 (6 residents)
            ('Quentin', 'Perez', 'quentin.perez@example.com', NULL, NULL, 1, 'D', 'Categorical', 3, '2025-11-27 15:07:40.570716'::timestamp),
            ('Riley', 'Phillips', 'riley.phillips@example.com', NULL, NULL, 1, 'D', 'Categorical', 3, '2025-11-27 15:07:40.570716'::timestamp),
            ('Sophia', 'Rogers', 'sophia.rogers@example.com', NULL, NULL, 1, 'D', 'Categorical', 3, '2025-11-27 15:07:40.570716'::timestamp),
            ('Thomas', 'Sanchez', 'thomas.sanchez@example.com', NULL, NULL, 1, 'D', 'Categorical', 3, '2025-11-27 15:07:40.570716'::timestamp),
            ('Uma', 'Torres', 'uma.torres@example.com', NULL, NULL, 1, 'D', 'Categorical', 3, '2025-11-27 15:07:40.570716'::timestamp),
            ('Vincent', 'Vasquez', 'vincent.vasquez@example.com', NULL, NULL, 1, 'D', 'Categorical', 3, '2025-11-27 15:07:40.570716'::timestamp)
            ) AS t(first_name, last_name, email, phone, avatar, dept_id, cohort, track, pgy_level, created_ts)
        )
        SELECT 
            first_name, last_name, email, phone, avatar, dept_id, cohort, track, pgy_level, created_ts
        FROM resident_data
    LOOP
        -- Create or get core.mst_users entry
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
            v_resident_data.phone,
            v_resident_data.avatar,
            '{}'::jsonb,  -- preferences
            '{}'::jsonb,  -- metadata
            'ACTIVE',
            v_resident_role_id,
            'LOCAL',
            false,
            false,
            v_resident_data.created_ts,
            v_resident_data.created_ts
        )
        ON CONFLICT (username) DO UPDATE SET
            email = EXCLUDED.email,
            first_name = EXCLUDED.first_name,
            last_name = EXCLUDED.last_name,
            phone = EXCLUDED.phone,
            avatar = EXCLUDED.avatar,
            updated_at = EXCLUDED.updated_at
        RETURNING id INTO v_core_user_id;
        
        -- Get the user_id if it already existed
        IF v_core_user_id IS NULL THEN
            SELECT id INTO v_core_user_id
            FROM core.mst_users
            WHERE username = v_resident_data.email;
        END IF;
        
        -- Create tenant_users entry
        INSERT INTO tenant_1.tenant_users (
            core_user_id, tenant_id, department_ids, primary_department_id, pgy_level, cohort, track, status,
            created_at, updated_at
        )
        VALUES (
            v_core_user_id,
            1,  -- tenant_id
            ARRAY[v_resident_data.dept_id],  -- department_ids
            v_resident_data.dept_id,  -- primary_department_id
            v_resident_data.pgy_level,  -- pgy_level
            v_resident_data.cohort,
            v_resident_data.track,
            'ACTIVE',
            v_resident_data.created_ts,
            v_resident_data.created_ts
        )
        ON CONFLICT (core_user_id, tenant_id) DO UPDATE SET
            department_ids = EXCLUDED.department_ids,
            primary_department_id = EXCLUDED.primary_department_id,
            pgy_level = EXCLUDED.pgy_level,
            cohort = EXCLUDED.cohort,
            track = EXCLUDED.track,
            updated_at = EXCLUDED.updated_at;
        
        -- Create residents entry with all fields
        INSERT INTO tenant_1.residents (
            core_user_id, tenant_id, department_id,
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
            v_core_user_id,
            1,  -- tenant_id
            v_resident_data.dept_id,
            v_resident_data.first_name,
            v_resident_data.last_name,
            v_resident_data.email,
            v_resident_data.phone,
            v_resident_data.avatar,
            NULL,  -- password_hash (set later)
            'LOCAL',  -- auth_provider
            NULL,  -- cognito_user_id
            v_resident_data.pgy_level,  -- pgy_level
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
            v_resident_data.created_ts,
            v_resident_data.created_ts
        )
ON CONFLICT (email) DO UPDATE SET
            core_user_id = EXCLUDED.core_user_id,
    tenant_id = EXCLUDED.tenant_id,
    department_id = EXCLUDED.department_id,
    first_name = EXCLUDED.first_name,
    last_name = EXCLUDED.last_name,
    phone = EXCLUDED.phone,
    avatar = EXCLUDED.avatar,
    pgy_level = EXCLUDED.pgy_level,
    cohort = EXCLUDED.cohort,
    track = EXCLUDED.track,
    academic_year = EXCLUDED.academic_year,
    status = EXCLUDED.status,
    updated_at = EXCLUDED.updated_at;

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
    v_by_dept RECORD;
    v_resident_info RECORD;
BEGIN
    SELECT COUNT(*) INTO v_resident_count FROM tenant_1.residents;
    
    RAISE NOTICE '';
    RAISE NOTICE '=====================================================';
    RAISE NOTICE 'RESIDENT SEED DATA LOADED SUCCESSFULLY!';
    RAISE NOTICE '=====================================================';
    RAISE NOTICE 'Total residents: %', v_resident_count;
    RAISE NOTICE '';
    RAISE NOTICE 'Residents by department:';
    
    FOR v_by_dept IN 
        SELECT d.id, d.name, COUNT(r.id) as count
        FROM tenant_1.departments d
        LEFT JOIN tenant_1.residents r ON r.department_id = d.id
        GROUP BY d.id, d.name
        ORDER BY d.id
    LOOP
        IF v_by_dept.count > 0 THEN
            RAISE NOTICE '  % (ID: %): % residents', v_by_dept.name, v_by_dept.id, v_by_dept.count;
        END IF;
    END LOOP;
    
    RAISE NOTICE '';
    RAISE NOTICE 'Sample residents (first 5):';
    
    FOR v_resident_info IN 
        SELECT 
            r.id, r.core_user_id, r.department_id,
            u.username, u.email, u.first_name, u.last_name,
            tu.pgy_level, tu.cohort, tu.track
        FROM tenant_1.residents r
        JOIN core.mst_users u ON u.id = r.core_user_id
        LEFT JOIN tenant_1.tenant_users tu ON tu.core_user_id = r.core_user_id
        ORDER BY r.id
        LIMIT 5
    LOOP
        RAISE NOTICE '  [%] % % (%) - PGY: %, Cohort: %, Track: %, Dept: %', 
            v_resident_info.id,
            v_resident_info.first_name,
            v_resident_info.last_name,
            v_resident_info.email,
            v_resident_info.pgy_level,
            v_resident_info.cohort,
            v_resident_info.track,
            v_resident_info.department_id;
    END LOOP;
    
    RAISE NOTICE '';
    RAISE NOTICE 'Current sequence value: %', currval('tenant_1.residents_id_seq');
    RAISE NOTICE '=====================================================';
END $$;
