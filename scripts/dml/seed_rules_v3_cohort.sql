-- =====================================================
-- DML Script: Seed Rules for Cohort-Based Scheduling (V3)
-- Based on client's Rules.pdf specification
-- =====================================================
-- Execute in tenant schema context
-- Replace {SCHEMA}, {TENANT_ID}, {DEPARTMENT_ID} with actual values

-- =====================================================
-- DELETE EXISTING RULES (Required for clean migration)
-- =====================================================
DELETE FROM {SCHEMA}.rules 
WHERE tenant_id = {TENANT_ID} AND department_id = {DEPARTMENT_ID};

-- =====================================================
-- BLOCK STRUCTURE RULES
-- =====================================================

INSERT INTO {SCHEMA}.rules (tenant_id, department_id, rule_code, rule_type, description, severity, parameters, active)
VALUES (
    {TENANT_ID}, {DEPARTMENT_ID}, 
    'BLOCK_6_2', 'Hard',
    '6+2 model: 6 weeks inpatient + 2 weeks outpatient per 8-week cycle',
    'Critical',
    '{"category": "BLOCK_STRUCTURE", "inpatient_weeks": 6, "outpatient_weeks": 2, "cycle_blocks": 4, "clinic_position": 4}',
    true
) ON CONFLICT (rule_code) DO UPDATE SET
    parameters = EXCLUDED.parameters,
    description = EXCLUDED.description;

INSERT INTO {SCHEMA}.rules (tenant_id, department_id, rule_code, rule_type, description, severity, parameters, active)
VALUES (
    {TENANT_ID}, {DEPARTMENT_ID},
    'ACAD_YEAR', 'Hard',
    'Academic year: July 1 - June 30, 26 blocks of 2 weeks',
    'Critical',
    '{"category": "BLOCK_STRUCTURE", "total_blocks": 26, "block_duration_days": 14, "last_block_days": 15}',
    true
) ON CONFLICT (rule_code) DO UPDATE SET
    parameters = EXCLUDED.parameters;

-- =====================================================
-- VACATION RULES
-- =====================================================

INSERT INTO {SCHEMA}.rules (tenant_id, department_id, rule_code, rule_type, description, severity, parameters, active)
VALUES (
    {TENANT_ID}, {DEPARTMENT_ID},
    'VAC_COUNT', 'Hard',
    '2 vacation blocks per resident per academic year',
    'Critical',
    '{"category": "VACATION", "vacation_count": 2, "vacation_codes": ["VAC", "VACATION"]}',
    true
) ON CONFLICT (rule_code) DO UPDATE SET
    parameters = EXCLUDED.parameters;

INSERT INTO {SCHEMA}.rules (tenant_id, department_id, rule_code, rule_type, description, severity, parameters, active)
VALUES (
    {TENANT_ID}, {DEPARTMENT_ID},
    'VAC_DIST', 'Hard',
    '1 vacation in first 13 blocks, 1 in last 13 blocks',
    'Critical',
    '{"category": "VACATION", "first_half_count": 1, "second_half_count": 1, "first_half_end": 13, "second_half_start": 14}',
    true
) ON CONFLICT (rule_code) DO UPDATE SET
    parameters = EXCLUDED.parameters;

INSERT INTO {SCHEMA}.rules (tenant_id, department_id, rule_code, rule_type, description, severity, parameters, active)
VALUES (
    {TENANT_ID}, {DEPARTMENT_ID},
    'VAC_CLINIC', 'Hard',
    'Vacation cannot be on clinic blocks',
    'Critical',
    '{"category": "VACATION", "forbidden_rotation_types": ["CLINIC"]}',
    true
) ON CONFLICT (rule_code) DO UPDATE SET
    parameters = EXCLUDED.parameters;

INSERT INTO {SCHEMA}.rules (tenant_id, department_id, rule_code, rule_type, description, severity, parameters, active)
VALUES (
    {TENANT_ID}, {DEPARTMENT_ID},
    'VAC_CONSEC', 'Hard',
    'Vacation blocks cannot be consecutive',
    'Critical',
    '{"category": "VACATION", "min_gap_blocks": 1}',
    true
) ON CONFLICT (rule_code) DO UPDATE SET
    parameters = EXCLUDED.parameters;

