-- Seed rotations based on the scheduling sheet only (tenant_1 / department_1)
-- Run with search_path pointing to tenant_1

SET search_path TO tenant_1, core, public;

-- ICU (day) and ICU Night - Updated capacities based on manual schedule (min 5 total, teams of 2-3 seniors + 2-3 interns)
INSERT INTO rotations (tenant_id, department_id, code, name, min_capacity, max_capacity, duration_weeks, eligible_pgy, duty_hours_per_week, is_elective, requires_weekend_coverage, status, rules, min_required, max_allowed, created_at) VALUES
(1, 1, 'ICU',   'Intensive Care Unit',            5, 8, 4, '[1,2,3]'::jsonb, 80, false, true,  'Active', '{"rule_codes":["R001","R002","R102","R106"],"min_pgy3_per_block":1,"team_structure":"mixed"}'::jsonb, NULL, 3, CURRENT_TIMESTAMP),
(1, 1, 'ICUN',  'Intensive Care Unit - Night',    1, 2, 4, '[2,3]'::jsonb,   80, false, true,  'Active', '{"rule_codes":["R001","R002","R102","R106"],"team_size":2,"upper_levels_only":true}'::jsonb, NULL, 3, CURRENT_TIMESTAMP),
(1, 1, 'ICUD',  'ICU Day (alias ICU)',            5, 8, 4, '[1,2,3]'::jsonb, 80, false, true,  'Active', '{"rule_codes":["R001","R002","R102","R106"],"min_pgy3_per_block":1}'::jsonb, NULL, 3, CURRENT_TIMESTAMP);

-- Night rotations - Updated based on manual schedule patterns
INSERT INTO rotations (tenant_id, department_id, code, name, min_capacity, max_capacity, duration_weeks, eligible_pgy, duty_hours_per_week, is_elective, requires_weekend_coverage, status, rules, min_required, max_allowed, created_at) VALUES
(1, 1, 'HOSPN', 'Hospital Night Float',           1, 1, 4, '[3]'::jsonb,     80, false, true,  'Active', '{"rule_codes":["R001","R009","R101","R102","R106"],"pgy3_exclusive":true,"weekend_coverage":"clinic_pgy3"}'::jsonb, NULL, NULL, CURRENT_TIMESTAMP),
(1, 1, 'TELEN', 'Telemetry Night',                1, 2, 4, '[1,2,3]'::jsonb, 80, false, true,  'Active', '{"rule_codes":["R001","R009","R101","R102"],"team_structure":"1_pgy3_2_pgy1"}'::jsonb, NULL, NULL, CURRENT_TIMESTAMP),
(1, 1, 'GMFN',  'General Medicine Night Float',   3, 3, 4, '[1,2]'::jsonb,   80, false, true,  'Active', '{"rule_codes":["R001","R009","R101","R102","R106"],"team_structure":"1_pgy2_2_pgy1","weekend_coverage":"clinic"}'::jsonb, NULL, NULL, CURRENT_TIMESTAMP),
(1, 1, 'T3NIGHTS', 'Telemetry Nights T3',         1, 1, 4, '[2]'::jsonb,     80, false, true,  'Active', '{"rule_codes":["R001","R009","R101","R102","R106"],"pgy2_exclusive":true,"weekend_coverage":"clinic"}'::jsonb, NULL, NULL, CURRENT_TIMESTAMP);

-- Clinic / ambulatory - Updated for cohort-based assignment (6+2 pattern)
INSERT INTO rotations (tenant_id, department_id, code, name, min_capacity, max_capacity, duration_weeks, eligible_pgy, duty_hours_per_week, is_elective, requires_weekend_coverage, status, rules, min_required, max_allowed, created_at) VALUES
(1, 1, 'CLINIC', 'Ambulatory Clinic',             19, 20, 2, '[1,2,3]'::jsonb, 40, false, false, 'Active', '{"rule_codes":["R009","R101","R102","R104","R108"],"cohort_based":true,"pattern_6_plus_2":true,"cohort_sizes":{"A":19,"B":19,"C":19,"D":20},"weekend_staffing":{"first_weekend":4,"second_weekend":6}}'::jsonb, NULL, NULL, CURRENT_TIMESTAMP),
(1, 1, 'TELE',   'Telemetry',                     6, 6, 4, '[1,2,3]'::jsonb, 60, false, true,  'Active', '{"rule_codes":["R102","R103"],"team_structure":"2_teams_each_1_pgy2_2_pgy1"}'::jsonb, NULL, NULL, CURRENT_TIMESTAMP),
(1, 1, 'TELE3',  'Telemetry 3',                   2, 2, 4, '[1,2,3]'::jsonb, 60, false, true,  'Active', '{"rule_codes":["R102","R103"],"team_structure":"1_pgy3_1_pgy1"}'::jsonb, NULL, NULL, CURRENT_TIMESTAMP);

