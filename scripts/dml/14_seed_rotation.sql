-- ================================================================
-- Seed Rotations Data (Based on Master Grid Analysis)
-- ================================================================
-- This script populates rotation data based on Schedule_Grid.csv
-- Source: Client's production master scheduling grid
-- Generated: 2025-01-XX
-- ================================================================
-- 
-- IMPORTANT: 
-- 1. Replace {tenant_id} and {department_id} with actual values
-- 2. The rotations table exists in tenant schemas (e.g., tenant_1.rotations)
-- ================================================================

-- ================================================================
-- STEP 1: SET TENANT SCHEMA CONTEXT
-- ================================================================
SET search_path TO tenant_1, core, public;

-- ================================================================
-- SECTION 1: ICU ROTATIONS (R001, R002 rules)
-- ================================================================

INSERT INTO rotations (
    tenant_id, department_id, code, name,
    min_capacity, max_capacity, duration_weeks,
    eligible_pgy, duty_hours_per_week,
    is_elective, requires_weekend_coverage, status,
    rules, min_required, max_allowed,
    created_at
) VALUES
-- ICU Day (ICUD in grid maps to ICU)
(1, 1, 'ICU', 'Intensive Care Unit', 
 2, 6, 4,
 '[1,2,3]'::jsonb, 80,
 false, true, 'Active',
 '{"rule_codes": ["R001", "R002"], "max_blocks_per_year": 6}'::jsonb,
 NULL, 6,
 CURRENT_TIMESTAMP),

-- ICU Night
(1, 1, 'ICUN', 'Intensive Care Unit - Night', 
 1, 3, 4,
 '[2,3]'::jsonb, 80,
 false, true, 'Active',
 '{"rule_codes": ["R001", "R002", "R009"], "max_blocks_per_year": 3}'::jsonb,
 NULL, 3,
 CURRENT_TIMESTAMP)

ON CONFLICT (code) DO UPDATE SET
    name = EXCLUDED.name,
    min_capacity = EXCLUDED.min_capacity,
    max_capacity = EXCLUDED.max_capacity,
    eligible_pgy = EXCLUDED.eligible_pgy,
    duty_hours_per_week = EXCLUDED.duty_hours_per_week,
    is_elective = EXCLUDED.is_elective,
    requires_weekend_coverage = EXCLUDED.requires_weekend_coverage,
    rules = EXCLUDED.rules,
    max_allowed = EXCLUDED.max_allowed;

-- ================================================================
-- SECTION 2: NIGHT ROTATIONS (R001, R009 rules)
-- ================================================================

INSERT INTO rotations (
    tenant_id, department_id, code, name,
    min_capacity, max_capacity, duration_weeks,
    eligible_pgy, duty_hours_per_week,
    is_elective, requires_weekend_coverage, status,
    rules, min_required, max_allowed,
    created_at
) VALUES
-- Hospital Night Float
(1, 1, 'HOSPN', 'Hospital Night Float', 
 2, 5, 4,
 '[1,2,3]'::jsonb, 80,
 false, true, 'Active',
 '{"rule_codes": ["R001", "R009"]}'::jsonb,
 NULL, NULL,
 CURRENT_TIMESTAMP),

-- Nights (Temporary)
(1, 1, 'NIGHTS(T)', 'Nights (Temporary)', 
 1, 4, 4,
 '[1,2,3]'::jsonb, 80,
 false, true, 'Active',
 '{"rule_codes": ["R001", "R009"]}'::jsonb,
 NULL, NULL,
 CURRENT_TIMESTAMP),

-- PGY3 Nights
(1, 1, 'T3NIGHTS', 'PGY3 Nights', 
 1, 2, 4,
 '[2,3]'::jsonb, 80,
 false, true, 'Active',
 '{"rule_codes": ["R001", "R009"]}'::jsonb,
 NULL, NULL,
 CURRENT_TIMESTAMP)