-- =====================================================
-- COHORT RULES
-- =====================================================

INSERT INTO {SCHEMA}.rules (tenant_id, department_id, rule_code, rule_type, description, severity, parameters, active)
VALUES (
    {TENANT_ID}, {DEPARTMENT_ID},
    'COHORT_CLI', 'Hard',
    'Entire cohort (PGY1+PGY2+PGY3) together on clinic blocks',
    'Critical',
    '{"category": "COHORT", "clinic_codes": ["CLINIC"], "all_pgy_together": true}',
    true
) ON CONFLICT (rule_code) DO UPDATE SET
    parameters = EXCLUDED.parameters;

-- =====================================================
-- PGY-1 CATEGORICAL RULES
-- =====================================================

INSERT INTO {SCHEMA}.rules (tenant_id, department_id, rule_code, rule_type, description, severity, parameters, active)
VALUES (
    {TENANT_ID}, {DEPARTMENT_ID},
    'PGY1C_FLD', 'Hard',
    'PGY-1 Categorical: 9-11 floor day blocks',
    'Critical',
    '{"category": "PGY_QUANTITY", "applicable_pgy": [1], "applicable_track": ["CATEGORICAL"], "min_blocks": 9, "max_blocks": 11, "affected_codes": ["GMF", "TELE", "TELE3", "GERI", "ICU"]}',
    true
) ON CONFLICT (rule_code) DO UPDATE SET
    parameters = EXCLUDED.parameters;

INSERT INTO {SCHEMA}.rules (tenant_id, department_id, rule_code, rule_type, description, severity, parameters, active)
VALUES (
    {TENANT_ID}, {DEPARTMENT_ID},
    'PGY1C_FLN', 'Hard',
    'PGY-1 Categorical: 3-4 floor night blocks',
    'Critical',
    '{"category": "PGY_QUANTITY", "applicable_pgy": [1], "applicable_track": ["CATEGORICAL"], "min_blocks": 3, "max_blocks": 4, "affected_codes": ["GMFN", "TELEN"]}',
    true
) ON CONFLICT (rule_code) DO UPDATE SET
    parameters = EXCLUDED.parameters;

INSERT INTO {SCHEMA}.rules (tenant_id, department_id, rule_code, rule_type, description, severity, parameters, active)
VALUES (
    {TENANT_ID}, {DEPARTMENT_ID},
    'PGY1C_ICU', 'Hard',
    'PGY-1 Categorical: ~2 ICU blocks (days only, no ICU nights)',
    'Critical',
    '{"category": "PGY_QUANTITY", "applicable_pgy": [1], "target_blocks": 2, "day_only": true, "affected_codes": ["ICU"], "forbidden_codes": ["ICUN"]}',
    true
) ON CONFLICT (rule_code) DO UPDATE SET
    parameters = EXCLUDED.parameters;

INSERT INTO {SCHEMA}.rules (tenant_id, department_id, rule_code, rule_type, description, severity, parameters, active)
VALUES (
    {TENANT_ID}, {DEPARTMENT_ID},
    'PGY1_FORB', 'Hard',
    'PGY-1 forbidden: HOSP, CCU, ONC, ED, CCM, MEDRHEUM, OFFSITE',
    'Critical',
    '{"category": "PGY_ELIGIBILITY", "applicable_pgy": [1], "forbidden_codes": ["HOSP", "HOSPN", "CCU", "ONC", "ED", "CCM", "MEDRHEUM", "OFFSITE"]}',
    true
) ON CONFLICT (rule_code) DO UPDATE SET
    parameters = EXCLUDED.parameters;

