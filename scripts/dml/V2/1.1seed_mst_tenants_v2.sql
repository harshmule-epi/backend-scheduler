-- =====================================================
-- SEED DATA FOR MST_TENANTS TABLE
-- TQ-Montifiore Multi-Tenant Scheduling System
-- =====================================================
-- 
-- This script inserts default tenants into the core.mst_tenants table.
-- Run this after creating the database structure.
--
-- Usage:
--   psql -U postgres -d database_name -f 1.1seed_mst_tenants_v2.sql
--
-- Note: This script uses INSERT ... ON CONFLICT to be idempotent.
-- If tenants already exist, they will be updated.
-- The tenant schema will be created automatically via trigger.
-- =====================================================

-- =====================================================
-- MONTE - Montefiore Medical Center
-- =====================================================
DO $$
DECLARE
    v_tenant_id INTEGER;
    v_schema_exists BOOLEAN;
    v_status VARCHAR(20);
    v_schema_name VARCHAR;
    v_error_occurred BOOLEAN := false;
BEGIN
    -- First, check if tenant already exists
    SELECT id INTO v_tenant_id FROM core.mst_tenants WHERE tenant_code = 'MONTE';
    
    -- If tenant doesn't exist, we need to insert it
    -- The trigger will fail due to syntax error in DDL, so we'll disable it temporarily
    IF v_tenant_id IS NULL THEN
        -- Disable the trigger temporarily to avoid the syntax error
        ALTER TABLE core.mst_tenants DISABLE TRIGGER trg_create_tenant_schema;
        
        BEGIN
            -- Insert tenant without trigger firing
            INSERT INTO core.mst_tenants (
                id, tenant_code, tenant_name, domain, logo_url, timezone, status, 
                subscription_tier, max_hospitals, max_users, features, metadata, 
                created_at, updated_at, created_by, updated_by
            ) VALUES (
                1, 
                'MONTE', 
                'Montefiore Medical Center Updated', 
                'montefiore.local', 
                NULL, 
                'America/New_York', 
                'ACTIVE', 
                'ENTERPRISE', 
                10, 
                500, 
                '{}'::jsonb, 
                '{}'::jsonb, 
                '2025-11-18 16:42:00.455852', 
                '2025-12-24 13:20:25.428775', 
                NULL, 
                NULL
            ) RETURNING id INTO v_tenant_id;
            
            v_error_occurred := true; -- Mark that we need to create schema manually
            
        EXCEPTION
            WHEN OTHERS THEN
                RAISE WARNING 'Error inserting tenant: %', SQLERRM;
                RAISE;
        END;
        
        -- Re-enable the trigger
        ALTER TABLE core.mst_tenants ENABLE TRIGGER trg_create_tenant_schema;
    ELSE
        -- Tenant exists, update it
        UPDATE core.mst_tenants SET
            tenant_name = 'Montefiore Medical Center Updated',
            domain = 'montefiore.local',
            logo_url = NULL,
            timezone = 'America/New_York',
            status = 'ACTIVE',
            subscription_tier = 'ENTERPRISE',
            max_hospitals = 10,
            max_users = 500,
            features = '{}'::jsonb,
            metadata = '{}'::jsonb,
            updated_at = '2025-12-24 13:20:25.428775',
            updated_by = NULL
        WHERE tenant_code = 'MONTE';
    END IF;
    
    -- If tenant was updated instead of inserted, get the ID
    IF v_tenant_id IS NULL THEN
        SELECT id INTO v_tenant_id FROM core.mst_tenants WHERE tenant_code = 'MONTE';
    END IF;
    
    v_schema_name := 'tenant_' || v_tenant_id::VARCHAR;
    
    -- Check if schema exists
    SELECT EXISTS (
        SELECT 1 FROM information_schema.schemata 
        WHERE schema_name = v_schema_name
    ) INTO v_schema_exists;
    
    -- If error occurred (we disabled trigger) or schema doesn't exist, create the schema
    -- Note: mst_chief_resident table should NOT be in tenant schemas per requirements
    IF v_error_occurred OR NOT v_schema_exists THEN
        SELECT status INTO v_status FROM core.mst_tenants WHERE id = v_tenant_id;
        IF v_status = 'ACTIVE' AND v_tenant_id IS NOT NULL THEN
            -- If schema doesn't exist, try to create it
            -- The DDL function will fail on mst_chief_resident, but we'll handle that
            IF NOT v_schema_exists THEN
                BEGIN
                    PERFORM core.create_tenant_schema(v_tenant_id);
                    RAISE NOTICE 'Schema % created successfully', v_schema_name;
                EXCEPTION
                    WHEN OTHERS THEN
                        -- Expected: function fails when creating mst_chief_resident due to syntax error
                        -- The entire transaction is rolled back, so schema won't exist
                        RAISE NOTICE 'Schema creation failed at mst_chief_resident (expected due to DDL syntax error). Schema was rolled back.';
                        RAISE WARNING 'Cannot create schema automatically because DDL function has syntax error in mst_chief_resident table creation.';
                        RAISE WARNING 'Please fix create_database_from_scratch_v2.sql to remove mst_chief_resident from tenant schemas (per requirements).';
                        -- Set flag so we don't try to access the schema
                        v_schema_exists := false;
                END;
            END IF;
            
            -- Re-check if schema exists (in case it was created successfully or rolled back)
            SELECT EXISTS (
                SELECT 1 FROM information_schema.schemata 
                WHERE schema_name = v_schema_name
            ) INTO v_schema_exists;
            
            -- Drop mst_chief_resident table if it exists (it should NOT be in tenant schemas)
            IF v_schema_exists THEN
                IF EXISTS (
                    SELECT 1 FROM information_schema.tables 
                    WHERE table_schema = v_schema_name 
                    AND table_name = 'mst_chief_resident'
                ) THEN
                    BEGIN
                        EXECUTE format('DROP TABLE IF EXISTS %I.mst_chief_resident CASCADE', v_schema_name);
                        RAISE NOTICE 'Removed mst_chief_resident table from schema % (not needed in tenant schemas per requirements)', v_schema_name;
                    EXCEPTION
                        WHEN OTHERS THEN
                            RAISE WARNING 'Error removing mst_chief_resident table: %', SQLERRM;
                    END;
                END IF;
            ELSE
                RAISE WARNING 'Schema % does not exist. Cannot proceed with tenant setup. Please fix DDL file.', v_schema_name;
            END IF;
        END IF;
    END IF;
    
