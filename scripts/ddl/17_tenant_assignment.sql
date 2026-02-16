-- =====================================================
-- DDL Script: tenant_X.assignments
-- Assignment Table (Tenant Schema)
-- =====================================================
-- Note: This script should be executed in the tenant schema context
-- Replace {SCHEMA} with the actual tenant schema name (e.g., tenant_1)

CREATE TABLE IF NOT EXISTS {SCHEMA}.assignments (
    id SERIAL PRIMARY KEY,
    tenant_id INTEGER,
    department_id INTEGER,
    schedule_run_id INTEGER REFERENCES {SCHEMA}.schedule_runs(id),
    resident_id INTEGER NOT NULL REFERENCES {SCHEMA}.residents(id) ON DELETE CASCADE,
    rotation_id INTEGER NOT NULL REFERENCES {SCHEMA}.rotations(id) ON DELETE CASCADE,
    block_id INTEGER NOT NULL REFERENCES {SCHEMA}.blocks(id) ON DELETE CASCADE,
    status VARCHAR(20) DEFAULT 'Assigned' NOT NULL CHECK (status IN ('Assigned', 'Confirmed', 'Validated')),
    source VARCHAR(20) DEFAULT 'Manual' NOT NULL CHECK (source IN ('Manual', 'Auto-generated')),
    fairness_score NUMERIC(5, 2),
    validation_status VARCHAR(20) CHECK (validation_status IN ('Pass', 'Warning', 'Failed') OR validation_status IS NULL),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL,
    CONSTRAINT uq_schedule_resident_block UNIQUE (schedule_run_id, resident_id, block_id)
);

-- Indexes
CREATE INDEX IF NOT EXISTS idx_assignments_tenant ON {SCHEMA}.assignments(tenant_id);
CREATE INDEX IF NOT EXISTS idx_assignments_department ON {SCHEMA}.assignments(department_id);
CREATE INDEX IF NOT EXISTS idx_assignments_schedule_run ON {SCHEMA}.assignments(schedule_run_id);
CREATE INDEX IF NOT EXISTS idx_assignments_resident ON {SCHEMA}.assignments(resident_id);
CREATE INDEX IF NOT EXISTS idx_assignments_rotation ON {SCHEMA}.assignments(rotation_id);
CREATE INDEX IF NOT EXISTS idx_assignments_block ON {SCHEMA}.assignments(block_id);
CREATE INDEX IF NOT EXISTS idx_assignments_status ON {SCHEMA}.assignments(status);
CREATE INDEX IF NOT EXISTS idx_assignments_validation ON {SCHEMA}.assignments(validation_status);

-- Comments
COMMENT ON TABLE {SCHEMA}.assignments IS 'Assignment table for tenant schemas';
COMMENT ON COLUMN {SCHEMA}.assignments.status IS 'Assignment status: Assigned, Confirmed, Validated';
COMMENT ON COLUMN {SCHEMA}.assignments.source IS 'Assignment source: Manual, Auto-generated';

