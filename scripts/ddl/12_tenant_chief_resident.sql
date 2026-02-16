-- =====================================================
-- DDL Script: tenant_X.mst_chief_resident
-- Chief Resident Table (Tenant Schema)
-- =====================================================
-- Note: This script should be executed in the tenant schema context
-- Replace {SCHEMA} with the actual tenant schema name (e.g., tenant_1)
-- Chief residents are independent of mst_users

CREATE TABLE IF NOT EXISTS {SCHEMA}.mst_chief_resident (
    id SERIAL PRIMARY KEY,
    tenant_id INTEGER NOT NULL REFERENCES core.mst_tenants(id) ON DELETE CASCADE,
    dept_id INTEGER NOT NULL REFERENCES {SCHEMA}.departments(id) ON DELETE CASCADE,
    
    -- Authentication fields (independent of mst_users)
    username VARCHAR(50) NOT NULL,
    email VARCHAR(100) NOT NULL,
    password_hash VARCHAR(255),
    
    -- Personal information
    first_name VARCHAR(50) NOT NULL,
    last_name VARCHAR(50) NOT NULL,
    phone VARCHAR(20),
    
    -- Status and activity
    status VARCHAR(20) DEFAULT 'ACTIVE' NOT NULL CHECK (status IN ('ACTIVE', 'INACTIVE', 'SUSPENDED', 'DELETED')),
    is_active BOOLEAN NOT NULL DEFAULT true,
    
    -- Assignment period
    assigned_from TIMESTAMP NOT NULL,
    assigned_to TIMESTAMP,
    
    -- Authentication tracking
    last_login TIMESTAMP,
    failed_login_attempts INTEGER DEFAULT 0 NOT NULL,
    account_locked_until TIMESTAMP,
    
    -- Password reset
    password_reset_token VARCHAR(255),
    password_reset_expires TIMESTAMP,
    
    -- Email verification
    email_verified BOOLEAN DEFAULT false NOT NULL,
    
    -- Two-factor authentication
    two_factor_enabled BOOLEAN DEFAULT false NOT NULL,
    two_factor_secret VARCHAR(100),
    
    -- Additional fields
    remarks TEXT,
    preferences JSONB DEFAULT '{}' NOT NULL,
    metadata JSONB DEFAULT '{}' NOT NULL,
    
    -- Audit fields (usernames of admins, not user IDs)
    assigned_by_username VARCHAR(50),
    created_by_username VARCHAR(50),
    updated_by_username VARCHAR(50),
    
    -- Timestamps
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL,
    
    -- Soft delete
    is_deleted BOOLEAN DEFAULT false NOT NULL,
    
    -- Constraints
    CONSTRAINT uq_chief_resident_username_tenant UNIQUE (username, tenant_id),
    CONSTRAINT uq_chief_resident_email_tenant UNIQUE (email, tenant_id),
    CONSTRAINT chk_assigned_dates CHECK (assigned_to IS NULL OR assigned_to >= assigned_from)
);

-- Indexes
CREATE INDEX IF NOT EXISTS idx_chief_resident_tenant ON {SCHEMA}.mst_chief_resident(tenant_id);
CREATE INDEX IF NOT EXISTS idx_chief_resident_dept ON {SCHEMA}.mst_chief_resident(dept_id);
CREATE INDEX IF NOT EXISTS idx_chief_resident_username ON {SCHEMA}.mst_chief_resident(username);
CREATE INDEX IF NOT EXISTS idx_chief_resident_email ON {SCHEMA}.mst_chief_resident(email);
CREATE INDEX IF NOT EXISTS idx_chief_resident_status ON {SCHEMA}.mst_chief_resident(status);
CREATE INDEX IF NOT EXISTS idx_chief_resident_is_active ON {SCHEMA}.mst_chief_resident(is_active);
CREATE INDEX IF NOT EXISTS idx_chief_resident_assigned_from ON {SCHEMA}.mst_chief_resident(assigned_from);
CREATE INDEX IF NOT EXISTS idx_chief_resident_assigned_to ON {SCHEMA}.mst_chief_resident(assigned_to);
CREATE INDEX IF NOT EXISTS idx_chief_resident_last_login ON {SCHEMA}.mst_chief_resident(last_login);
CREATE INDEX IF NOT EXISTS idx_chief_resident_is_deleted ON {SCHEMA}.mst_chief_resident(is_deleted);

-- Partial unique index to ensure only one active chief resident per department
CREATE UNIQUE INDEX IF NOT EXISTS uq_active_chief_resident_per_dept 
    ON {SCHEMA}.mst_chief_resident(dept_id, is_active) 
    WHERE is_active = true AND is_deleted = false;

-- Comments
COMMENT ON TABLE {SCHEMA}.mst_chief_resident IS 'Chief Resident table - independent of mst_users';
COMMENT ON COLUMN {SCHEMA}.mst_chief_resident.username IS 'Unique username per tenant';
COMMENT ON COLUMN {SCHEMA}.mst_chief_resident.is_active IS 'True if this is the currently active chief resident for the department';