ON CONFLICT (code) DO UPDATE SET
    name = EXCLUDED.name,
    min_capacity = EXCLUDED.min_capacity,
    max_capacity = EXCLUDED.max_capacity,
    eligible_pgy = EXCLUDED.eligible_pgy,
    duty_hours_per_week = EXCLUDED.duty_hours_per_week,
    is_elective = EXCLUDED.is_elective,
    requires_weekend_coverage = EXCLUDED.requires_weekend_coverage,
    rules = EXCLUDED.rules;

-- ================================================================
-- SECTION 3: CLINIC/AMBULATORY ROTATIONS (R009 rule)
-- ================================================================

INSERT INTO rotations (
    tenant_id, department_id, code, name,
    min_capacity, max_capacity, duration_weeks,
    eligible_pgy, duty_hours_per_week,
    is_elective, requires_weekend_coverage, status,
    rules, min_required, max_allowed,
    created_at
) VALUES
-- Ambulatory Clinic
(1, 1, 'CLINIC', 'Ambulatory Clinic', 
 3, 10, 4,
 '[1,2,3]'::jsonb, 40,
 false, false, 'Active',
 '{"rule_codes": ["R009"]}'::jsonb,
 NULL, NULL,
 CURRENT_TIMESTAMP)

ON CONFLICT (code) DO UPDATE SET
    name = EXCLUDED.name,
    min_capacity = EXCLUDED.min_capacity,
    max_capacity = EXCLUDED.max_capacity,
    eligible_pgy = EXCLUDED.eligible_pgy,
    duty_hours_per_week = EXCLUDED.duty_hours_per_week,
    is_elective = EXCLUDED.is_elective,
    requires_weekend_coverage = EXCLUDED.requires_weekend_coverage,
    rules = EXCLUDED.rules;

-- ================================================================
-- SECTION 4: VACATION ROTATIONS (R004 rule)
-- ================================================================

INSERT INTO rotations (
    tenant_id, department_id, code, name,
    min_capacity, max_capacity, duration_weeks,
    eligible_pgy, duty_hours_per_week,
    is_elective, requires_weekend_coverage, status,
    rules, min_required, max_allowed,
    created_at
) VALUES
-- Vacation (VACAY in grid maps to VAC)
(1, 1, 'VAC', 'Vacation', 
 0, 999, 2,
 '[1,2,3]'::jsonb, 0,
 false, false, 'Active',
 '{"rule_codes": ["R004"], "min_gap_blocks": 1}'::jsonb,
 NULL, NULL,
 CURRENT_TIMESTAMP)

ON CONFLICT (code) DO UPDATE SET
    name = EXCLUDED.name,
    min_capacity = EXCLUDED.min_capacity,
    max_capacity = EXCLUDED.max_capacity,
    eligible_pgy = EXCLUDED.eligible_pgy,
    duty_hours_per_week = EXCLUDED.duty_hours_per_week,
    is_elective = EXCLUDED.is_elective,
    requires_weekend_coverage = EXCLUDED.requires_weekend_coverage,
    rules = EXCLUDED.rules;

-- ================================================================
-- SECTION 5: JEOPARDY ROTATIONS (R010 rule)
-- ================================================================
-- Note: JEOP/ELECTIVE combinations are handled as separate rotations
-- Each JEOP/ELECTIVE is a jeopardy coverage assignment for that elective

INSERT INTO rotations (
    tenant_id, department_id, code, name,
    min_capacity, max_capacity, duration_weeks,
    eligible_pgy, duty_hours_per_week,
    is_elective, requires_weekend_coverage, status,
    rules, min_required, max_allowed,
    created_at
) VALUES
-- Jeopardy - Cardiology
(1, 1, 'JEOP/CARDS', 'Jeopardy - Cardiology', 
 0, 2, 4,
 '[1,2,3]'::jsonb, 80,
 true, true, 'Active',
 '{"rule_codes": ["R010", "E001"], "min_pgy1": 0, "min_pgy2": 0, "min_pgy3": 1}'::jsonb,
 NULL, NULL,
 CURRENT_TIMESTAMP),

