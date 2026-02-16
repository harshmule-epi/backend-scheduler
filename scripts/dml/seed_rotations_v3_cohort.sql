-- =====================================================
-- DML Script: Seed Rotations for Cohort-Based Scheduling (V3)
-- Based on client's Rules.pdf specification
-- =====================================================
-- Execute in tenant schema context
-- Usage: Replace {SCHEMA}, {TENANT_ID}, {DEPARTMENT_ID} with actual values
-- Example: SET search_path TO tenant_1; then run with tenant_id=1, department_id=1

-- =====================================================
-- CLEAR EXISTING DATA (Optional - uncomment if needed)
-- =====================================================
-- DELETE FROM {SCHEMA}.rotations WHERE tenant_id = {TENANT_ID} AND department_id = {DEPARTMENT_ID};

-- =====================================================
-- FLOOR ROTATIONS - DAY SHIFTS
-- =====================================================

-- GMF (General Medicine Floor) - PGY1, PGY2
INSERT INTO {SCHEMA}.rotations (
    tenant_id, department_id, code, name, 
    min_capacity, max_capacity, duration_weeks,
    eligible_pgy, forbidden_pgy, is_elective,
    rotation_category, shift_type, is_clinic, is_floor,
    pgy_block_limits, allows_night, night_rotation_code,
    track_eligibility, duty_hours_per_week, status, display_order
) VALUES (
    {TENANT_ID}, {DEPARTMENT_ID}, 'GMF', 'General Medicine Floor',
    2, 6, 2,
    '[1, 2]', NULL, false,
    'INPATIENT', 'DAY', false, true,
    '{"pgy1": {"min": 3, "max": 4, "target": 3}, "pgy2": {"min": 1, "max": 3, "target": 2}}',
    true, 'GMFN',
    NULL, 60, 'Active', 10
) ON CONFLICT (code) DO UPDATE SET
    eligible_pgy = EXCLUDED.eligible_pgy,
    rotation_category = EXCLUDED.rotation_category,
    shift_type = EXCLUDED.shift_type,
    is_floor = EXCLUDED.is_floor,
    pgy_block_limits = EXCLUDED.pgy_block_limits,
    allows_night = EXCLUDED.allows_night,
    night_rotation_code = EXCLUDED.night_rotation_code,
    display_order = EXCLUDED.display_order;

-- TELE (Telemetry) - PGY1, PGY2
INSERT INTO {SCHEMA}.rotations (
    tenant_id, department_id, code, name,
    min_capacity, max_capacity, duration_weeks,
    eligible_pgy, forbidden_pgy, is_elective,
    rotation_category, shift_type, is_clinic, is_floor,
    pgy_block_limits, allows_night, night_rotation_code,
    duty_hours_per_week, status, display_order
) VALUES (
    {TENANT_ID}, {DEPARTMENT_ID}, 'TELE', 'Telemetry',
    2, 6, 2,
    '[1, 2]', NULL, false,
    'INPATIENT', 'DAY', false, true,
    '{"pgy1": {"min": 3, "max": 4, "target": 3}, "pgy2": {"min": 1, "max": 3, "target": 2}}',
    true, 'TELEN',
    60, 'Active', 20
) ON CONFLICT (code) DO UPDATE SET
    eligible_pgy = EXCLUDED.eligible_pgy,
    rotation_category = EXCLUDED.rotation_category,
    shift_type = EXCLUDED.shift_type,
    is_floor = EXCLUDED.is_floor,
    pgy_block_limits = EXCLUDED.pgy_block_limits,
    allows_night = EXCLUDED.allows_night,
    night_rotation_code = EXCLUDED.night_rotation_code,
    display_order = EXCLUDED.display_order;

-- TELE3 (Telemetry 3) - PGY1 Categorical only, PGY3
INSERT INTO {SCHEMA}.rotations (
    tenant_id, department_id, code, name,
    min_capacity, max_capacity, duration_weeks,
    eligible_pgy, forbidden_pgy, is_elective,
    rotation_category, shift_type, is_clinic, is_floor,
    pgy_block_limits, allows_night, night_rotation_code,
    track_eligibility, duty_hours_per_week, status, display_order
) VALUES (
    {TENANT_ID}, {DEPARTMENT_ID}, 'TELE3', 'Telemetry 3',
    1, 4, 2,
    '[1, 3]', '[2]', false,
    'INPATIENT', 'DAY', false, true,
    '{"pgy1": {"min": 1, "max": 2, "target": 1}, "pgy3": {"min": 1, "max": 1, "target": 1}}',
    true, 'TELE3N',
    '["CATEGORICAL"]', 60, 'Active', 30
) ON CONFLICT (code) DO UPDATE SET
    eligible_pgy = EXCLUDED.eligible_pgy,
    forbidden_pgy = EXCLUDED.forbidden_pgy,
    rotation_category = EXCLUDED.rotation_category,
    shift_type = EXCLUDED.shift_type,
    is_floor = EXCLUDED.is_floor,
    pgy_block_limits = EXCLUDED.pgy_block_limits,
    allows_night = EXCLUDED.allows_night,
    night_rotation_code = EXCLUDED.night_rotation_code,
    track_eligibility = EXCLUDED.track_eligibility,
    display_order = EXCLUDED.display_order;

