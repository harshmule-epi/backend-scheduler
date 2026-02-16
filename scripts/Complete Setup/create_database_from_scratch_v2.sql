-- =====================================================
-- COMPLETE DATABASE SETUP FROM SCRATCH
-- TQ-Montifiore Multi-Tenant Scheduling System
-- PostgreSQL 15+
-- =====================================================
-- 
-- This script creates the complete database structure from scratch:
-- 1. Creates the core schema
-- 2. Creates all core tables (tenants, roles, users, etc.)
-- 3. Creates all functions and triggers
-- 4. Sets up automatic tenant schema creation with tenant_users and roles
-- 5. Creates schemas for existing tenants (if any)
-- 
-- Note: auth_identity table has been removed. All authentication is handled
-- through core.mst_users table. Tenant-specific user details are stored in
-- tenant_users tables within tenant schemas.
--
-- Usage:
--   psql -U postgres -d database_name -f create_database_from_scratch_v2_fixed.sql
--
-- Prerequisites:
--   - PostgreSQL 15 or higher
--   - Database must already exist
--   - User must have CREATE SCHEMA, CREATE TABLE, CREATE FUNCTION privileges
--
-- Idempotent - can be run multiple times safely
-- =====================================================

-- =====================================================
-- PART 1: CREATE CORE SCHEMA
-- =====================================================

CREATE SCHEMA IF NOT EXISTS core;
COMMENT ON SCHEMA core IS 'Shared functional tables including tenant registry, users, roles, and global settings';

-- Grant necessary permissions
GRANT USAGE ON SCHEMA core TO CURRENT_USER;
GRANT ALL PRIVILEGES ON SCHEMA core TO CURRENT_USER;

-- =====================================================
-- PART 2: CREATE CORE TABLES
-- =====================================================

-- =====================================================
-- 2.1 TENANT REGISTRY
-- =====================================================

CREATE TABLE IF NOT EXISTS core.mst_tenants (
    id SERIAL PRIMARY KEY,
    tenant_code VARCHAR(20) UNIQUE NOT NULL,
    tenant_name VARCHAR(100) NOT NULL,
    domain VARCHAR(100) UNIQUE,
    logo_url VARCHAR(255),
    timezone VARCHAR(50) DEFAULT 'America/New_York',
    status VARCHAR(20) DEFAULT 'ACTIVE' CHECK (status IN ('ACTIVE', 'SUSPENDED', 'DELETED')),
    subscription_tier VARCHAR(30) DEFAULT 'BASIC' CHECK (subscription_tier IN ('BASIC', 'PROFESSIONAL', 'ENTERPRISE')),
    max_hospitals INTEGER DEFAULT 5,
    max_users INTEGER DEFAULT 100,
    features JSONB DEFAULT '{}',
    metadata JSONB DEFAULT '{}',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    created_by INTEGER,
    updated_by INTEGER
);

CREATE INDEX IF NOT EXISTS idx_tenants_code ON core.mst_tenants(tenant_code);
CREATE INDEX IF NOT EXISTS idx_tenants_status ON core.mst_tenants(status);
CREATE INDEX IF NOT EXISTS idx_tenants_domain ON core.mst_tenants(domain);
CREATE INDEX IF NOT EXISTS idx_tenants_created_at ON core.mst_tenants(created_at);

COMMENT ON TABLE core.mst_tenants IS 'Tenant registry - root level organizations with isolated schemas';

-- =====================================================
-- 2.2 ROLES (Platform-Level Only)
-- =====================================================

CREATE TABLE IF NOT EXISTS core.mst_roles (
    id SERIAL PRIMARY KEY,
    role_code VARCHAR(30) UNIQUE NOT NULL,
    role_name VARCHAR(100) NOT NULL,
    description TEXT,
    role_level VARCHAR(30) CHECK (role_level IN ('PLATFORM_ADMIN', 'TENANT_ADMIN', 'PROGRAM_DIRECTOR', 'CHIEF_RESIDENT', 'RESIDENT', 'COORDINATOR')),
    permissions JSONB DEFAULT '[]',
    is_system_role BOOLEAN DEFAULT false,
    is_active BOOLEAN DEFAULT true,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Fix existing constraint to include 'RESIDENT' if table already exists
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_schema = 'core' AND table_name = 'mst_roles') THEN
        ALTER TABLE core.mst_roles DROP CONSTRAINT IF EXISTS mst_roles_role_level_check;
        ALTER TABLE core.mst_roles ADD CONSTRAINT mst_roles_role_level_check 
            CHECK (role_level IN ('PLATFORM_ADMIN', 'TENANT_ADMIN', 'PROGRAM_DIRECTOR', 'CHIEF_RESIDENT', 'RESIDENT', 'COORDINATOR'));
    END IF;
END $$;

CREATE INDEX IF NOT EXISTS idx_roles_code ON core.mst_roles(role_code);
CREATE INDEX IF NOT EXISTS idx_roles_level ON core.mst_roles(role_level);
CREATE INDEX IF NOT EXISTS idx_roles_active ON core.mst_roles(is_active);

COMMENT ON TABLE core.mst_roles IS 'Platform-level user roles and permissions (tenant-scoped roles are in tenant_X.roles)';

-- =====================================================
-- 2.3 USERS
-- =====================================================

CREATE TABLE IF NOT EXISTS core.mst_users (
    id SERIAL PRIMARY KEY,
    tenant_id INTEGER REFERENCES core.mst_tenants(id) ON DELETE CASCADE,
    username VARCHAR(50) UNIQUE NOT NULL,
    email VARCHAR(100) UNIQUE NOT NULL,
    password_hash VARCHAR(255),
    first_name VARCHAR(50) NOT NULL,
    last_name VARCHAR(50) NOT NULL,
    phone VARCHAR(20),
    avatar TEXT,
    auth_provider VARCHAR(30) DEFAULT 'LOCAL' CHECK (auth_provider IN ('LOCAL', 'AWS_COGNITO', 'SAML', 'OAUTH')),
    cognito_user_id VARCHAR(100),
    role_id INTEGER REFERENCES core.mst_roles(id),
    status VARCHAR(20) DEFAULT 'ACTIVE' CHECK (status IN ('ACTIVE', 'INACTIVE', 'SUSPENDED', 'DELETED')),
    last_login TIMESTAMP,
    failed_login_attempts INTEGER DEFAULT 0,
    account_locked_until TIMESTAMP,
    password_reset_token VARCHAR(255),
    password_reset_expires TIMESTAMP,
    email_verified BOOLEAN DEFAULT false,
    two_factor_enabled BOOLEAN DEFAULT false,
    two_factor_secret VARCHAR(100),
    preferences JSONB DEFAULT '{}',
    metadata JSONB DEFAULT '{}',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    created_by INTEGER REFERENCES core.mst_users(id),
    updated_by INTEGER REFERENCES core.mst_users(id)
);

CREATE INDEX IF NOT EXISTS idx_users_tenant ON core.mst_users(tenant_id);
CREATE INDEX IF NOT EXISTS idx_users_username ON core.mst_users(username);
CREATE INDEX IF NOT EXISTS idx_users_email ON core.mst_users(email);
CREATE INDEX IF NOT EXISTS idx_users_role ON core.mst_users(role_id);
CREATE INDEX IF NOT EXISTS idx_users_status ON core.mst_users(status);
CREATE INDEX IF NOT EXISTS idx_users_auth_provider ON core.mst_users(auth_provider);
CREATE INDEX IF NOT EXISTS idx_users_last_login ON core.mst_users(last_login);

-- Add missing authentication columns if table already exists (migration support)
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns 
        WHERE table_schema = 'core' 
        AND table_name = 'mst_users' 
        AND column_name = 'avatar'
    ) THEN
        ALTER TABLE core.mst_users ADD COLUMN avatar TEXT;
    END IF;
    
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns 
        WHERE table_schema = 'core' 
        AND table_name = 'mst_users' 
        AND column_name = 'preferences'
    ) THEN
        ALTER TABLE core.mst_users ADD COLUMN preferences JSONB DEFAULT '{}'::jsonb NOT NULL;
    END IF;
    
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns 
        WHERE table_schema = 'core' 
        AND table_name = 'mst_users' 
        AND column_name = 'metadata'
    ) THEN
        ALTER TABLE core.mst_users ADD COLUMN metadata JSONB DEFAULT '{}'::jsonb NOT NULL;
    END IF;
END $$;

COMMENT ON COLUMN core.mst_users.avatar IS 'Base64-encoded profile image or URL';
COMMENT ON COLUMN core.mst_users.preferences IS 'User preferences stored as JSON';
COMMENT ON COLUMN core.mst_users.metadata IS 'Additional metadata stored as JSON';
COMMENT ON TABLE core.mst_users IS 'Global user registry - all users across all tenants';

-- Add deferred FK constraints to mst_users (circular reference)
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint 
        WHERE conname = 'fk_tenants_created_by' 
        AND conrelid = 'core.mst_tenants'::regclass
    ) THEN
        ALTER TABLE core.mst_tenants
            ADD CONSTRAINT fk_tenants_created_by FOREIGN KEY (created_by) REFERENCES core.mst_users(id);
    END IF;
    
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint 
        WHERE conname = 'fk_tenants_updated_by' 
        AND conrelid = 'core.mst_tenants'::regclass
    ) THEN
        ALTER TABLE core.mst_tenants
            ADD CONSTRAINT fk_tenants_updated_by FOREIGN KEY (updated_by) REFERENCES core.mst_users(id);
    END IF;
END $$;

