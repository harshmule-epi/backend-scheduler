-- =====================================================
-- SEED DATA FOR COHORT ROTATION SEQUENCES (V3)
-- =====================================================
-- Stores block TYPE per cohort (CLINIC, NIGHT/ELEC, ROTATION)
-- Individual resident rotations are determined by the scheduler
--
-- Pattern from client grid (repeating every 4 blocks):
--   Cohort A: ROTATION, ROTATION, NIGHT/ELEC, CLINIC
--   Cohort B: ROTATION, ROTATION, CLINIC, NIGHT/ELEC
--   Cohort C: ROTATION, ROTATION, NIGHT/ELEC, CLINIC (shifted)
--   Cohort D: ROTATION, ROTATION, CLINIC, NIGHT/ELEC (shifted)
-- =====================================================

SET search_path = tenant_1, public;

-- Clear existing sequences for this academic year
DELETE FROM tenant_1.cohort_rotation_sequences 
WHERE tenant_id = 1 AND department_id = 1 AND academic_year = '2025-2026';

-- =====================================================
-- COHORT A - Block Types (26 blocks)
-- Pattern: ROTATION, ROTATION, NIGHT/ELEC, CLINIC (repeating)
-- Clinic blocks: 4, 8, 12, 16, 20, 24
-- =====================================================
INSERT INTO tenant_1.cohort_rotation_sequences 
(tenant_id, department_id, cohort, block_number, academic_year, rotation_type, is_clinic_block)
VALUES
(1, 1, 'A', 1, '2025-2026', 'ROTATION', false),
(1, 1, 'A', 2, '2025-2026', 'ROTATION', false),
(1, 1, 'A', 3, '2025-2026', 'NIGHT/ELEC', false),
(1, 1, 'A', 4, '2025-2026', 'CLINIC', true),
(1, 1, 'A', 5, '2025-2026', 'ROTATION', false),
(1, 1, 'A', 6, '2025-2026', 'ROTATION', false),
(1, 1, 'A', 7, '2025-2026', 'NIGHT/ELEC', false),
(1, 1, 'A', 8, '2025-2026', 'CLINIC', true),
(1, 1, 'A', 9, '2025-2026', 'ROTATION', false),
(1, 1, 'A', 10, '2025-2026', 'ROTATION', false),
(1, 1, 'A', 11, '2025-2026', 'NIGHT/ELEC', false),
(1, 1, 'A', 12, '2025-2026', 'CLINIC', true),
(1, 1, 'A', 13, '2025-2026', 'ROTATION', false),
(1, 1, 'A', 14, '2025-2026', 'ROTATION', false),
(1, 1, 'A', 15, '2025-2026', 'NIGHT/ELEC', false),
(1, 1, 'A', 16, '2025-2026', 'CLINIC', true),
(1, 1, 'A', 17, '2025-2026', 'ROTATION', false),
(1, 1, 'A', 18, '2025-2026', 'ROTATION', false),
(1, 1, 'A', 19, '2025-2026', 'NIGHT/ELEC', false),
(1, 1, 'A', 20, '2025-2026', 'CLINIC', true),
(1, 1, 'A', 21, '2025-2026', 'ROTATION', false),
(1, 1, 'A', 22, '2025-2026', 'ROTATION', false),
(1, 1, 'A', 23, '2025-2026', 'NIGHT/ELEC', false),
(1, 1, 'A', 24, '2025-2026', 'CLINIC', true),
(1, 1, 'A', 25, '2025-2026', 'ROTATION', false),
(1, 1, 'A', 26, '2025-2026', 'ROTATION', false);

