-- =====================================================
-- DML Script: Seed tenant_X.schedule_runs
-- Schedule Run Data from Production Database
-- =====================================================
-- Note: Replace {SCHEMA} with actual tenant schema (e.g., tenant_1)
-- Note: This creates schedule_run_id = 29 which is referenced by assignments

-- Create schedule_run with id = 29 for academic year 2025-2026
-- Using a workaround to set specific ID since SERIAL doesn't allow direct ID assignment in INSERT
DO $$
DECLARE
    v_department_id INTEGER;
    v_max_id INTEGER;
    v_new_id INTEGER;
BEGIN
    -- Get department ID
    SELECT id INTO v_department_id FROM {SCHEMA}.departments WHERE code = 'IM' LIMIT 1;
    
    IF v_department_id IS NULL THEN
        RAISE EXCEPTION 'Department IM not found';
    END IF;
    
    -- Check if schedule_run_id = 29 already exists
    IF NOT EXISTS (SELECT 1 FROM {SCHEMA}.schedule_runs WHERE id = 29) THEN
        -- Get current max ID
        SELECT COALESCE(MAX(id), 0) INTO v_max_id FROM {SCHEMA}.schedule_runs;
        
        -- If max_id < 29, we need to set the sequence
        IF v_max_id < 29 THEN
            -- Set sequence to start from 29
            PERFORM setval(pg_get_serial_sequence('{SCHEMA}.schedule_runs', 'id'), 29, false);
        END IF;
        
        -- Insert the schedule run (will get id = 29)
        INSERT INTO {SCHEMA}.schedule_runs (
            tenant_id, department_id, academic_year, start_block, end_block,
            status, algorithm_version, configuration,
            total_assignments, total_violations, critical_violations,
            created_at, updated_at
        )
        VALUES (
            1,
            v_department_id,
            '2025-2026',
            1,
            26,
            'COMPLETED',
            'v2.1.0',
            '{"fairness_weight": 0.7, "preference_weight": 0.3}'::jsonb,
            4005,  -- Total assignments from CSV
            0,
            0,
            '2025-12-09 12:56:03.000000'::timestamp,
            '2025-12-09 12:56:03.000000'::timestamp
        );
        
        RAISE NOTICE 'Created schedule_run with id = 29';
    ELSE
        RAISE NOTICE 'Schedule_run with id = 29 already exists';
    END IF;
END $$;