-- Wards / core - Updated for team-based structure
INSERT INTO rotations (tenant_id, department_id, code, name, min_capacity, max_capacity, duration_weeks, eligible_pgy, duty_hours_per_week, is_elective, requires_weekend_coverage, status, rules, min_required, max_allowed, created_at) VALUES
(1, 1, 'GMF',   'General Medicine Ward',          6, 6, 4, '[1,2,3]'::jsonb, 70, false, true,  'Active', '{"rule_codes":["R102","R103"],"team_structure":"2_teams_B_C_each_1_pgy2_2_pgy1","days_off_per_week":1}'::jsonb, NULL, NULL, CURRENT_TIMESTAMP),
(1, 1, 'HOSP',  'Hospitalist Day',                2, 2, 4, '[3]'::jsonb,     70, false, true,  'Active', '{"rule_codes":["R102","R106"],"pgy3_exclusive":true,"days_off_per_week":1,"shift_hours":12}'::jsonb, NULL, NULL, CURRENT_TIMESTAMP);

-- Jeopardy
INSERT INTO rotations (tenant_id, department_id, code, name, min_capacity, max_capacity, duration_weeks, eligible_pgy, duty_hours_per_week, is_elective, requires_weekend_coverage, status, rules, min_required, max_allowed, created_at) VALUES
(1, 1, 'JEOP',  'Jeopardy Coverage',              3, 5, 4, '[1,2,3]'::jsonb, 80, false, true,  'Active', '{"rule_codes":["R010"],"min_seniors":3,"min_interns":2}'::jsonb, NULL, NULL, CURRENT_TIMESTAMP);

-- Vacation
INSERT INTO rotations (tenant_id, department_id, code, name, min_capacity, max_capacity, duration_weeks, eligible_pgy, duty_hours_per_week, is_elective, requires_weekend_coverage, status, rules, min_required, max_allowed, created_at) VALUES
(1, 1, 'VAC',   'Vacation',                       0, 999,2, '[1,2,3]'::jsonb, 0,  false, false, 'Active', '{"rule_codes":["R004"],"min_gap_weeks":12}'::jsonb, NULL, NULL, CURRENT_TIMESTAMP);

