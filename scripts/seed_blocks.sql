-- ================================================================
-- Seed Blocks Data
-- ================================================================
-- This script populates blocks (time periods) for an academic year
-- Blocks are REQUIRED before schedule generation
-- ================================================================
-- 
-- IMPORTANT: 
-- 1. Replace {tenant_id} and {department_id} with actual values
-- 2. The blocks table exists in tenant schemas (e.g., tenant_1.blocks)
-- 3. Update academic_year, start_date, and end_date as needed
-- ================================================================
--
-- COMMON ERROR: "relation blocks does not exist"
-- ================================================================
-- This error occurs because the blocks table is in a tenant schema,
-- not in the public schema. To fix:
--
-- 1. Ensure tenant schema exists:
--    SELECT core.create_tenant_schema(1);  -- Replace 1 with your tenant_id
--
-- 2. Set search_path before running this script:
--    SET search_path TO tenant_1, core, public;  -- Replace 1 with your tenant_id
--
-- 3. Verify schema exists:
--    SELECT schema_name FROM information_schema.schemata WHERE schema_name = 'tenant_1';
--
-- 4. Verify blocks table exists:
--    SELECT table_name FROM information_schema.tables 
--    WHERE table_schema = 'tenant_1' AND table_name = 'blocks';
-- ================================================================

-- ================================================================
-- STEP 1: SET TENANT SCHEMA CONTEXT
-- ================================================================
-- CRITICAL: Set search_path to include the tenant schema
-- Replace {tenant_id} with your actual tenant ID (e.g., 1, 2, 3)
-- ================================================================

-- Example for tenant_id = 1:
SET search_path TO tenant_1, core, public;

-- For other tenants, use:
-- SET search_path TO tenant_2, core, public;  -- for tenant_id = 2
-- SET search_path TO tenant_3, core, public;  -- for tenant_id = 3

-- ================================================================
-- STEP 2: VERIFY TENANT SCHEMA EXISTS
-- ================================================================
-- This will raise an error if the tenant schema doesn't exist
-- ================================================================

DO $$
DECLARE
    v_schema_name VARCHAR;
    v_tenant_id INTEGER := 1;  -- REPLACE with your tenant_id
BEGIN
    v_schema_name := 'tenant_' || v_tenant_id::VARCHAR;
    
    IF NOT EXISTS (
        SELECT 1 
        FROM information_schema.schemata 
        WHERE schema_name = v_schema_name
    ) THEN
        RAISE EXCEPTION 'Tenant schema % does not exist. Please create it first using core.create_tenant_schema(%)', 
            v_schema_name, v_tenant_id;
    END IF;
    
    IF NOT EXISTS (
        SELECT 1 
        FROM information_schema.tables 
        WHERE table_schema = v_schema_name 
        AND table_name = 'blocks'
    ) THEN
        RAISE EXCEPTION 'Blocks table does not exist in schema %. Please ensure tenant schema was created properly.', 
            v_schema_name;
    END IF;
    
    RAISE NOTICE 'Using tenant schema: %', v_schema_name;
END;
$$;

-- ================================================================
-- BLOCKS FOR ACADEMIC YEAR 2025-2026
-- ================================================================
-- Academic Year: July 1, 2025 - June 30, 2026
-- Each block is 2 weeks (14 days)
-- Total: 26 blocks
-- ================================================================

INSERT INTO blocks (
    tenant_id, department_id, academic_year, block_number,
    start_date, end_date, is_active, created_at
) VALUES
-- Block 1: July 1-14, 2025
(1, 1, '2025-2026', 1, '2025-07-01', '2025-07-14', true, CURRENT_TIMESTAMP),

-- Block 2: July 15-28, 2025
(1, 1, '2025-2026', 2, '2025-07-15', '2025-07-28', true, CURRENT_TIMESTAMP),

-- Block 3: July 29 - August 11, 2025
(1, 1, '2025-2026', 3, '2025-07-29', '2025-08-11', true, CURRENT_TIMESTAMP),

-- Block 4: August 12-25, 2025
(1, 1, '2025-2026', 4, '2025-08-12', '2025-08-25', true, CURRENT_TIMESTAMP),

-- Block 5: August 26 - September 8, 2025
(1, 1, '2025-2026', 5, '2025-08-26', '2025-09-08', true, CURRENT_TIMESTAMP),