INSERT INTO {SCHEMA}.rules (tenant_id, department_id, rule_code, rule_type, description, severity, parameters, active)
VALUES (
    {TENANT_ID}, {DEPARTMENT_ID},
    'PGY1C_JEO', 'Hard',
    'PGY-1 Categorical: 2 Jeopardy blocks',
    'Critical',
    '{"category": "PGY_QUANTITY", "applicable_pgy": [1], "applicable_track": ["CATEGORICAL"], "target_blocks": 2, "affected_codes": ["JEOP"]}',
    true
) ON CONFLICT (rule_code) DO UPDATE SET
    parameters = EXCLUDED.parameters;

-- =====================================================
-- PGY-1 PRELIM RULES
-- =====================================================

INSERT INTO {SCHEMA}.rules (tenant_id, department_id, rule_code, rule_type, description, severity, parameters, active)
VALUES (
    {TENANT_ID}, {DEPARTMENT_ID},
    'PGY1P_TEL', 'Hard',
    'PGY-1 Prelim: 4 Tele blocks',
    'Critical',
    '{"category": "PGY_QUANTITY", "applicable_pgy": [1], "applicable_track": ["PRELIM"], "target_blocks": 4, "affected_codes": ["TELE"]}',
    true
) ON CONFLICT (rule_code) DO UPDATE SET
    parameters = EXCLUDED.parameters;

INSERT INTO {SCHEMA}.rules (tenant_id, department_id, rule_code, rule_type, description, severity, parameters, active)
VALUES (
    {TENANT_ID}, {DEPARTMENT_ID},
    'PGY1P_GMF', 'Hard',
    'PGY-1 Prelim: 4 GMF blocks',
    'Critical',
    '{"category": "PGY_QUANTITY", "applicable_pgy": [1], "applicable_track": ["PRELIM"], "target_blocks": 4, "affected_codes": ["GMF"]}',
    true
) ON CONFLICT (rule_code) DO UPDATE SET
    parameters = EXCLUDED.parameters;

INSERT INTO {SCHEMA}.rules (tenant_id, department_id, rule_code, rule_type, description, severity, parameters, active)
VALUES (
    {TENANT_ID}, {DEPARTMENT_ID},
    'PGY1P_NT3', 'Hard',
    'PGY-1 Prelim: No Tele3',
    'Critical',
    '{"category": "PGY_ELIGIBILITY", "applicable_pgy": [1], "applicable_track": ["PRELIM"], "forbidden_codes": ["TELE3"]}',
    true
) ON CONFLICT (rule_code) DO UPDATE SET
    parameters = EXCLUDED.parameters;

INSERT INTO {SCHEMA}.rules (tenant_id, department_id, rule_code, rule_type, description, severity, parameters, active)
VALUES (
    {TENANT_ID}, {DEPARTMENT_ID},
    'PGY1P_JEO', 'Hard',
    'PGY-1 Prelim: 4-5 Jeopardy blocks',
    'Critical',
    '{"category": "PGY_QUANTITY", "applicable_pgy": [1], "applicable_track": ["PRELIM"], "min_blocks": 4, "max_blocks": 5, "affected_codes": ["JEOP"]}',
    true
) ON CONFLICT (rule_code) DO UPDATE SET
    parameters = EXCLUDED.parameters;

-- =====================================================
-- PGY-2 RULES
-- =====================================================

INSERT INTO {SCHEMA}.rules (tenant_id, department_id, rule_code, rule_type, description, severity, parameters, active)
VALUES (
    {TENANT_ID}, {DEPARTMENT_ID},
    'PGY2_FLD', 'Hard',
    'PGY-2: 7 floor day blocks (Tele, GMF, ICU)',
    'Critical',
    '{"category": "PGY_QUANTITY", "applicable_pgy": [2], "target_blocks": 7, "affected_codes": ["TELE", "GMF", "ICU"]}',
    true
) ON CONFLICT (rule_code) DO UPDATE SET
    parameters = EXCLUDED.parameters;

