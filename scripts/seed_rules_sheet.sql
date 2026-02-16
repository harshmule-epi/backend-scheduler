-- Seed additional scheduling rules aligned with sheet requirements
-- Scope: tenant_1 / department_1
-- Run with:  SET search_path TO tenant_1, core, public;
-- Safely insert only if the rule_code does not already exist for this tenant/department.

INSERT INTO rules (
    tenant_id, department_id, rule_code, rule_type,
    description, severity, parameters, active, created_at
)
SELECT 1, 1, v.rule_code, v.rule_type, v.description, v.severity, v.parameters, true, CURRENT_TIMESTAMP
FROM (
    VALUES
    -- Weekend coverage patterns
    ('R101', 'Hard', 'Weekend coverage/offs patterns by rotation', 'Major',
     '{"applies_to":["CLINIC","HOSPN","ICUN","GMFN","T3NIGHTS"],"notes":"Clinic weekend staffing rules; ICU night weekends off; GMFN/T3NIGHTS weekends off covered by clinic; HOSPN weekends covered by clinic PGY-3"}'::jsonb)

    -- One day off per week (soft)
  , ('R102', 'Soft', 'One day off per week per resident (approximation)', 'Minor',
     '{"target_days_off_per_week":1,"rotations":["GMF","TELE","TELE3","ICU","ICUN","HOSP","HOSPN","CLINIC","GMFN","T3NIGHTS"]}'::jsonb)

    -- Long call cadence (soft approximation)
  , ('R103', 'Soft', 'Long-call cadence by role (upper q3, intern q4) where specified', 'Minor',
     '{"rotations":["GMF","TELE","TELE3"],"upper_q3":true,"intern_q4":true,"weekend_always_long_upper":true}'::jsonb)

    -- Vacation placement rules
  , ('R104', 'Hard', 'Vacation placement: 2x2 weeks non-consecutive, one in first half, one in second half; not during clinic; generally not July', 'Major',
     '{"blocks_per_resident":2,"block_length_weeks":2,"non_consecutive":true,"first_half":1,"second_half":1,"disallow_in_clinic":true,"discourage_july":true,"first_half_blocks":[2,3,4,5,6,7,8,9,10,11,12,13],"second_half_blocks":[14,15,16,17,18,19,20,21,22,23,24,25,26]}'::jsonb)
    
    -- Cohort-based clinic assignment (6+2 pattern)
  , ('R108', 'Hard', 'Cohort-based clinic assignment: entire cohort goes together every 6 weeks (6+2 pattern)', 'Critical',
     '{"cohort_based":true,"pattern_6_plus_2":true,"clinic_blocks":[2,5,8,11,14,17,20,23,26],"duration_weeks":2,"disallow_vacation":true,"cohort_sizes":{"A":19,"B":19,"C":19,"D":20}}'::jsonb)
    
    -- Night shift distribution requirements
  , ('R109', 'Hard', 'Night shift distribution: PGY-specific requirements, balanced across residents', 'Major',
     '{"pgy1_nights":3,"pgy1_night_types":["GMFN","TELEN"],"pgy2_nights":3,"pgy2_night_types":["TELEN","T3NIGHTS","ICUN"],"pgy3_nights":2,"pgy3_night_types":["HOSPN","TELEN"],"no_consecutive":true}'::jsonb)
    
    -- Jeopardy combination with electives
  , ('R110', 'Hard', 'Jeopardy must be combined with elective/consult rotation', 'Major',
     '{"requires_elective_combination":true,"jeopardy_elective_format":"JEOP/{ELECTIVE}","allowed_electives":["ID","RENAL","CARDS","GI","PULM","HO","ENDO","NEURO"]}'::jsonb)

    -- Jeopardy staffing/rest
  , ('R105', 'Hard', 'Jeopardy coverage: min seniors+interns; rest after night; max 16h continuous', 'Critical',
     '{"rotation_code":"JEOP","min_seniors":3,"min_interns":2,"max_continuous_hours":16,"rest_after_night":true}'::jsonb)

    -- PGY exclusivity enforcement
  , ('R106', 'Hard', 'PGY exclusivity for specific rotations (e.g., HOSPN PGY-3, CCM PGY-2)', 'Critical',
     '{"pgy_map":{"HOSPN":[3],"HOSP":[3],"ED":[3],"CCM":[2],"MEDRHEUM":[3],"ICUN":[2,3],"ICU":[1,2,3],"ICUD":[1,2,3],"GMFN":[1,2],"T3NIGHTS":[2],"ONCOLOGY":[2],"OFFSITE":[2,3]}}'::jsonb)

    -- Offsite / single-slot electives
  , ('R107', 'Hard', 'Offsite / single-slot electives capacity limits', 'Major',
     '{"single_slot":["ONCOLOGY","OFFSITE"],"max_per_block":1}'::jsonb)
) AS v(rule_code, rule_type, description, severity, parameters)
WHERE NOT EXISTS (
    SELECT 1 FROM rules r
    WHERE r.tenant_id = 1 AND r.department_id = 1 AND r.rule_code = v.rule_code
);

-- Optional verification
-- SELECT rule_code, description, parameters FROM rules WHERE tenant_id=1 AND department_id=1 AND rule_code IN ('R101','R102','R103','R104','R105','R106','R107');