-- GERI (Geriatrics) - PGY1 only
INSERT INTO {SCHEMA}.rotations (
    tenant_id, department_id, code, name,
    min_capacity, max_capacity, duration_weeks,
    eligible_pgy, forbidden_pgy, is_elective,
    rotation_category, shift_type, is_clinic, is_floor,
    pgy_block_limits,
    duty_hours_per_week, status, display_order
) VALUES (
    {TENANT_ID}, {DEPARTMENT_ID}, 'GERI', 'Geriatrics',
    1, 3, 2,
    '[1]', '[2, 3]', false,
    'INPATIENT', 'DAY', false, true,
    '{"pgy1": {"min": 1, "max": 1, "target": 1}}',
    50, 'Active', 40
) ON CONFLICT (code) DO UPDATE SET
    eligible_pgy = EXCLUDED.eligible_pgy,
    forbidden_pgy = EXCLUDED.forbidden_pgy,
    rotation_category = EXCLUDED.rotation_category,
    shift_type = EXCLUDED.shift_type,
    is_floor = EXCLUDED.is_floor,
    pgy_block_limits = EXCLUDED.pgy_block_limits,
    display_order = EXCLUDED.display_order;

-- HOSP (Hospitalist) - PGY3 only
INSERT INTO {SCHEMA}.rotations (
    tenant_id, department_id, code, name,
    min_capacity, max_capacity, duration_weeks,
    eligible_pgy, forbidden_pgy, is_elective,
    rotation_category, shift_type, is_clinic, is_floor,
    pgy_block_limits, allows_night, night_rotation_code,
    duty_hours_per_week, status, display_order
) VALUES (
    {TENANT_ID}, {DEPARTMENT_ID}, 'HOSP', 'Hospitalist',
    1, 4, 2,
    '[3]', '[1, 2]', false,
    'INPATIENT', 'DAY', false, true,
    '{"pgy3": {"min": 2, "max": 3, "target": 3}}',
    true, 'HOSPN',
    60, 'Active', 50
) ON CONFLICT (code) DO UPDATE SET
    eligible_pgy = EXCLUDED.eligible_pgy,
    forbidden_pgy = EXCLUDED.forbidden_pgy,
    rotation_category = EXCLUDED.rotation_category,
    shift_type = EXCLUDED.shift_type,
    is_floor = EXCLUDED.is_floor,
    pgy_block_limits = EXCLUDED.pgy_block_limits,
    allows_night = EXCLUDED.allows_night,
    night_rotation_code = EXCLUDED.night_rotation_code,
    display_order = EXCLUDED.display_order;

-- ICU (Intensive Care Unit) - All PGY, but PGY1 day only
INSERT INTO {SCHEMA}.rotations (
    tenant_id, department_id, code, name,
    min_capacity, max_capacity, duration_weeks,
    eligible_pgy, forbidden_pgy, is_elective,
    rotation_category, shift_type, is_clinic, is_floor,
    pgy_block_limits, allows_night, night_rotation_code,
    duty_hours_per_week, status, display_order
) VALUES (
    {TENANT_ID}, {DEPARTMENT_ID}, 'ICU', 'Intensive Care Unit',
    2, 4, 2,
    '[1, 2, 3]', NULL, false,
    'INPATIENT', 'DAY', false, true,
    '{"pgy1": {"min": 2, "max": 2, "target": 2}, "pgy2": {"min": 2, "max": 3, "target": 2}, "pgy3": {"min": 1, "max": 2, "target": 1}}',
    true, 'ICUN',
    70, 'Active', 60
) ON CONFLICT (code) DO UPDATE SET
    eligible_pgy = EXCLUDED.eligible_pgy,
    rotation_category = EXCLUDED.rotation_category,
    shift_type = EXCLUDED.shift_type,
    is_floor = EXCLUDED.is_floor,
    pgy_block_limits = EXCLUDED.pgy_block_limits,
    allows_night = EXCLUDED.allows_night,
    night_rotation_code = EXCLUDED.night_rotation_code,
    display_order = EXCLUDED.display_order;

-- =====================================================
-- FLOOR ROTATIONS - NIGHT SHIFTS
-- =====================================================

