-- =====================================================
-- DML Script: Seed tenant_X.assignments
-- Assignment Data from Production Database
-- =====================================================
-- Note: Replace {SCHEMA} with actual tenant schema (e.g., tenant_1)
-- Note: This script contains sample assignments. For full dataset (4005 assignments),
--       consider using PostgreSQL COPY command or loading in batches.
-- IMPORTANT: Run scripts/dml/16_seed_schedule_run.sql FIRST to create schedule_run_id = 29

-- Sample assignments using bulk VALUES insert for efficiency
-- All assignments are for schedule_run_id = 29, tenant_id = 1, department_id = 1

-- Ensure schedule_run_id = 29 exists before inserting assignments
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM {SCHEMA}.schedule_runs WHERE id = 29) THEN
        RAISE EXCEPTION 'Schedule_run with id = 29 does not exist. Please run scripts/dml/16_seed_schedule_run.sql first.';
    END IF;
END $$;

INSERT INTO {SCHEMA}.assignments (
    tenant_id, department_id, schedule_run_id, resident_id, rotation_id, block_id,
    status, source, fairness_score, validation_status, created_at
)
SELECT * FROM (VALUES
    (1, 1, 29, 77, 3, 1, 'Assigned', 'Auto-generated', NULL::numeric, NULL::varchar, '2025-12-09 12:56:03.907522'::timestamp),
    (1, 1, 29, 77, 22, 2, 'Assigned', 'Auto-generated', NULL::numeric, NULL::varchar, '2025-12-09 12:56:03.907522'::timestamp),
    (1, 1, 29, 77, 20, 3, 'Assigned', 'Auto-generated', NULL::numeric, NULL::varchar, '2025-12-09 12:56:03.907522'::timestamp),
    (1, 1, 29, 77, 12, 4, 'Assigned', 'Auto-generated', NULL::numeric, NULL::varchar, '2025-12-09 12:56:03.907522'::timestamp),
    (1, 1, 29, 77, 14, 5, 'Assigned', 'Auto-generated', NULL::numeric, NULL::varchar, '2025-12-09 12:56:03.907522'::timestamp),
    (1, 1, 29, 77, 22, 6, 'Assigned', 'Auto-generated', NULL::numeric, NULL::varchar, '2025-12-09 12:56:03.907522'::timestamp),
    (1, 1, 29, 77, 28, 7, 'Assigned', 'Auto-generated', NULL::numeric, NULL::varchar, '2025-12-09 12:56:03.908523'::timestamp),
    (1, 1, 29, 77, 9, 8, 'Assigned', 'Auto-generated', NULL::numeric, NULL::varchar, '2025-12-09 12:56:03.908523'::timestamp),
    (1, 1, 29, 77, 26, 9, 'Assigned', 'Auto-generated', NULL::numeric, NULL::varchar, '2025-12-09 12:56:03.908523'::timestamp),
    (1, 1, 29, 77, 11, 10, 'Assigned', 'Auto-generated', NULL::numeric, NULL::varchar, '2025-12-09 12:56:03.908523'::timestamp),
    (1, 1, 29, 77, 10, 11, 'Assigned', 'Auto-generated', NULL::numeric, NULL::varchar, '2025-12-09 12:56:03.908523'::timestamp),
    (1, 1, 29, 77, 12, 12, 'Assigned', 'Auto-generated', NULL::numeric, NULL::varchar, '2025-12-09 12:56:03.908523'::timestamp),
    (1, 1, 29, 77, 20, 13, 'Assigned', 'Auto-generated', NULL::numeric, NULL::varchar, '2025-12-09 12:56:03.908523'::timestamp),
    (1, 1, 29, 77, 3, 14, 'Assigned', 'Auto-generated', NULL::numeric, NULL::varchar, '2025-12-09 12:56:03.908523'::timestamp),
    (1, 1, 29, 77, 26, 15, 'Assigned', 'Auto-generated', NULL::numeric, NULL::varchar, '2025-12-09 12:56:03.908523'::timestamp),
    (1, 1, 29, 77, 8, 16, 'Assigned', 'Auto-generated', NULL::numeric, NULL::varchar, '2025-12-09 12:56:03.908523'::timestamp),
    (1, 1, 29, 77, 7, 17, 'Assigned', 'Auto-generated', NULL::numeric, NULL::varchar, '2025-12-09 12:56:03.908523'::timestamp),
    (1, 1, 29, 77, 8, 18, 'Assigned', 'Auto-generated', NULL::numeric, NULL::varchar, '2025-12-09 12:56:03.908523'::timestamp),
    (1, 1, 29, 77, 18, 19, 'Assigned', 'Auto-generated', NULL::numeric, NULL::varchar, '2025-12-09 12:56:03.908523'::timestamp),
    (1, 1, 29, 77, 6, 20, 'Assigned', 'Auto-generated', NULL::numeric, NULL::varchar, '2025-12-09 12:56:03.908523'::timestamp),
    (1, 1, 29, 77, 25, 21, 'Assigned', 'Auto-generated', NULL::numeric, NULL::varchar, '2025-12-09 12:56:03.908523'::timestamp),
    (1, 1, 29, 77, 6, 22, 'Assigned', 'Auto-generated', NULL::numeric, NULL::varchar, '2025-12-09 12:56:03.908523'::timestamp),
    (1, 1, 29, 77, 1, 23, 'Assigned', 'Auto-generated', NULL::numeric, NULL::varchar, '2025-12-09 12:56:03.908523'::timestamp),
    (1, 1, 29, 77, 10, 24, 'Assigned', 'Auto-generated', NULL::numeric, NULL::varchar, '2025-12-09 12:56:03.908523'::timestamp),
    (1, 1, 29, 77, 16, 25, 'Assigned', 'Auto-generated', NULL::numeric, NULL::varchar, '2025-12-09 12:56:03.908523'::timestamp),
    (1, 1, 29, 77, 8, 26, 'Assigned', 'Auto-generated', NULL::numeric, NULL::varchar, '2025-12-09 12:56:03.908523'::timestamp),
    (1, 1, 29, 23, 24, 1, 'Assigned', 'Auto-generated', NULL::numeric, NULL::varchar, '2025-12-09 12:56:03.909521'::timestamp),
    (1, 1, 29, 23, 6, 2, 'Assigned', 'Auto-generated', NULL::numeric, NULL::varchar, '2025-12-09 12:56:03.909521'::timestamp),
    (1, 1, 29, 23, 11, 3, 'Assigned', 'Auto-generated', NULL::numeric, NULL::varchar, '2025-12-09 12:56:03.909521'::timestamp),
    (1, 1, 29, 23, 4, 4, 'Assigned', 'Auto-generated', NULL::numeric, NULL::varchar, '2025-12-09 12:56:03.909521'::timestamp),
    (1, 1, 29, 23, 10, 5, 'Assigned', 'Auto-generated', NULL::numeric, NULL::varchar, '2025-12-09 12:56:03.909521'::timestamp),
    (1, 1, 29, 23, 10, 6, 'Assigned', 'Auto-generated', NULL::numeric, NULL::varchar, '2025-12-09 12:56:03.909521'::timestamp),
    (1, 1, 29, 23, 24, 7, 'Assigned', 'Auto-generated', NULL::numeric, NULL::varchar, '2025-12-09 12:56:03.909521'::timestamp),
    (1, 1, 29, 23, 11, 8, 'Assigned', 'Auto-generated', NULL::numeric, NULL::varchar, '2025-12-09 12:56:03.909521'::timestamp),
    (1, 1, 29, 23, 11, 9, 'Assigned', 'Auto-generated', NULL::numeric, NULL::varchar, '2025-12-09 12:56:03.909521'::timestamp),
    (1, 1, 29, 23, 9, 10, 'Assigned', 'Auto-generated', NULL::numeric, NULL::varchar, '2025-12-09 12:56:03.909521'::timestamp),
    (1, 1, 29, 23, 24, 11, 'Assigned', 'Auto-generated', NULL::numeric, NULL::varchar, '2025-12-09 12:56:03.909521'::timestamp),
    (1, 1, 29, 23, 28, 12, 'Assigned', 'Auto-generated', NULL::numeric, NULL::varchar, '2025-12-09 12:56:03.909521'::timestamp),
    (1, 1, 29, 23, 6, 13, 'Assigned', 'Auto-generated', NULL::numeric, NULL::varchar, '2025-12-09 12:56:03.909521'::timestamp),
    (1, 1, 29, 23, 6, 14, 'Assigned', 'Auto-generated', NULL::numeric, NULL::varchar, '2025-12-09 12:56:03.909521'::timestamp),
    (1, 1, 29, 23, 8, 15, 'Assigned', 'Auto-generated', NULL::numeric, NULL::varchar, '2025-12-09 12:56:03.909521'::timestamp),
    (1, 1, 29, 23, 14, 16, 'Assigned', 'Auto-generated', NULL::numeric, NULL::varchar, '2025-12-09 12:56:03.909521'::timestamp),
    (1, 1, 29, 23, 8, 17, 'Assigned', 'Auto-generated', NULL::numeric, NULL::varchar, '2025-12-09 12:56:03.909521'::timestamp),
    (1, 1, 29, 23, 13, 18, 'Assigned', 'Auto-generated', NULL::numeric, NULL::varchar, '2025-12-09 12:56:03.909521'::timestamp),
    (1, 1, 29, 23, 1, 19, 'Assigned', 'Auto-generated', NULL::numeric, NULL::varchar, '2025-12-09 12:56:03.909521'::timestamp),
    (1, 1, 29, 23, 24, 20, 'Assigned', 'Auto-generated', NULL::numeric, NULL::varchar, '2025-12-09 12:56:03.909521'::timestamp),
    (1, 1, 29, 23, 8, 21, 'Assigned', 'Auto-generated', NULL::numeric, NULL::varchar, '2025-12-09 12:56:03.909521'::timestamp),
    (1, 1, 29, 23, 28, 22, 'Assigned', 'Auto-generated', NULL::numeric, NULL::varchar, '2025-12-09 12:56:03.909521'::timestamp),
    (1, 1, 29, 23, 24, 23, 'Assigned', 'Auto-generated', NULL::numeric, NULL::varchar, '2025-12-09 12:56:03.909521'::timestamp)
) AS v(tenant_id, department_id, schedule_run_id, resident_id, rotation_id, block_id, status, source, fairness_score, validation_status, created_at)
WHERE NOT EXISTS (
    SELECT 1 FROM {SCHEMA}.assignments 
    WHERE schedule_run_id = v.schedule_run_id 
      AND resident_id = v.resident_id 
      AND block_id = v.block_id
);

-- Note: The full dataset contains 4005 assignments. 
-- To load all assignments efficiently, use PostgreSQL COPY command:
-- 
-- COPY {SCHEMA}.assignments (tenant_id, department_id, schedule_run_id, resident_id, rotation_id, block_id, status, source, fairness_score, validation_status, created_at)
-- FROM '/path/to/assignments.csv' 
-- WITH (FORMAT csv, HEADER true, NULL 'NULL');