-- =====================================================
-- 2.4 REFRESH TOKENS
-- =====================================================
-- Note: auth_identity table has been removed as part of refactoring
-- All authentication is now handled through core.mst_users table

CREATE TABLE IF NOT EXISTS core.refresh_tokens (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES core.mst_users(id) ON DELETE CASCADE,
    tenant_id INTEGER NOT NULL REFERENCES core.mst_tenants(id) ON DELETE CASCADE,
    user_type VARCHAR(50) NOT NULL,
    token_id VARCHAR(255) UNIQUE NOT NULL,
    token_hash VARCHAR(255),
    issued_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL,
    expires_at TIMESTAMP NOT NULL,
    last_used_at TIMESTAMP,
    use_count INTEGER DEFAULT 0 NOT NULL,
    is_active BOOLEAN DEFAULT true NOT NULL,
    revoked_at TIMESTAMP,
    revocation_reason VARCHAR(50),
    device_id VARCHAR(100),
    device_name VARCHAR(200),
    ip_address VARCHAR(45),
    user_agent VARCHAR(500)
);

CREATE INDEX IF NOT EXISTS idx_refresh_tokens_token_id ON core.refresh_tokens(token_id);
CREATE INDEX IF NOT EXISTS idx_refresh_tokens_user_id ON core.refresh_tokens(user_id);
CREATE INDEX IF NOT EXISTS idx_refresh_tokens_expires_at ON core.refresh_tokens(expires_at);
CREATE INDEX IF NOT EXISTS idx_refresh_tokens_is_active ON core.refresh_tokens(is_active);

COMMENT ON TABLE core.refresh_tokens IS 'Tracks active refresh tokens for security monitoring';

-- =====================================================
-- 2.6 TOKEN BLACKLIST
-- =====================================================

CREATE TABLE IF NOT EXISTS core.token_blacklist (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES core.mst_users(id) ON DELETE CASCADE,
    tenant_id INTEGER NOT NULL REFERENCES core.mst_tenants(id) ON DELETE CASCADE,
    token_id VARCHAR(255) UNIQUE NOT NULL,
    token_type VARCHAR(20) NOT NULL DEFAULT 'ACCESS',
    issued_at TIMESTAMP NOT NULL,
    expires_at TIMESTAMP NOT NULL,
    revoked_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL,
    revocation_reason VARCHAR(50),
    ip_address VARCHAR(45),
    user_agent VARCHAR(500)
);

CREATE INDEX IF NOT EXISTS idx_token_blacklist_token_id ON core.token_blacklist(token_id);
CREATE INDEX IF NOT EXISTS idx_token_blacklist_expires_at ON core.token_blacklist(expires_at);

COMMENT ON TABLE core.token_blacklist IS 'Stores revoked tokens until expiration';

-- =====================================================
-- 2.7 PASSWORD RESET TOKENS
-- =====================================================

CREATE TABLE IF NOT EXISTS core.password_reset_tokens (
    id SERIAL PRIMARY KEY,
    user_id INTEGER,
    tenant_id INTEGER NOT NULL REFERENCES core.mst_tenants(id) ON DELETE CASCADE,
    token_hash VARCHAR(255) NOT NULL,
    token_type VARCHAR(30) NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    expires_at TIMESTAMP NOT NULL,
    used_at TIMESTAMP,
    is_used BOOLEAN NOT NULL DEFAULT false,
    ip_address VARCHAR(45),
    user_agent VARCHAR(500),
    user_type VARCHAR(50) NOT NULL
);

-- Create indexes
CREATE UNIQUE INDEX IF NOT EXISTS ix_core_password_reset_tokens_token_hash ON core.password_reset_tokens(token_hash);
CREATE INDEX IF NOT EXISTS idx_password_reset_tokens_token_hash ON core.password_reset_tokens(token_hash);
CREATE INDEX IF NOT EXISTS idx_password_reset_tokens_user_id ON core.password_reset_tokens(user_id);
CREATE INDEX IF NOT EXISTS idx_password_reset_tokens_tenant_id ON core.password_reset_tokens(tenant_id);
CREATE INDEX IF NOT EXISTS idx_password_reset_tokens_expires_at ON core.password_reset_tokens(expires_at);
CREATE INDEX IF NOT EXISTS idx_password_reset_tokens_is_used ON core.password_reset_tokens(is_used);
CREATE INDEX IF NOT EXISTS idx_password_reset_tokens_user_type ON core.password_reset_tokens(user_type);
CREATE INDEX IF NOT EXISTS idx_password_reset_tokens_user_type_user_id ON core.password_reset_tokens(user_type, user_id);

-- Additional indexes (ix_core_* naming convention)
CREATE INDEX IF NOT EXISTS ix_core_password_reset_tokens_id ON core.password_reset_tokens(id);
CREATE INDEX IF NOT EXISTS ix_core_password_reset_tokens_user_id ON core.password_reset_tokens(user_id);
CREATE INDEX IF NOT EXISTS ix_core_password_reset_tokens_tenant_id ON core.password_reset_tokens(tenant_id);
CREATE INDEX IF NOT EXISTS ix_core_password_reset_tokens_expires_at ON core.password_reset_tokens(expires_at);
CREATE INDEX IF NOT EXISTS ix_core_password_reset_tokens_is_used ON core.password_reset_tokens(is_used);

COMMENT ON TABLE core.password_reset_tokens IS 'Stores temporary password reset tokens';
COMMENT ON COLUMN core.password_reset_tokens.token_hash IS 'SHA-256 hash of the reset token';
COMMENT ON COLUMN core.password_reset_tokens.token_type IS 'Token type: PASSWORD_RESET or EMAIL_VERIFICATION';