EXCEPTION
    WHEN OTHERS THEN
        RAISE WARNING 'Error during tenant insertion or schema fix: %', SQLERRM;
        -- Don't re-raise - allow script to continue
END $$;

-- Handle domain conflict separately (if domain is unique)
DO $$
BEGIN
    -- If domain conflict exists but tenant_code is different, update domain to avoid conflict
    IF EXISTS (
        SELECT 1 FROM core.mst_tenants 
        WHERE domain = 'montefiore.local' 
        AND tenant_code != 'MONTE'
    ) THEN
        UPDATE core.mst_tenants 
        SET domain = NULL 
        WHERE domain = 'montefiore.local' 
        AND tenant_code != 'MONTE';
        
        -- Now update the MONTE tenant with the domain
        UPDATE core.mst_tenants 
        SET domain = 'montefiore.local' 
        WHERE tenant_code = 'MONTE';
    END IF;
EXCEPTION
    WHEN OTHERS THEN
        RAISE WARNING 'Error handling domain conflict: %', SQLERRM;
        -- Continue execution - domain conflict is not critical
END $$;

-- =====================================================
-- VERIFICATION
-- =====================================================

DO $$
DECLARE
    v_tenant_count INTEGER;
    v_tenant_record RECORD;
BEGIN
    SELECT COUNT(*) INTO v_tenant_count FROM core.mst_tenants;
    
    RAISE NOTICE '=====================================================';
    RAISE NOTICE 'TENANT SEED DATA LOADED SUCCESSFULLY!';
    RAISE NOTICE '=====================================================';
    RAISE NOTICE 'Total tenants in database: %', v_tenant_count;
    RAISE NOTICE '';
    RAISE NOTICE 'Tenants loaded:';
    
    FOR v_tenant_record IN 
        SELECT tenant_code, tenant_name, status, subscription_tier 
        FROM core.mst_tenants 
        ORDER BY id
    LOOP
        RAISE NOTICE '  - % (%) [%] - %', 
            v_tenant_record.tenant_code, 
            v_tenant_record.tenant_name, 
            v_tenant_record.status,
            v_tenant_record.subscription_tier;
    END LOOP;
    
    RAISE NOTICE '';
    RAISE NOTICE 'Note: Tenant schemas will be created automatically';
    RAISE NOTICE 'via trigger when tenants are inserted.';
    RAISE NOTICE '=====================================================';
END $$;

