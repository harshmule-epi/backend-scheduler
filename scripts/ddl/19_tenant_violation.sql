-- =====================================================
-- DDL Script: tenant_X.violations
-- Violation Table (Tenant Schema)
-- =====================================================
-- Note: This script should be executed in the tenant schema context
-- Replace {SCHEMA} with the actual tenant schema name (e.g., tenant_1)

CREATE TABLE IF NOT EXISTS {SCHEMA}.violations (
    id SERIAL PRIMARY KEY,
    tenant_id INTEGER,
    department_id INTEGER,
    schedule_run_id INTEGER REFERENCES {SCHEMA}.schedule_runs(id),
    assignment_id INTEGER REFERENCES {SCHEMA}.assignments(id) ON DELETE CASCADE,
    rule_id INTEGER NOT NULL REFERENCES {SCHEMA}.rules(id) ON DELETE RESTRICT,
    resident_id INTEGER REFERENCES {SCHEMA}.residents(id) ON DELETE CASCADE,
    block_id INTEGER REFERENCES {SCHEMA}.blocks(id) ON DELETE CASCADE,
    message TEXT NOT NULL,
    severity VARCHAR(10) CHECK (severity IN ('Critical', 'Major', 'Minor') OR severity IS NULL),
    resolved BOOLEAN DEFAULT false,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL
);

-- Indexes
CREATE INDEX IF NOT EXISTS idx_violations_tenant ON {SCHEMA}.violations(tenant_id);
CREATE INDEX IF NOT EXISTS idx_violations_department ON {SCHEMA}.violations(department_id);
CREATE INDEX IF NOT EXISTS idx_violations_schedule_run ON {SCHEMA}.violations(schedule_run_id);
CREATE INDEX IF NOT EXISTS idx_violations_assignment ON {SCHEMA}.violations(assignment_id);
CREATE INDEX IF NOT EXISTS idx_violations_rule ON {SCHEMA}.violations(rule_id);
CREATE INDEX IF NOT EXISTS idx_violations_resident ON {SCHEMA}.violations(resident_id);
CREATE INDEX IF NOT EXISTS idx_violations_block ON {SCHEMA}.violations(block_id);
CREATE INDEX IF NOT EXISTS idx_violations_severity ON {SCHEMA}.violations(severity);
CREATE INDEX IF NOT EXISTS idx_violations_resolved ON {SCHEMA}.violations(resolved);

-- Comments
COMMENT ON TABLE {SCHEMA}.violations IS 'Violation table for tenant schemas';
COMMENT ON COLUMN {SCHEMA}.violations.severity IS 'Violation severity: Critical, Major, Minor';
COMMENT ON COLUMN {SCHEMA}.violations.resolved IS 'True if the violation has been resolved';