-- Add missing columns if table already exists (migration support)
DO $$
BEGIN
    -- Add user_type column if missing
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns 
        WHERE table_schema = 'core' 
        AND table_name = 'password_reset_tokens' 
        AND column_name = 'user_type'
    ) THEN
        ALTER TABLE core.password_reset_tokens ADD COLUMN user_type VARCHAR(50) NOT NULL DEFAULT 'USER';
    END IF;
    
    -- Make user_id nullable if it's currently NOT NULL
    IF EXISTS (
        SELECT 1 FROM information_schema.columns 
        WHERE table_schema = 'core' 
        AND table_name = 'password_reset_tokens' 
        AND column_name = 'user_id'
        AND is_nullable = 'NO'
    ) THEN
        -- Drop foreign key constraint if it exists
        ALTER TABLE core.password_reset_tokens DROP CONSTRAINT IF EXISTS password_reset_tokens_user_id_fkey;
        -- Make column nullable
        ALTER TABLE core.password_reset_tokens ALTER COLUMN user_id DROP NOT NULL;
    END IF;
    
    -- Remove UNIQUE constraint from token_hash if it exists as a table constraint
    -- (we'll use unique index instead)
    ALTER TABLE core.password_reset_tokens DROP CONSTRAINT IF EXISTS password_reset_tokens_token_hash_key;
    
    -- Create missing indexes
    CREATE UNIQUE INDEX IF NOT EXISTS ix_core_password_reset_tokens_token_hash ON core.password_reset_tokens(token_hash);
    CREATE INDEX IF NOT EXISTS idx_password_reset_tokens_tenant_id ON core.password_reset_tokens(tenant_id);
    CREATE INDEX IF NOT EXISTS idx_password_reset_tokens_user_type ON core.password_reset_tokens(user_type);
    CREATE INDEX IF NOT EXISTS idx_password_reset_tokens_user_type_user_id ON core.password_reset_tokens(user_type, user_id);
    CREATE INDEX IF NOT EXISTS ix_core_password_reset_tokens_id ON core.password_reset_tokens(id);
    CREATE INDEX IF NOT EXISTS ix_core_password_reset_tokens_user_id ON core.password_reset_tokens(user_id);
    CREATE INDEX IF NOT EXISTS ix_core_password_reset_tokens_tenant_id ON core.password_reset_tokens(tenant_id);
    CREATE INDEX IF NOT EXISTS ix_core_password_reset_tokens_expires_at ON core.password_reset_tokens(expires_at);
    CREATE INDEX IF NOT EXISTS ix_core_password_reset_tokens_is_used ON core.password_reset_tokens(is_used);
END $$;

-- =====================================================
-- 2.8 USER ACCESS CONTROL
-- =====================================================

CREATE TABLE IF NOT EXISTS core.txn_user_access_control (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES core.mst_users(id) ON DELETE CASCADE,
    tenant_id INTEGER NOT NULL REFERENCES core.mst_tenants(id) ON DELETE CASCADE,
    hospital_id INTEGER,
    department_id INTEGER,
    program_id INTEGER,
    access_level VARCHAR(20) NOT NULL CHECK (access_level IN ('PLATFORM', 'TENANT', 'HOSPITAL', 'DEPARTMENT', 'PROGRAM')),
    permissions JSONB DEFAULT '[]',
    is_primary BOOLEAN DEFAULT false,
    granted_by INTEGER REFERENCES core.mst_users(id),
    granted_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    expires_at TIMESTAMP,
    status VARCHAR(20) DEFAULT 'ACTIVE' CHECK (status IN ('ACTIVE', 'REVOKED', 'EXPIRED')),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_access_user ON core.txn_user_access_control(user_id);
CREATE INDEX IF NOT EXISTS idx_access_tenant ON core.txn_user_access_control(tenant_id);
CREATE INDEX IF NOT EXISTS idx_access_hospital ON core.txn_user_access_control(hospital_id);
CREATE INDEX IF NOT EXISTS idx_access_department ON core.txn_user_access_control(department_id);
CREATE INDEX IF NOT EXISTS idx_access_program ON core.txn_user_access_control(program_id);
CREATE INDEX IF NOT EXISTS idx_access_status ON core.txn_user_access_control(status);
CREATE INDEX IF NOT EXISTS idx_access_level ON core.txn_user_access_control(access_level);

COMMENT ON TABLE core.txn_user_access_control IS 'User access control - grants additional permissions beyond role-based permissions';

-- =====================================================
-- 2.9 PLATFORM CONFIGURATION
-- =====================================================

CREATE TABLE IF NOT EXISTS core.cfg_platform_config (
    id SERIAL PRIMARY KEY,
    config_key VARCHAR(100) UNIQUE NOT NULL,
    config_value TEXT,
    data_type VARCHAR(20) CHECK (data_type IN ('STRING', 'NUMBER', 'BOOLEAN', 'JSON')),
    category VARCHAR(50),
    description TEXT,
    is_sensitive BOOLEAN DEFAULT false,
    editable BOOLEAN DEFAULT true,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_config_key ON core.cfg_platform_config(config_key);
CREATE INDEX IF NOT EXISTS idx_config_category ON core.cfg_platform_config(category);

COMMENT ON TABLE core.cfg_platform_config IS 'Platform-wide configuration settings';

-- Add missing columns if table already exists (migration support)
DO $$
BEGIN
    -- Add data_type column if missing
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns 
        WHERE table_schema = 'core' 
        AND table_name = 'cfg_platform_config' 
        AND column_name = 'data_type'
    ) THEN
        ALTER TABLE core.cfg_platform_config ADD COLUMN data_type VARCHAR(20);
        ALTER TABLE core.cfg_platform_config ADD CONSTRAINT cfg_platform_config_data_type_check 
            CHECK (data_type IN ('STRING', 'NUMBER', 'BOOLEAN', 'JSON'));
    END IF;
    
    -- Add category column if missing
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns 
        WHERE table_schema = 'core' 
        AND table_name = 'cfg_platform_config' 
        AND column_name = 'category'
    ) THEN
        ALTER TABLE core.cfg_platform_config ADD COLUMN category VARCHAR(50);
    END IF;
    
    -- Add is_sensitive column if missing
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns 
        WHERE table_schema = 'core' 
        AND table_name = 'cfg_platform_config' 
        AND column_name = 'is_sensitive'
    ) THEN
        ALTER TABLE core.cfg_platform_config ADD COLUMN is_sensitive BOOLEAN DEFAULT false;
    END IF;
    
    -- Add editable column if missing
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns 
        WHERE table_schema = 'core' 
        AND table_name = 'cfg_platform_config' 
        AND column_name = 'editable'
    ) THEN
        ALTER TABLE core.cfg_platform_config ADD COLUMN editable BOOLEAN DEFAULT true;
    END IF;
    
    -- Change config_value from JSONB to TEXT if needed
    IF EXISTS (
        SELECT 1 FROM information_schema.columns 
        WHERE table_schema = 'core' 
        AND table_name = 'cfg_platform_config' 
        AND column_name = 'config_value'
        AND data_type = 'jsonb'
    ) THEN
        ALTER TABLE core.cfg_platform_config ALTER COLUMN config_value TYPE TEXT USING config_value::TEXT;
    END IF;
    
    -- Remove old columns if they exist
    IF EXISTS (
        SELECT 1 FROM information_schema.columns 
        WHERE table_schema = 'core' 
        AND table_name = 'cfg_platform_config' 
        AND column_name = 'is_encrypted'
    ) THEN
        ALTER TABLE core.cfg_platform_config DROP COLUMN is_encrypted;
    END IF;
    
    IF EXISTS (
        SELECT 1 FROM information_schema.columns 
        WHERE table_schema = 'core' 
        AND table_name = 'cfg_platform_config' 
        AND column_name = 'is_tenant_specific'
    ) THEN
        ALTER TABLE core.cfg_platform_config DROP COLUMN is_tenant_specific;
    END IF;
    
    IF EXISTS (
        SELECT 1 FROM information_schema.columns 
        WHERE table_schema = 'core' 
        AND table_name = 'cfg_platform_config' 
        AND column_name = 'updated_by'
    ) THEN
        ALTER TABLE core.cfg_platform_config DROP COLUMN updated_by;
    END IF;
    
    -- Update constraint name if needed
    IF EXISTS (
        SELECT 1 FROM pg_constraint 
        WHERE conname = 'cfg_platform_config_data_type_check'
    ) THEN
        ALTER TABLE core.cfg_platform_config DROP CONSTRAINT IF EXISTS cfg_platform_config_data_type_check;
    END IF;
    ALTER TABLE core.cfg_platform_config ADD CONSTRAINT cfg_platform_config_data_type_check 
        CHECK (data_type IN ('STRING', 'NUMBER', 'BOOLEAN', 'JSON'));
    
    -- Update indexes
    DROP INDEX IF EXISTS core.idx_platform_config_key;
    DROP INDEX IF EXISTS core.idx_platform_config_tenant_specific;
    CREATE INDEX IF NOT EXISTS idx_config_key ON core.cfg_platform_config(config_key);
    CREATE INDEX IF NOT EXISTS idx_config_category ON core.cfg_platform_config(category);
END $$;

-- =====================================================
-- 2.10 AUDIT LOGS
-- =====================================================

