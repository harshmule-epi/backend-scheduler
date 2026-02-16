-- =====================================================
-- Migration Script: Add 'PUBLISHED' status to schedule_runs
-- =====================================================
-- This script updates the schedule_runs_status_check constraint to include 'PUBLISHED'
-- Run this for all tenant schemas

-- Function to update constraint for all tenant schemas
DO $$
DECLARE
    v_schema_name TEXT;
    v_tenant_id INTEGER;
BEGIN
    -- Loop through all tenant schemas
    FOR v_schema_name IN 
        SELECT schema_name 
        FROM information_schema.schemata 
        WHERE schema_name LIKE 'tenant_%'
        ORDER BY schema_name
    LOOP
        -- Drop the old constraint
        EXECUTE format('
            ALTER TABLE %I.schedule_runs 
            DROP CONSTRAINT IF EXISTS schedule_runs_status_check', v_schema_name);
        
        -- Add the new constraint with PUBLISHED status
        EXECUTE format('
            ALTER TABLE %I.schedule_runs 
            ADD CONSTRAINT schedule_runs_status_check 
            CHECK (status IN (''INITIATED'', ''RUNNING'', ''COMPLETED'', ''FAILED'', ''CANCELLED'', ''PUBLISHED''))', v_schema_name);
        
        RAISE NOTICE 'Updated constraint for schema: %', v_schema_name;
    END LOOP;
END $$;

