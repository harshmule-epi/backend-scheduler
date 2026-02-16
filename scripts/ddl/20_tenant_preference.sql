-- =====================================================
-- DDL Script: tenant_X.preferences
-- Preference Table (Tenant Schema)
-- =====================================================
-- Note: This script should be executed in the tenant schema context
-- Replace {SCHEMA} with the actual tenant schema name (e.g., tenant_1)

CREATE TABLE IF NOT EXISTS {SCHEMA}.preferences (
    id SERIAL PRIMARY KEY,
    tenant_id INTEGER NOT NULL REFERENCES core.mst_tenants(id) ON DELETE CASCADE,
    department_id INTEGER NOT NULL REFERENCES {SCHEMA}.departments(id) ON DELETE CASCADE,
    resident_id INTEGER REFERENCES {SCHEMA}.residents(id) ON DELETE CASCADE,
    rotation_id INTEGER REFERENCES {SCHEMA}.rotations(id) ON DELETE CASCADE,
    academic_year VARCHAR(20),
    rank SMALLINT CHECK (rank >= 1),
    weight NUMERIC(4,2) CHECK (weight >= 0.0 AND weight <= 1.0),
    notes TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL,
    CONSTRAINT uq_preference_unique UNIQUE (tenant_id, department_id, resident_id, rotation_id, academic_year)
);

-- Indexes
CREATE INDEX IF NOT EXISTS idx_preferences_tenant ON {SCHEMA}.preferences(tenant_id);
CREATE INDEX IF NOT EXISTS idx_preferences_department ON {SCHEMA}.preferences(department_id);
CREATE INDEX IF NOT EXISTS idx_preferences_resident ON {SCHEMA}.preferences(resident_id);
CREATE INDEX IF NOT EXISTS idx_preferences_rotation ON {SCHEMA}.preferences(rotation_id);
CREATE INDEX IF NOT EXISTS idx_preferences_academic_year ON {SCHEMA}.preferences(academic_year);
CREATE INDEX IF NOT EXISTS idx_preferences_rank ON {SCHEMA}.preferences(rank);

-- Comments
COMMENT ON TABLE {SCHEMA}.preferences IS 'Preference table for tenant schemas';
COMMENT ON COLUMN {SCHEMA}.preferences.rank IS 'Preference rank (1 = highest preference)';
COMMENT ON COLUMN {SCHEMA}.preferences.weight IS 'Preference weight (0.0 to 1.0)';