CREATE TABLE IF NOT EXISTS core.txn_audit_log (
    id SERIAL PRIMARY KEY,
    tenant_id INTEGER REFERENCES core.mst_tenants(id) ON DELETE CASCADE,
    department_id INTEGER,
    user_id INTEGER REFERENCES core.mst_users(id) ON DELETE SET NULL,
    username VARCHAR(100),
    resource_type VARCHAR(50) NOT NULL,
    resource_id INTEGER,
    action_type VARCHAR(50) NOT NULL,
    action_category VARCHAR(50),
    severity VARCHAR(20) NOT NULL,
    old_value JSONB,
    new_value JSONB,
    description TEXT,
    ip_address INET,
    user_agent TEXT,
    session_id VARCHAR(100),
    request_id VARCHAR(100),
    endpoint VARCHAR(255),
    http_method VARCHAR(10),
    metadata JSONB NOT NULL DEFAULT '{}',
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Enable Row Level Security
ALTER TABLE IF EXISTS core.txn_audit_log ENABLE ROW LEVEL SECURITY;

-- Create indexes (idx_* naming convention)
CREATE INDEX IF NOT EXISTS idx_audit_log_tenant_id ON core.txn_audit_log(tenant_id);
CREATE INDEX IF NOT EXISTS idx_audit_log_department_id ON core.txn_audit_log(department_id);
CREATE INDEX IF NOT EXISTS idx_audit_log_user_id ON core.txn_audit_log(user_id);
CREATE INDEX IF NOT EXISTS idx_audit_log_action_type ON core.txn_audit_log(action_type);
CREATE INDEX IF NOT EXISTS idx_audit_log_action_category ON core.txn_audit_log(action_category);
CREATE INDEX IF NOT EXISTS idx_audit_log_severity ON core.txn_audit_log(severity);
CREATE INDEX IF NOT EXISTS idx_audit_log_created_at ON core.txn_audit_log(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_audit_log_resource ON core.txn_audit_log(resource_type, resource_id);
CREATE INDEX IF NOT EXISTS idx_audit_log_metadata_gin ON core.txn_audit_log USING GIN(metadata);

-- Composite indexes
CREATE INDEX IF NOT EXISTS idx_audit_log_tenant_created ON core.txn_audit_log(tenant_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_audit_log_tenant_action ON core.txn_audit_log(tenant_id, action_type, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_audit_log_tenant_resource ON core.txn_audit_log(tenant_id, resource_type, resource_id);
CREATE INDEX IF NOT EXISTS idx_audit_log_dept_created ON core.txn_audit_log(department_id, created_at DESC) WHERE department_id IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_audit_log_dept_action ON core.txn_audit_log(department_id, action_type, created_at DESC) WHERE department_id IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_audit_log_user_created ON core.txn_audit_log(user_id, created_at DESC) WHERE user_id IS NOT NULL;

-- Additional indexes (ix_core_* naming convention)
CREATE INDEX IF NOT EXISTS ix_core_txn_audit_log_id ON core.txn_audit_log(id);
CREATE INDEX IF NOT EXISTS ix_core_txn_audit_log_tenant_id ON core.txn_audit_log(tenant_id);
CREATE INDEX IF NOT EXISTS ix_core_txn_audit_log_department_id ON core.txn_audit_log(department_id);
CREATE INDEX IF NOT EXISTS ix_core_txn_audit_log_user_id ON core.txn_audit_log(user_id);
CREATE INDEX IF NOT EXISTS ix_core_txn_audit_log_action_type ON core.txn_audit_log(action_type);
CREATE INDEX IF NOT EXISTS ix_core_txn_audit_log_action_category ON core.txn_audit_log(action_category);
CREATE INDEX IF NOT EXISTS ix_core_txn_audit_log_severity ON core.txn_audit_log(severity);
CREATE INDEX IF NOT EXISTS ix_core_txn_audit_log_created_at ON core.txn_audit_log(created_at);
CREATE INDEX IF NOT EXISTS ix_core_txn_audit_log_resource_type ON core.txn_audit_log(resource_type);
CREATE INDEX IF NOT EXISTS ix_core_txn_audit_log_resource_id ON core.txn_audit_log(resource_id);

COMMENT ON TABLE core.txn_audit_log IS 'Immutable audit log for all system and user actions';
COMMENT ON COLUMN core.txn_audit_log.resource_type IS 'Type of resource being audited (e.g., user, schedule, rule)';
COMMENT ON COLUMN core.txn_audit_log.resource_id IS 'ID of the resource being audited';
COMMENT ON COLUMN core.txn_audit_log.action_type IS 'Type of action (CREATE, UPDATE, DELETE, VIEW, SCHEDULE_RUN, etc.)';
COMMENT ON COLUMN core.txn_audit_log.action_category IS 'Category of action (AUTH, SCHEDULING, RULE_MANAGEMENT, etc.)';
COMMENT ON COLUMN core.txn_audit_log.severity IS 'Severity level (DEBUG, INFO, WARNING, ERROR, CRITICAL)';
COMMENT ON COLUMN core.txn_audit_log.old_value IS 'Previous state (for UPDATE/DELETE operations)';
COMMENT ON COLUMN core.txn_audit_log.new_value IS 'New state (for CREATE/UPDATE operations)';
COMMENT ON COLUMN core.txn_audit_log.metadata IS 'Additional context as JSON (e.g., request body, response status)';

-- Add missing columns and migrate existing table if it exists (migration support)
DO $$
BEGIN
    -- Rename table if it exists with old name
    IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_schema = 'core' AND table_name = 'txn_audit_logs') THEN
        ALTER TABLE core.txn_audit_logs RENAME TO txn_audit_log;
    END IF;
    
    -- Add department_id column if missing
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns 
        WHERE table_schema = 'core' 
        AND table_name = 'txn_audit_log' 
        AND column_name = 'department_id'
    ) THEN
        ALTER TABLE core.txn_audit_log ADD COLUMN department_id INTEGER;
    END IF;
    
    -- Add username column if missing
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns 
        WHERE table_schema = 'core' 
        AND table_name = 'txn_audit_log' 
        AND column_name = 'username'
    ) THEN
        ALTER TABLE core.txn_audit_log ADD COLUMN username VARCHAR(100);
    END IF;
    
    -- Rename entity_type to resource_type if it exists
    IF EXISTS (
        SELECT 1 FROM information_schema.columns 
        WHERE table_schema = 'core' 
        AND table_name = 'txn_audit_log' 
        AND column_name = 'entity_type'
    ) THEN
        ALTER TABLE core.txn_audit_log RENAME COLUMN entity_type TO resource_type;
    END IF;
    
    -- Rename entity_id to resource_id if it exists
    IF EXISTS (
        SELECT 1 FROM information_schema.columns 
        WHERE table_schema = 'core' 
        AND table_name = 'txn_audit_log' 
        AND column_name = 'entity_id'
    ) THEN
        ALTER TABLE core.txn_audit_log RENAME COLUMN entity_id TO resource_id;
    END IF;
    
    -- Rename old_values to old_value if it exists
    IF EXISTS (
        SELECT 1 FROM information_schema.columns 
        WHERE table_schema = 'core' 
        AND table_name = 'txn_audit_log' 
        AND column_name = 'old_values'
    ) THEN
        ALTER TABLE core.txn_audit_log RENAME COLUMN old_values TO old_value;
    END IF;
    
    -- Rename new_values to new_value if it exists
    IF EXISTS (
        SELECT 1 FROM information_schema.columns 
        WHERE table_schema = 'core' 
        AND table_name = 'txn_audit_log' 
        AND column_name = 'new_values'
    ) THEN
        ALTER TABLE core.txn_audit_log RENAME COLUMN new_values TO new_value;
    END IF;
    
    -- Add severity column if missing
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns 
        WHERE table_schema = 'core' 
        AND table_name = 'txn_audit_log' 
        AND column_name = 'severity'
    ) THEN
        ALTER TABLE core.txn_audit_log ADD COLUMN severity VARCHAR(20) NOT NULL DEFAULT 'INFO';
    END IF;
    
    -- Add request_id column if missing
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns 
        WHERE table_schema = 'core' 
        AND table_name = 'txn_audit_log' 
        AND column_name = 'request_id'
    ) THEN
        ALTER TABLE core.txn_audit_log ADD COLUMN request_id VARCHAR(100);
    END IF;
    
    -- Add endpoint column if missing
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns 
        WHERE table_schema = 'core' 
        AND table_name = 'txn_audit_log' 
        AND column_name = 'endpoint'
    ) THEN
        ALTER TABLE core.txn_audit_log ADD COLUMN endpoint VARCHAR(255);
    END IF;
    
    -- Add http_method column if missing
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns 
        WHERE table_schema = 'core' 
        AND table_name = 'txn_audit_log' 
        AND column_name = 'http_method'
    ) THEN
        ALTER TABLE core.txn_audit_log ADD COLUMN http_method VARCHAR(10);
    END IF;
    
    -- Update metadata to be NOT NULL if it's nullable
    IF EXISTS (
        SELECT 1 FROM information_schema.columns 
        WHERE table_schema = 'core' 
        AND table_name = 'txn_audit_log' 
        AND column_name = 'metadata'
        AND is_nullable = 'YES'
    ) THEN
        ALTER TABLE core.txn_audit_log ALTER COLUMN metadata SET NOT NULL;
        ALTER TABLE core.txn_audit_log ALTER COLUMN metadata SET DEFAULT '{}';
    END IF;
    
    -- Update created_at to be NOT NULL if it's nullable
    IF EXISTS (
        SELECT 1 FROM information_schema.columns 
        WHERE table_schema = 'core' 
        AND table_name = 'txn_audit_log' 
        AND column_name = 'created_at'
        AND is_nullable = 'YES'
    ) THEN
        ALTER TABLE core.txn_audit_log ALTER COLUMN created_at SET NOT NULL;
    END IF;
    
    -- Update foreign key constraint for user_id to ON DELETE SET NULL
    ALTER TABLE core.txn_audit_log DROP CONSTRAINT IF EXISTS txn_audit_log_user_id_fkey;
    ALTER TABLE core.txn_audit_log ADD CONSTRAINT txn_audit_log_user_id_fkey 
        FOREIGN KEY (user_id) REFERENCES core.mst_users(id) ON DELETE SET NULL;
    
    -- Enable Row Level Security
    ALTER TABLE core.txn_audit_log ENABLE ROW LEVEL SECURITY;
    
    -- Create all indexes
    CREATE INDEX IF NOT EXISTS idx_audit_log_tenant_id ON core.txn_audit_log(tenant_id);
    CREATE INDEX IF NOT EXISTS idx_audit_log_department_id ON core.txn_audit_log(department_id);
    CREATE INDEX IF NOT EXISTS idx_audit_log_user_id ON core.txn_audit_log(user_id);
    CREATE INDEX IF NOT EXISTS idx_audit_log_action_type ON core.txn_audit_log(action_type);
    CREATE INDEX IF NOT EXISTS idx_audit_log_action_category ON core.txn_audit_log(action_category);
    CREATE INDEX IF NOT EXISTS idx_audit_log_severity ON core.txn_audit_log(severity);
    CREATE INDEX IF NOT EXISTS idx_audit_log_created_at ON core.txn_audit_log(created_at DESC);
    CREATE INDEX IF NOT EXISTS idx_audit_log_resource ON core.txn_audit_log(resource_type, resource_id);
    CREATE INDEX IF NOT EXISTS idx_audit_log_metadata_gin ON core.txn_audit_log USING GIN(metadata);
    CREATE INDEX IF NOT EXISTS idx_audit_log_tenant_created ON core.txn_audit_log(tenant_id, created_at DESC);
    CREATE INDEX IF NOT EXISTS idx_audit_log_tenant_action ON core.txn_audit_log(tenant_id, action_type, created_at DESC);
    CREATE INDEX IF NOT EXISTS idx_audit_log_tenant_resource ON core.txn_audit_log(tenant_id, resource_type, resource_id);
    CREATE INDEX IF NOT EXISTS idx_audit_log_dept_created ON core.txn_audit_log(department_id, created_at DESC) WHERE department_id IS NOT NULL;
    CREATE INDEX IF NOT EXISTS idx_audit_log_dept_action ON core.txn_audit_log(department_id, action_type, created_at DESC) WHERE department_id IS NOT NULL;
    CREATE INDEX IF NOT EXISTS idx_audit_log_user_created ON core.txn_audit_log(user_id, created_at DESC) WHERE user_id IS NOT NULL;
    CREATE INDEX IF NOT EXISTS ix_core_txn_audit_log_id ON core.txn_audit_log(id);
    CREATE INDEX IF NOT EXISTS ix_core_txn_audit_log_tenant_id ON core.txn_audit_log(tenant_id);
    CREATE INDEX IF NOT EXISTS ix_core_txn_audit_log_department_id ON core.txn_audit_log(department_id);
    CREATE INDEX IF NOT EXISTS ix_core_txn_audit_log_user_id ON core.txn_audit_log(user_id);
    CREATE INDEX IF NOT EXISTS ix_core_txn_audit_log_action_type ON core.txn_audit_log(action_type);
    CREATE INDEX IF NOT EXISTS ix_core_txn_audit_log_action_category ON core.txn_audit_log(action_category);
    CREATE INDEX IF NOT EXISTS ix_core_txn_audit_log_severity ON core.txn_audit_log(severity);
    CREATE INDEX IF NOT EXISTS ix_core_txn_audit_log_created_at ON core.txn_audit_log(created_at);
    CREATE INDEX IF NOT EXISTS ix_core_txn_audit_log_resource_type ON core.txn_audit_log(resource_type);
    CREATE INDEX IF NOT EXISTS ix_core_txn_audit_log_resource_id ON core.txn_audit_log(resource_id);