INSERT INTO {SCHEMA}.rules (tenant_id, department_id, rule_code, rule_type, description, severity, parameters, active)
VALUES (
    {TENANT_ID}, {DEPARTMENT_ID},
    'PGY2_FLN', 'Hard',
    'PGY-2: 3 floor night blocks (TeleN, Tele3N, ICUN - 1 each)',
    'Critical',
    '{"category": "PGY_QUANTITY", "applicable_pgy": [2], "target_blocks": 3, "affected_codes": ["TELEN", "TELE3N", "ICUN"], "one_each": true}',
    true
) ON CONFLICT (rule_code) DO UPDATE SET
    parameters = EXCLUDED.parameters;

INSERT INTO {SCHEMA}.rules (tenant_id, department_id, rule_code, rule_type, description, severity, parameters, active)
VALUES (
    {TENANT_ID}, {DEPARTMENT_ID},
    'PGY2_ICU', 'Hard',
    'PGY-2: 2-3 ICU day blocks',
    'Critical',
    '{"category": "PGY_QUANTITY", "applicable_pgy": [2], "min_blocks": 2, "max_blocks": 3, "affected_codes": ["ICU"]}',
    true
) ON CONFLICT (rule_code) DO UPDATE SET
    parameters = EXCLUDED.parameters;

INSERT INTO {SCHEMA}.rules (tenant_id, department_id, rule_code, rule_type, description, severity, parameters, active)
VALUES (
    {TENANT_ID}, {DEPARTMENT_ID},
    'PGY2_CCU', 'Hard',
    'PGY-2: CCU mandatory at Block 1',
    'Critical',
    '{"category": "MANDATORY", "applicable_pgy": [2], "rotation_code": "CCU", "mandatory_block": 1}',
    true
) ON CONFLICT (rule_code) DO UPDATE SET
    parameters = EXCLUDED.parameters;

INSERT INTO {SCHEMA}.rules (tenant_id, department_id, rule_code, rule_type, description, severity, parameters, active)
VALUES (
    {TENANT_ID}, {DEPARTMENT_ID},
    'PGY2_ONC', 'Hard',
    'PGY-2: Oncology mandatory at Block 4',
    'Critical',
    '{"category": "MANDATORY", "applicable_pgy": [2], "rotation_code": "ONC", "mandatory_block": 4}',
    true
) ON CONFLICT (rule_code) DO UPDATE SET
    parameters = EXCLUDED.parameters;

INSERT INTO {SCHEMA}.rules (tenant_id, department_id, rule_code, rule_type, description, severity, parameters, active)
VALUES (
    {TENANT_ID}, {DEPARTMENT_ID},
    'PGY2_OFF', 'Hard',
    'PGY-2: 1 Offsite elective mandatory',
    'Critical',
    '{"category": "MANDATORY", "applicable_pgy": [2], "rotation_code": "OFFSITE", "target_blocks": 1}',
    true
) ON CONFLICT (rule_code) DO UPDATE SET
    parameters = EXCLUDED.parameters;

INSERT INTO {SCHEMA}.rules (tenant_id, department_id, rule_code, rule_type, description, severity, parameters, active)
VALUES (
    {TENANT_ID}, {DEPARTMENT_ID},
    'PGY2_CCM', 'Hard',
    'PGY-2: 1 CCM elective mandatory',
    'Critical',
    '{"category": "MANDATORY", "applicable_pgy": [2], "rotation_code": "CCM", "target_blocks": 1}',
    true
) ON CONFLICT (rule_code) DO UPDATE SET
    parameters = EXCLUDED.parameters;

INSERT INTO {SCHEMA}.rules (tenant_id, department_id, rule_code, rule_type, description, severity, parameters, active)
VALUES (
    {TENANT_ID}, {DEPARTMENT_ID},
    'PGY2_JEO', 'Hard',
    'PGY-2: 2 Jeopardy blocks',
    'Critical',
    '{"category": "PGY_QUANTITY", "applicable_pgy": [2], "target_blocks": 2, "affected_codes": ["JEOP"]}',
    true
) ON CONFLICT (rule_code) DO UPDATE SET
    parameters = EXCLUDED.parameters;

-- =====================================================
-- PGY-3 RULES
-- =====================================================