-- Subspecialty / electives from sheet - Added missing rotations
INSERT INTO rotations (tenant_id, department_id, code, name, min_capacity, max_capacity, duration_weeks, eligible_pgy, duty_hours_per_week, is_elective, requires_weekend_coverage, status, rules, min_required, max_allowed, created_at) VALUES
(1, 1, 'GERI',     'Geriatrics',                  1, 3, 4, '[1]'::jsonb,     60, false, false, 'Active', '{"rule_codes":["R106"],"pgy1_exclusive":true,"weeks_per_pgy1":2}'::jsonb, NULL, NULL, CURRENT_TIMESTAMP),
(1, 1, 'RENAL',    'Renal',                       1, 3, 4, '[1,2,3]'::jsonb, 60, false, false, 'Active', NULL, NULL, NULL, CURRENT_TIMESTAMP),
(1, 1, 'CARDS',    'Cardiology',                  1, 4, 4, '[2,3]'::jsonb,   70, true,  false, 'Active', '{"rule_codes":["E001"],"min_pgy3_for_tele3_long_call":1}'::jsonb, NULL, NULL, CURRENT_TIMESTAMP),
(1, 1, 'GI',       'Gastroenterology',            1, 3, 4, '[1,2,3]'::jsonb, 60, false, false, 'Active', NULL, NULL, NULL, CURRENT_TIMESTAMP),
(1, 1, 'ID',       'Infectious Disease',          1, 2, 4, '[2,3]'::jsonb,   50, true,  true,  'Active', '{"rule_codes":["E001","E002"],"requires_weekend_coverage":true}'::jsonb, NULL, NULL, CURRENT_TIMESTAMP),
(1, 1, 'PULM',     'Pulmonary Medicine',          1, 2, 4, '[2,3]'::jsonb,   50, true,  true,  'Active', '{"rule_codes":["E001","E002"],"requires_weekend_coverage":true}'::jsonb, NULL, NULL, CURRENT_TIMESTAMP),
(1, 1, 'ENDO',     'Endocrinology',               0, 2, 4, '[2,3]'::jsonb,   50, true,  false, 'Active', '{"rule_codes":["E001"]}'::jsonb, NULL, NULL, CURRENT_TIMESTAMP),
(1, 1, 'MEDRHEUM', 'Medicine Rheumatology',       1, 1, 4, '[3]'::jsonb,     50, true,  false, 'Active', '{"rule_codes":["E001","R106"],"pgy3_exclusive":true}'::jsonb, NULL, NULL, CURRENT_TIMESTAMP),
(1, 1, 'NEURO',    'Neurology',                   0, 2, 4, '[2,3]'::jsonb,   60, true,  false, 'Active', '{"rule_codes":["E001"]}'::jsonb, NULL, NULL, CURRENT_TIMESTAMP),
(1, 1, 'CCM',      'Critical Care Medicine',      1, 1, 4, '[2]'::jsonb,     80, true,  false, 'Active', '{"rule_codes":["E001","E003","R106"],"pgy2_exclusive":true,"max_residents_per_block":1,"covers_icu_24h_saturday":true}'::jsonb, NULL, NULL, CURRENT_TIMESTAMP),
(1, 1, 'CCU',      'Coronary Care Unit',          1, 3, 4, '[2,3]'::jsonb,   70, false, false, 'Active', '{"rule_codes":["R106"],"campus":"Weiler","schedule_by_cardiology_fellow":true}'::jsonb, NULL, NULL, CURRENT_TIMESTAMP),
(1, 1, 'ONCOLOGY', 'Oncology',                    1, 1, 2, '[2]'::jsonb,     60, false, false, 'Active', '{"rule_codes":["R106","R107"],"pgy2_exclusive":true,"campus":"Moses","starts_block_4":true}'::jsonb, NULL, NULL, CURRENT_TIMESTAMP),
(1, 1, 'ED',       'Emergency Department',        2, 2, 2, '[3]'::jsonb,     80, false, true,  'Active', '{"rule_codes":["R106"],"pgy3_exclusive":true,"blocks_per_year":2,"non_consecutive":true,"shifts_per_14_days":9,"shift_hours":12}'::jsonb, NULL, NULL, CURRENT_TIMESTAMP),
(1, 1, 'TTC',      'Transition to Chief',         2, 2, 4, '[3]'::jsonb,     40, false, false, 'Active', '{"rule_codes":["R106"],"pgy3_chief_only":true,"total_weeks":4,"split_blocks":true}'::jsonb, NULL, NULL, CURRENT_TIMESTAMP),
(1, 1, 'EMU',      'Educational Make-up',         0, 5, 2, '[1,2,3]'::jsonb, 40, false, false, 'Active', '{"rule_codes":[],"assignment_pool":true,"only_during_electives_or_clinic_weekend_off":true,"month_advance_notice":true}'::jsonb, NULL, NULL, CURRENT_TIMESTAMP),
(1, 1, 'OFFSITE',  'Offsite',                     1, 1, 4, '[2]'::jsonb,     60, true,  false, 'Active', '{"rule_codes":["R106","R107"],"pgy2_exclusive":true,"max_per_block":1,"any_campus":true}'::jsonb, NULL, NULL, CURRENT_TIMESTAMP);

-- Clean up: inactivate anything not in the sheet list
UPDATE rotations
SET status = 'Inactive'
WHERE tenant_id = 1 AND department_id = 1
  AND code NOT IN (
    'ICU','ICUN','ICUD',
    'HOSPN','TELEN','GMFN','T3NIGHTS',
    'CLINIC','TELE','TELE3',
    'GMF','HOSP','JEOP','VAC',
    'GERI','RENAL','CARDS','GI','ID','PULM','ENDO','MEDRHEUM','NEURO','CCM','CCU','ONCOLOGY','ED','TTC','EMU','OFFSITE'
  );

