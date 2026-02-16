-- =====================================================
-- Migration: Add academic_year column to preferences table
-- This column is required by business logic but missing from the initial table structure
-- =====================================================
-- 
-- This script:
-- 1. Adds academic_year column to preferences table in all tenant schemas
-- 2. Creates index on academic_year for better query performance
-- 3. Adds unique constraint to prevent duplicate preferences per academic year
-- 
-- Safe to run multiple times (uses IF NOT EXISTS)
-- =====================================================

-- Add academic_year column to all tenant schemas
DO $$
DECLARE
    v_tenant_id INTEGER;
    v_schema_name TEXT;
    v_constraint_exists BOOLEAN;
BEGIN
    FOR v_tenant_id IN
        SELECT id FROM core.mst_tenants WHERE status = 'ACTIVE'
    LOOP
        v_schema_name := 'tenant_' || v_tenant_id;
        
        -- Check if schema exists
        IF EXISTS (SELECT 1 FROM information_schema.schemata WHERE schema_name = v_schema_name) THEN
            
            -- Add academic_year column if it doesn't exist
            EXECUTE format('
                ALTER TABLE %I.preferences 
                ADD COLUMN IF NOT EXISTS academic_year VARCHAR(20);
            ', v_schema_name);
            
            -- Create index on academic_year if it doesn't exist
            EXECUTE format('
                CREATE INDEX IF NOT EXISTS idx_preferences_academic_year 
                ON %I.preferences(academic_year);
            ', v_schema_name);
            
            -- Check if unique constraint already exists
            SELECT EXISTS (
                SELECT 1 
                FROM information_schema.table_constraints 
                WHERE table_schema = v_schema_name 
                AND table_name = 'preferences' 
                AND constraint_name = 'uq_preference_unique'
            ) INTO v_constraint_exists;
            
            -- Add unique constraint if it doesn't exist
            IF NOT v_constraint_exists THEN
                BEGIN
                    EXECUTE format('
                        ALTER TABLE %I.preferences 
                        ADD CONSTRAINT uq_preference_unique 
                        UNIQUE (tenant_id, department_id, resident_id, rotation_id, academic_year);
                    ', v_schema_name);
                    RAISE NOTICE 'Added unique constraint to schema %', v_schema_name;
                EXCEPTION 
                    WHEN duplicate_object THEN
                        RAISE NOTICE 'Unique constraint already exists in schema %', v_schema_name;
                    WHEN OTHERS THEN
                        RAISE WARNING 'Could not add unique constraint to schema %: %', v_schema_name, SQLERRM;
                END;
            END IF;
            
            RAISE NOTICE 'Migration completed for schema %', v_schema_name;
        ELSE
            RAISE NOTICE 'Schema % does not exist, skipping', v_schema_name;
        END IF;
    END LOOP;
END $$;

-- Verify the column was added
SELECT 
    table_schema,
    column_name,
    data_type,
    is_nullable
FROM information_schema.columns
WHERE table_name = 'preferences' 
  AND column_name = 'academic_year'
ORDER BY table_schema;