INSERT INTO {SCHEMA}.rules (tenant_id, department_id, rule_code, rule_type, description, severity, parameters, active)
VALUES (
    {TENANT_ID}, {DEPARTMENT_ID},
    'PGY3_FLD', 'Hard',
    'PGY-3: 3-4 floor day blocks (mostly HOSP + 1 Tele3)',
    'Critical',
    '{"category": "PGY_QUANTITY", "applicable_pgy": [3], "min_blocks": 3, "max_blocks": 4, "affected_codes": ["HOSP", "TELE3"]}',
    true
) ON CONFLICT (rule_code) DO UPDATE SET
    parameters = EXCLUDED.parameters;

INSERT INTO {SCHEMA}.rules (tenant_id, department_id, rule_code, rule_type, description, severity, parameters, active)
VALUES (
    {TENANT_ID}, {DEPARTMENT_ID},
    'PGY3_FLN', 'Hard',
    'PGY-3: 2-3 floor night blocks (1 TeleN, rest HOSPN)',
    'Critical',
    '{"category": "PGY_QUANTITY", "applicable_pgy": [3], "min_blocks": 2, "max_blocks": 3, "affected_codes": ["TELEN", "HOSPN"], "telen_count": 1}',
    true
) ON CONFLICT (rule_code) DO UPDATE SET
    parameters = EXCLUDED.parameters;

INSERT INTO {SCHEMA}.rules (tenant_id, department_id, rule_code, rule_type, description, severity, parameters, active)
VALUES (
    {TENANT_ID}, {DEPARTMENT_ID},
    'PGY3_ICU', 'Hard',
    'PGY-3: 2-3 ICU blocks (ICUD + ICUN)',
    'Critical',
    '{"category": "PGY_QUANTITY", "applicable_pgy": [3], "min_blocks": 2, "max_blocks": 3, "affected_codes": ["ICU", "ICUN"]}',
    true
) ON CONFLICT (rule_code) DO UPDATE SET
    parameters = EXCLUDED.parameters;

INSERT INTO {SCHEMA}.rules (tenant_id, department_id, rule_code, rule_type, description, severity, parameters, active)
VALUES (
    {TENANT_ID}, {DEPARTMENT_ID},
    'PGY3_CCU', 'Hard',
    'PGY-3: CCU mandatory at Block 1',
    'Critical',
    '{"category": "MANDATORY", "applicable_pgy": [3], "rotation_code": "CCU", "mandatory_block": 1}',
    true
) ON CONFLICT (rule_code) DO UPDATE SET
    parameters = EXCLUDED.parameters;

INSERT INTO {SCHEMA}.rules (tenant_id, department_id, rule_code, rule_type, description, severity, parameters, active)
VALUES (
    {TENANT_ID}, {DEPARTMENT_ID},
    'PGY3_MRH', 'Hard',
    'PGY-3: 1 Med-Rheum block mandatory',
    'Critical',
    '{"category": "MANDATORY", "applicable_pgy": [3], "rotation_code": "MEDRHEUM", "target_blocks": 1}',
    true
) ON CONFLICT (rule_code) DO UPDATE SET
    parameters = EXCLUDED.parameters;

INSERT INTO {SCHEMA}.rules (tenant_id, department_id, rule_code, rule_type, description, severity, parameters, active)
VALUES (
    {TENANT_ID}, {DEPARTMENT_ID},
    'PGY3_ED', 'Hard',
    'PGY-3: 2 ED blocks (2 PGY3 together per block)',
    'Critical',
    '{"category": "MANDATORY", "applicable_pgy": [3], "rotation_code": "ED", "target_blocks": 2, "requires_pairing": true, "pairing_count": 2}',
    true
) ON CONFLICT (rule_code) DO UPDATE SET
    parameters = EXCLUDED.parameters;