-- Jeopardy - Endocrinology
(1, 1, 'JEOP/ENDO', 'Jeopardy - Endocrinology', 
 0, 2, 4,
 '[1,2,3]'::jsonb, 80,
 true, true, 'Active',
 '{"rule_codes": ["R010", "E001"], "min_pgy1": 0, "min_pgy2": 0, "min_pgy3": 1}'::jsonb,
 NULL, NULL,
 CURRENT_TIMESTAMP),

-- Jeopardy - Gastroenterology
(1, 1, 'JEOP/GI', 'Jeopardy - Gastroenterology', 
 0, 2, 4,
 '[1,2,3]'::jsonb, 80,
 true, true, 'Active',
 '{"rule_codes": ["R010", "E001"], "min_pgy1": 0, "min_pgy2": 0, "min_pgy3": 1}'::jsonb,
 NULL, NULL,
 CURRENT_TIMESTAMP),

-- Jeopardy - Housestaff Office
(1, 1, 'JEOP/HO', 'Jeopardy - Housestaff Office', 
 0, 2, 4,
 '[1,2,3]'::jsonb, 80,
 true, true, 'Active',
 '{"rule_codes": ["R010", "E001"], "min_pgy1": 0, "min_pgy2": 0, "min_pgy3": 1}'::jsonb,
 NULL, NULL,
 CURRENT_TIMESTAMP),

-- Jeopardy - Infectious Disease
(1, 1, 'JEOP/ID', 'Jeopardy - Infectious Disease', 
 0, 2, 4,
 '[1,2,3]'::jsonb, 80,
 true, true, 'Active',
 '{"rule_codes": ["R010", "E001"], "min_pgy1": 0, "min_pgy2": 0, "min_pgy3": 1}'::jsonb,
 NULL, NULL,
 CURRENT_TIMESTAMP),

-- Jeopardy - Medicine Rheumatology
(1, 1, 'JEOP/MEDRHEUM', 'Jeopardy - Medicine Rheumatology', 
 0, 1, 4,
 '[2]'::jsonb, 80,
 true, true, 'Active',
 '{"rule_codes": ["R010", "E001"], "min_pgy1": 0, "min_pgy2": 1, "min_pgy3": 0}'::jsonb,
 NULL, NULL,
 CURRENT_TIMESTAMP),

-- Jeopardy - Neurology
(1, 1, 'JEOP/NEURO', 'Jeopardy - Neurology', 
 0, 2, 4,
 '[1,2,3]'::jsonb, 80,
 true, true, 'Active',
 '{"rule_codes": ["R010", "E001"], "min_pgy1": 0, "min_pgy2": 0, "min_pgy3": 1}'::jsonb,
 NULL, NULL,
 CURRENT_TIMESTAMP),

-- Jeopardy - Pulmonary
(1, 1, 'JEOP/PULM', 'Jeopardy - Pulmonary', 
 0, 2, 4,
 '[1,2,3]'::jsonb, 80,
 true, true, 'Active',
 '{"rule_codes": ["R010", "E001"], "min_pgy1": 0, "min_pgy2": 0, "min_pgy3": 1}'::jsonb,
 NULL, NULL,
 CURRENT_TIMESTAMP),

-- Jeopardy - Nephrology
(1, 1, 'JEOP/RENAL', 'Jeopardy - Nephrology', 
 0, 2, 4,
 '[1,2,3]'::jsonb, 80,
 true, true, 'Active',
 '{"rule_codes": ["R010", "E001"], "min_pgy1": 0, "min_pgy2": 0, "min_pgy3": 1}'::jsonb,
 NULL, NULL,
 CURRENT_TIMESTAMP)