-- =====================================================
-- COHORT B - Block Types (26 blocks)
-- Pattern: ROTATION, ROTATION, CLINIC, NIGHT/ELEC (repeating)
-- Clinic blocks: 3, 7, 11, 15, 19, 23
-- =====================================================
INSERT INTO tenant_1.cohort_rotation_sequences 
(tenant_id, department_id, cohort, block_number, academic_year, rotation_type, is_clinic_block)
VALUES
(1, 1, 'B', 1, '2025-2026', 'ROTATION', false),
(1, 1, 'B', 2, '2025-2026', 'ROTATION', false),
(1, 1, 'B', 3, '2025-2026', 'CLINIC', true),
(1, 1, 'B', 4, '2025-2026', 'NIGHT/ELEC', false),
(1, 1, 'B', 5, '2025-2026', 'ROTATION', false),
(1, 1, 'B', 6, '2025-2026', 'ROTATION', false),
(1, 1, 'B', 7, '2025-2026', 'CLINIC', true),
(1, 1, 'B', 8, '2025-2026', 'NIGHT/ELEC', false),
(1, 1, 'B', 9, '2025-2026', 'ROTATION', false),
(1, 1, 'B', 10, '2025-2026', 'ROTATION', false),
(1, 1, 'B', 11, '2025-2026', 'CLINIC', true),
(1, 1, 'B', 12, '2025-2026', 'NIGHT/ELEC', false),
(1, 1, 'B', 13, '2025-2026', 'ROTATION', false),
(1, 1, 'B', 14, '2025-2026', 'ROTATION', false),
(1, 1, 'B', 15, '2025-2026', 'CLINIC', true),
(1, 1, 'B', 16, '2025-2026', 'NIGHT/ELEC', false),
(1, 1, 'B', 17, '2025-2026', 'ROTATION', false),
(1, 1, 'B', 18, '2025-2026', 'ROTATION', false),
(1, 1, 'B', 19, '2025-2026', 'CLINIC', true),
(1, 1, 'B', 20, '2025-2026', 'NIGHT/ELEC', false),
(1, 1, 'B', 21, '2025-2026', 'ROTATION', false),
(1, 1, 'B', 22, '2025-2026', 'ROTATION', false),
(1, 1, 'B', 23, '2025-2026', 'CLINIC', true),
(1, 1, 'B', 24, '2025-2026', 'NIGHT/ELEC', false),
(1, 1, 'B', 25, '2025-2026', 'ROTATION', false),
(1, 1, 'B', 26, '2025-2026', 'ROTATION', false);

-- =====================================================
-- COHORT C - Block Types (26 blocks)
-- Pattern: NIGHT/ELEC, CLINIC, ROTATION, ROTATION (repeating)
-- Clinic blocks: 2, 6, 10, 14, 18, 22, 26
-- =====================================================
INSERT INTO tenant_1.cohort_rotation_sequences 
(tenant_id, department_id, cohort, block_number, academic_year, rotation_type, is_clinic_block)
VALUES
(1, 1, 'C', 1, '2025-2026', 'NIGHT/ELEC', false),
(1, 1, 'C', 2, '2025-2026', 'CLINIC', true),
(1, 1, 'C', 3, '2025-2026', 'ROTATION', false),
(1, 1, 'C', 4, '2025-2026', 'ROTATION', false),
(1, 1, 'C', 5, '2025-2026', 'NIGHT/ELEC', false),
(1, 1, 'C', 6, '2025-2026', 'CLINIC', true),
(1, 1, 'C', 7, '2025-2026', 'ROTATION', false),
(1, 1, 'C', 8, '2025-2026', 'ROTATION', false),
(1, 1, 'C', 9, '2025-2026', 'NIGHT/ELEC', false),
(1, 1, 'C', 10, '2025-2026', 'CLINIC', true),
(1, 1, 'C', 11, '2025-2026', 'ROTATION', false),
(1, 1, 'C', 12, '2025-2026', 'ROTATION', false),
(1, 1, 'C', 13, '2025-2026', 'NIGHT/ELEC', false),
(1, 1, 'C', 14, '2025-2026', 'CLINIC', true),
(1, 1, 'C', 15, '2025-2026', 'ROTATION', false),
(1, 1, 'C', 16, '2025-2026', 'ROTATION', false),
(1, 1, 'C', 17, '2025-2026', 'NIGHT/ELEC', false),
(1, 1, 'C', 18, '2025-2026', 'CLINIC', true),
(1, 1, 'C', 19, '2025-2026', 'ROTATION', false),
(1, 1, 'C', 20, '2025-2026', 'ROTATION', false),
(1, 1, 'C', 21, '2025-2026', 'NIGHT/ELEC', false),
(1, 1, 'C', 22, '2025-2026', 'CLINIC', true),
(1, 1, 'C', 23, '2025-2026', 'ROTATION', false),
(1, 1, 'C', 24, '2025-2026', 'ROTATION', false),
(1, 1, 'C', 25, '2025-2026', 'NIGHT/ELEC', false),
(1, 1, 'C', 26, '2025-2026', 'CLINIC', true);