-- GMFN (GMF Night) - PGY1 only
INSERT INTO {SCHEMA}.rotations (
    tenant_id, department_id, code, name,
    min_capacity, max_capacity, duration_weeks,
    eligible_pgy, forbidden_pgy, is_elective,
    rotation_category, shift_type, is_clinic, is_floor,
    pgy_block_limits, day_rotation_code,
    duty_hours_per_week, status, display_order
) VALUES (
    {TENANT_ID}, {DEPARTMENT_ID}, 'GMFN', 'General Medicine Floor Night',
    1, 3, 2,
    '[1]', '[2, 3]', false,
    'NIGHT', 'NIGHT', false, true,
    '{"pgy1": {"min": 1, "max": 2, "target": 1}}',
    'GMF',
    60, 'Active', 110
) ON CONFLICT (code) DO UPDATE SET
    eligible_pgy = EXCLUDED.eligible_pgy,
    forbidden_pgy = EXCLUDED.forbidden_pgy,
    rotation_category = EXCLUDED.rotation_category,
    shift_type = EXCLUDED.shift_type,
    is_floor = EXCLUDED.is_floor,
    pgy_block_limits = EXCLUDED.pgy_block_limits,
    day_rotation_code = EXCLUDED.day_rotation_code,
    display_order = EXCLUDED.display_order;

-- TELEN (Telemetry Night) - All PGY
INSERT INTO {SCHEMA}.rotations (
    tenant_id, department_id, code, name,
    min_capacity, max_capacity, duration_weeks,
    eligible_pgy, forbidden_pgy, is_elective,
    rotation_category, shift_type, is_clinic, is_floor,
    pgy_block_limits, day_rotation_code,
    duty_hours_per_week, status, display_order
) VALUES (
    {TENANT_ID}, {DEPARTMENT_ID}, 'TELEN', 'Telemetry Night',
    1, 3, 2,
    '[1, 2, 3]', NULL, false,
    'NIGHT', 'NIGHT', false, true,
    '{"pgy1": {"min": 1, "max": 2, "target": 1}, "pgy2": {"min": 1, "max": 1, "target": 1}, "pgy3": {"min": 1, "max": 1, "target": 1}}',
    'TELE',
    60, 'Active', 120
) ON CONFLICT (code) DO UPDATE SET
    eligible_pgy = EXCLUDED.eligible_pgy,
    rotation_category = EXCLUDED.rotation_category,
    shift_type = EXCLUDED.shift_type,
    is_floor = EXCLUDED.is_floor,
    pgy_block_limits = EXCLUDED.pgy_block_limits,
    day_rotation_code = EXCLUDED.day_rotation_code,
    display_order = EXCLUDED.display_order;

-- TELE3N (Telemetry 3 Night) - PGY2 only
INSERT INTO {SCHEMA}.rotations (
    tenant_id, department_id, code, name,
    min_capacity, max_capacity, duration_weeks,
    eligible_pgy, forbidden_pgy, is_elective,
    rotation_category, shift_type, is_clinic, is_floor,
    pgy_block_limits, day_rotation_code,
    duty_hours_per_week, status, display_order
) VALUES (
    {TENANT_ID}, {DEPARTMENT_ID}, 'TELE3N', 'Telemetry 3 Night',
    1, 2, 2,
    '[2]', '[1, 3]', false,
    'NIGHT', 'NIGHT', false, true,
    '{"pgy2": {"min": 1, "max": 1, "target": 1}}',
    'TELE3',
    60, 'Active', 130
) ON CONFLICT (code) DO UPDATE SET
    eligible_pgy = EXCLUDED.eligible_pgy,
    forbidden_pgy = EXCLUDED.forbidden_pgy,
    rotation_category = EXCLUDED.rotation_category,
    shift_type = EXCLUDED.shift_type,
    is_floor = EXCLUDED.is_floor,
    pgy_block_limits = EXCLUDED.pgy_block_limits,
    day_rotation_code = EXCLUDED.day_rotation_code,
    display_order = EXCLUDED.display_order;

-- HOSPN (Hospitalist Night) - PGY3 only
INSERT INTO {SCHEMA}.rotations (
    tenant_id, department_id, code, name,
    min_capacity, max_capacity, duration_weeks,
    eligible_pgy, forbidden_pgy, is_elective,
    rotation_category, shift_type, is_clinic, is_floor,
    pgy_block_limits, day_rotation_code,
    duty_hours_per_week, status, display_order
) VALUES (
    {TENANT_ID}, {DEPARTMENT_ID}, 'HOSPN', 'Hospitalist Night',
    1, 3, 2,
    '[3]', '[1, 2]', false,
    'NIGHT', 'NIGHT', false, true,
    '{"pgy3": {"min": 1, "max": 2, "target": 1}}',
    'HOSP',
    60, 'Active', 140
) ON CONFLICT (code) DO UPDATE SET
    eligible_pgy = EXCLUDED.eligible_pgy,
    forbidden_pgy = EXCLUDED.forbidden_pgy,
    rotation_category = EXCLUDED.rotation_category,
    shift_type = EXCLUDED.shift_type,
    is_floor = EXCLUDED.is_floor,
    pgy_block_limits = EXCLUDED.pgy_block_limits,
    day_rotation_code = EXCLUDED.day_rotation_code,
    display_order = EXCLUDED.display_order;

