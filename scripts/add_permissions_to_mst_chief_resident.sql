-- =====================================================
-- Migration Script: Add permissions column to mst_chief_resident table
-- Adds permissions JSONB column to store Chief Resident permissions
-- =====================================================
-- 
-- This script:
-- 1. Adds permissions column to all existing tenant_X.mst_chief_resident tables
-- 2. Sets default value to empty array
-- 3. Ensures the column is NOT NULL with default
--
-- Usage:
--   psql -U postgres -d database_name -f add_permissions_to_mst_chief_resident.sql
--
-- Idempotent - can be run multiple times safely
-- =====================================================

DO $$
DECLARE
    v_schema_name TEXT;
    v_tenant_record RECORD;
    v_column_exists BOOLEAN;
BEGIN
    RAISE NOTICE '=====================================================';
    RAISE NOTICE 'Adding permissions column to mst_chief_resident tables...';
    RAISE NOTICE '=====================================================';
    
    -- Loop through all tenant schemas
    FOR v_tenant_record IN 
        SELECT id, tenant_code 
        FROM core.mst_tenants 
        WHERE status = 'ACTIVE'
        ORDER BY id
    LOOP
        v_schema_name := 'tenant_' || v_tenant_record.id;
        
        -- Check if schema exists
        IF EXISTS (
            SELECT 1 FROM information_schema.schemata 
            WHERE schema_name = v_schema_name
        ) THEN
            -- Check if mst_chief_resident table exists
            IF EXISTS (
                SELECT 1 FROM information_schema.tables 
                WHERE table_schema = v_schema_name 
                AND table_name = 'mst_chief_resident'
            ) THEN
                -- Check if permissions column already exists
                SELECT EXISTS (
                    SELECT 1 FROM information_schema.columns 
                    WHERE table_schema = v_schema_name 
                    AND table_name = 'mst_chief_resident' 
                    AND column_name = 'permissions'
                ) INTO v_column_exists;
                
                IF NOT v_column_exists THEN
                    -- Add permissions column
                    EXECUTE format('ALTER TABLE %I.mst_chief_resident ADD COLUMN permissions JSONB DEFAULT ''[]''::jsonb NOT NULL', v_schema_name);
                    RAISE NOTICE 'Added permissions column to %.mst_chief_resident', v_schema_name;
                ELSE
                    -- Column exists, ensure it has the correct default and NOT NULL constraint
                    EXECUTE format('UPDATE %I.mst_chief_resident SET permissions = ''[]''::jsonb WHERE permissions IS NULL', v_schema_name);
                    EXECUTE format('ALTER TABLE %I.mst_chief_resident ALTER COLUMN permissions SET DEFAULT ''[]''::jsonb', v_schema_name);
                    EXECUTE format('ALTER TABLE %I.mst_chief_resident ALTER COLUMN permissions SET NOT NULL', v_schema_name);
                    RAISE NOTICE 'Updated permissions column in %.mst_chief_resident (already exists)', v_schema_name;
                END IF;
                
                -- Add comment
                EXECUTE format('COMMENT ON COLUMN %I.mst_chief_resident.permissions IS ''Chief Resident role permissions stored as JSON array''', v_schema_name);
            ELSE
                RAISE NOTICE 'Table mst_chief_resident does not exist in schema %, skipping', v_schema_name;
            END IF;
        ELSE
            RAISE NOTICE 'Schema % does not exist, skipping', v_schema_name;
        END IF;
    END LOOP;
    
    RAISE NOTICE '=====================================================';
    RAISE NOTICE 'Migration complete!';
    RAISE NOTICE '=====================================================';
END $$;