END $$;

-- =====================================================
-- ROW LEVEL SECURITY POLICIES FOR AUDIT LOG
-- =====================================================

-- Drop existing policies if they exist
DROP POLICY IF EXISTS audit_log_department_isolation ON core.txn_audit_log;
DROP POLICY IF EXISTS audit_log_no_deletes ON core.txn_audit_log;
DROP POLICY IF EXISTS audit_log_no_updates ON core.txn_audit_log;
DROP POLICY IF EXISTS audit_log_rbac_read ON core.txn_audit_log;
DROP POLICY IF EXISTS audit_log_service_write ON core.txn_audit_log;
DROP POLICY IF EXISTS audit_log_tenant_isolation ON core.txn_audit_log;

-- Policy: Department isolation
CREATE POLICY audit_log_department_isolation
    ON core.txn_audit_log
    AS PERMISSIVE
    FOR SELECT
    TO public
    USING (
        (current_setting('app.current_role', true) = ANY (ARRAY['PLATFORM_ADMIN', 'TENANT_ADMIN'])) OR
        (current_setting('app.current_role', true) = 'HOSPITAL_ADMIN') OR
        (department_id IS NULL) OR
        (department_id = (NULLIF(current_setting('app.current_department_id', true), ''))::integer) OR
        (user_id = (NULLIF(current_setting('app.current_user_id', true), ''))::integer)
    );

-- Policy: No deletes (immutable audit log)
CREATE POLICY audit_log_no_deletes
    ON core.txn_audit_log
    AS PERMISSIVE
    FOR DELETE
    TO public
    USING (false);

-- Policy: No updates (immutable audit log)
CREATE POLICY audit_log_no_updates
    ON core.txn_audit_log
    AS PERMISSIVE
    FOR UPDATE
    TO public
    USING (false);

-- Policy: RBAC read access
CREATE POLICY audit_log_rbac_read
    ON core.txn_audit_log
    AS PERMISSIVE
    FOR SELECT
    TO public
    USING (
        (current_setting('app.has_audit_read', true) = 'true') OR
        (current_setting('app.current_role', true) = ANY (ARRAY['PLATFORM_ADMIN', 'TENANT_ADMIN', 'HOSPITAL_ADMIN']))
    );

-- Policy: Service write access
CREATE POLICY audit_log_service_write
    ON core.txn_audit_log
    AS PERMISSIVE
    FOR INSERT
    TO public
    WITH CHECK (
        (current_setting('app.is_service_token', true) = 'true') OR
        (current_setting('app.has_audit_write', true) = 'true') OR
        (current_setting('app.current_role', true) = ANY (ARRAY['PLATFORM_ADMIN', 'TENANT_ADMIN']))
    );

-- Policy: Tenant isolation
CREATE POLICY audit_log_tenant_isolation
    ON core.txn_audit_log
    AS PERMISSIVE
    FOR SELECT
    TO public
    USING (
        (current_setting('app.current_role', true) = 'PLATFORM_ADMIN') OR
        (tenant_id = (current_setting('app.current_tenant_id', true))::integer) OR
        (tenant_id = (NULLIF(current_setting('app.current_tenant_id', true), ''))::integer)
    );

-- =====================================================
-- PART 3: CREATE FUNCTIONS
-- =====================================================

-- =====================================================
-- 3.1 FUNCTION: Update timestamp
-- =====================================================

CREATE OR REPLACE FUNCTION core.update_timestamp()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$;

COMMENT ON FUNCTION core.update_timestamp IS 'Trigger function to automatically update updated_at timestamp';

-- =====================================================
-- 3.2 FUNCTION: Get tenant schema name
-- =====================================================

CREATE OR REPLACE FUNCTION core.get_tenant_schema_name(p_tenant_id INTEGER)
RETURNS VARCHAR
LANGUAGE plpgsql
IMMUTABLE
AS $$
BEGIN
    RETURN 'tenant_' || p_tenant_id::VARCHAR;
END;
$$;

COMMENT ON FUNCTION core.get_tenant_schema_name IS 'Returns the schema name for a given tenant ID';

-- =====================================================
-- 3.3 FUNCTION: Create tenant schema and all tables
-- =====================================================

CREATE OR REPLACE FUNCTION core.create_tenant_schema(p_tenant_id INTEGER)
RETURNS VOID
LANGUAGE plpgsql
SECURITY DEFINER
AS $$
DECLARE
    v_schema_name VARCHAR;