INSERT INTO {SCHEMA}.rules (tenant_id, department_id, rule_code, rule_type, description, severity, parameters, active)
VALUES (
    {TENANT_ID}, {DEPARTMENT_ID},
    'PGY3_JEO', 'Hard',
    'PGY-3: 2 Jeopardy blocks',
    'Critical',
    '{"category": "PGY_QUANTITY", "applicable_pgy": [3], "target_blocks": 2, "affected_codes": ["JEOP"]}',
    true
) ON CONFLICT (rule_code) DO UPDATE SET
    parameters = EXCLUDED.parameters;

-- =====================================================
-- CHIEF RESIDENT RULES
-- =====================================================

INSERT INTO {SCHEMA}.rules (tenant_id, department_id, rule_code, rule_type, description, severity, parameters, active)
VALUES (
    {TENANT_ID}, {DEPARTMENT_ID},
    'CHIEF_ELE', 'Hard',
    'Chiefs: Only 3 elective blocks',
    'Critical',
    '{"category": "PGY_QUANTITY", "applicable_pgy": [3], "applicable_role": ["CHIEF"], "target_blocks": 3, "rotation_type": "ELECTIVE"}',
    true
) ON CONFLICT (rule_code) DO UPDATE SET
    parameters = EXCLUDED.parameters;

INSERT INTO {SCHEMA}.rules (tenant_id, department_id, rule_code, rule_type, description, severity, parameters, active)
VALUES (
    {TENANT_ID}, {DEPARTMENT_ID},
    'CHIEF_TTC', 'Hard',
    'Chiefs: 2 TTC (Transition to Chief) blocks',
    'Critical',
    '{"category": "MANDATORY", "applicable_pgy": [3], "applicable_role": ["CHIEF"], "rotation_code": "TTC", "target_blocks": 2}',
    true
) ON CONFLICT (rule_code) DO UPDATE SET
    parameters = EXCLUDED.parameters;

-- =====================================================
-- CONSECUTIVE BLOCK RULES
-- =====================================================

INSERT INTO {SCHEMA}.rules (tenant_id, department_id, rule_code, rule_type, description, severity, parameters, active)
VALUES (
    {TENANT_ID}, {DEPARTMENT_ID},
    'NO_CONSEC', 'Hard',
    'No consecutive ICU or Night blocks',
    'Critical',
    '{"category": "CONSECUTIVE", "max_consecutive": 1, "affected_codes": ["ICU", "ICUN", "HOSPN", "TELEN", "GMFN", "TELE3N"]}',
    true
) ON CONFLICT (rule_code) DO UPDATE SET
    parameters = EXCLUDED.parameters;

-- =====================================================
-- SOFT RULES (Preferences, Fairness)
-- =====================================================

INSERT INTO {SCHEMA}.rules (tenant_id, department_id, rule_code, rule_type, description, severity, parameters, active)
VALUES (
    {TENANT_ID}, {DEPARTMENT_ID},
    'PREF_SAT', 'Soft',
    'Maximize resident preference satisfaction',
    'Major',
    '{"category": "PREFERENCE", "preference_weight": 1.0, "penalty_weight": 100}',
    true
) ON CONFLICT (rule_code) DO UPDATE SET
    parameters = EXCLUDED.parameters;

INSERT INTO {SCHEMA}.rules (tenant_id, department_id, rule_code, rule_type, description, severity, parameters, active)
VALUES (
    {TENANT_ID}, {DEPARTMENT_ID},
    'FAIRNESS', 'Soft',
    'Fair distribution of critical rotations',
    'Major',
    '{"category": "FAIRNESS", "fairness_weight": 0.7, "critical_codes": ["ICU", "ICUN", "HOSPN", "JEOP"]}',
    true
) ON CONFLICT (rule_code) DO UPDATE SET
    parameters = EXCLUDED.parameters;

INSERT INTO {SCHEMA}.rules (tenant_id, department_id, rule_code, rule_type, description, severity, parameters, active)
VALUES (
    {TENANT_ID}, {DEPARTMENT_ID},
    'PGY1C_ELE', 'Soft',
    'PGY-1 Categorical: 3-4 elective blocks',
    'Major',
    '{"category": "PGY_QUANTITY", "applicable_pgy": [1], "applicable_track": ["CATEGORICAL"], "min_blocks": 3, "max_blocks": 4, "rotation_type": "ELECTIVE", "penalty_weight": 200}',
    true
) ON CONFLICT (rule_code) DO UPDATE SET
    parameters = EXCLUDED.parameters;

