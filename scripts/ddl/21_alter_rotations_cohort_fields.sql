-- =====================================================
-- DDL Script: ALTER tenant_X.rotations
-- Add new fields for cohort-based scheduling
-- =====================================================
-- Note: This script should be executed in the tenant schema context
-- Replace {SCHEMA} with the actual tenant schema name (e.g., tenant_1)

-- Add rotation classification fields
ALTER TABLE {SCHEMA}.rotations 
ADD COLUMN IF NOT EXISTS rotation_category VARCHAR(20) DEFAULT 'INPATIENT';

ALTER TABLE {SCHEMA}.rotations 
ADD COLUMN IF NOT EXISTS shift_type VARCHAR(10) DEFAULT 'DAY';

ALTER TABLE {SCHEMA}.rotations 
ADD COLUMN IF NOT EXISTS is_clinic BOOLEAN DEFAULT false;

ALTER TABLE {SCHEMA}.rotations 
ADD COLUMN IF NOT EXISTS is_floor BOOLEAN DEFAULT false;

-- Add PGY-specific block limits
ALTER TABLE {SCHEMA}.rotations 
ADD COLUMN IF NOT EXISTS pgy_block_limits JSONB;

ALTER TABLE {SCHEMA}.rotations 
ADD COLUMN IF NOT EXISTS forbidden_pgy JSONB;

-- Add mandatory rotation settings
ALTER TABLE {SCHEMA}.rotations 
ADD COLUMN IF NOT EXISTS is_mandatory BOOLEAN DEFAULT false;

ALTER TABLE {SCHEMA}.rotations 
ADD COLUMN IF NOT EXISTS mandatory_block SMALLINT;

ALTER TABLE {SCHEMA}.rotations 
ADD COLUMN IF NOT EXISTS mandatory_pgy JSONB;

-- Add pairing rules
ALTER TABLE {SCHEMA}.rotations 
ADD COLUMN IF NOT EXISTS requires_pairing BOOLEAN DEFAULT false;

ALTER TABLE {SCHEMA}.rotations 
ADD COLUMN IF NOT EXISTS pairing_count SMALLINT;

ALTER TABLE {SCHEMA}.rotations 
ADD COLUMN IF NOT EXISTS pairing_pgy JSONB;

-- Add night-specific fields
ALTER TABLE {SCHEMA}.rotations 
ADD COLUMN IF NOT EXISTS allows_night BOOLEAN DEFAULT false;

ALTER TABLE {SCHEMA}.rotations 
ADD COLUMN IF NOT EXISTS night_rotation_code VARCHAR(20);

ALTER TABLE {SCHEMA}.rotations 
ADD COLUMN IF NOT EXISTS day_rotation_code VARCHAR(20);

-- Add track eligibility
ALTER TABLE {SCHEMA}.rotations 
ADD COLUMN IF NOT EXISTS track_eligibility JSONB;

-- Add display order
ALTER TABLE {SCHEMA}.rotations 
ADD COLUMN IF NOT EXISTS display_order SMALLINT;

-- Add check constraints (only if they don't exist)
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint WHERE conname = 'chk_rotation_category'
    ) THEN
        ALTER TABLE {SCHEMA}.rotations 
        ADD CONSTRAINT chk_rotation_category 
        CHECK (rotation_category IN ('INPATIENT', 'OUTPATIENT', 'ELECTIVE', 'CLINIC', 'VACATION', 'NIGHT', 'JEOPARDY') OR rotation_category IS NULL);
    END IF;
    
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint WHERE conname = 'chk_shift_type'
    ) THEN
        ALTER TABLE {SCHEMA}.rotations 
        ADD CONSTRAINT chk_shift_type 
        CHECK (shift_type IN ('DAY', 'NIGHT') OR shift_type IS NULL);
    END IF;
END $$;

-- Create indexes
CREATE INDEX IF NOT EXISTS idx_rotations_category ON {SCHEMA}.rotations(rotation_category);
CREATE INDEX IF NOT EXISTS idx_rotations_shift_type ON {SCHEMA}.rotations(shift_type);
CREATE INDEX IF NOT EXISTS idx_rotations_is_clinic ON {SCHEMA}.rotations(is_clinic);
CREATE INDEX IF NOT EXISTS idx_rotations_is_floor ON {SCHEMA}.rotations(is_floor);

-- Comments
COMMENT ON COLUMN {SCHEMA}.rotations.rotation_category IS 'Category: INPATIENT, OUTPATIENT, ELECTIVE, CLINIC, VACATION, NIGHT, JEOPARDY';
COMMENT ON COLUMN {SCHEMA}.rotations.shift_type IS 'Shift type: DAY or NIGHT';
COMMENT ON COLUMN {SCHEMA}.rotations.is_clinic IS 'True for clinic/outpatient blocks in 6+2 model';
COMMENT ON COLUMN {SCHEMA}.rotations.is_floor IS 'True for floor rotations (GMF, TELE, HOSP, ICU, etc.)';
COMMENT ON COLUMN {SCHEMA}.rotations.pgy_block_limits IS 'PGY-specific min/max/target block counts as JSONB';
COMMENT ON COLUMN {SCHEMA}.rotations.forbidden_pgy IS 'List of PGY levels that cannot do this rotation';
COMMENT ON COLUMN {SCHEMA}.rotations.is_mandatory IS 'True if mandatory for certain PGY levels';
COMMENT ON COLUMN {SCHEMA}.rotations.mandatory_block IS 'Fixed block number if rotation must occur at specific block';
COMMENT ON COLUMN {SCHEMA}.rotations.mandatory_pgy IS 'PGY levels for which this rotation is mandatory';
COMMENT ON COLUMN {SCHEMA}.rotations.requires_pairing IS 'True if residents must be paired (e.g., ED requires 2 PGY3)';
COMMENT ON COLUMN {SCHEMA}.rotations.pairing_count IS 'Number of residents that must be paired together';
COMMENT ON COLUMN {SCHEMA}.rotations.pairing_pgy IS 'PGY levels that must be paired';
COMMENT ON COLUMN {SCHEMA}.rotations.allows_night IS 'True if this rotation has a night version';
COMMENT ON COLUMN {SCHEMA}.rotations.night_rotation_code IS 'Code of the corresponding night rotation';
COMMENT ON COLUMN {SCHEMA}.rotations.day_rotation_code IS 'Code of the corresponding day rotation';
COMMENT ON COLUMN {SCHEMA}.rotations.track_eligibility IS 'Tracks eligible for this rotation: ["CATEGORICAL", "PRELIM"]';

