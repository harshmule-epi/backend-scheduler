-- =====================================================
-- DDL Script: core.txn_user_access_control
-- User Access Control Table
-- =====================================================

CREATE TABLE IF NOT EXISTS core.txn_user_access_control (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES core.mst_users(id) ON DELETE CASCADE,
    tenant_id INTEGER NOT NULL REFERENCES core.mst_tenants(id) ON DELETE CASCADE,
    hospital_id INTEGER,  -- References tenant schema table
    department_id INTEGER,  -- References tenant schema table
    program_id INTEGER,  -- References tenant schema table
    access_level VARCHAR(20) NOT NULL CHECK (access_level IN ('PLATFORM', 'TENANT', 'HOSPITAL', 'DEPARTMENT', 'PROGRAM')),
    permissions JSONB DEFAULT '[]' NOT NULL,
    is_primary BOOLEAN DEFAULT false NOT NULL,
    status VARCHAR(20) DEFAULT 'ACTIVE' NOT NULL CHECK (status IN ('ACTIVE', 'REVOKED', 'EXPIRED')),
    granted_by INTEGER REFERENCES core.mst_users(id),
    granted_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL,
    expires_at TIMESTAMP,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL
);

-- Indexes
CREATE INDEX IF NOT EXISTS idx_user_access_user ON core.txn_user_access_control(user_id);
CREATE INDEX IF NOT EXISTS idx_user_access_tenant ON core.txn_user_access_control(tenant_id);
CREATE INDEX IF NOT EXISTS idx_user_access_department ON core.txn_user_access_control(department_id);
CREATE INDEX IF NOT EXISTS idx_user_access_status ON core.txn_user_access_control(status);
CREATE INDEX IF NOT EXISTS idx_user_access_level ON core.txn_user_access_control(access_level);

-- Comments
COMMENT ON TABLE core.txn_user_access_control IS 'User access control - grants additional permissions beyond role-based permissions';
COMMENT ON COLUMN core.txn_user_access_control.access_level IS 'Access level: PLATFORM, TENANT, HOSPITAL, DEPARTMENT, PROGRAM';
COMMENT ON COLUMN core.txn_user_access_control.is_primary IS 'True if this is the primary access control for the user';