INSERT INTO {SCHEMA}.rules (tenant_id, department_id, rule_code, rule_type, description, severity, parameters, active)
VALUES (
    {TENANT_ID}, {DEPARTMENT_ID},
    'PGY1P_ELE', 'Soft',
    'PGY-1 Prelim: 9-10 elective blocks',
    'Major',
    '{"category": "PGY_QUANTITY", "applicable_pgy": [1], "applicable_track": ["PRELIM"], "min_blocks": 9, "max_blocks": 10, "rotation_type": "ELECTIVE", "penalty_weight": 200}',
    true
) ON CONFLICT (rule_code) DO UPDATE SET
    parameters = EXCLUDED.parameters;

INSERT INTO {SCHEMA}.rules (tenant_id, department_id, rule_code, rule_type, description, severity, parameters, active)
VALUES (
    {TENANT_ID}, {DEPARTMENT_ID},
    'PGY2_ELE', 'Soft',
    'PGY-2: ~5 elective blocks',
    'Major',
    '{"category": "PGY_QUANTITY", "applicable_pgy": [2], "target_blocks": 5, "rotation_type": "ELECTIVE", "penalty_weight": 200}',
    true
) ON CONFLICT (rule_code) DO UPDATE SET
    parameters = EXCLUDED.parameters;

INSERT INTO {SCHEMA}.rules (tenant_id, department_id, rule_code, rule_type, description, severity, parameters, active)
VALUES (
    {TENANT_ID}, {DEPARTMENT_ID},
    'PGY3_ELE', 'Soft',
    'PGY-3: 6-7 elective blocks',
    'Major',
    '{"category": "PGY_QUANTITY", "applicable_pgy": [3], "min_blocks": 6, "max_blocks": 7, "rotation_type": "ELECTIVE", "penalty_weight": 200}',
    true
) ON CONFLICT (rule_code) DO UPDATE SET
    parameters = EXCLUDED.parameters;

-- =====================================================
-- VERIFICATION QUERY
-- =====================================================
/*
SELECT rule_code, rule_type, severity, description, 
       parameters->>'category' as category,
       active
FROM {SCHEMA}.rules 
WHERE tenant_id = {TENANT_ID} AND department_id = {DEPARTMENT_ID}
ORDER BY rule_type, rule_code;
*/

-- =====================================================
-- SUMMARY
-- =====================================================
/*
Total Rules: 40
- Hard Rules: 34
  - Block Structure: 2 (BLOCK_6_2, ACAD_YEAR)
  - Vacation: 4 (VAC_COUNT, VAC_DIST, VAC_CLINIC, VAC_CONSEC)
  - Cohort: 1 (COHORT_CLI)
  - PGY-1 Categorical: 5 (PGY1C_FLD, PGY1C_FLN, PGY1C_ICU, PGY1_FORB, PGY1C_JEO)
  - PGY-1 Prelim: 4 (PGY1P_TEL, PGY1P_GMF, PGY1P_NT3, PGY1P_JEO)
  - PGY-2: 8 (PGY2_FLD, PGY2_FLN, PGY2_ICU, PGY2_CCU, PGY2_ONC, PGY2_OFF, PGY2_CCM, PGY2_JEO)
  - PGY-3: 7 (PGY3_FLD, PGY3_FLN, PGY3_ICU, PGY3_CCU, PGY3_MRH, PGY3_ED, PGY3_JEO)
  - Chief: 2 (CHIEF_ELE, CHIEF_TTC)
  - Consecutive: 1 (NO_CONSEC)
- Soft Rules: 6
  - Preferences: 1 (PREF_SAT)
  - Fairness: 1 (FAIRNESS)
  - Electives: 4 (PGY1C_ELE, PGY1P_ELE, PGY2_ELE, PGY3_ELE)
*/