ON CONFLICT (code) DO UPDATE SET
    name = EXCLUDED.name,
    min_capacity = EXCLUDED.min_capacity,
    max_capacity = EXCLUDED.max_capacity,
    eligible_pgy = EXCLUDED.eligible_pgy,
    duty_hours_per_week = EXCLUDED.duty_hours_per_week,
    is_elective = EXCLUDED.is_elective,
    requires_weekend_coverage = EXCLUDED.requires_weekend_coverage,
    rules = EXCLUDED.rules;

-- ================================================================
-- SECTION 6: GENERAL MEDICINE ROTATIONS
-- ================================================================

INSERT INTO rotations (
    tenant_id, department_id, code, name,
    min_capacity, max_capacity, duration_weeks,
    eligible_pgy, duty_hours_per_week,
    is_elective, requires_weekend_coverage, status,
    rules, min_required, max_allowed,
    created_at
) VALUES
-- General Medicine Float
(1, 1, 'GMF', 'General Medicine Float', 
 2, 6, 4,
 '[1,2,3]'::jsonb, 70,
 false, true, 'Active',
 NULL,
 NULL, NULL,
 CURRENT_TIMESTAMP),

-- Telemetry
(1, 1, 'TELE', 'Telemetry', 
 2, 5, 4,
 '[1,2,3]'::jsonb, 70,
 false, true, 'Active',
 NULL,
 NULL, NULL,
 CURRENT_TIMESTAMP),

-- Telemetry PGY3
(1, 1, 'TELE3', 'Telemetry PGY3', 
 1, 3, 4,
 '[1,2,3]'::jsonb, 70,
 false, true, 'Active',
 NULL,
 NULL, NULL,
 CURRENT_TIMESTAMP),

-- Cardiology (CARDS in grid maps to CARD)
(1, 1, 'CARD', 'Cardiology', 
 1, 3, 4,
 '[1,2,3]'::jsonb, 70,
 false, false, 'Active',
 NULL,
 NULL, NULL,
 CURRENT_TIMESTAMP),

-- Nephrology (RENAL in grid maps to NEPH)
(1, 1, 'NEPH', 'Nephrology', 
 1, 2, 4,
 '[1,2,3]'::jsonb, 60,
 false, false, 'Active',
 NULL,
 NULL, NULL,
 CURRENT_TIMESTAMP),

-- Gastroenterology
(1, 1, 'GI', 'Gastroenterology', 
 1, 2, 4,
 '[1,2,3]'::jsonb, 60,
 false, false, 'Active',
 NULL,
 NULL, NULL,
 CURRENT_TIMESTAMP),

-- Geriatrics
(1, 1, 'GERI', 'Geriatrics', 
 1, 2, 4,
 '[1,2]'::jsonb, 60,
 false, false, 'Active',
 NULL,
 NULL, NULL,
 CURRENT_TIMESTAMP),

-- Housestaff Office
(1, 1, 'HO', 'Housestaff Office', 
 0, 2, 4,
 '[1,2,3]'::jsonb, 40,
 false, false, 'Active',
 NULL,
 NULL, NULL,
 CURRENT_TIMESTAMP),

-- Hospital (PGY3 only)
(1, 1, 'HOSP', 'Hospital', 
 1, 3, 4,
 '[3]'::jsonb, 70,
 false, true, 'Active',
 NULL,
 NULL, NULL,
 CURRENT_TIMESTAMP),

-- Cardiac Care Unit
(1, 1, 'CCU', 'Cardiac Care Unit', 
 1, 3, 4,
 '[2,3]'::jsonb, 80,
 false, true, 'Active',
 NULL,
 NULL, NULL,
 CURRENT_TIMESTAMP),

-- Oncology (PGY2 only)
(1, 1, 'ONC', 'Oncology', 
 1, 2, 4,
 '[2]'::jsonb, 60,
 false, false, 'Active',
 NULL,
 NULL, NULL,
 CURRENT_TIMESTAMP),

