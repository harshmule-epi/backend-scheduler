-- ================================================================
-- Seed Rules Data (Based on Master Grid Analysis)
-- ================================================================
-- This script populates scheduling rules based on Schedule_Grid.csv
-- Source: Client's production master scheduling grid
-- Generated: 2025-01-XX
-- ================================================================
-- 
-- IMPORTANT: 
-- 1. Replace {tenant_id} and {department_id} with actual values
-- 2. The rules table exists in tenant schemas (e.g., tenant_1.rules)
-- ================================================================

-- ================================================================
-- STEP 1: SET TENANT SCHEMA CONTEXT
-- ================================================================
SET search_path TO tenant_1, core, public;

-- ================================================================
-- SECTION 1: CORE HARD CONSTRAINTS
-- ================================================================

-- R001: No consecutive ICU/Night blocks
INSERT INTO rules (
    tenant_id, department_id, rule_code, rule_type, description, severity,
    parameters, active, created_at
) VALUES
(1, 1, 'R001', 'Soft', 
 'No consecutive ICU/Night blocks', 'Minor',
 '{"max_consecutive": 1, "affected_codes": ["ICU", "ICUD", "ICUN", "HOSPN", "TELEN", "GMFN", "NIGHTS", "NIGHTS(T)", "T3NIGHTS"]}'::jsonb,
 true, CURRENT_TIMESTAMP)

ON CONFLICT (rule_code) DO UPDATE SET
    rule_type = EXCLUDED.rule_type,
    description = EXCLUDED.description,
    severity = EXCLUDED.severity,
    parameters = EXCLUDED.parameters,
    active = EXCLUDED.active;

-- R002: ICU blocks per academic year (from grid: 1-6 blocks, target 2)
INSERT INTO rules (
    tenant_id, department_id, rule_code, rule_type, description, severity,
    parameters, active, created_at
) VALUES
(1, 1, 'R002', 'Soft', 
 'ICU blocks per academic year', 'Major',
 '{"min_blocks": 1, "max_blocks": 6, "target_blocks": 2, "icu_codes": ["ICU", "ICUD", "ICUN"]}'::jsonb,
 true, CURRENT_TIMESTAMP)

ON CONFLICT (rule_code) DO UPDATE SET
    rule_type = EXCLUDED.rule_type,
    description = EXCLUDED.description,
    severity = EXCLUDED.severity,
    parameters = EXCLUDED.parameters,
    active = EXCLUDED.active;

-- R003: Maximum duty hours per week (ACGME limit)
INSERT INTO rules (
    tenant_id, department_id, rule_code, rule_type, description, severity,
    parameters, active, created_at
) VALUES
(1, 1, 'R003', 'Hard', 
 'Maximum duty hours per week (ACGME limit)', 'Critical',
 '{"max_hours_per_week": 80}'::jsonb,
 true, CURRENT_TIMESTAMP)

ON CONFLICT (rule_code) DO UPDATE SET
    rule_type = EXCLUDED.rule_type,
    description = EXCLUDED.description,
    severity = EXCLUDED.severity,
    parameters = EXCLUDED.parameters,
    active = EXCLUDED.active;

-- R004: Vacation gap and distribution (from grid: 1-4 vacations, target 2, min 1 block gap)
INSERT INTO rules (
    tenant_id, department_id, rule_code, rule_type, description, severity,
    parameters, active, created_at
) VALUES
(1, 1, 'R004', 'Soft', 
 'Vacation gap and distribution', 'Minor',
 '{"min_gap_blocks": 1, "preferred_gap_blocks": 6, "vacation_codes": ["VAC", "VACAY", "VACATION"]}'::jsonb,
 true, CURRENT_TIMESTAMP)

ON CONFLICT (rule_code) DO UPDATE SET
    rule_type = EXCLUDED.rule_type,
    description = EXCLUDED.description,
    severity = EXCLUDED.severity,
    parameters = EXCLUDED.parameters,
    active = EXCLUDED.active;

-- R007: Rotation capacity constraints
INSERT INTO rules (
    tenant_id, department_id, rule_code, rule_type, description, severity,
    parameters, active, created_at
) VALUES
(1, 1, 'R007', 'Hard', 
 'Rotation capacity constraints', 'Critical',
 '{}'::jsonb,
 true, CURRENT_TIMESTAMP)

