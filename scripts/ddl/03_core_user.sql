-- =====================================================
-- DDL Script: core.mst_users
-- User Registry Table
-- =====================================================

CREATE TABLE IF NOT EXISTS core.mst_users (
    id SERIAL PRIMARY KEY,
    tenant_id INTEGER NOT NULL REFERENCES core.mst_tenants(id) ON DELETE CASCADE,
    username VARCHAR(50) UNIQUE NOT NULL,
    email VARCHAR(100) UNIQUE NOT NULL,
    password_hash VARCHAR(255),
    first_name VARCHAR(50) NOT NULL,
    last_name VARCHAR(50) NOT NULL,
    phone VARCHAR(20),
    avatar VARCHAR,  -- Base64-encoded profile image
    auth_provider VARCHAR(30) DEFAULT 'LOCAL' NOT NULL CHECK (auth_provider IN ('LOCAL', 'AWS_COGNITO', 'SAML', 'OAUTH')),
    cognito_user_id VARCHAR(100),
    role_id INTEGER REFERENCES core.mst_roles(id),
    status VARCHAR(20) DEFAULT 'ACTIVE' NOT NULL CHECK (status IN ('ACTIVE', 'INACTIVE', 'SUSPENDED', 'DELETED')),
    last_login TIMESTAMP,
    failed_login_attempts INTEGER DEFAULT 0 NOT NULL,
    account_locked_until TIMESTAMP,
    password_reset_token VARCHAR(255),
    password_reset_expires TIMESTAMP,
    email_verified BOOLEAN DEFAULT false NOT NULL,
    two_factor_enabled BOOLEAN DEFAULT false NOT NULL,
    two_factor_secret VARCHAR(100),
    preferences JSONB DEFAULT '{}' NOT NULL,
    metadata JSONB DEFAULT '{}' NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL,
    created_by INTEGER REFERENCES core.mst_users(id),
    updated_by INTEGER REFERENCES core.mst_users(id)
);

-- Indexes
CREATE INDEX IF NOT EXISTS idx_users_tenant ON core.mst_users(tenant_id);
CREATE INDEX IF NOT EXISTS idx_users_username ON core.mst_users(username);
CREATE INDEX IF NOT EXISTS idx_users_email ON core.mst_users(email);
CREATE INDEX IF NOT EXISTS idx_users_role ON core.mst_users(role_id);
CREATE INDEX IF NOT EXISTS idx_users_status ON core.mst_users(status);
CREATE INDEX IF NOT EXISTS idx_users_auth_provider ON core.mst_users(auth_provider);
CREATE INDEX IF NOT EXISTS idx_users_last_login ON core.mst_users(last_login);

-- Comments
COMMENT ON TABLE core.mst_users IS 'Global user registry - all users across all tenants';
COMMENT ON COLUMN core.mst_users.username IS 'Unique username for authentication';
COMMENT ON COLUMN core.mst_users.email IS 'Unique email address';
COMMENT ON COLUMN core.mst_users.auth_provider IS 'Authentication provider: LOCAL, AWS_COGNITO, SAML, OAUTH';
COMMENT ON COLUMN core.mst_users.status IS 'User status: ACTIVE, INACTIVE, SUSPENDED, DELETED';