-- Block 6: September 9-22, 2025
(1, 1, '2025-2026', 6, '2025-09-09', '2025-09-22', true, CURRENT_TIMESTAMP),

-- Block 7: September 23 - October 6, 2025
(1, 1, '2025-2026', 7, '2025-09-23', '2025-10-06', true, CURRENT_TIMESTAMP),

-- Block 8: October 7-20, 2025
(1, 1, '2025-2026', 8, '2025-10-07', '2025-10-20', true, CURRENT_TIMESTAMP),

-- Block 9: October 21 - November 3, 2025
(1, 1, '2025-2026', 9, '2025-10-21', '2025-11-03', true, CURRENT_TIMESTAMP),

-- Block 10: November 4-17, 2025
(1, 1, '2025-2026', 10, '2025-11-04', '2025-11-17', true, CURRENT_TIMESTAMP),

-- Block 11: November 18 - December 1, 2025
(1, 1, '2025-2026', 11, '2025-11-18', '2025-12-01', true, CURRENT_TIMESTAMP),

-- Block 12: December 2-15, 2025
(1, 1, '2025-2026', 12, '2025-12-02', '2025-12-15', true, CURRENT_TIMESTAMP),

-- Block 13: December 16-29, 2025
(1, 1, '2025-2026', 13, '2025-12-16', '2025-12-29', true, CURRENT_TIMESTAMP),

-- Block 14: December 30, 2025 - January 12, 2026
(1, 1, '2025-2026', 14, '2025-12-30', '2026-01-12', true, CURRENT_TIMESTAMP),

-- Block 15: January 13-26, 2026
(1, 1, '2025-2026', 15, '2026-01-13', '2026-01-26', true, CURRENT_TIMESTAMP),

-- Block 16: January 27 - February 9, 2026
(1, 1, '2025-2026', 16, '2026-01-27', '2026-02-09', true, CURRENT_TIMESTAMP),

-- Block 17: February 10-23, 2026
(1, 1, '2025-2026', 17, '2026-02-10', '2026-02-23', true, CURRENT_TIMESTAMP),

-- Block 18: February 24 - March 9, 2026
(1, 1, '2025-2026', 18, '2026-02-24', '2026-03-09', true, CURRENT_TIMESTAMP),

-- Block 19: March 10-23, 2026
(1, 1, '2025-2026', 19, '2026-03-10', '2026-03-23', true, CURRENT_TIMESTAMP),

-- Block 20: March 24 - April 6, 2026
(1, 1, '2025-2026', 20, '2026-03-24', '2026-04-06', true, CURRENT_TIMESTAMP),

-- Block 21: April 7-20, 2026
(1, 1, '2025-2026', 21, '2026-04-07', '2026-04-20', true, CURRENT_TIMESTAMP),

-- Block 22: April 21 - May 4, 2026
(1, 1, '2025-2026', 22, '2026-04-21', '2026-05-04', true, CURRENT_TIMESTAMP),

-- Block 23: May 5-18, 2026
(1, 1, '2025-2026', 23, '2026-05-05', '2026-05-18', true, CURRENT_TIMESTAMP),

-- Block 24: May 19 - June 1, 2026
(1, 1, '2025-2026', 24, '2026-05-19', '2026-06-01', true, CURRENT_TIMESTAMP),

-- Block 25: June 2-15, 2026
(1, 1, '2025-2026', 25, '2026-06-02', '2026-06-15', true, CURRENT_TIMESTAMP),

-- Block 26: June 16-29, 2026
(1, 1, '2025-2026', 26, '2026-06-16', '2026-06-30', true, CURRENT_TIMESTAMP);

-- ================================================================
-- VERIFICATION QUERIES
-- ================================================================
-- Note: These queries use the search_path set above
-- Make sure you've set the correct tenant schema before running
-- ================================================================

-- Count blocks by academic year
SELECT 
    academic_year,
    COUNT(*) as total_blocks,
    MIN(start_date) as first_block_start,
    MAX(end_date) as last_block_end
FROM blocks
WHERE tenant_id = 1 AND department_id = 1  -- REPLACE with your tenant_id and department_id
GROUP BY academic_year
ORDER BY academic_year;

-- List all blocks for academic year
SELECT 
    block_number,
    start_date,
    end_date,
    end_date - start_date + 1 AS days,
    is_active
