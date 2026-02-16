-- =====================================================
-- Create auth_identity table
-- Central authentication table for all login types
-- =====================================================

-- Create enum type for login_type
DO $$ 
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'login_type_enum') THEN
        CREATE TYPE core.login_type_enum AS ENUM ('ADMIN', 'CHIEF_RESIDENT', 'RESIDENT');
    END IF;
END $$;

-- Create auth_identity table
CREATE TABLE IF NOT EXISTS core.auth_identity (
    id SERIAL PRIMARY KEY,
    
    -- Login type and reference
    login_type core.login_type_enum NOT NULL,
    reference_id INTEGER NOT NULL,  -- FK to respective user table
    
    -- Authentication credentials
    username VARCHAR(100) NOT NULL,
    password_hash VARCHAR(255),
    
    -- Multi-tenant
    tenant_id INTEGER NOT NULL REFERENCES core.mst_tenants(id) ON DELETE CASCADE,
    
    -- Status
    is_active BOOLEAN NOT NULL DEFAULT true,
    
    -- Authentication tracking
    last_login TIMESTAMP,
    failed_login_attempts INTEGER DEFAULT 0 NOT NULL,
    account_locked_until TIMESTAMP,
    
    -- Timestamps
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL,
    
    -- Unique constraint: login_type + username + tenant_id must be unique
    CONSTRAINT uq_auth_identity_login_type_username_tenant 
        UNIQUE (login_type, username, tenant_id)
);

-- Create indexes for fast lookups
CREATE INDEX IF NOT EXISTS idx_auth_identity_login_type_username 
    ON core.auth_identity(login_type, username);
    
CREATE INDEX IF NOT EXISTS idx_auth_identity_tenant_login_type_username 
    ON core.auth_identity(tenant_id, login_type, username);
    
CREATE INDEX IF NOT EXISTS idx_auth_identity_reference 
    ON core.auth_identity(login_type, reference_id);
    
CREATE INDEX IF NOT EXISTS idx_auth_identity_is_active 
    ON core.auth_identity(is_active);
    
CREATE INDEX IF NOT EXISTS idx_auth_identity_tenant_id 
    ON core.auth_identity(tenant_id);

-- Add comments
COMMENT ON TABLE core.auth_identity IS 'Central authentication table managing credentials for all login types (ADMIN, CHIEF_RESIDENT, RESIDENT)';
COMMENT ON COLUMN core.auth_identity.login_type IS 'Login type: ADMIN (mst_users), CHIEF_RESIDENT (mst_chief_resident), RESIDENT (residents)';
COMMENT ON COLUMN core.auth_identity.reference_id IS 'Foreign key to respective user table based on login_type';
COMMENT ON COLUMN core.auth_identity.username IS 'Username for authentication (unique per login_type + tenant_id)';
COMMENT ON COLUMN core.auth_identity.password_hash IS 'Hashed password for local authentication';
COMMENT ON COLUMN core.auth_identity.tenant_id IS 'Tenant ID for multi-tenant isolation';

