-- Update rotation rule mappings for sheet-aligned rules (tenant_1 / department_1)
-- Run with: SET search_path TO tenant_1, core, public;

SET search_path TO tenant_1, core, public;

-- Helper: upsert rules array
-- This script overwrites the rules JSON for listed rotations to the intended set.

-- ICU day / night variants
UPDATE rotations SET rules = '{"rule_codes":["R001","R002","R102","R106"]}'::jsonb
WHERE tenant_id=1 AND department_id=1 AND code IN ('ICU','ICUD','ICUN');

-- Night rotations (hospital / tele / gmfn / t3nights)
UPDATE rotations SET rules = '{"rule_codes":["R001","R009","R101","R102","R106"]}'::jsonb
WHERE tenant_id=1 AND department_id=1 AND code IN ('HOSPN','TELEN','GMFN','T3NIGHTS');

-- Clinic
UPDATE rotations SET rules = '{"rule_codes":["R009","R101","R102","R104"]}'::jsonb
WHERE tenant_id=1 AND department_id=1 AND code IN ('CLINIC');

-- Telemetry day teams
UPDATE rotations SET rules = '{"rule_codes":["R009","R102","R103"]}'::jsonb
WHERE tenant_id=1 AND department_id=1 AND code IN ('TELE','TELE3');

-- GMF day
UPDATE rotations SET rules = '{"rule_codes":["R102","R103"]}'::jsonb
WHERE tenant_id=1 AND department_id=1 AND code IN ('GMF');

-- HOSP (day hospitalist) PGY-3 only
UPDATE rotations SET rules = '{"rule_codes":["R102","R106"]}'::jsonb
WHERE tenant_id=1 AND department_id=1 AND code IN ('HOSP');

-- JEOP
UPDATE rotations SET rules = '{"rule_codes":["R010","R105"]}'::jsonb
WHERE tenant_id=1 AND department_id=1 AND code IN ('JEOP');

-- Vacation
UPDATE rotations SET rules = '{"rule_codes":["R004","R104"]}'::jsonb
WHERE tenant_id=1 AND department_id=1 AND code IN ('VAC');

-- Subspecialty / electives with PGY exclusivity or weekend rules
UPDATE rotations SET rules = '{"rule_codes":["R106"]}'::jsonb
WHERE tenant_id=1 AND department_id=1 AND code IN ('HOSPN','HOSP','ED','CCM','MEDRHEUM','ICUN','ICU','ICUD','GMFN','T3NIGHTS','ONCOLOGY','OFFSITE');

-- Offsite / single-slot electives
UPDATE rotations SET rules = '{"rule_codes":["R106","R107"]}'::jsonb
WHERE tenant_id=1 AND department_id=1 AND code IN ('ONCOLOGY','OFFSITE');

-- GERI / RENAL / CARDS / GI / ID / PULM / ENDO / MEDRHEUM / NEURO / CCM / OFFSITE (ensure at least default set)
UPDATE rotations SET rules = COALESCE(rules,'{"rule_codes":[]}'::jsonb) WHERE tenant_id=1 AND department_id=1 AND code IN
('GERI','RENAL','CARDS','GI','ID','PULM','ENDO','MEDRHEUM','NEURO','CCM','OFFSITE');

-- Optional: verify
-- SELECT code, rules FROM rotations WHERE tenant_id=1 AND department_id=1 ORDER BY code;