FROM blocks
WHERE tenant_id = 1   -- REPLACE with your tenant_id
  AND department_id = 1  -- REPLACE with your department_id
  AND academic_year = '2025-2026'
ORDER BY block_number;

-- Check for gaps or overlaps
SELECT 
    b1.block_number AS block1,
    b1.end_date AS block1_end,
    b2.block_number AS block2,
    b2.start_date AS block2_start,
    b2.start_date - b1.end_date - 1 AS gap_days
FROM blocks b1
JOIN blocks b2 ON b2.block_number = b1.block_number + 1
WHERE b1.academic_year = '2025-2026'
  AND b1.tenant_id = 1   -- REPLACE with your tenant_id
  AND b1.department_id = 1  -- REPLACE with your department_id
  AND b2.academic_year = '2025-2026'
  AND b2.tenant_id = 1   -- REPLACE with your tenant_id
  AND b2.department_id = 1  -- REPLACE with your department_id
ORDER BY b1.block_number;

-- ================================================================
-- NOTES
-- ================================================================
-- 
-- 1. BLOCKS ARE REQUIRED:
--    - Schedule generation will FAIL if blocks don't exist
--    - Error: "Missing required data: residents, rotations, or blocks"
--    - Blocks must exist for the specified academic_year
--    - Blocks must cover the start_block to end_block range
--
-- 2. Block Structure:
--    - Each block is typically 2 weeks (14 days)
--    - Academic year has 26 blocks (52 weeks)
--    - Blocks are numbered 1-26
--    - start_date and end_date must be valid dates
--    - end_date must be > start_date
--
-- 3. Academic Year:
--    - Format: "YYYY-YYYY" (e.g., "2025-2026")
--    - Typically runs July 1 to June 30
--    - Must match the academic_year in schedule generation request
--
-- 4. Block Number:
--    - Must be between 1 and 26
--    - Must be unique per academic_year
--    - Used to order blocks chronologically
--
-- 5. Dates:
--    - start_date: First day of the block
--    - end_date: Last day of the block
--    - Should be consecutive (no gaps between blocks)
--    - Used for date-based rule validation
--
-- 6. is_active:
--    - Set to true for active blocks
--    - Inactive blocks may be excluded from scheduling
--
-- 7. Multi-Tenant Schema Structure:
--    - Blocks table exists in tenant schemas (e.g., tenant_1.blocks)
--    - NOT in public schema or core schema
--    - Each tenant has its own schema: tenant_{tenant_id}
--    - Schema is created automatically when tenant is inserted (if trigger enabled)
--    - Or manually using: SELECT core.create_tenant_schema(1);
--    - ALWAYS set search_path before running: SET search_path TO tenant_1, core, public;
--    - Blocks are tenant and department specific
--    - Each tenant/department can have different block schedules
--    - Schema isolation ensures data separation
--
-- ================================================================
-- ALTERNATIVE: Generate Blocks Dynamically
-- ================================================================
-- 
-- If you need to generate blocks programmatically, use this function:
--
-- CREATE OR REPLACE FUNCTION generate_blocks(
--     p_tenant_id INTEGER,
--     p_department_id INTEGER,
--     p_academic_year VARCHAR(10),
--     p_start_date DATE
-- ) RETURNS VOID AS $$
-- DECLARE
--     block_num INTEGER;
--     current_date DATE;
--     block_start DATE;
--     block_end DATE;
-- BEGIN
--     current_date := p_start_date;
--     
--     FOR block_num IN 1..26 LOOP
--         block_start := current_date;
--         block_end := current_date + INTERVAL '13 days';  -- 14 days total (0-13 = 14 days)
--         
--         INSERT INTO blocks (
--             tenant_id, department_id, academic_year, block_number,
--             start_date, end_date, is_active, created_at
--         ) VALUES (
--             p_tenant_id, p_department_id, p_academic_year, block_num,
--             block_start, block_end, true, CURRENT_TIMESTAMP
--         );
--         
--         current_date := block_end + INTERVAL '1 day';  -- Next block starts day after
--     END LOOP;
-- END;
-- $$ LANGUAGE plpgsql;
--
-- Usage:
-- SELECT generate_blocks(1, 1, '2025-2026', '2025-07-01');
--
-- ================================================================

