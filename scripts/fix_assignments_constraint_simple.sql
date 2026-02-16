-- ================================================================
-- Migration: Fix Assignments Unique Constraint
-- ================================================================
-- This script fixes the unique constraint on assignments table
-- to include schedule_run_id, allowing multiple schedule runs
-- with different assignments for the same resident+block combination.
--
-- The script automatically runs for all active tenant schemas.
-- ================================================================

DO $$
DECLARE
    v_tenant_id INTEGER;
    v_schema_name TEXT;
    v_table_exists BOOLEAN;
BEGIN
    -- Loop through all active tenants
    FOR v_tenant_id IN
        SELECT id FROM core.mst_tenants WHERE status = 'ACTIVE'
    LOOP
        v_schema_name := 'tenant_' || v_tenant_id;
        
        -- Check if assignments table exists in this schema
        SELECT EXISTS (
            SELECT 1 
            FROM information_schema.tables 
            WHERE table_schema = v_schema_name 
            AND table_name = 'assignments'
        ) INTO v_table_exists;
        
        IF NOT v_table_exists THEN
            RAISE NOTICE 'Schema % does not have assignments table, skipping...', v_schema_name;
            CONTINUE;
        END IF;
        
        RAISE NOTICE 'Processing schema: %', v_schema_name;
        
        -- Drop ALL possible constraint variations (old and new)
        BEGIN
            EXECUTE format('ALTER TABLE %I.assignments DROP CONSTRAINT IF EXISTS uq_resident_block', v_schema_name);
            EXECUTE format('ALTER TABLE %I.assignments DROP CONSTRAINT IF EXISTS assignments_resident_id_block_id_key', v_schema_name);
            EXECUTE format('ALTER TABLE %I.assignments DROP CONSTRAINT IF EXISTS uq_schedule_resident_block', v_schema_name);
        EXCEPTION WHEN OTHERS THEN
            RAISE NOTICE 'Error dropping constraints in %: %', v_schema_name, SQLERRM;
        END;
        
        -- Drop all possible indexes (schema-qualified)
        BEGIN
            EXECUTE format('DROP INDEX IF EXISTS %I.uq_resident_block', v_schema_name);
            EXECUTE format('DROP INDEX IF EXISTS %I.assignments_resident_id_block_id_key', v_schema_name);
            EXECUTE format('DROP INDEX IF EXISTS %I.idx_assignments_resident_block', v_schema_name);
            EXECUTE format('DROP INDEX IF EXISTS %I.uq_schedule_resident_block', v_schema_name);
            EXECUTE format('DROP INDEX IF EXISTS %I.idx_assignments_schedule_resident_block', v_schema_name);
        EXCEPTION WHEN OTHERS THEN
            RAISE NOTICE 'Error dropping indexes in %: %', v_schema_name, SQLERRM;
        END;
        
        -- Add new unique constraint including schedule_run_id
        -- This allows multiple schedule runs with different assignments
        BEGIN
            EXECUTE format('
                ALTER TABLE %I.assignments 
                ADD CONSTRAINT uq_schedule_resident_block 
                UNIQUE (schedule_run_id, resident_id, block_id)
            ', v_schema_name);
            RAISE NOTICE 'Added unique constraint uq_schedule_resident_block to %', v_schema_name;
        EXCEPTION 
            WHEN duplicate_object THEN
                RAISE NOTICE 'Constraint uq_schedule_resident_block already exists in %, skipping...', v_schema_name;
            WHEN OTHERS THEN
                RAISE WARNING 'Error adding constraint in %: %', v_schema_name, SQLERRM;
        END;
        
        -- Create index for better query performance
        BEGIN
            EXECUTE format('
                CREATE INDEX IF NOT EXISTS idx_assignments_schedule_resident_block 
                ON %I.assignments (schedule_run_id, resident_id, block_id)
            ', v_schema_name);
            RAISE NOTICE 'Created index idx_assignments_schedule_resident_block in %', v_schema_name;
        EXCEPTION WHEN OTHERS THEN
            RAISE WARNING 'Error creating index in %: %', v_schema_name, SQLERRM;
        END;
        
    END LOOP;
    
    RAISE NOTICE 'Migration completed for all tenant schemas';
END $$;

-- ================================================================
-- Verify the migration for all tenant schemas
-- ================================================================
SELECT 
    n.nspname AS schema_name,
    conname AS constraint_name,
    pg_get_constraintdef(c.oid) AS constraint_definition
FROM pg_constraint c
JOIN pg_class cl ON c.conrelid = cl.oid
JOIN pg_namespace n ON cl.relnamespace = n.oid
WHERE cl.relname = 'assignments'
AND c.contype = 'u'
AND n.nspname LIKE 'tenant_%'
ORDER BY n.nspname, conname;
