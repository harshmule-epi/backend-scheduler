-- =====================================================
-- DDL Script: tenant_X.rotations
-- Rotation Table (Tenant Schema)
-- =====================================================
-- Note: This script should be executed in the tenant schema context
-- Replace {SCHEMA} with the actual tenant schema name (e.g., tenant_1)

CREATE TABLE IF NOT EXISTS {SCHEMA}.rotations (
    id SERIAL PRIMARY KEY,
    tenant_id INTEGER,
    department_id INTEGER REFERENCES {SCHEMA}.departments(id) ON DELETE CASCADE,
    code VARCHAR(20) NOT NULL UNIQUE,
    name VARCHAR(100) NOT NULL,
    min_capacity SMALLINT DEFAULT 0,
    max_capacity SMALLINT CHECK (max_capacity >= min_capacity OR max_capacity IS NULL),
    duration_weeks SMALLINT,
    rules JSONB,
    is_elective BOOLEAN DEFAULT false,
    eligible_pgy JSONB,
    requires_weekend_coverage BOOLEAN DEFAULT false,
    exclusive_rule VARCHAR(50),
    min_required SMALLINT,
    max_allowed SMALLINT,
    status VARCHAR(20) DEFAULT 'Active',
    duty_hours_per_week SMALLINT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL
);

-- Indexes
CREATE INDEX IF NOT EXISTS idx_rotations_tenant ON {SCHEMA}.rotations(tenant_id);
CREATE INDEX IF NOT EXISTS idx_rotations_department ON {SCHEMA}.rotations(department_id);
CREATE INDEX IF NOT EXISTS idx_rotations_code ON {SCHEMA}.rotations(code);
CREATE INDEX IF NOT EXISTS idx_rotations_status ON {SCHEMA}.rotations(status);
CREATE INDEX IF NOT EXISTS idx_rotations_elective ON {SCHEMA}.rotations(is_elective);

-- Comments
COMMENT ON TABLE {SCHEMA}.rotations IS 'Rotation table for tenant schemas';
COMMENT ON COLUMN {SCHEMA}.rotations.code IS 'Unique rotation code';
COMMENT ON COLUMN {SCHEMA}.rotations.is_elective IS 'True if this is an elective rotation';