ON CONFLICT (rule_code) DO UPDATE SET
    rule_type = EXCLUDED.rule_type,
    description = EXCLUDED.description,
    severity = EXCLUDED.severity,
    parameters = EXCLUDED.parameters,
    active = EXCLUDED.active;

-- R008: PGY-specific rotation assignments
INSERT INTO rules (
    tenant_id, department_id, rule_code, rule_type, description, severity,
    parameters, active, created_at
) VALUES
(1, 1, 'R008', 'Hard', 
 'PGY-specific rotation assignments', 'Critical',
 '{}'::jsonb,
 true, CURRENT_TIMESTAMP)

ON CONFLICT (rule_code) DO UPDATE SET
    rule_type = EXCLUDED.rule_type,
    description = EXCLUDED.description,
    severity = EXCLUDED.severity,
    parameters = EXCLUDED.parameters,
    active = EXCLUDED.active;

-- R009: No night shift around clinic (from grid pattern)
INSERT INTO rules (
    tenant_id, department_id, rule_code, rule_type, description, severity,
    parameters, active, created_at
) VALUES
(1, 1, 'R009', 'Soft', 
 'No night shift around clinic', 'Minor',
 '{"enabled": true, "clinic_codes": ["CLINIC"], "night_codes": ["HOSPN", "TELEN", "GMFN", "ICUN", "NIGHTS", "NIGHTS(T)", "T3NIGHTS"]}'::jsonb,
 true, CURRENT_TIMESTAMP)

ON CONFLICT (rule_code) DO UPDATE SET
    rule_type = EXCLUDED.rule_type,
    description = EXCLUDED.description,
    severity = EXCLUDED.severity,
    parameters = EXCLUDED.parameters,
    active = EXCLUDED.active;

-- R010: Jeopardy coverage requirements
INSERT INTO rules (
    tenant_id, department_id, rule_code, rule_type, description, severity,
    parameters, active, created_at
) VALUES
(1, 1, 'R010', 'Hard', 
 'Jeopardy coverage requirements per block', 'Critical',
 '{"min_pgy1": 2, "min_pgy2": 1, "min_pgy3": 2, "jeopardy_codes": ["JEOP", "JEOPARDY", "JEOP/CARDS", "JEOP/ENDO", "JEOP/GI", "JEOP/HO", "JEOP/ID", "JEOP/MEDRHEUM", "JEOP/NEURO", "JEOP/PULM", "JEOP/RENAL"]}'::jsonb,
 true, CURRENT_TIMESTAMP)

ON CONFLICT (rule_code) DO UPDATE SET
    rule_type = EXCLUDED.rule_type,
    description = EXCLUDED.description,
    severity = EXCLUDED.severity,
    parameters = EXCLUDED.parameters,
    active = EXCLUDED.active;

-- ================================================================
-- SECTION 2: INFERRED RULES FROM MASTER GRID
-- ================================================================

-- R104: Vacation count per academic year (from grid: 1-4 vacations, target 2)
INSERT INTO rules (
    tenant_id, department_id, rule_code, rule_type, description, severity,
    parameters, active, created_at
) VALUES
(1, 1, 'R104', 'Soft', 
 'Vacation blocks per academic year', 'Major',
 '{"min_vacation_count": 1, "max_vacation_count": 4, "target_vacation_count": 2, "vacation_codes": ["VAC", "VACAY", "VACATION"]}'::jsonb,
 true, CURRENT_TIMESTAMP)

ON CONFLICT (rule_code) DO UPDATE SET
    rule_type = EXCLUDED.rule_type,
    description = EXCLUDED.description,
    severity = EXCLUDED.severity,
    parameters = EXCLUDED.parameters,
    active = EXCLUDED.active;

-- R106: PGY-specific rotation eligibility (from grid analysis)
INSERT INTO rules (
    tenant_id, department_id, rule_code, rule_type, description, severity,
    parameters, active, created_at
) VALUES
(1, 1, 'R106', 'Hard', 
 'PGY-specific rotation eligibility', 'Critical',
 '{"pgy_map": {"ONC": [2], "OFFSITE": [2], "ED": [3], "HOSP": [3], "MEDRHEUM": [3], "TTC": [3], "CMR": [3], "JEOP/MEDRHEUM": [2]}}'::jsonb,
 true, CURRENT_TIMESTAMP)

