-- ================================================================
-- Verify Scheduling Prerequisites
-- ================================================================
-- This script checks if all prerequisites are met before scheduling
-- Run this before calling the scheduling API
-- ================================================================
-- 
-- IMPORTANT: 
-- 1. Replace {tenant_id} and {department_id} with actual values
-- 2. Replace {academic_year} with your academic year
-- 3. Set the correct tenant schema before running
-- 4. Example: SET search_path TO tenant_1, core, public;
-- ================================================================

-- Set variables (replace with your values)
-- \set tenant_id 1
-- \set department_id 1
-- \set academic_year '2025-2026'

-- ================================================================
-- SECTION 1: HARD REQUIREMENTS CHECK
-- ================================================================

-- Check 1: Residents
SELECT 
    'Residents' AS requirement,
    COUNT(*) AS count,
    CASE 
        WHEN COUNT(*) > 0 THEN '✅ PASS'
        ELSE '❌ FAIL - No active residents found'
    END AS status
FROM residents
WHERE tenant_id = 1 
  AND department_id = 1 
  AND status = 'Active';

-- Check 2: Rotations
SELECT 
    'Rotations' AS requirement,
    COUNT(*) AS count,
    CASE 
        WHEN COUNT(*) > 0 THEN '✅ PASS'
        ELSE '❌ FAIL - No active rotations found'
    END AS status
FROM rotations
WHERE tenant_id = 1 
  AND department_id = 1 
  AND status = 'Active';

-- Check 3: Blocks
SELECT 
    'Blocks' AS requirement,
    COUNT(*) AS count,
    CASE 
        WHEN COUNT(*) >= 26 THEN '✅ PASS - Full year (26 blocks)'
        WHEN COUNT(*) > 0 THEN '⚠️ WARNING - Partial blocks (' || COUNT(*) || ' blocks)'
        ELSE '❌ FAIL - No blocks found'
    END AS status
FROM blocks
WHERE tenant_id = 1 
  AND department_id = 1 
  AND academic_year = '2025-2026';

-- Check 4: Blocks Range Coverage
SELECT 
    'Blocks Range' AS requirement,
    MIN(block_number) AS min_block,
    MAX(block_number) AS max_block,
    CASE 
        WHEN MIN(block_number) <= 1 AND MAX(block_number) >= 26 THEN '✅ PASS - Covers blocks 1-26'
        WHEN MIN(block_number) <= 1 AND MAX(block_number) >= 13 THEN '⚠️ WARNING - Covers blocks 1-' || MAX(block_number)
        ELSE '❌ FAIL - Missing blocks in range'
    END AS status
FROM blocks
WHERE tenant_id = 1 
  AND department_id = 1 
  AND academic_year = '2025-2026';

-- Check 5: Department
SELECT 
    'Department' AS requirement,
    COUNT(*) AS count,
    CASE 
        WHEN COUNT(*) > 0 THEN '✅ PASS'
        ELSE '❌ FAIL - Department not found'
    END AS status
FROM departments
WHERE tenant_id = 1 
  AND id = 1 
  AND status = 'ACTIVE';

-- Check 6: Tenant (in core schema)
SELECT 
    'Tenant' AS requirement,
    COUNT(*) AS count,
    CASE 
        WHEN COUNT(*) > 0 THEN '✅ PASS'
        ELSE '❌ FAIL - Tenant not found in core.mst_tenants'
    END AS status
FROM core.mst_tenants
WHERE id = 1 
  AND status = 'ACTIVE';

-- ================================================================
-- SECTION 2: RECOMMENDED REQUIREMENTS CHECK
-- ================================================================

-- Check 7: Rules
SELECT 
    'Rules' AS requirement,
    COUNT(*) AS count,
    CASE 
        WHEN COUNT(*) >= 11 THEN '✅ PASS - All rules present'
        WHEN COUNT(*) > 0 THEN '⚠️ WARNING - Partial rules (' || COUNT(*) || ' rules)'
        ELSE '⚠️ WARNING - No rules found (will use defaults)'
    END AS status
FROM rules
WHERE tenant_id = 1 
  AND department_id = 1 
  AND active = true;

-- Check 8: Tenant Configuration
SELECT 
    'Tenant Config' AS requirement,
    subscription_tier,
    CASE 
        WHEN subscription_tier IS NOT NULL THEN '✅ PASS - Tier: ' || subscription_tier
        ELSE '⚠️ WARNING - No subscription tier (defaults to Basic)'
    END AS status
FROM core.mst_tenants
WHERE id = 1;

-- Check 9: Department Configuration
SELECT 
    'Department Config' AS requirement,
    CASE 
        WHEN configuration IS NOT NULL AND configuration != '{}'::jsonb THEN '✅ PASS - Configuration present'
        ELSE '⚠️ WARNING - No configuration (uses defaults)'
    END AS status
FROM departments
WHERE tenant_id = 1 
  AND id = 1;

-- ================================================================
-- SECTION 3: DATA QUALITY CHECKS
-- ================================================================

-- Check 10: Residents by PGY Level
SELECT 
    'Residents by PGY' AS check_type,
    pgy_level,
    COUNT(*) AS count
FROM residents
WHERE tenant_id = 1 
  AND department_id = 1 
  AND status = 'Active'
GROUP BY pgy_level
ORDER BY pgy_level;