-- ICUN (ICU Night) - PGY2, PGY3 only (PGY1 forbidden)
INSERT INTO {SCHEMA}.rotations (
    tenant_id, department_id, code, name,
    min_capacity, max_capacity, duration_weeks,
    eligible_pgy, forbidden_pgy, is_elective,
    rotation_category, shift_type, is_clinic, is_floor,
    pgy_block_limits, day_rotation_code,
    duty_hours_per_week, status, display_order
) VALUES (
    {TENANT_ID}, {DEPARTMENT_ID}, 'ICUN', 'ICU Night',
    1, 2, 2,
    '[2, 3]', '[1]', false,
    'NIGHT', 'NIGHT', false, true,
    '{"pgy2": {"min": 1, "max": 1, "target": 1}, "pgy3": {"min": 1, "max": 1, "target": 1}}',
    'ICU',
    70, 'Active', 150
) ON CONFLICT (code) DO UPDATE SET
    eligible_pgy = EXCLUDED.eligible_pgy,
    forbidden_pgy = EXCLUDED.forbidden_pgy,
    rotation_category = EXCLUDED.rotation_category,
    shift_type = EXCLUDED.shift_type,
    is_floor = EXCLUDED.is_floor,
    pgy_block_limits = EXCLUDED.pgy_block_limits,
    day_rotation_code = EXCLUDED.day_rotation_code,
    display_order = EXCLUDED.display_order;

-- =====================================================
-- MANDATORY ROTATIONS WITH FIXED BLOCKS
-- =====================================================

-- CCU (Coronary Care Unit) - Mandatory Block 1 for PGY2, PGY3
INSERT INTO {SCHEMA}.rotations (
    tenant_id, department_id, code, name,
    min_capacity, max_capacity, duration_weeks,
    eligible_pgy, forbidden_pgy, is_elective,
    rotation_category, shift_type, is_clinic, is_floor,
    is_mandatory, mandatory_block, mandatory_pgy,
    pgy_block_limits,
    duty_hours_per_week, status, display_order
) VALUES (
    {TENANT_ID}, {DEPARTMENT_ID}, 'CCU', 'Coronary Care Unit',
    2, 4, 2,
    '[2, 3]', '[1]', false,
    'INPATIENT', 'DAY', false, true,
    true, 1, '[2, 3]',
    '{"pgy2": {"min": 1, "max": 1, "target": 1}, "pgy3": {"min": 1, "max": 1, "target": 1}}',
    70, 'Active', 200
) ON CONFLICT (code) DO UPDATE SET
    eligible_pgy = EXCLUDED.eligible_pgy,
    forbidden_pgy = EXCLUDED.forbidden_pgy,
    rotation_category = EXCLUDED.rotation_category,
    is_mandatory = EXCLUDED.is_mandatory,
    mandatory_block = EXCLUDED.mandatory_block,
    mandatory_pgy = EXCLUDED.mandatory_pgy,
    pgy_block_limits = EXCLUDED.pgy_block_limits,
    display_order = EXCLUDED.display_order;

-- ONC (Oncology) - Mandatory Block 4 for PGY2
INSERT INTO {SCHEMA}.rotations (
    tenant_id, department_id, code, name,
    min_capacity, max_capacity, duration_weeks,
    eligible_pgy, forbidden_pgy, is_elective,
    rotation_category, shift_type, is_clinic, is_floor,
    is_mandatory, mandatory_block, mandatory_pgy,
    pgy_block_limits,
    duty_hours_per_week, status, display_order
) VALUES (
    {TENANT_ID}, {DEPARTMENT_ID}, 'ONC', 'Oncology',
    1, 3, 2,
    '[2]', '[1, 3]', false,
    'INPATIENT', 'DAY', false, false,
    true, 4, '[2]',
    '{"pgy2": {"min": 1, "max": 1, "target": 1}}',
    50, 'Active', 210
) ON CONFLICT (code) DO UPDATE SET
    eligible_pgy = EXCLUDED.eligible_pgy,
    forbidden_pgy = EXCLUDED.forbidden_pgy,
    rotation_category = EXCLUDED.rotation_category,
    is_mandatory = EXCLUDED.is_mandatory,
    mandatory_block = EXCLUDED.mandatory_block,
    mandatory_pgy = EXCLUDED.mandatory_pgy,
    pgy_block_limits = EXCLUDED.pgy_block_limits,
    display_order = EXCLUDED.display_order;