-- =====================================================
-- COHORT D - Block Types (26 blocks)
-- Pattern: CLINIC, NIGHT/ELEC, ROTATION, ROTATION (repeating)
-- Clinic blocks: 1, 5, 9, 13, 17, 21, 25
-- =====================================================
INSERT INTO tenant_1.cohort_rotation_sequences 
(tenant_id, department_id, cohort, block_number, academic_year, rotation_type, is_clinic_block)
VALUES
(1, 1, 'D', 1, '2025-2026', 'CLINIC', true),
(1, 1, 'D', 2, '2025-2026', 'NIGHT/ELEC', false),
(1, 1, 'D', 3, '2025-2026', 'ROTATION', false),
(1, 1, 'D', 4, '2025-2026', 'ROTATION', false),
(1, 1, 'D', 5, '2025-2026', 'CLINIC', true),
(1, 1, 'D', 6, '2025-2026', 'NIGHT/ELEC', false),
(1, 1, 'D', 7, '2025-2026', 'ROTATION', false),
(1, 1, 'D', 8, '2025-2026', 'ROTATION', false),
(1, 1, 'D', 9, '2025-2026', 'CLINIC', true),
(1, 1, 'D', 10, '2025-2026', 'NIGHT/ELEC', false),
(1, 1, 'D', 11, '2025-2026', 'ROTATION', false),
(1, 1, 'D', 12, '2025-2026', 'ROTATION', false),
(1, 1, 'D', 13, '2025-2026', 'CLINIC', true),
(1, 1, 'D', 14, '2025-2026', 'NIGHT/ELEC', false),
(1, 1, 'D', 15, '2025-2026', 'ROTATION', false),
(1, 1, 'D', 16, '2025-2026', 'ROTATION', false),
(1, 1, 'D', 17, '2025-2026', 'CLINIC', true),
(1, 1, 'D', 18, '2025-2026', 'NIGHT/ELEC', false),
(1, 1, 'D', 19, '2025-2026', 'ROTATION', false),
(1, 1, 'D', 20, '2025-2026', 'ROTATION', false),
(1, 1, 'D', 21, '2025-2026', 'CLINIC', true),
(1, 1, 'D', 22, '2025-2026', 'NIGHT/ELEC', false),
(1, 1, 'D', 23, '2025-2026', 'ROTATION', false),
(1, 1, 'D', 24, '2025-2026', 'ROTATION', false),
(1, 1, 'D', 25, '2025-2026', 'CLINIC', true),
(1, 1, 'D', 26, '2025-2026', 'NIGHT/ELEC', false);

-- =====================================================
-- VERIFICATION
-- =====================================================
DO $$
DECLARE
    v_count INTEGER;
    v_cohort_summary RECORD;
BEGIN
    SELECT COUNT(*) INTO v_count FROM tenant_1.cohort_rotation_sequences 
    WHERE academic_year = '2025-2026';
    
    RAISE NOTICE '';
    RAISE NOTICE '=====================================================';
    RAISE NOTICE 'COHORT ROTATION SEQUENCES LOADED';
    RAISE NOTICE '=====================================================';
    RAISE NOTICE 'Total sequences: % (should be 104 = 4 cohorts x 26 blocks)', v_count;
    RAISE NOTICE '';
    
    -- Show clinic blocks per cohort
    RAISE NOTICE 'Clinic blocks by cohort:';
    FOR v_cohort_summary IN 
        SELECT cohort, 
               string_agg(block_number::text, ', ' ORDER BY block_number) as clinic_blocks,
               COUNT(*) as clinic_count
        FROM tenant_1.cohort_rotation_sequences
        WHERE academic_year = '2025-2026' AND is_clinic_block = true
        GROUP BY cohort
        ORDER BY cohort
    LOOP
        RAISE NOTICE '  Cohort %: Blocks % (% total)', 
            v_cohort_summary.cohort, 
            v_cohort_summary.clinic_blocks,
            v_cohort_summary.clinic_count;
    END LOOP;
    
    RAISE NOTICE '';
    RAISE NOTICE 'Block type distribution:';
    FOR v_cohort_summary IN 
        SELECT cohort, rotation_type, COUNT(*) as cnt
        FROM tenant_1.cohort_rotation_sequences
        WHERE academic_year = '2025-2026'
        GROUP BY cohort, rotation_type
        ORDER BY cohort, rotation_type
    LOOP
        RAISE NOTICE '  Cohort % - %: % blocks', 
            v_cohort_summary.cohort, 
            v_cohort_summary.rotation_type,
            v_cohort_summary.cnt;
    END LOOP;
    
    RAISE NOTICE '=====================================================';
END $$;