-- Offsite (PGY2 only)
(1, 1, 'OFFSITE', 'Offsite Rotation', 
 1, 2, 4,
 '[2]'::jsonb, 60,
 false, false, 'Active',
 NULL,
 NULL, NULL,
 CURRENT_TIMESTAMP)

ON CONFLICT (code) DO UPDATE SET
    name = EXCLUDED.name,
    min_capacity = EXCLUDED.min_capacity,
    max_capacity = EXCLUDED.max_capacity,
    eligible_pgy = EXCLUDED.eligible_pgy,
    duty_hours_per_week = EXCLUDED.duty_hours_per_week,
    is_elective = EXCLUDED.is_elective,
    requires_weekend_coverage = EXCLUDED.requires_weekend_coverage,
    rules = EXCLUDED.rules;

-- ================================================================
-- SECTION 7: ELECTIVE ROTATIONS (E001, E002, E003 rules)
-- ================================================================

INSERT INTO rotations (
    tenant_id, department_id, code, name,
    min_capacity, max_capacity, duration_weeks,
    eligible_pgy, duty_hours_per_week,
    is_elective, requires_weekend_coverage, exclusive_rule, status,
    rules, min_required, max_allowed,
    created_at
) VALUES
-- Critical Care Medicine (Exclusive - E003)
(1, 1, 'CCM', 'Critical Care Medicine', 
 0, 1, 4,
 '[2,3]'::jsonb, 80,
 true, false, 'E003', 'Active',
 '{"rule_codes": ["E001", "E003"], "max_residents_per_block": 1}'::jsonb,
 NULL, NULL,
 CURRENT_TIMESTAMP),

-- Infectious Disease
(1, 1, 'ID', 'Infectious Disease', 
 0, 2, 4,
 '[1,2,3]'::jsonb, 50,
 true, true, NULL, 'Active',
 '{"rule_codes": ["E001", "E002"], "requires_weekend_coverage": true}'::jsonb,
 NULL, NULL,
 CURRENT_TIMESTAMP),

-- Pulmonary Medicine
(1, 1, 'PULM', 'Pulmonary Medicine', 
 0, 2, 4,
 '[1,2,3]'::jsonb, 50,
 true, true, NULL, 'Active',
 '{"rule_codes": ["E001", "E002"], "requires_weekend_coverage": true}'::jsonb,
 NULL, NULL,
 CURRENT_TIMESTAMP),

-- Endocrinology
(1, 1, 'ENDO', 'Endocrinology', 
 0, 2, 4,
 '[1,2,3]'::jsonb, 50,
 true, false, NULL, 'Active',
 '{"rule_codes": ["E001"]}'::jsonb,
 NULL, NULL,
 CURRENT_TIMESTAMP),

-- Neurology
(1, 1, 'NEURO', 'Neurology', 
 0, 2, 4,
 '[1,2,3]'::jsonb, 60,
 true, false, NULL, 'Active',
 '{"rule_codes": ["E001"]}'::jsonb,
 NULL, NULL,
 CURRENT_TIMESTAMP),

-- Medicine Rheumatology (PGY3 only)
(1, 1, 'MEDRHEUM', 'Medicine Rheumatology', 
 0, 2, 4,
 '[3]'::jsonb, 50,
 true, false, NULL, 'Active',
 '{"rule_codes": ["E001"]}'::jsonb,
 NULL, NULL,
 CURRENT_TIMESTAMP),

-- Emergency Department (PGY3 only)
(1, 1, 'ED', 'Emergency Department', 
 1, 3, 4,
 '[3]'::jsonb, 70,
 false, true, NULL, 'Active',
 NULL,
 NULL, NULL,
 CURRENT_TIMESTAMP),

-- Transition to Care (PGY3 only)
(1, 1, 'TTC', 'Transition to Care', 
 0, 1, 4,
 '[3]'::jsonb, 40,
 false, false, NULL, 'Active',
 NULL,
 NULL, NULL,
 CURRENT_TIMESTAMP),