ON CONFLICT (rule_code) DO UPDATE SET
    rule_type = EXCLUDED.rule_type,
    description = EXCLUDED.description,
    severity = EXCLUDED.severity,
    parameters = EXCLUDED.parameters,
    active = EXCLUDED.active;

-- R107: Single-slot electives (from grid: max 1-2 per block for most electives)
INSERT INTO rules (
    tenant_id, department_id, rule_code, rule_type, description, severity,
    parameters, active, created_at
) VALUES
(1, 1, 'R107', 'Soft', 
 'Single-slot electives distribution', 'Major',
 '{"max_per_block": 5, "preferred_max": 1, "affected_codes": ["ID", "PULM", "CCM", "ENDO", "NEURO", "MEDRHEUM"]}'::jsonb,
 true, CURRENT_TIMESTAMP)

ON CONFLICT (rule_code) DO UPDATE SET
    rule_type = EXCLUDED.rule_type,
    description = EXCLUDED.description,
    severity = EXCLUDED.severity,
    parameters = EXCLUDED.parameters,
    active = EXCLUDED.active;

-- R108: Cohort-based clinic assignments (from grid: CLINIC appears cohort-based)
INSERT INTO rules (
    tenant_id, department_id, rule_code, rule_type, description, severity,
    parameters, active, created_at
) VALUES
(1, 1, 'R108', 'Soft', 
 'Cohort-based clinic assignments', 'Major',
 '{"enabled": false, "cohort_based": false, "clinic_codes": ["CLINIC"]}'::jsonb,
 true, CURRENT_TIMESTAMP)

ON CONFLICT (rule_code) DO UPDATE SET
    rule_type = EXCLUDED.rule_type,
    description = EXCLUDED.description,
    severity = EXCLUDED.severity,
    parameters = EXCLUDED.parameters,
    active = EXCLUDED.active;

-- R109: Night shift distribution by PGY (from grid analysis)
-- PGY1: 3-4 nights, PGY2: 3-7 nights, PGY3: 2-5 nights
INSERT INTO rules (
    tenant_id, department_id, rule_code, rule_type, description, severity,
    parameters, active, created_at
) VALUES
(1, 1, 'R109', 'Soft', 
 'Night shift distribution by PGY', 'Major',
 '{"pgy1_min_nights": 3, "pgy1_max_nights": 4, "pgy1_night_types": ["HOSPN", "TELEN", "GMFN", "ICUN", "NIGHTS", "NIGHTS(T)"], "pgy2_min_nights": 3, "pgy2_max_nights": 7, "pgy2_night_types": ["HOSPN", "TELEN", "GMFN", "ICUN", "T3NIGHTS"], "pgy3_min_nights": 2, "pgy3_max_nights": 5, "pgy3_night_types": ["HOSPN", "TELEN", "GMFN", "ICUN", "T3NIGHTS", "NIGHTS(T)"]}'::jsonb,
 true, CURRENT_TIMESTAMP)

ON CONFLICT (rule_code) DO UPDATE SET
    rule_type = EXCLUDED.rule_type,
    description = EXCLUDED.description,
    severity = EXCLUDED.severity,
    parameters = EXCLUDED.parameters,
    active = EXCLUDED.active;