-- ED (Emergency Department) - PGY3 only, requires 2 PGY3 paired
INSERT INTO {SCHEMA}.rotations (
    tenant_id, department_id, code, name,
    min_capacity, max_capacity, duration_weeks,
    eligible_pgy, forbidden_pgy, is_elective,
    rotation_category, shift_type, is_clinic, is_floor,
    is_mandatory, mandatory_pgy,
    requires_pairing, pairing_count, pairing_pgy,
    pgy_block_limits,
    duty_hours_per_week, status, display_order
) VALUES (
    {TENANT_ID}, {DEPARTMENT_ID}, 'ED', 'Emergency Department',
    2, 2, 2,
    '[3]', '[1, 2]', false,
    'INPATIENT', 'DAY', false, false,
    true, '[3]',
    true, 2, '[3]',
    '{"pgy3": {"min": 2, "max": 2, "target": 2}}',
    60, 'Active', 220
) ON CONFLICT (code) DO UPDATE SET
    eligible_pgy = EXCLUDED.eligible_pgy,
    forbidden_pgy = EXCLUDED.forbidden_pgy,
    rotation_category = EXCLUDED.rotation_category,
    is_mandatory = EXCLUDED.is_mandatory,
    mandatory_pgy = EXCLUDED.mandatory_pgy,
    requires_pairing = EXCLUDED.requires_pairing,
    pairing_count = EXCLUDED.pairing_count,
    pairing_pgy = EXCLUDED.pairing_pgy,
    pgy_block_limits = EXCLUDED.pgy_block_limits,
    display_order = EXCLUDED.display_order;

-- MEDRHEUM (Med-Rheumatology) - Mandatory for PGY3
INSERT INTO {SCHEMA}.rotations (
    tenant_id, department_id, code, name,
    min_capacity, max_capacity, duration_weeks,
    eligible_pgy, forbidden_pgy, is_elective,
    rotation_category, shift_type, is_clinic, is_floor,
    is_mandatory, mandatory_pgy,
    pgy_block_limits,
    duty_hours_per_week, status, display_order
) VALUES (
    {TENANT_ID}, {DEPARTMENT_ID}, 'MEDRHEUM', 'Med-Rheumatology',
    1, 2, 2,
    '[3]', '[1, 2]', true,
    'ELECTIVE', 'DAY', false, false,
    true, '[3]',
    '{"pgy3": {"min": 1, "max": 1, "target": 1}}',
    50, 'Active', 230
) ON CONFLICT (code) DO UPDATE SET
    eligible_pgy = EXCLUDED.eligible_pgy,
    forbidden_pgy = EXCLUDED.forbidden_pgy,
    is_elective = EXCLUDED.is_elective,
    rotation_category = EXCLUDED.rotation_category,
    is_mandatory = EXCLUDED.is_mandatory,
    mandatory_pgy = EXCLUDED.mandatory_pgy,
    pgy_block_limits = EXCLUDED.pgy_block_limits,
    display_order = EXCLUDED.display_order;

-- =====================================================
-- MANDATORY ELECTIVES (Required for specific PGY)
-- =====================================================

-- OFFSITE - Mandatory elective for PGY2
INSERT INTO {SCHEMA}.rotations (
    tenant_id, department_id, code, name,
    min_capacity, max_capacity, duration_weeks,
    eligible_pgy, forbidden_pgy, is_elective,
    rotation_category, shift_type, is_clinic, is_floor,
    is_mandatory, mandatory_pgy,
    pgy_block_limits,
    duty_hours_per_week, status, display_order
) VALUES (
    {TENANT_ID}, {DEPARTMENT_ID}, 'OFFSITE', 'Offsite Elective',
    0, 3, 2,
    '[2]', '[1, 3]', true,
    'ELECTIVE', 'DAY', false, false,
    true, '[2]',
    '{"pgy2": {"min": 1, "max": 1, "target": 1}}',
    40, 'Active', 300
) ON CONFLICT (code) DO UPDATE SET
    eligible_pgy = EXCLUDED.eligible_pgy,
    forbidden_pgy = EXCLUDED.forbidden_pgy,
    is_elective = EXCLUDED.is_elective,
    rotation_category = EXCLUDED.rotation_category,
    is_mandatory = EXCLUDED.is_mandatory,
    mandatory_pgy = EXCLUDED.mandatory_pgy,
    pgy_block_limits = EXCLUDED.pgy_block_limits,
    display_order = EXCLUDED.display_order;

-- CCM (Critical Care Medicine) - Mandatory elective for PGY2, exclusive
INSERT INTO {SCHEMA}.rotations (
    tenant_id, department_id, code, name,
    min_capacity, max_capacity, duration_weeks,
    eligible_pgy, forbidden_pgy, is_elective,
    rotation_category, shift_type, is_clinic, is_floor,
    is_mandatory, mandatory_pgy, exclusive_rule,
    pgy_block_limits,
    duty_hours_per_week, status, display_order
) VALUES (
    {TENANT_ID}, {DEPARTMENT_ID}, 'CCM', 'Critical Care Medicine',
    0, 1, 2,
    '[2]', '[1, 3]', true,
    'ELECTIVE', 'DAY', false, false,
    true, '[2]', 'EXCLUSIVE',
    '{"pgy2": {"min": 1, "max": 1, "target": 1}}',
    50, 'Active', 310
) ON CONFLICT (code) DO UPDATE SET
    eligible_pgy = EXCLUDED.eligible_pgy,
    forbidden_pgy = EXCLUDED.forbidden_pgy,
    is_elective = EXCLUDED.is_elective,
    rotation_category = EXCLUDED.rotation_category,
    is_mandatory = EXCLUDED.is_mandatory,
    mandatory_pgy = EXCLUDED.mandatory_pgy,
    exclusive_rule = EXCLUDED.exclusive_rule,
    pgy_block_limits = EXCLUDED.pgy_block_limits,
    display_order = EXCLUDED.display_order;