-- Chief Medical Resident (PGY3 only)
(1, 1, 'CMR', 'Chief Medical Resident', 
 0, 1, 4,
 '[3]'::jsonb, 40,
 false, false, NULL, 'Active',
 NULL,
 NULL, NULL,
 CURRENT_TIMESTAMP)

ON CONFLICT (code) DO UPDATE SET
    name = EXCLUDED.name,
    min_capacity = EXCLUDED.min_capacity,
    max_capacity = EXCLUDED.max_capacity,
    eligible_pgy = EXCLUDED.eligible_pgy,
    duty_hours_per_week = EXCLUDED.duty_hours_per_week,
    is_elective = EXCLUDED.is_elective,
    requires_weekend_coverage = EXCLUDED.requires_weekend_coverage,
    exclusive_rule = EXCLUDED.exclusive_rule,
    rules = EXCLUDED.rules;

-- ================================================================
-- VERIFICATION QUERIES
-- ================================================================

-- Count rotations by type
SELECT 
    CASE 
        WHEN code IN ('ICU', 'ICUN') THEN 'ICU'
        WHEN code IN ('HOSPN', 'TELEN', 'GMFN', 'NIGHTS(T)', 'T3NIGHTS') THEN 'Night'
        WHEN code = 'CLINIC' THEN 'Clinic'
        WHEN code LIKE 'JEOP/%' OR code = 'JEOP' THEN 'Jeopardy'
        WHEN code IN ('VAC', 'VACAY', 'VACATION') THEN 'Vacation'
        WHEN is_elective = true THEN 'Elective'
        ELSE 'Other'
    END as rotation_type,
    COUNT(*) as count
FROM rotations
WHERE tenant_id = 1 AND department_id = 1 AND status = 'Active'
GROUP BY rotation_type
ORDER BY rotation_type;

-- List all active rotations
SELECT 
    code,
    name,
    min_capacity,
    max_capacity,
    eligible_pgy,
    duty_hours_per_week,
    is_elective,
    rules,
    min_required,
    max_allowed,
    status
FROM rotations
WHERE tenant_id = 1 AND department_id = 1 AND status = 'Active'
ORDER BY code;

-- ================================================================
-- NOTES
-- ================================================================
-- 
-- 1. Rotation Code Mappings from Grid:
--    - ICUD -> ICU (ICU Day)
--    - VACAY -> VAC (Vacation)
--    - CARDS -> CARD (Cardiology)
--    - RENAL -> NEPH (Nephrology)
--
-- 2. JEOP/ELECTIVE Combinations:
--    - Each JEOP/ELECTIVE is a separate rotation code
--    - These represent jeopardy coverage assignments for specific electives
--    - All JEOP/* rotations are electives with jeopardy coverage requirements
--
-- 3. PGY-Specific Rotations:
--    - ONC, OFFSITE: PGY2 only
--    - ED, HOSP, MEDRHEUM, TTC, CMR: PGY3 only
--    - GERI: PGY1-2 only
--    - ICUN, CCU, T3NIGHTS: PGY2-3 only
--
-- 4. Capacity Guidelines (from grid analysis):
--    - ICU: 2-6 residents per block
--    - Night: 1-5 residents per block
--    - Clinic: 3-10 residents per block
--    - Electives: 0-2 residents per block
--    - JEOP/*: 0-2 residents per block
--
-- 5. Rules Applied:
--    - ICU: R001 (no consecutive), R002 (max blocks per year)
--    - Night: R001 (no consecutive), R009 (no night around clinic)
--    - Clinic: R009 (no night around clinic)
--    - Vacation: R004 (minimum gap between vacations)
--    - Jeopardy: R010 (coverage requirements)
--    - Electives: E001 (PGY eligibility), E002 (weekend coverage), E003 (exclusivity)
--
-- 6. Duration:
--    - Most rotations: 4 weeks (1 block)
--    - Vacation: 2 weeks (0.5 block)
--
-- ================================================================

