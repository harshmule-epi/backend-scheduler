-- =====================================================
-- DDL Script: tenant_X.rules
-- Rule Table (Tenant Schema)
-- =====================================================
-- Note: This script should be executed in the tenant schema context
-- Replace {SCHEMA} with the actual tenant schema name (e.g., tenant_1)

CREATE TABLE IF NOT EXISTS {SCHEMA}.rules (
    id SERIAL PRIMARY KEY,
    tenant_id INTEGER,
    department_id INTEGER REFERENCES {SCHEMA}.departments(id) ON DELETE CASCADE,
    rule_code VARCHAR(10) NOT NULL UNIQUE,
    rule_type VARCHAR(10) NOT NULL CHECK (rule_type IN ('Hard', 'Soft')),
    description TEXT NOT NULL,
    severity VARCHAR(10) CHECK (severity IN ('Critical', 'Major', 'Minor') OR severity IS NULL),
    parameters JSONB,
    active BOOLEAN DEFAULT true,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL
);

-- Indexes
CREATE INDEX IF NOT EXISTS idx_rules_tenant ON {SCHEMA}.rules(tenant_id);
CREATE INDEX IF NOT EXISTS idx_rules_department ON {SCHEMA}.rules(department_id);
CREATE INDEX IF NOT EXISTS idx_rules_code ON {SCHEMA}.rules(rule_code);
CREATE INDEX IF NOT EXISTS idx_rules_type ON {SCHEMA}.rules(rule_type);
CREATE INDEX IF NOT EXISTS idx_rules_severity ON {SCHEMA}.rules(severity);
CREATE INDEX IF NOT EXISTS idx_rules_active ON {SCHEMA}.rules(active);

-- Comments
COMMENT ON TABLE {SCHEMA}.rules IS 'Rule table for tenant schemas';
COMMENT ON COLUMN {SCHEMA}.rules.rule_type IS 'Rule type: Hard, Soft';
COMMENT ON COLUMN {SCHEMA}.rules.severity IS 'Rule severity: Critical, Major, Minor';

