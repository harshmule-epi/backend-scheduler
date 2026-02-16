-- =====================================================
-- DDL Script: core.txn_audit_log
-- Audit Log Table
-- =====================================================

CREATE TABLE IF NOT EXISTS core.txn_audit_log (
    id SERIAL PRIMARY KEY,
    tenant_id INTEGER REFERENCES core.mst_tenants(id) ON DELETE CASCADE,
    department_id INTEGER,  -- References tenant schema departments (no FK to avoid schema resolution)
    user_id INTEGER REFERENCES core.mst_users(id) ON DELETE SET NULL,
    username VARCHAR(100),
    resource_type VARCHAR(50) NOT NULL,  -- e.g., 'user', 'schedule', 'rule', 'department'
    resource_id INTEGER,  -- ID of the resource being audited
    action_type VARCHAR(50) NOT NULL,  -- e.g., 'CREATE', 'UPDATE', 'DELETE', 'VIEW', 'SCHEDULE_RUN'
    action_category VARCHAR(50),  -- e.g., 'AUTH', 'SCHEDULING', 'RULE_MANAGEMENT'
    severity VARCHAR(20) DEFAULT 'INFO' NOT NULL CHECK (severity IN ('DEBUG', 'INFO', 'WARNING', 'ERROR', 'CRITICAL')),
    old_value JSONB,  -- Previous state (for UPDATE/DELETE)
    new_value JSONB,  -- New state (for CREATE/UPDATE)
    description TEXT,
    ip_address INET,
    user_agent TEXT,
    session_id VARCHAR(100),
    request_id VARCHAR(100),  -- For tracing requests across services
    endpoint VARCHAR(255),  -- API endpoint that triggered the action
    http_method VARCHAR(10),  -- GET, POST, PUT, DELETE, etc.
    metadata JSONB DEFAULT '{}' NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL
);

-- Indexes
CREATE INDEX IF NOT EXISTS idx_audit_log_tenant_id ON core.txn_audit_log(tenant_id);
CREATE INDEX IF NOT EXISTS idx_audit_log_department_id ON core.txn_audit_log(department_id);
CREATE INDEX IF NOT EXISTS idx_audit_log_user_id ON core.txn_audit_log(user_id);
CREATE INDEX IF NOT EXISTS idx_audit_log_resource ON core.txn_audit_log(resource_type, resource_id);
CREATE INDEX IF NOT EXISTS idx_audit_log_action_type ON core.txn_audit_log(action_type);
CREATE INDEX IF NOT EXISTS idx_audit_log_action_category ON core.txn_audit_log(action_category);
CREATE INDEX IF NOT EXISTS idx_audit_log_severity ON core.txn_audit_log(severity);
CREATE INDEX IF NOT EXISTS idx_audit_log_created_at ON core.txn_audit_log(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_audit_log_tenant_created ON core.txn_audit_log(tenant_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_audit_log_metadata_gin ON core.txn_audit_log USING GIN(metadata);

-- Comments
COMMENT ON TABLE core.txn_audit_log IS 'Immutable audit log for all system and user actions';
COMMENT ON COLUMN core.txn_audit_log.resource_type IS 'Type of resource being audited (e.g., user, schedule, rule)';
COMMENT ON COLUMN core.txn_audit_log.action_type IS 'Type of action (CREATE, UPDATE, DELETE, VIEW, SCHEDULE_RUN, etc.)';
COMMENT ON COLUMN core.txn_audit_log.severity IS 'Severity level (DEBUG, INFO, WARNING, ERROR, CRITICAL)';