-- =====================================================
-- GENERAL ELECTIVES (All PGY eligible)
-- =====================================================

-- ID (Infectious Disease)
INSERT INTO {SCHEMA}.rotations (
    tenant_id, department_id, code, name,
    min_capacity, max_capacity, duration_weeks,
    eligible_pgy, is_elective,
    rotation_category, shift_type, is_clinic, is_floor,
    requires_weekend_coverage,
    duty_hours_per_week, status, display_order
) VALUES (
    {TENANT_ID}, {DEPARTMENT_ID}, 'ID', 'Infectious Disease',
    0, 2, 2,
    '[1, 2, 3]', true,
    'ELECTIVE', 'DAY', false, false,
    true,
    40, 'Active', 400
) ON CONFLICT (code) DO UPDATE SET
    eligible_pgy = EXCLUDED.eligible_pgy,
    is_elective = EXCLUDED.is_elective,
    rotation_category = EXCLUDED.rotation_category,
    requires_weekend_coverage = EXCLUDED.requires_weekend_coverage,
    display_order = EXCLUDED.display_order;

-- PULM (Pulmonology)
INSERT INTO {SCHEMA}.rotations (
    tenant_id, department_id, code, name,
    min_capacity, max_capacity, duration_weeks,
    eligible_pgy, is_elective,
    rotation_category, shift_type, is_clinic, is_floor,
    requires_weekend_coverage,
    duty_hours_per_week, status, display_order
) VALUES (
    {TENANT_ID}, {DEPARTMENT_ID}, 'PULM', 'Pulmonology',
    0, 2, 2,
    '[1, 2, 3]', true,
    'ELECTIVE', 'DAY', false, false,
    true,
    40, 'Active', 410
) ON CONFLICT (code) DO UPDATE SET
    eligible_pgy = EXCLUDED.eligible_pgy,
    is_elective = EXCLUDED.is_elective,
    rotation_category = EXCLUDED.rotation_category,
    requires_weekend_coverage = EXCLUDED.requires_weekend_coverage,
    display_order = EXCLUDED.display_order;

-- CARDS (Cardiology)
INSERT INTO {SCHEMA}.rotations (
    tenant_id, department_id, code, name,
    min_capacity, max_capacity, duration_weeks,
    eligible_pgy, is_elective,
    rotation_category, shift_type, is_clinic, is_floor,
    duty_hours_per_week, status, display_order
) VALUES (
    {TENANT_ID}, {DEPARTMENT_ID}, 'CARDS', 'Cardiology',
    0, 2, 2,
    '[1, 2, 3]', true,
    'ELECTIVE', 'DAY', false, false,
    40, 'Active', 420
) ON CONFLICT (code) DO UPDATE SET
    eligible_pgy = EXCLUDED.eligible_pgy,
    is_elective = EXCLUDED.is_elective,
    rotation_category = EXCLUDED.rotation_category,
    display_order = EXCLUDED.display_order;

-- GI (Gastroenterology)
INSERT INTO {SCHEMA}.rotations (
    tenant_id, department_id, code, name,
    min_capacity, max_capacity, duration_weeks,
    eligible_pgy, is_elective,
    rotation_category, shift_type, is_clinic, is_floor,
    duty_hours_per_week, status, display_order
) VALUES (
    {TENANT_ID}, {DEPARTMENT_ID}, 'GI', 'Gastroenterology',
    0, 2, 2,
    '[1, 2, 3]', true,
    'ELECTIVE', 'DAY', false, false,
    40, 'Active', 430
) ON CONFLICT (code) DO UPDATE SET
    eligible_pgy = EXCLUDED.eligible_pgy,
    is_elective = EXCLUDED.is_elective,
    rotation_category = EXCLUDED.rotation_category,
    display_order = EXCLUDED.display_order;

-- ENDO (Endocrinology)
INSERT INTO {SCHEMA}.rotations (
    tenant_id, department_id, code, name,
    min_capacity, max_capacity, duration_weeks,
    eligible_pgy, is_elective,
    rotation_category, shift_type, is_clinic, is_floor,
    duty_hours_per_week, status, display_order
) VALUES (
    {TENANT_ID}, {DEPARTMENT_ID}, 'ENDO', 'Endocrinology',
    0, 2, 2,
    '[1, 2, 3]', true,
    'ELECTIVE', 'DAY', false, false,
    40, 'Active', 440
) ON CONFLICT (code) DO UPDATE SET
    eligible_pgy = EXCLUDED.eligible_pgy,
    is_elective = EXCLUDED.is_elective,
    rotation_category = EXCLUDED.rotation_category,
    display_order = EXCLUDED.display_order;