BEGIN
    -- Get schema name
    v_schema_name := core.get_tenant_schema_name(p_tenant_id);
    
    -- Check if schema already exists
    IF EXISTS (SELECT 1 FROM information_schema.schemata WHERE schema_name = v_schema_name) THEN
        RAISE NOTICE 'Schema % already exists, skipping creation', v_schema_name;
        RETURN;
    END IF;
    
    -- Create the schema
    EXECUTE format('CREATE SCHEMA IF NOT EXISTS %I', v_schema_name);
    RAISE NOTICE 'Created schema: %', v_schema_name;
    
    -- =====================================================
    -- Create departments table
    -- =====================================================
    EXECUTE format('
        CREATE TABLE %I.departments (
            id SERIAL PRIMARY KEY,
            tenant_id INTEGER NOT NULL REFERENCES core.mst_tenants(id) ON DELETE CASCADE,
            name VARCHAR(100) NOT NULL,
            code VARCHAR(20),
            specialty VARCHAR(100),
            configuration JSONB DEFAULT ''{}'',
            status VARCHAR(20) DEFAULT ''ACTIVE'' CHECK (status IN (''ACTIVE'', ''INACTIVE'', ''Active'', ''Inactive'')),
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            created_by INTEGER REFERENCES core.mst_users(id)
        )', v_schema_name);
    
    EXECUTE format('CREATE INDEX idx_departments_tenant ON %I.departments(tenant_id)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_departments_code ON %I.departments(code)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_departments_status ON %I.departments(status)', v_schema_name);
    
    -- Fix existing status constraint if it doesn't allow ACTIVE/INACTIVE
    EXECUTE format('ALTER TABLE %I.departments DROP CONSTRAINT IF EXISTS departments_status_check', v_schema_name);
    EXECUTE format('ALTER TABLE %I.departments ADD CONSTRAINT departments_status_check CHECK (status IN (''ACTIVE'', ''INACTIVE'', ''Active'', ''Inactive''))', v_schema_name);
    
    -- =====================================================
    -- Create roles table (Tenant-specific roles)
    -- =====================================================
    EXECUTE format('
        CREATE TABLE %I.roles (
            id SERIAL PRIMARY KEY,
            tenant_id INTEGER NOT NULL REFERENCES core.mst_tenants(id) ON DELETE CASCADE,
            core_role_id INTEGER REFERENCES core.mst_roles(id),
            role_code VARCHAR(30) NOT NULL,
            role_name VARCHAR(100) NOT NULL,
            description TEXT,
            permissions JSONB DEFAULT ''[]'',
            is_active BOOLEAN DEFAULT true,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            CONSTRAINT uq_roles_tenant_code UNIQUE (tenant_id, role_code)
        )', v_schema_name);
    
    EXECUTE format('CREATE INDEX idx_roles_tenant ON %I.roles(tenant_id)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_roles_core_role ON %I.roles(core_role_id)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_roles_code ON %I.roles(role_code)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_roles_active ON %I.roles(is_active)', v_schema_name);
    
    EXECUTE format('COMMENT ON TABLE %I.roles IS ''Tenant-specific role definitions allowing customization of roles and permissions''', v_schema_name);
    
    -- =====================================================
    -- Create tenant_users table (Tenant-scoped user details)
    -- =====================================================
    EXECUTE format('
        CREATE TABLE %I.tenant_users (
            id SERIAL PRIMARY KEY,
            user_id INTEGER,
            core_user_id INTEGER NOT NULL REFERENCES core.mst_users(id) ON DELETE CASCADE,
            tenant_id INTEGER NOT NULL REFERENCES core.mst_tenants(id) ON DELETE CASCADE,
            role_id INTEGER REFERENCES %I.roles(id),
            
            -- Department access (array of department IDs)
            department_ids INTEGER[] DEFAULT ARRAY[]::INTEGER[],
            primary_department_id INTEGER REFERENCES %I.departments(id) ON DELETE SET NULL,
            
            -- Resident-specific fields (nullable)
            pgy_level SMALLINT CHECK (pgy_level BETWEEN 1 AND 7),
            cohort VARCHAR(1) CHECK (cohort IN (''A'', ''B'', ''C'', ''D'') OR cohort IS NULL),
            track VARCHAR(50),
            
            -- Chief Resident-specific fields (nullable)
            chief_resident_dept_id INTEGER REFERENCES %I.departments(id) ON DELETE SET NULL,
            assigned_from TIMESTAMP,
            assigned_to TIMESTAMP,
            is_active BOOLEAN DEFAULT true,
            is_deleted BOOLEAN DEFAULT false,
            remarks TEXT,
            
            -- Status
            status VARCHAR(20) DEFAULT ''ACTIVE'' CHECK (status IN (''ACTIVE'', ''INACTIVE'', ''SUSPENDED'', ''DELETED'')),
            
            -- Timestamps
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            created_by INTEGER REFERENCES core.mst_users(id),
            updated_by INTEGER REFERENCES core.mst_users(id),
            
            CONSTRAINT uq_tenant_users_core_user_tenant UNIQUE (core_user_id, tenant_id)
        )', v_schema_name, v_schema_name, v_schema_name, v_schema_name);
    
    EXECUTE format('CREATE INDEX idx_tenant_users_user_id ON %I.tenant_users(user_id)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_tenant_users_core_user ON %I.tenant_users(core_user_id)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_tenant_users_tenant ON %I.tenant_users(tenant_id)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_tenant_users_role ON %I.tenant_users(role_id)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_tenant_users_department_ids ON %I.tenant_users USING GIN(department_ids)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_tenant_users_primary_dept ON %I.tenant_users(primary_department_id)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_tenant_users_chief_dept ON %I.tenant_users(chief_resident_dept_id)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_tenant_users_status ON %I.tenant_users(status)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_tenant_users_pgy ON %I.tenant_users(pgy_level) WHERE pgy_level IS NOT NULL', v_schema_name);
    
    EXECUTE format('COMMENT ON TABLE %I.tenant_users IS ''Tenant-scoped user details linking to core.mst_users for authentication and profile data''', v_schema_name);
    EXECUTE format('COMMENT ON COLUMN %I.tenant_users.user_id IS ''Legacy or alternative user identifier''', v_schema_name);
    EXECUTE format('COMMENT ON COLUMN %I.tenant_users.core_user_id IS ''Reference to core.mst_users for authentication and global user data''', v_schema_name);
    EXECUTE format('COMMENT ON COLUMN %I.tenant_users.department_ids IS ''Array of department IDs this user has access to''', v_schema_name);
    EXECUTE format('COMMENT ON COLUMN %I.tenant_users.primary_department_id IS ''Primary department for this user (typically for residents)''', v_schema_name);
    
    -- =====================================================
    -- Create residents table
    -- resident_master_id: stable identity across academic years (for rollover / move to next year)
    -- =====================================================
    EXECUTE format('
        CREATE TABLE %I.residents (
            id SERIAL PRIMARY KEY,
            resident_master_id UUID DEFAULT gen_random_uuid() NOT NULL,
            core_user_id INTEGER NOT NULL REFERENCES core.mst_users(id) ON DELETE CASCADE,
            tenant_id INTEGER,
            department_id INTEGER REFERENCES %I.departments(id) ON DELETE CASCADE,
            first_name VARCHAR(50) NOT NULL,
            last_name VARCHAR(50) NOT NULL,
            email VARCHAR(100) NOT NULL,
            phone VARCHAR(20),
            avatar TEXT,
            password_hash VARCHAR(255),
            auth_provider VARCHAR(30) DEFAULT ''LOCAL'' NOT NULL,
            cognito_user_id VARCHAR(100),
            pgy_level SMALLINT NOT NULL CHECK (pgy_level BETWEEN 1 AND 7),
            cohort VARCHAR(1) CHECK (cohort IN (''A'', ''B'', ''C'', ''D'') OR cohort IS NULL),
            track VARCHAR(50),
            academic_year VARCHAR(10),
            status VARCHAR(20) DEFAULT ''Active'' CHECK (status IN (''Active'', ''Inactive'')),
            preferences JSONB DEFAULT ''{}'',
            metadata JSONB DEFAULT ''{}'',
            last_login TIMESTAMP,
            failed_login_attempts INTEGER DEFAULT 0 NOT NULL,
            account_locked_until TIMESTAMP,
            password_reset_token VARCHAR(255),
            password_reset_expires TIMESTAMP,
            email_verified BOOLEAN DEFAULT false NOT NULL,
            two_factor_enabled BOOLEAN DEFAULT false NOT NULL,
            two_factor_secret VARCHAR(100),
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            CONSTRAINT chk_residents_auth_provider CHECK (auth_provider IN (''LOCAL'', ''AWS_COGNITO'', ''SAML'', ''OAUTH'')),
            CONSTRAINT uq_residents_tenant_dept_year_master UNIQUE (tenant_id, department_id, academic_year, resident_master_id),
            CONSTRAINT uq_residents_tenant_dept_year_email UNIQUE (tenant_id, department_id, academic_year, email)
        )', v_schema_name, v_schema_name);
    
    EXECUTE format('CREATE INDEX idx_residents_master_id ON %I.residents(resident_master_id)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_residents_core_user ON %I.residents(core_user_id)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_residents_tenant ON %I.residents(tenant_id)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_residents_department ON %I.residents(department_id)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_residents_email ON %I.residents(email)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_residents_pgy ON %I.residents(pgy_level)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_residents_academic_year ON %I.residents(academic_year)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_residents_status ON %I.residents(status)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_residents_name ON %I.residents(last_name, first_name)', v_schema_name);
    
    EXECUTE format('COMMENT ON TABLE %I.residents IS ''Resident data with full profile and authentication fields. Links to core.mst_users via core_user_id. Each row is one academic-year instance; resident_master_id links same person across years.''', v_schema_name);
    EXECUTE format('COMMENT ON COLUMN %I.residents.resident_master_id IS ''Stable identity for the same person across academic years; used for rollover linkage.''', v_schema_name);
    
    -- =====================================================
    -- Create rotations table
    -- =====================================================
    EXECUTE format('
        CREATE TABLE %I.rotations (
            id SERIAL PRIMARY KEY,
            tenant_id INTEGER,
            department_id INTEGER REFERENCES %I.departments(id) ON DELETE CASCADE,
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
            status VARCHAR(20) DEFAULT ''Active'',
            duty_hours_per_week SMALLINT,
            -- Cohort-based scheduling fields
            rotation_category VARCHAR(20) DEFAULT ''INPATIENT'',
            shift_type VARCHAR(10) DEFAULT ''DAY'',
            is_clinic BOOLEAN DEFAULT false,
            is_floor BOOLEAN DEFAULT false,
            pgy_block_limits JSONB,
            forbidden_pgy JSONB,
            is_mandatory BOOLEAN DEFAULT false,
            mandatory_block SMALLINT,
            mandatory_pgy JSONB,
            requires_pairing BOOLEAN DEFAULT false,
            pairing_count SMALLINT,
            pairing_pgy JSONB,
            allows_night BOOLEAN DEFAULT false,
            night_rotation_code VARCHAR(20),
            day_rotation_code VARCHAR(20),
            track_eligibility JSONB,
            display_order SMALLINT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            CONSTRAINT chk_rotation_category CHECK (rotation_category IN (''INPATIENT'', ''OUTPATIENT'', ''ELECTIVE'', ''CLINIC'', ''VACATION'', ''NIGHT'', ''JEOPARDY'') OR rotation_category IS NULL),
            CONSTRAINT chk_shift_type CHECK (shift_type IN (''DAY'', ''NIGHT'') OR shift_type IS NULL)
        )', v_schema_name, v_schema_name);
    
    EXECUTE format('CREATE INDEX idx_rotations_tenant ON %I.rotations(tenant_id)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_rotations_department ON %I.rotations(department_id)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_rotations_code ON %I.rotations(code)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_rotations_status ON %I.rotations(status)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_rotations_elective ON %I.rotations(is_elective)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_rotations_category ON %I.rotations(rotation_category)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_rotations_shift_type ON %I.rotations(shift_type)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_rotations_is_clinic ON %I.rotations(is_clinic)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_rotations_is_floor ON %I.rotations(is_floor)', v_schema_name);
    
    -- =====================================================
    -- Create blocks table
    -- =====================================================
    EXECUTE format('
        CREATE TABLE %I.blocks (
            id SERIAL PRIMARY KEY,
            tenant_id INTEGER,
            department_id INTEGER REFERENCES %I.departments(id) ON DELETE CASCADE,
            academic_year VARCHAR(10) NOT NULL,
            block_number SMALLINT NOT NULL CHECK (block_number BETWEEN 1 AND 26),
            start_date DATE NOT NULL,
            end_date DATE NOT NULL CHECK (end_date > start_date),
            is_active BOOLEAN DEFAULT false,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(academic_year, block_number)
        )', v_schema_name, v_schema_name);
    
    EXECUTE format('CREATE INDEX idx_blocks_tenant ON %I.blocks(tenant_id)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_blocks_department ON %I.blocks(department_id)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_blocks_academic_year ON %I.blocks(academic_year)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_blocks_number ON %I.blocks(block_number)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_blocks_active ON %I.blocks(is_active)', v_schema_name);
    
    -- =====================================================
    -- Create schedule_runs table
    -- =====================================================
    EXECUTE format('
        CREATE TABLE %I.schedule_runs (
            id SERIAL PRIMARY KEY,
            tenant_id INTEGER NOT NULL,
            department_id INTEGER NOT NULL REFERENCES %I.departments(id) ON DELETE CASCADE,
            academic_year VARCHAR(10) NOT NULL,
            start_block INTEGER NOT NULL,
            end_block INTEGER NOT NULL,
            status VARCHAR(20) NOT NULL DEFAULT ''INITIATED'' CHECK (status IN (''INITIATED'', ''RUNNING'', ''COMPLETED'', ''FAILED'', ''CANCELLED'', ''PUBLISHED'', ''ARCHIVED'')),
            algorithm_version VARCHAR(20) DEFAULT ''v2.1.0'',
            configuration JSONB DEFAULT ''{}'',
            created_by INTEGER REFERENCES core.mst_users(id),
            execution_time_seconds FLOAT,
            fairness_score FLOAT,
            total_assignments INTEGER DEFAULT 0,
            total_violations INTEGER DEFAULT 0,
            critical_violations INTEGER DEFAULT 0,
            completed_at TIMESTAMP,
            error_message VARCHAR(500),
            published BOOLEAN DEFAULT false,
            published_at TIMESTAMP,
            published_by INTEGER REFERENCES core.mst_users(id),
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )', v_schema_name, v_schema_name);
    
    EXECUTE format('CREATE INDEX idx_schedule_runs_tenant ON %I.schedule_runs(tenant_id)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_schedule_runs_department ON %I.schedule_runs(department_id)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_schedule_runs_academic_year ON %I.schedule_runs(academic_year)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_schedule_runs_status ON %I.schedule_runs(status)', v_schema_name);
    
    -- =====================================================
    -- Create assignments table
    -- =====================================================
    EXECUTE format('
        CREATE TABLE %I.assignments (
            id SERIAL PRIMARY KEY,
            tenant_id INTEGER,
            department_id INTEGER,
            schedule_run_id INTEGER REFERENCES %I.schedule_runs(id),
            resident_id INTEGER NOT NULL REFERENCES %I.residents(id) ON DELETE CASCADE,
            rotation_id INTEGER NOT NULL REFERENCES %I.rotations(id) ON DELETE CASCADE,
            block_id INTEGER NOT NULL REFERENCES %I.blocks(id) ON DELETE CASCADE,
            status VARCHAR(20) DEFAULT ''Assigned'' CHECK (status IN (''Assigned'', ''Confirmed'', ''Validated'')),
            source VARCHAR(20) DEFAULT ''Manual'' CHECK (source IN (''Manual'', ''Auto-generated'')),
            fairness_score NUMERIC(5, 2),
            validation_status VARCHAR(20) CHECK (validation_status IN (''Pass'', ''Warning'', ''Failed'') OR validation_status IS NULL),
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            CONSTRAINT uq_schedule_resident_block UNIQUE (schedule_run_id, resident_id, block_id)
        )', v_schema_name, v_schema_name, v_schema_name, v_schema_name, v_schema_name);
    
    EXECUTE format('CREATE INDEX idx_assignments_tenant ON %I.assignments(tenant_id)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_assignments_department ON %I.assignments(department_id)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_assignments_schedule_run ON %I.assignments(schedule_run_id)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_assignments_resident ON %I.assignments(resident_id)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_assignments_rotation ON %I.assignments(rotation_id)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_assignments_block ON %I.assignments(block_id)', v_schema_name);
    
    -- =====================================================
    -- Create rules table
    -- =====================================================
    EXECUTE format('
        CREATE TABLE %I.rules (
            id SERIAL PRIMARY KEY,
            tenant_id INTEGER,
            department_id INTEGER REFERENCES %I.departments(id) ON DELETE CASCADE,
            rule_code VARCHAR(10) NOT NULL UNIQUE,
            rule_type VARCHAR(10) NOT NULL CHECK (rule_type IN (''Hard'', ''Soft'')),
            description TEXT NOT NULL,
            severity VARCHAR(10) CHECK (severity IN (''Critical'', ''Major'', ''Minor'') OR severity IS NULL),
            parameters JSONB,
            active BOOLEAN DEFAULT true,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )', v_schema_name, v_schema_name);
    
    EXECUTE format('CREATE INDEX idx_rules_tenant ON %I.rules(tenant_id)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_rules_department ON %I.rules(department_id)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_rules_code ON %I.rules(rule_code)', v_schema_name);
    
    -- =====================================================
    -- Create violations table
    -- =====================================================
    EXECUTE format('
        CREATE TABLE %I.violations (
            id SERIAL PRIMARY KEY,
            tenant_id INTEGER,
            department_id INTEGER,
            schedule_run_id INTEGER REFERENCES %I.schedule_runs(id),
            assignment_id INTEGER REFERENCES %I.assignments(id) ON DELETE CASCADE,
            rule_id INTEGER NOT NULL REFERENCES %I.rules(id) ON DELETE RESTRICT,
            resident_id INTEGER REFERENCES %I.residents(id) ON DELETE CASCADE,
            block_id INTEGER REFERENCES %I.blocks(id) ON DELETE CASCADE,
            message TEXT NOT NULL,
            severity VARCHAR(10) CHECK (severity IN (''Critical'', ''Major'', ''Minor'') OR severity IS NULL),
            resolved BOOLEAN DEFAULT false,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )', v_schema_name, v_schema_name, v_schema_name, v_schema_name, v_schema_name, v_schema_name);
    
    EXECUTE format('CREATE INDEX idx_violations_tenant ON %I.violations(tenant_id)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_violations_schedule_run ON %I.violations(schedule_run_id)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_violations_resolved ON %I.violations(resolved)', v_schema_name);
    
    -- =====================================================
    -- Create preferences table
    -- =====================================================
    EXECUTE format('
        CREATE TABLE %I.preferences (
            id SERIAL PRIMARY KEY,
            tenant_id INTEGER NOT NULL REFERENCES core.mst_tenants(id) ON DELETE CASCADE,
            department_id INTEGER NOT NULL REFERENCES %I.departments(id) ON DELETE CASCADE,
            resident_id INTEGER REFERENCES %I.residents(id) ON DELETE CASCADE,
            rotation_id INTEGER REFERENCES %I.rotations(id) ON DELETE CASCADE,
            academic_year VARCHAR(20),
            rank SMALLINT CHECK (rank >= 1),
            weight NUMERIC(4,2) CHECK (weight >= 0.0 AND weight <= 1.0),
            notes TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            CONSTRAINT uq_preference_unique UNIQUE (tenant_id, department_id, resident_id, rotation_id, academic_year)
        )', v_schema_name, v_schema_name, v_schema_name, v_schema_name);
    
    EXECUTE format('CREATE INDEX idx_preferences_tenant ON %I.preferences(tenant_id)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_preferences_department ON %I.preferences(department_id)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_preferences_resident ON %I.preferences(resident_id)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_preferences_rotation ON %I.preferences(rotation_id)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_preferences_academic_year ON %I.preferences(academic_year)', v_schema_name);
    
    -- =====================================================
    -- Create cohort_rotation_sequences table
    -- =====================================================
    EXECUTE format('
        CREATE TABLE %I.cohort_rotation_sequences (
            id SERIAL PRIMARY KEY,
            tenant_id INTEGER NOT NULL,
            department_id INTEGER NOT NULL REFERENCES %I.departments(id) ON DELETE CASCADE,
            cohort VARCHAR(1) NOT NULL CHECK (cohort IN (''A'', ''B'', ''C'', ''D'')),
            block_number SMALLINT NOT NULL CHECK (block_number BETWEEN 1 AND 26),
            academic_year VARCHAR(10) NOT NULL,
            rotation_type VARCHAR(20) NOT NULL CHECK (rotation_type IN (''CLINIC'', ''NIGHT/ELEC'', ''ROTATION'')),
            is_clinic_block BOOLEAN DEFAULT FALSE,
            notes VARCHAR(500),
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(tenant_id, department_id, cohort, block_number, academic_year)
        )', v_schema_name, v_schema_name);
    
    EXECUTE format('CREATE INDEX idx_cohort_seq_tenant ON %I.cohort_rotation_sequences(tenant_id)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_cohort_seq_department ON %I.cohort_rotation_sequences(department_id)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_cohort_seq_cohort ON %I.cohort_rotation_sequences(cohort)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_cohort_seq_block ON %I.cohort_rotation_sequences(block_number)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_cohort_seq_year ON %I.cohort_rotation_sequences(academic_year)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_cohort_seq_lookup ON %I.cohort_rotation_sequences(tenant_id, department_id, academic_year, cohort)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_cohort_seq_type ON %I.cohort_rotation_sequences(rotation_type)', v_schema_name);
    
    -- =====================================================
    -- Create reports table
    -- =====================================================
    EXECUTE format('
        CREATE TABLE %I.reports (
            id SERIAL PRIMARY KEY,
            tenant_id INTEGER NOT NULL REFERENCES core.mst_tenants(id) ON DELETE CASCADE,
            department_id INTEGER NOT NULL REFERENCES %I.departments(id) ON DELETE CASCADE,
            schedule_run_id INTEGER REFERENCES %I.schedule_runs(id) ON DELETE NO ACTION,
            run_id INTEGER REFERENCES %I.schedule_runs(id) ON DELETE NO ACTION,
            report_type VARCHAR(50) NOT NULL,
            report_name VARCHAR(200) NOT NULL,
            file_name VARCHAR(255),
            report_format VARCHAR(20),
            file_format VARCHAR(10),
            file_path VARCHAR(500),
            file_size_kb INTEGER,
            file_size_bytes BIGINT,
            status VARCHAR(20) DEFAULT ''PENDING'',
            generated_by INTEGER REFERENCES core.mst_users(id) ON DELETE NO ACTION,
            generated_at TIMESTAMP,
            expires_at TIMESTAMP,
            download_count INTEGER DEFAULT 0,
            parameters JSONB DEFAULT ''{}'',
            error_message TEXT,
            metadata JSONB DEFAULT ''{}'',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            CONSTRAINT reports_report_format_check CHECK (report_format IN (''PDF'', ''EXCEL'', ''CSV'', ''JSON'')),
            CONSTRAINT reports_status_check CHECK (status IN (''PENDING'', ''GENERATING'', ''COMPLETED'', ''FAILED''))
        )', v_schema_name, v_schema_name, v_schema_name, v_schema_name);
    
    -- Create indexes
    EXECUTE format('CREATE INDEX idx_reports_tenant ON %I.reports(tenant_id)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_reports_department ON %I.reports(department_id)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_reports_status ON %I.reports(status)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_reports_type ON %I.reports(report_type)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_reports_generated ON %I.reports(generated_at)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_reports_run_id ON %I.reports(run_id)', v_schema_name);
    
    -- =====================================================
    -- Create update timestamp triggers for tenant tables
    -- =====================================================
    EXECUTE format('
        CREATE TRIGGER trg_departments_update_timestamp
        BEFORE UPDATE ON %I.departments
        FOR EACH ROW
        EXECUTE FUNCTION core.update_timestamp()', v_schema_name);
    
    EXECUTE format('
        CREATE TRIGGER trg_residents_update_timestamp
        BEFORE UPDATE ON %I.residents
        FOR EACH ROW
        EXECUTE FUNCTION core.update_timestamp()', v_schema_name);
    
    EXECUTE format('
        CREATE TRIGGER trg_preferences_update_timestamp
        BEFORE UPDATE ON %I.preferences
        FOR EACH ROW
        EXECUTE FUNCTION core.update_timestamp()', v_schema_name);
    
    EXECUTE format('
        CREATE TRIGGER trg_schedule_runs_update_timestamp
        BEFORE UPDATE ON %I.schedule_runs
        FOR EACH ROW
        EXECUTE FUNCTION core.update_timestamp()', v_schema_name);
    
    EXECUTE format('
        CREATE TRIGGER trg_tenant_users_update_timestamp
        BEFORE UPDATE ON %I.tenant_users
        FOR EACH ROW
        EXECUTE FUNCTION core.update_timestamp()', v_schema_name);
    
    EXECUTE format('
        CREATE TRIGGER trg_roles_update_timestamp
        BEFORE UPDATE ON %I.roles
        FOR EACH ROW
        EXECUTE FUNCTION core.update_timestamp()', v_schema_name);
    
    -- Grant necessary permissions
    EXECUTE format('GRANT USAGE ON SCHEMA %I TO CURRENT_USER', v_schema_name);
    EXECUTE format('GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA %I TO CURRENT_USER', v_schema_name);
    EXECUTE format('GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA %I TO CURRENT_USER', v_schema_name);
    
    -- Set default privileges for future objects
    EXECUTE format('ALTER DEFAULT PRIVILEGES IN SCHEMA %I GRANT ALL ON TABLES TO CURRENT_USER', v_schema_name);
    EXECUTE format('ALTER DEFAULT PRIVILEGES IN SCHEMA %I GRANT ALL ON SEQUENCES TO CURRENT_USER', v_schema_name);
    
    RAISE NOTICE 'Tenant schema % created successfully with all tables', v_schema_name;
    
END;
$$;

COMMENT ON FUNCTION core.create_tenant_schema IS 'Creates a new tenant schema and all tenant-specific tables. Call with tenant ID as parameter.';

-- =====================================================
-- PART 4: CREATE TRIGGERS
-- =====================================================

-- =====================================================
-- 4.1 TRIGGER FUNCTION: Auto-create tenant schema on insert
-- =====================================================

CREATE OR REPLACE FUNCTION core.trigger_create_tenant_schema()
RETURNS TRIGGER
LANGUAGE plpgsql
SECURITY DEFINER
AS $$
BEGIN
    -- Only create schema for new active tenants
    IF TG_OP = 'INSERT' AND NEW.status = 'ACTIVE' THEN
        PERFORM core.create_tenant_schema(NEW.id);
    END IF;
    
    RETURN NEW;
END;
$$;

COMMENT ON FUNCTION core.trigger_create_tenant_schema IS 'Trigger function to automatically create tenant schema when new tenant is inserted';

-- Create trigger
DROP TRIGGER IF EXISTS trg_create_tenant_schema ON core.mst_tenants;
CREATE TRIGGER trg_create_tenant_schema
    AFTER INSERT ON core.mst_tenants
    FOR EACH ROW
    WHEN (NEW.status = 'ACTIVE')
    EXECUTE FUNCTION core.trigger_create_tenant_schema();

COMMENT ON TRIGGER trg_create_tenant_schema ON core.mst_tenants IS 'Automatically creates tenant schema when a new active tenant is inserted';

-- =====================================================
-- PART 5: CREATE UPDATE TIMESTAMP TRIGGERS FOR CORE TABLES
-- =====================================================

DROP TRIGGER IF EXISTS trg_tenants_update_timestamp ON core.mst_tenants;
CREATE TRIGGER trg_tenants_update_timestamp
    BEFORE UPDATE ON core.mst_tenants
    FOR EACH ROW
    EXECUTE FUNCTION core.update_timestamp();

DROP TRIGGER IF EXISTS trg_roles_update_timestamp ON core.mst_roles;
CREATE TRIGGER trg_roles_update_timestamp
    BEFORE UPDATE ON core.mst_roles
    FOR EACH ROW
    EXECUTE FUNCTION core.update_timestamp();

DROP TRIGGER IF EXISTS trg_users_update_timestamp ON core.mst_users;
CREATE TRIGGER trg_users_update_timestamp
    BEFORE UPDATE ON core.mst_users
    FOR EACH ROW
    EXECUTE FUNCTION core.update_timestamp();

-- Note: auth_identity table and trigger removed as part of refactoring
-- All authentication is now handled through core.mst_users table

DROP TRIGGER IF EXISTS trg_user_access_control_update_timestamp ON core.txn_user_access_control;
CREATE TRIGGER trg_user_access_control_update_timestamp
    BEFORE UPDATE ON core.txn_user_access_control
    FOR EACH ROW
    EXECUTE FUNCTION core.update_timestamp();

DROP TRIGGER IF EXISTS trg_platform_config_update_timestamp ON core.cfg_platform_config;
CREATE TRIGGER trg_platform_config_update_timestamp
    BEFORE UPDATE ON core.cfg_platform_config
    FOR EACH ROW
    EXECUTE FUNCTION core.update_timestamp();

-- =====================================================
-- PART 6: DYNAMICALLY CREATE SCHEMAS FOR EXISTING TENANTS
-- =====================================================

DO $$
DECLARE
    v_tenant RECORD;
    v_schema_name VARCHAR;
    v_count INTEGER := 0;
BEGIN
    RAISE NOTICE '=====================================================';
    RAISE NOTICE 'Creating schemas for existing tenants...';
    RAISE NOTICE '=====================================================';
    
    -- Loop through all tenants and create their schemas
    FOR v_tenant IN 
        SELECT id, tenant_code, tenant_name, status 
        FROM core.mst_tenants
        ORDER BY id
    LOOP
        v_schema_name := core.get_tenant_schema_name(v_tenant.id);
        
        -- Check if schema already exists
        IF EXISTS (SELECT 1 FROM information_schema.schemata WHERE schema_name = v_schema_name) THEN
            RAISE NOTICE 'Schema % already exists for tenant % (%), skipping', v_schema_name, v_tenant.tenant_code, v_tenant.id;
        ELSE
            -- Create schema using the function
            PERFORM core.create_tenant_schema(v_tenant.id);
            v_count := v_count + 1;
            RAISE NOTICE 'Created schema % for tenant % (%)', v_schema_name, v_tenant.tenant_code, v_tenant.id;
        END IF;
    END LOOP;
    
    RAISE NOTICE '=====================================================';
    RAISE NOTICE 'Schema creation complete. Created % new schemas.', v_count;
    RAISE NOTICE '=====================================================';
END $$;

-- =====================================================
-- PART 7: VERIFICATION AND SUMMARY
-- =====================================================

DO $$
DECLARE
    v_core_tables INTEGER;
    v_functions INTEGER;
    v_triggers INTEGER;
    v_tenant_schemas INTEGER;
    v_tenant_tables INTEGER;
BEGIN
    -- Count core tables
    SELECT COUNT(*) INTO v_core_tables
    FROM information_schema.tables
    WHERE table_schema = 'core'
      AND table_type = 'BASE TABLE';
    
    -- Count functions
    SELECT COUNT(*) INTO v_functions
    FROM pg_proc p
    JOIN pg_namespace n ON p.pronamespace = n.oid
    WHERE n.nspname = 'core';
    
    -- Count triggers
    SELECT COUNT(*) INTO v_triggers
    FROM pg_trigger t
    JOIN pg_class c ON t.tgrelid = c.oid
    JOIN pg_namespace n ON c.relnamespace = n.oid
    WHERE n.nspname = 'core';
    
    -- Count tenant schemas
    SELECT COUNT(*) INTO v_tenant_schemas
    FROM information_schema.schemata
    WHERE schema_name LIKE 'tenant_%';
    
    -- Count tenant tables (sample from first tenant schema if exists)
    SELECT COUNT(*) INTO v_tenant_tables
    FROM information_schema.tables
    WHERE table_schema LIKE 'tenant_%'
      AND table_type = 'BASE TABLE';
    
    RAISE NOTICE '';
    RAISE NOTICE '=====================================================';
    RAISE NOTICE 'DATABASE SETUP COMPLETE!';
    RAISE NOTICE '=====================================================';
    RAISE NOTICE 'Core schema tables created: %', v_core_tables;
    RAISE NOTICE 'Core functions created: %', v_functions;
    RAISE NOTICE 'Core triggers created: %', v_triggers;
    RAISE NOTICE 'Tenant schemas created: %', v_tenant_schemas;
    RAISE NOTICE 'Tenant tables created: %', v_tenant_tables;
    RAISE NOTICE '';
    RAISE NOTICE 'To create a new tenant, run:';
    RAISE NOTICE '  INSERT INTO core.mst_tenants (tenant_code, tenant_name, status)';
    RAISE NOTICE '  VALUES (''TENANT_CODE'', ''Tenant Name'', ''ACTIVE'');';
    RAISE NOTICE '';
    RAISE NOTICE 'The tenant schema will be created automatically via trigger.';
    RAISE NOTICE '=====================================================';
END $$;