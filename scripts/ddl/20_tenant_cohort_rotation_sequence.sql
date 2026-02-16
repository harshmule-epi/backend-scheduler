-- =====================================================
-- DDL Script: tenant_X.cohort_rotation_sequences
-- Cohort Rotation Sequence Table (Tenant Schema)
-- =====================================================
-- Stores block TYPE per cohort (CLINIC, NIGHT/ELEC, ROTATION)
-- Individual resident rotations are determined by the scheduler
--
-- Replace {SCHEMA} with the actual tenant schema name (e.g., tenant_1)

-- Create the cohort_rotation_sequences table
CREATE TABLE IF NOT EXISTS {SCHEMA}.cohort_rotation_sequences (
    id SERIAL PRIMARY KEY,
    tenant_id INTEGER NOT NULL,
    department_id INTEGER NOT NULL REFERENCES {SCHEMA}.departments(id) ON DELETE CASCADE,
    
    -- Sequence fields
    cohort VARCHAR(1) NOT NULL CHECK (cohort IN ('A', 'B', 'C', 'D')),
    block_number SMALLINT NOT NULL CHECK (block_number BETWEEN 1 AND 26),
    academic_year VARCHAR(10) NOT NULL,
    
    -- Block type (determines what category of rotations are allowed)
    rotation_type VARCHAR(20) NOT NULL CHECK (rotation_type IN ('CLINIC', 'NIGHT/ELEC', 'ROTATION')),
    is_clinic_block BOOLEAN DEFAULT FALSE,
    
    -- Metadata
    notes VARCHAR(500),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    
    -- Unique constraint: one type per cohort per block per academic year
    UNIQUE(tenant_id, department_id, cohort, block_number, academic_year)
);

-- Indexes for efficient lookups
CREATE INDEX IF NOT EXISTS idx_cohort_seq_tenant ON {SCHEMA}.cohort_rotation_sequences(tenant_id);
CREATE INDEX IF NOT EXISTS idx_cohort_seq_department ON {SCHEMA}.cohort_rotation_sequences(department_id);
CREATE INDEX IF NOT EXISTS idx_cohort_seq_cohort ON {SCHEMA}.cohort_rotation_sequences(cohort);
CREATE INDEX IF NOT EXISTS idx_cohort_seq_block ON {SCHEMA}.cohort_rotation_sequences(block_number);
CREATE INDEX IF NOT EXISTS idx_cohort_seq_year ON {SCHEMA}.cohort_rotation_sequences(academic_year);
CREATE INDEX IF NOT EXISTS idx_cohort_seq_lookup ON {SCHEMA}.cohort_rotation_sequences(tenant_id, department_id, academic_year, cohort);
CREATE INDEX IF NOT EXISTS idx_cohort_seq_type ON {SCHEMA}.cohort_rotation_sequences(rotation_type);

-- Comments
COMMENT ON TABLE {SCHEMA}.cohort_rotation_sequences IS 'Defines the block type for each cohort (A, B, C, D) across 26 blocks';
COMMENT ON COLUMN {SCHEMA}.cohort_rotation_sequences.cohort IS 'Cohort identifier (A, B, C, D)';
COMMENT ON COLUMN {SCHEMA}.cohort_rotation_sequences.block_number IS 'Block number (1-26) in the academic year';
COMMENT ON COLUMN {SCHEMA}.cohort_rotation_sequences.rotation_type IS 'Block type: CLINIC (entire cohort), NIGHT/ELEC (night/elective), ROTATION (floor rotations)';
COMMENT ON COLUMN {SCHEMA}.cohort_rotation_sequences.is_clinic_block IS 'TRUE if this is a clinic block where entire cohort is together';