-- NEURO (Neurology)
INSERT INTO {SCHEMA}.rotations (
    tenant_id, department_id, code, name,
    min_capacity, max_capacity, duration_weeks,
    eligible_pgy, is_elective,
    rotation_category, shift_type, is_clinic, is_floor,
    duty_hours_per_week, status, display_order
) VALUES (
    {TENANT_ID}, {DEPARTMENT_ID}, 'NEURO', 'Neurology',
    0, 2, 2,
    '[1, 2, 3]', true,
    'ELECTIVE', 'DAY', false, false,
    40, 'Active', 450
) ON CONFLICT (code) DO UPDATE SET
    eligible_pgy = EXCLUDED.eligible_pgy,
    is_elective = EXCLUDED.is_elective,
    rotation_category = EXCLUDED.rotation_category,
    display_order = EXCLUDED.display_order;

-- RENAL (Nephrology)
INSERT INTO {SCHEMA}.rotations (
    tenant_id, department_id, code, name,
    min_capacity, max_capacity, duration_weeks,
    eligible_pgy, is_elective,
    rotation_category, shift_type, is_clinic, is_floor,
    duty_hours_per_week, status, display_order
) VALUES (
    {TENANT_ID}, {DEPARTMENT_ID}, 'RENAL', 'Nephrology',
    0, 2, 2,
    '[1, 2, 3]', true,
    'ELECTIVE', 'DAY', false, false,
    40, 'Active', 460
) ON CONFLICT (code) DO UPDATE SET
    eligible_pgy = EXCLUDED.eligible_pgy,
    is_elective = EXCLUDED.is_elective,
    rotation_category = EXCLUDED.rotation_category,
    display_order = EXCLUDED.display_order;

-- HO (Hematology/Oncology)
INSERT INTO {SCHEMA}.rotations (
    tenant_id, department_id, code, name,
    min_capacity, max_capacity, duration_weeks,
    eligible_pgy, is_elective,
    rotation_category, shift_type, is_clinic, is_floor,
    duty_hours_per_week, status, display_order
) VALUES (
    {TENANT_ID}, {DEPARTMENT_ID}, 'HO', 'Hematology/Oncology',
    0, 2, 2,
    '[1, 2, 3]', true,
    'ELECTIVE', 'DAY', false, false,
    40, 'Active', 470
) ON CONFLICT (code) DO UPDATE SET
    eligible_pgy = EXCLUDED.eligible_pgy,
    is_elective = EXCLUDED.is_elective,
    rotation_category = EXCLUDED.rotation_category,
    display_order = EXCLUDED.display_order;

-- =====================================================
-- JEOPARDY
-- =====================================================

INSERT INTO {SCHEMA}.rotations (
    tenant_id, department_id, code, name,
    min_capacity, max_capacity, duration_weeks,
    eligible_pgy, is_elective,
    rotation_category, shift_type, is_clinic, is_floor,
    pgy_block_limits,
    duty_hours_per_week, status, display_order
) VALUES (
    {TENANT_ID}, {DEPARTMENT_ID}, 'JEOP', 'Jeopardy',
    3, 6, 2,
    '[1, 2, 3]', false,
    'JEOPARDY', 'DAY', false, false,
    '{"pgy1": {"min": 2, "max": 2, "target": 2}, "pgy2": {"min": 2, "max": 2, "target": 2}, "pgy3": {"min": 2, "max": 2, "target": 2}}',
    40, 'Active', 500
) ON CONFLICT (code) DO UPDATE SET
    eligible_pgy = EXCLUDED.eligible_pgy,
    rotation_category = EXCLUDED.rotation_category,
    pgy_block_limits = EXCLUDED.pgy_block_limits,
    display_order = EXCLUDED.display_order;

-- =====================================================
-- CLINIC / OUTPATIENT (Cohort-wide)
-- =====================================================

INSERT INTO {SCHEMA}.rotations (
    tenant_id, department_id, code, name,
    min_capacity, max_capacity, duration_weeks,
    eligible_pgy, is_elective,
    rotation_category, shift_type, is_clinic, is_floor,
    duty_hours_per_week, status, display_order
) VALUES (
    {TENANT_ID}, {DEPARTMENT_ID}, 'CLINIC', 'Clinic',
    5, 25, 2,
    '[1, 2, 3]', false,
    'CLINIC', 'DAY', true, false,
    40, 'Active', 600
) ON CONFLICT (code) DO UPDATE SET
    eligible_pgy = EXCLUDED.eligible_pgy,
    rotation_category = EXCLUDED.rotation_category,
    is_clinic = EXCLUDED.is_clinic,
    display_order = EXCLUDED.display_order;