-- R110: Jeopardy elective combination rules (from grid: JEOP/* with various electives)
INSERT INTO rules (
    tenant_id, department_id, rule_code, rule_type, description, severity,
    parameters, active, created_at
) VALUES
(1, 1, 'R110', 'Soft', 
 'Jeopardy elective combination rules', 'Minor',
 '{"allowed_electives": ["CARDS", "ENDO", "GI", "HO", "ID", "MEDRHEUM", "NEURO", "PULM", "RENAL"]}'::jsonb,
 true, CURRENT_TIMESTAMP)

ON CONFLICT (rule_code) DO UPDATE SET
    rule_type = EXCLUDED.rule_type,
    description = EXCLUDED.description,
    severity = EXCLUDED.severity,
    parameters = EXCLUDED.parameters,
    active = EXCLUDED.active;

-- ================================================================
-- SECTION 3: ELECTIVE RULES
-- ================================================================

-- E001: Elective PGY eligibility
INSERT INTO rules (
    tenant_id, department_id, rule_code, rule_type, description, severity,
    parameters, active, created_at
) VALUES
(1, 1, 'E001', 'Hard', 
 'Elective PGY eligibility', 'Critical',
 '{}'::jsonb,
 true, CURRENT_TIMESTAMP)

ON CONFLICT (rule_code) DO UPDATE SET
    rule_type = EXCLUDED.rule_type,
    description = EXCLUDED.description,
    severity = EXCLUDED.severity,
    parameters = EXCLUDED.parameters,
    active = EXCLUDED.active;

-- E002: Elective weekend coverage requirements
INSERT INTO rules (
    tenant_id, department_id, rule_code, rule_type, description, severity,
    parameters, active, created_at
) VALUES
(1, 1, 'E002', 'Hard', 
 'Elective weekend coverage requirements', 'Major',
 '{"weekend_required_codes": ["ID", "PULM"]}'::jsonb,
 true, CURRENT_TIMESTAMP)

ON CONFLICT (rule_code) DO UPDATE SET
    rule_type = EXCLUDED.rule_type,
    description = EXCLUDED.description,
    severity = EXCLUDED.severity,
    parameters = EXCLUDED.parameters,
    active = EXCLUDED.active;

-- E003: Exclusive elective assignments (max 1 resident)
INSERT INTO rules (
    tenant_id, department_id, rule_code, rule_type, description, severity,
    parameters, active, created_at
) VALUES
(1, 1, 'E003', 'Hard', 
 'Exclusive elective assignments (max 1 resident)', 'Critical',
 '{"max_residents": 1, "exclusive_codes": ["CCM"]}'::jsonb,
 true, CURRENT_TIMESTAMP)

ON CONFLICT (rule_code) DO UPDATE SET
    rule_type = EXCLUDED.rule_type,
    description = EXCLUDED.description,
    severity = EXCLUDED.severity,
    parameters = EXCLUDED.parameters,
    active = EXCLUDED.active;

-- ================================================================
-- VERIFICATION QUERIES
-- ================================================================

-- Count rules by type
SELECT 
    rule_type,
    COUNT(*) as count
FROM rules
WHERE tenant_id = 1 AND department_id = 3 AND active = true
GROUP BY rule_type
ORDER BY rule_type;

-- List all active rules
SELECT 
    rule_code,
    rule_type,
    description,
    severity,
    parameters,
    active
FROM rules
WHERE tenant_id = 1 AND department_id = 3 AND active = true
ORDER BY rule_code;

-- ================================================================
-- NOTES
-- ================================================================
-- 
-- 1. Rule Types:
--    - Hard: Must be satisfied for feasible schedule
--    - Soft: Preferred but can be relaxed with penalties
--
-- 2. Severity Levels:
--    - Critical: Blocks schedule generation if violated
--    - Major: Significant impact on schedule quality
--    - Minor: Acceptable deviations for soft constraints
--
-- 3. Inferred from Master Grid:
--    - R104: Vacation count (1-4, target 2) - from actual resident assignments
--    - R106: PGY exclusivity - from rotation assignments by PGY level
--    - R109: Night shift distribution - from actual night assignments by PGY
--    - R110: Jeopardy elective combinations - from JEOP/* patterns in grid
--
-- 4. Parameters Explained:
--    - R002: ICU blocks range 1-6, target 2 (from grid: avg 1.85, range 1-6)
--    - R104: Vacation blocks range 1-4, target 2 (from grid: avg 2.13, range 1-4)
--    - R109: Night shifts by PGY (PGY1: 3-4, PGY2: 3-7, PGY3: 2-5)
--
-- 5. Assumptions:
--    - R108 (cohort clinic) is disabled as grid shows CLINIC but not strict cohort enforcement
--    - R107 (single-slot electives) allows up to 5 per block but prefers 1
--    - R110 includes MEDRHEUM in allowed electives (seen in grid as JEOP/MEDRHEUM)
--
-- ================================================================