-- Check 11: Rotations by Type
SELECT 
    'Rotations by Type' AS check_type,
    CASE 
        WHEN code IN ('ICU', 'ICUN') THEN 'ICU'
        WHEN code IN ('HOSPN', 'TELEN', 'GMFN') THEN 'Night'
        WHEN code IN ('CLINIC', 'AMB') THEN 'Clinic'
        WHEN code IN ('JEOP', 'JEOPARDY') THEN 'Jeopardy'
        WHEN code IN ('VAC', 'VACATION') THEN 'Vacation'
        WHEN is_elective = true THEN 'Elective'
        ELSE 'Other'
    END AS rotation_type,
    COUNT(*) AS count
FROM rotations
WHERE tenant_id = 1 
  AND department_id = 1 
  AND status = 'Active'
GROUP BY rotation_type
ORDER BY rotation_type;

-- Check 12: Blocks Date Continuity
SELECT 
    'Block Continuity' AS check_type,
    b1.block_number AS block1,
    b1.end_date AS block1_end,
    b2.block_number AS block2,
    b2.start_date AS block2_start,
    b2.start_date - b1.end_date - 1 AS gap_days,
    CASE 
        WHEN b2.start_date - b1.end_date = 1 THEN '✅ Continuous'
        WHEN b2.start_date - b1.end_date > 1 THEN '⚠️ Gap of ' || (b2.start_date - b1.end_date - 1) || ' days'
        ELSE '❌ Overlap detected'
    END AS status
FROM blocks b1
JOIN blocks b2 ON b2.block_number = b1.block_number + 1
WHERE b1.academic_year = '2025-2026'
  AND b1.tenant_id = 1
  AND b1.department_id = 1
  AND b2.academic_year = '2025-2026'
  AND b2.tenant_id = 1
  AND b2.department_id = 1
ORDER BY b1.block_number
LIMIT 5;  -- Show first 5 for brevity

-- ================================================================
-- SECTION 4: COMPREHENSIVE SUMMARY
-- ================================================================

-- Overall Prerequisites Summary
WITH checks AS (
    SELECT 'Residents' AS req, COUNT(*) AS cnt FROM residents WHERE tenant_id = 1 AND department_id = 1 AND status = 'Active'
    UNION ALL
    SELECT 'Rotations', COUNT(*) FROM rotations WHERE tenant_id = 1 AND department_id = 1 AND status = 'Active'
    UNION ALL
    SELECT 'Blocks', COUNT(*) FROM blocks WHERE tenant_id = 1 AND department_id = 1 AND academic_year = '2025-2026'
    UNION ALL
    SELECT 'Department', COUNT(*) FROM departments WHERE tenant_id = 1 AND id = 1 AND status = 'ACTIVE'
    UNION ALL
    SELECT 'Tenant', COUNT(*) FROM core.mst_tenants WHERE id = 1 AND status = 'ACTIVE'
    UNION ALL
    SELECT 'Rules', COUNT(*) FROM rules WHERE tenant_id = 1 AND department_id = 1 AND active = true
)
SELECT 
    req AS requirement,
    cnt AS count,
    CASE 
        WHEN req IN ('Residents', 'Rotations', 'Blocks', 'Department', 'Tenant') AND cnt = 0 THEN '❌ FAIL'
        WHEN req = 'Rules' AND cnt = 0 THEN '⚠️ WARNING'
        WHEN req = 'Blocks' AND cnt < 26 THEN '⚠️ WARNING'
        ELSE '✅ PASS'
    END AS status
FROM checks
ORDER BY 
    CASE req
        WHEN 'Residents' THEN 1
        WHEN 'Rotations' THEN 2
        WHEN 'Blocks' THEN 3
        WHEN 'Department' THEN 4
        WHEN 'Tenant' THEN 5
        WHEN 'Rules' THEN 6
    END;

-- ================================================================
-- SECTION 5: READY TO SCHEDULE CHECK
-- ================================================================

-- Final Check: Ready for Schedule Generation?
SELECT 
    CASE 
        WHEN 
            (SELECT COUNT(*) FROM residents WHERE tenant_id = 1 AND department_id = 1 AND status = 'Active') > 0
            AND (SELECT COUNT(*) FROM rotations WHERE tenant_id = 1 AND department_id = 1 AND status = 'Active') > 0
            AND (SELECT COUNT(*) FROM blocks WHERE tenant_id = 1 AND department_id = 1 AND academic_year = '2025-2026') >= 1
            AND (SELECT COUNT(*) FROM departments WHERE tenant_id = 1 AND id = 1 AND status = 'ACTIVE') > 0
            AND (SELECT COUNT(*) FROM core.mst_tenants WHERE id = 1 AND status = 'ACTIVE') > 0
        THEN '✅ READY - All hard requirements met'
        ELSE '❌ NOT READY - Missing hard requirements'
    END AS schedule_readiness;

-- ================================================================
-- NOTES
-- ================================================================
--
-- 1. Replace tenant_id, department_id, and academic_year:
--    - Find and replace: 1 → your tenant_id
--    - Find and replace: 1 → your department_id  
--    - Find and replace: '2025-2026' → your academic_year
--
-- 2. Run this script before calling the scheduling API
--
-- 3. All hard requirements must show ✅ PASS
--
-- 4. Warnings are acceptable but may affect schedule quality
--
-- 5. If any check fails, fix the issue before scheduling
--
-- ================================================================