-- =====================================================
-- VACATION
-- =====================================================

INSERT INTO {SCHEMA}.rotations (
    tenant_id, department_id, code, name,
    min_capacity, max_capacity, duration_weeks,
    eligible_pgy, is_elective,
    rotation_category, shift_type, is_clinic, is_floor,
    pgy_block_limits,
    duty_hours_per_week, status, display_order
) VALUES (
    {TENANT_ID}, {DEPARTMENT_ID}, 'VAC', 'Vacation',
    0, 15, 2,
    '[1, 2, 3]', false,
    'VACATION', 'DAY', false, false,
    '{"pgy1": {"min": 2, "max": 2, "target": 2}, "pgy2": {"min": 2, "max": 2, "target": 2}, "pgy3": {"min": 2, "max": 2, "target": 2}}',
    0, 'Active', 700
) ON CONFLICT (code) DO UPDATE SET
    eligible_pgy = EXCLUDED.eligible_pgy,
    rotation_category = EXCLUDED.rotation_category,
    pgy_block_limits = EXCLUDED.pgy_block_limits,
    display_order = EXCLUDED.display_order;

-- =====================================================
-- CHIEF RESIDENT SPECIFIC
-- =====================================================

-- TTC (Transition to Chief) - PGY3 Chiefs only
INSERT INTO {SCHEMA}.rotations (
    tenant_id, department_id, code, name,
    min_capacity, max_capacity, duration_weeks,
    eligible_pgy, forbidden_pgy, is_elective,
    rotation_category, shift_type, is_clinic, is_floor,
    is_mandatory, mandatory_pgy,
    pgy_block_limits,
    duty_hours_per_week, status, display_order
) VALUES (
    {TENANT_ID}, {DEPARTMENT_ID}, 'TTC', 'Transition to Chief',
    0, 4, 2,
    '[3]', '[1, 2]', false,
    'INPATIENT', 'DAY', false, false,
    true, '[3]',
    '{"pgy3": {"min": 2, "max": 2, "target": 2}}',
    40, 'Active', 800
) ON CONFLICT (code) DO UPDATE SET
    eligible_pgy = EXCLUDED.eligible_pgy,
    forbidden_pgy = EXCLUDED.forbidden_pgy,
    rotation_category = EXCLUDED.rotation_category,
    is_mandatory = EXCLUDED.is_mandatory,
    mandatory_pgy = EXCLUDED.mandatory_pgy,
    pgy_block_limits = EXCLUDED.pgy_block_limits,
    display_order = EXCLUDED.display_order;

-- CMR (Chief Medical Resident)
INSERT INTO {SCHEMA}.rotations (
    tenant_id, department_id, code, name,
    min_capacity, max_capacity, duration_weeks,
    eligible_pgy, forbidden_pgy, is_elective,
    rotation_category, shift_type, is_clinic, is_floor,
    duty_hours_per_week, status, display_order
) VALUES (
    {TENANT_ID}, {DEPARTMENT_ID}, 'CMR', 'Chief Medical Resident',
    0, 4, 2,
    '[3]', '[1, 2]', false,
    'INPATIENT', 'DAY', false, false,
    40, 'Active', 810
) ON CONFLICT (code) DO UPDATE SET
    eligible_pgy = EXCLUDED.eligible_pgy,
    forbidden_pgy = EXCLUDED.forbidden_pgy,
    rotation_category = EXCLUDED.rotation_category,
    display_order = EXCLUDED.display_order;

-- =====================================================
-- VERIFICATION QUERY (Run after seeding)
-- =====================================================
/*
SELECT 
    code, 
    name, 
    rotation_category,
    shift_type,
    eligible_pgy,
    forbidden_pgy,
    is_mandatory,
    mandatory_block,
    mandatory_pgy,
    requires_pairing,
    pairing_count,
    pgy_block_limits,
    display_order
FROM {SCHEMA}.rotations 
WHERE tenant_id = {TENANT_ID} AND department_id = {DEPARTMENT_ID}
ORDER BY display_order, code;
*/

-- =====================================================
-- SUMMARY
-- =====================================================
/*
Total Rotations: 26
- Floor Day: 6 (GMF, TELE, TELE3, GERI, HOSP, ICU)
- Floor Night: 5 (GMFN, TELEN, TELE3N, HOSPN, ICUN)
- Mandatory: 4 (CCU, ONC, ED, MEDRHEUM)
- Mandatory Electives: 2 (OFFSITE, CCM)
- General Electives: 8 (ID, PULM, CARDS, GI, ENDO, NEURO, RENAL, HO)
- Jeopardy: 1 (JEOP)
- Clinic: 1 (CLINIC)
- Vacation: 1 (VAC)
- Chief: 2 (TTC, CMR)
*/

