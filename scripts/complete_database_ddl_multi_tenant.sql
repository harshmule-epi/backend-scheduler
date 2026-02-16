-- =====================================================
-- COMPLETE DATABASE DDL - MULTI-TENANT SCHEDULING SYSTEM
-- PostgreSQL 15+
-- =====================================================
-- 
-- This script creates:
-- 1. Core schema with shared functional tables
-- 2. Functions for automatic tenant schema creation
-- 3. Triggers to create tenant schemas when new tenant is added
-- 4. All tables use INTEGER SERIAL PRIMARY KEY
-- 5. All foreign keys reference integer primary keys
--
-- =====================================================

-- =====================================================
-- PART 1: EXTENSIONS AND SCHEMA SETUP
-- =====================================================

-- Create core schema for shared functional tables
CREATE SCHEMA IF NOT EXISTS core;
COMMENT ON SCHEMA core IS 'Shared functional tables including tenant registry and global settings';

-- Grant necessary permissions
GRANT USAGE ON SCHEMA core TO CURRENT_USER;
GRANT ALL PRIVILEGES ON SCHEMA core TO CURRENT_USER;

-- =====================================================
-- PART 2: CORE SCHEMA TABLES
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

COMMENT ON TABLE core.mst_tenants IS 'Tenant registry - root level organizations';

-- =====================================================
-- 2.2 ROLES (Shared across all tenants)
-- =====================================================

CREATE TABLE IF NOT EXISTS core.mst_roles (
    id SERIAL PRIMARY KEY,
    tenant_id INTEGER REFERENCES core.mst_tenants(id) ON DELETE CASCADE,
    role_code VARCHAR(30) UNIQUE NOT NULL,
    role_name VARCHAR(100) NOT NULL,
    description TEXT,
    role_level VARCHAR(30) CHECK (role_level IN ('PLATFORM_ADMIN', 'TENANT_ADMIN', 'PROGRAM_DIRECTOR', 'CHIEF_RESIDENT', 'COORDINATOR')),
    permissions JSONB DEFAULT '[]',
    is_system_role BOOLEAN DEFAULT false,
    is_active BOOLEAN DEFAULT true,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_roles_tenant ON core.mst_roles(tenant_id);
CREATE INDEX IF NOT EXISTS idx_roles_code ON core.mst_roles(role_code);
CREATE INDEX IF NOT EXISTS idx_roles_level ON core.mst_roles(role_level);
CREATE INDEX IF NOT EXISTS idx_roles_active ON core.mst_roles(is_active);

COMMENT ON TABLE core.mst_roles IS 'User roles and permissions - shared across tenants';

-- =====================================================
-- 2.3 USERS (Global user registry)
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
    auth_provider VARCHAR(30) DEFAULT 'LOCAL' CHECK (auth_provider IN ('LOCAL', 'AWS_COGNITO', 'SAML', 'OAUTH')),
    cognito_user_id VARCHAR(100),
    role_id INTEGER REFERENCES core.mst_roles(id),
    status VARCHAR(20) DEFAULT 'ACTIVE' CHECK (status IN ('ACTIVE', 'INACTIVE', 'SUSPENDED', 'DELETED')),
    last_login TIMESTAMP,
    failed_login_attempts INTEGER DEFAULT 0,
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
CREATE INDEX IF NOT EXISTS idx_users_email ON core.mst_users(email);
CREATE INDEX IF NOT EXISTS idx_users_username ON core.mst_users(username);
CREATE INDEX IF NOT EXISTS idx_users_status ON core.mst_users(status);
CREATE INDEX IF NOT EXISTS idx_users_role ON core.mst_users(role_id);

COMMENT ON TABLE core.mst_users IS 'Global user registry - stores user credentials and tenant linkage';

-- =====================================================
-- 2.4 USER ACCESS CONTROL (RBAC)
-- =====================================================

CREATE TABLE IF NOT EXISTS core.txn_user_access_control (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES core.mst_users(id) ON DELETE CASCADE,
    tenant_id INTEGER NOT NULL REFERENCES core.mst_tenants(id) ON DELETE CASCADE,
    hospital_id INTEGER,  -- References tenant schema table
    department_id INTEGER,  -- References tenant schema table
    program_id INTEGER,  -- References tenant schema table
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
CREATE INDEX IF NOT EXISTS idx_access_level ON core.txn_user_access_control(access_level);
CREATE INDEX IF NOT EXISTS idx_access_status ON core.txn_user_access_control(status);

COMMENT ON TABLE core.txn_user_access_control IS 'RBAC-based access control linking users, roles, and tenants';

-- =====================================================
-- 2.5 PLATFORM CONFIGURATION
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

-- =====================================================
-- 2.6 AUDIT LOGS
-- =====================================================

CREATE TABLE IF NOT EXISTS core.txn_audit_logs (
    id SERIAL PRIMARY KEY,
    tenant_id INTEGER REFERENCES core.mst_tenants(id) ON DELETE CASCADE,
    user_id INTEGER REFERENCES core.mst_users(id),
    entity_type VARCHAR(50) NOT NULL,
    entity_id INTEGER,
    action_type VARCHAR(50) NOT NULL,
    action_category VARCHAR(50),
    description TEXT,
    old_values JSONB,
    new_values JSONB,
    ip_address INET,
    user_agent TEXT,
    session_id VARCHAR(100),
    metadata JSONB DEFAULT '{}',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_audit_tenant ON core.txn_audit_logs(tenant_id);
CREATE INDEX IF NOT EXISTS idx_audit_user ON core.txn_audit_logs(user_id);
CREATE INDEX IF NOT EXISTS idx_audit_entity ON core.txn_audit_logs(entity_type, entity_id);
CREATE INDEX IF NOT EXISTS idx_audit_action ON core.txn_audit_logs(action_type);
CREATE INDEX IF NOT EXISTS idx_audit_created ON core.txn_audit_logs(created_at);

COMMENT ON TABLE core.txn_audit_logs IS 'Complete audit trail of system actions';

-- =====================================================
-- 2.7 TOKEN BLACKLIST
-- =====================================================

CREATE TABLE IF NOT EXISTS core.token_blacklist (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES core.mst_users(id) ON DELETE CASCADE,
    tenant_id INTEGER NOT NULL REFERENCES core.mst_tenants(id) ON DELETE CASCADE,
    token_id VARCHAR(255) NOT NULL,
    token_type VARCHAR(20) NOT NULL CHECK (token_type IN ('ACCESS', 'REFRESH')),
    issued_at TIMESTAMP NOT NULL,
    expires_at TIMESTAMP NOT NULL,
    revoked_at TIMESTAMP NOT NULL,
    revocation_reason VARCHAR(50),
    ip_address VARCHAR(45),
    user_agent VARCHAR(500)
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_token_blacklist_token_id ON core.token_blacklist(token_id);
CREATE INDEX IF NOT EXISTS idx_token_blacklist_user_id ON core.token_blacklist(user_id);
CREATE INDEX IF NOT EXISTS idx_token_blacklist_tenant_id ON core.token_blacklist(tenant_id);
CREATE INDEX IF NOT EXISTS idx_token_blacklist_expires_at ON core.token_blacklist(expires_at);

COMMENT ON TABLE core.token_blacklist IS 'Stores revoked JWT tokens until expiration';
COMMENT ON COLUMN core.token_blacklist.token_id IS 'JWT token ID (jti claim)';
COMMENT ON COLUMN core.token_blacklist.token_type IS 'Token type: ACCESS or REFRESH';
COMMENT ON COLUMN core.token_blacklist.revocation_reason IS 'Reason for revocation: LOGOUT, PASSWORD_CHANGED, SECURITY_INCIDENT';

-- =====================================================
-- 2.8 REFRESH TOKENS
-- =====================================================

CREATE TABLE IF NOT EXISTS core.refresh_tokens (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES core.mst_users(id) ON DELETE CASCADE,
    tenant_id INTEGER NOT NULL REFERENCES core.mst_tenants(id) ON DELETE CASCADE,
    token_id VARCHAR(255) NOT NULL UNIQUE,
    token_hash VARCHAR(255),
    issued_at TIMESTAMP NOT NULL,
    expires_at TIMESTAMP NOT NULL,
    last_used_at TIMESTAMP,
    use_count INTEGER NOT NULL DEFAULT 0,
    is_active BOOLEAN NOT NULL DEFAULT true,
    revoked_at TIMESTAMP,
    revocation_reason VARCHAR(50),
    device_id VARCHAR(100),
    device_name VARCHAR(200),
    ip_address VARCHAR(45),
    user_agent VARCHAR(500)
);

CREATE INDEX IF NOT EXISTS idx_refresh_tokens_user_id ON core.refresh_tokens(user_id);
CREATE INDEX IF NOT EXISTS idx_refresh_tokens_tenant_id ON core.refresh_tokens(tenant_id);
CREATE INDEX IF NOT EXISTS idx_refresh_tokens_token_id ON core.refresh_tokens(token_id);
CREATE INDEX IF NOT EXISTS idx_refresh_tokens_expires_at ON core.refresh_tokens(expires_at);
CREATE INDEX IF NOT EXISTS idx_refresh_tokens_is_active ON core.refresh_tokens(is_active);

COMMENT ON TABLE core.refresh_tokens IS 'Tracks active refresh tokens for security monitoring';
COMMENT ON COLUMN core.refresh_tokens.token_id IS 'JWT token ID (jti claim)';
COMMENT ON COLUMN core.refresh_tokens.token_hash IS 'Optional: hashed token for additional security';
COMMENT ON COLUMN core.refresh_tokens.revocation_reason IS 'Reason for revocation: LOGOUT, PASSWORD_CHANGED, SECURITY_INCIDENT';

-- =====================================================
-- 2.9 PASSWORD RESET TOKENS
-- =====================================================

CREATE TABLE IF NOT EXISTS core.password_reset_tokens (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES core.mst_users(id) ON DELETE CASCADE,
    tenant_id INTEGER NOT NULL REFERENCES core.mst_tenants(id) ON DELETE CASCADE,
    token_hash VARCHAR(255) NOT NULL UNIQUE,
    token_type VARCHAR(30) NOT NULL CHECK (token_type IN ('PASSWORD_RESET', 'EMAIL_VERIFICATION')),
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    expires_at TIMESTAMP NOT NULL,
    used_at TIMESTAMP,
    is_used BOOLEAN NOT NULL DEFAULT false,
    ip_address VARCHAR(45),
    user_agent VARCHAR(500)
);

CREATE INDEX IF NOT EXISTS idx_password_reset_tokens_user_id ON core.password_reset_tokens(user_id);
CREATE INDEX IF NOT EXISTS idx_password_reset_tokens_tenant_id ON core.password_reset_tokens(tenant_id);
CREATE INDEX IF NOT EXISTS idx_password_reset_tokens_token_hash ON core.password_reset_tokens(token_hash);
CREATE INDEX IF NOT EXISTS idx_password_reset_tokens_expires_at ON core.password_reset_tokens(expires_at);
CREATE INDEX IF NOT EXISTS idx_password_reset_tokens_is_used ON core.password_reset_tokens(is_used);

COMMENT ON TABLE core.password_reset_tokens IS 'Stores temporary password reset tokens';
COMMENT ON COLUMN core.password_reset_tokens.token_hash IS 'SHA-256 hash of the reset token';
COMMENT ON COLUMN core.password_reset_tokens.token_type IS 'Token type: PASSWORD_RESET or EMAIL_VERIFICATION';

-- =====================================================
-- 2.10 ADD DEFERRED FOREIGN KEY CONSTRAINTS
-- =====================================================
-- Add foreign key constraints that reference tables created later

-- Add FK constraints to mst_tenants (references mst_users)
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
-- PART 3: TENANT SCHEMA CREATION FUNCTIONS
-- =====================================================

-- =====================================================
-- 3.1 FUNCTION: Get tenant schema name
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
-- 3.2 FUNCTION: Create tenant schema and all tables
-- =====================================================

CREATE OR REPLACE FUNCTION core.create_tenant_schema(p_tenant_id INTEGER)
RETURNS VOID
LANGUAGE plpgsql
SECURITY DEFINER
AS $$
DECLARE
    v_schema_name VARCHAR;
    v_sql TEXT;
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
    -- Create tenant_departments table
    -- =====================================================
    EXECUTE format('
        CREATE TABLE %I.departments (
            id SERIAL PRIMARY KEY,
            tenant_id INTEGER NOT NULL REFERENCES core.mst_tenants(id) ON DELETE CASCADE,
            name VARCHAR(100) NOT NULL,
            code VARCHAR(20),
            specialty VARCHAR(100),
            program_director_id INTEGER REFERENCES core.mst_users(id),
            configuration JSONB DEFAULT ''{}'',
            status VARCHAR(20) DEFAULT ''Active'',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            created_by INTEGER REFERENCES core.mst_users(id)
        )', v_schema_name);
    
    EXECUTE format('CREATE INDEX idx_departments_tenant ON %I.departments(tenant_id)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_departments_code ON %I.departments(code)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_departments_status ON %I.departments(status)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_departments_program_director ON %I.departments(program_director_id)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_departments_created_by ON %I.departments(created_by)', v_schema_name);
    
    -- =====================================================
    -- Create tenant_mst_chief_resident table (INDEPENDENT of mst_users)
    -- =====================================================
    EXECUTE format('
        CREATE TABLE %I.mst_chief_resident (
            id SERIAL PRIMARY KEY,
            tenant_id INTEGER NOT NULL REFERENCES core.mst_tenants(id) ON DELETE CASCADE,
            dept_id INTEGER NOT NULL REFERENCES %I.departments(id) ON DELETE CASCADE,
            
            -- Authentication fields (independent of mst_users)
            username VARCHAR(50) NOT NULL,
            email VARCHAR(100) NOT NULL,
            password_hash VARCHAR(255),
            
            -- Personal information
            first_name VARCHAR(50) NOT NULL,
            last_name VARCHAR(50) NOT NULL,
            phone VARCHAR(20),
            
            -- Status and activity
            status VARCHAR(20) DEFAULT ''ACTIVE'' CHECK (status IN (''ACTIVE'', ''INACTIVE'', ''SUSPENDED'', ''DELETED'')),
            is_active BOOLEAN NOT NULL DEFAULT true,
            
            -- Assignment period
            assigned_from TIMESTAMP NOT NULL,
            assigned_to TIMESTAMP,
            
            -- Authentication tracking
            last_login TIMESTAMP,
            failed_login_attempts INTEGER DEFAULT 0,
            account_locked_until TIMESTAMP,
            
            -- Password reset
            password_reset_token VARCHAR(255),
            password_reset_expires TIMESTAMP,
            
            -- Email verification
            email_verified BOOLEAN DEFAULT false,
            
            -- Two-factor authentication
            two_factor_enabled BOOLEAN DEFAULT false,
            two_factor_secret VARCHAR(100),
            
            -- Additional fields
            remarks TEXT,
            preferences JSONB DEFAULT ''{}'',
            metadata JSONB DEFAULT ''{}'',
            
            -- Audit fields (references to admin usernames, not user IDs)
            assigned_by_username VARCHAR(50),
            created_by_username VARCHAR(50),
            updated_by_username VARCHAR(50),
            
            -- Timestamps
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            
            -- Soft delete
            is_deleted BOOLEAN DEFAULT false,
            
            -- Constraints
            CONSTRAINT uq_chief_resident_username_tenant UNIQUE (username, tenant_id),
            CONSTRAINT uq_chief_resident_email_tenant UNIQUE (email, tenant_id),
            CONSTRAINT chk_assigned_dates CHECK (assigned_to IS NULL OR assigned_to >= assigned_from)
        )', v_schema_name, v_schema_name);
    
    -- Create partial unique index to ensure only one active chief resident per department
    EXECUTE format('
        CREATE UNIQUE INDEX uq_active_chief_resident_per_dept 
        ON %I.mst_chief_resident(dept_id, is_active) 
        WHERE is_active = true AND is_deleted = false', v_schema_name);
    
    EXECUTE format('CREATE INDEX idx_chief_resident_tenant ON %I.mst_chief_resident(tenant_id)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_chief_resident_dept ON %I.mst_chief_resident(dept_id)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_chief_resident_username ON %I.mst_chief_resident(username)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_chief_resident_email ON %I.mst_chief_resident(email)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_chief_resident_status ON %I.mst_chief_resident(status)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_chief_resident_is_active ON %I.mst_chief_resident(is_active)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_chief_resident_assigned_from ON %I.mst_chief_resident(assigned_from)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_chief_resident_assigned_to ON %I.mst_chief_resident(assigned_to)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_chief_resident_last_login ON %I.mst_chief_resident(last_login)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_chief_resident_is_deleted ON %I.mst_chief_resident(is_deleted)', v_schema_name);
    
    -- Add table comment
    EXECUTE format('COMMENT ON TABLE %I.mst_chief_resident IS ''Chief residents master table - independent of mst_users. Stores chief resident user accounts with authentication, department assignments, and audit trail.''', v_schema_name);
    
    -- =====================================================
    -- Create tenant_residents table
    -- =====================================================
    EXECUTE format('
        CREATE TABLE %I.residents (
            id SERIAL PRIMARY KEY,
            tenant_id INTEGER,
            department_id INTEGER REFERENCES %I.departments(id) ON DELETE CASCADE,
            first_name VARCHAR(50) NOT NULL,
            last_name VARCHAR(50) NOT NULL,
            email VARCHAR(100) UNIQUE NOT NULL,
            pgy_level SMALLINT NOT NULL CHECK (pgy_level BETWEEN 1 AND 7),
            cohort VARCHAR(1) CHECK (cohort IN (''A'', ''B'', ''C'', ''D'') OR cohort IS NULL),
            track VARCHAR(50),
            status VARCHAR(20) DEFAULT ''Active'' CHECK (status IN (''Active'', ''Inactive'')),
            preferences JSONB,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )', v_schema_name, v_schema_name);
    
    EXECUTE format('CREATE INDEX idx_residents_tenant ON %I.residents(tenant_id)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_residents_department ON %I.residents(department_id)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_residents_email ON %I.residents(email)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_residents_pgy ON %I.residents(pgy_level)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_residents_status ON %I.residents(status)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_residents_name ON %I.residents(last_name, first_name)', v_schema_name);
    
    -- =====================================================
    -- Create tenant_rotations table
    -- =====================================================
    EXECUTE format('
        CREATE TABLE %I.rotations (
            id SERIAL PRIMARY KEY,
            tenant_id INTEGER,
            department_id INTEGER REFERENCES %I.departments(id) ON DELETE CASCADE,
            code VARCHAR(20) NOT NULL UNIQUE,
            name VARCHAR(100) NOT NULL,
            min_capacity SMALLINT DEFAULT 0,
            max_capacity SMALLINT CHECK (max_capacity >= min_capacity),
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
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )', v_schema_name, v_schema_name);
    
    EXECUTE format('CREATE INDEX idx_rotations_tenant ON %I.rotations(tenant_id)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_rotations_department ON %I.rotations(department_id)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_rotations_code ON %I.rotations(code)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_rotations_status ON %I.rotations(status)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_rotations_elective ON %I.rotations(is_elective)', v_schema_name);
    
    -- =====================================================
    -- Create tenant_blocks table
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
    -- Create tenant_schedule_runs table (before assignments)
    -- =====================================================
    EXECUTE format('
        CREATE TABLE %I.schedule_runs (
            id SERIAL PRIMARY KEY,
            tenant_id INTEGER NOT NULL,
            department_id INTEGER NOT NULL REFERENCES %I.departments(id) ON DELETE CASCADE,
            academic_year VARCHAR(10) NOT NULL,
            start_block INTEGER NOT NULL,
            end_block INTEGER NOT NULL,
            status VARCHAR(20) NOT NULL DEFAULT ''INITIATED'',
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
    EXECUTE format('CREATE INDEX idx_schedule_runs_created_by ON %I.schedule_runs(created_by)', v_schema_name);
    
    -- =====================================================
    -- Create tenant_assignments table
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
            -- Unique constraint: Within a schedule run, a resident can only be assigned once per block
            -- This allows multiple schedule runs with different assignments for the same resident+block
            CONSTRAINT uq_schedule_resident_block UNIQUE (schedule_run_id, resident_id, block_id)
        )', v_schema_name, v_schema_name, v_schema_name, v_schema_name, v_schema_name);
    
    EXECUTE format('CREATE INDEX idx_assignments_tenant ON %I.assignments(tenant_id)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_assignments_department ON %I.assignments(department_id)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_assignments_schedule_run ON %I.assignments(schedule_run_id)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_assignments_resident ON %I.assignments(resident_id)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_assignments_rotation ON %I.assignments(rotation_id)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_assignments_block ON %I.assignments(block_id)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_assignments_status ON %I.assignments(status)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_assignments_validation ON %I.assignments(validation_status)', v_schema_name);
    -- Index for the unique constraint to improve query performance
    EXECUTE format('CREATE INDEX idx_assignments_schedule_resident_block ON %I.assignments(schedule_run_id, resident_id, block_id)', v_schema_name);
    
    -- =====================================================
    -- Create tenant_rules table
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
    EXECUTE format('CREATE INDEX idx_rules_type ON %I.rules(rule_type)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_rules_severity ON %I.rules(severity)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_rules_active ON %I.rules(active)', v_schema_name);
    
    -- =====================================================
    -- Create tenant_violations table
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
    EXECUTE format('CREATE INDEX idx_violations_department ON %I.violations(department_id)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_violations_schedule_run ON %I.violations(schedule_run_id)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_violations_assignment ON %I.violations(assignment_id)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_violations_rule ON %I.violations(rule_id)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_violations_resident ON %I.violations(resident_id)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_violations_block ON %I.violations(block_id)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_violations_severity ON %I.violations(severity)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_violations_resolved ON %I.violations(resolved)', v_schema_name);
    
    -- =====================================================
    -- Create tenant_preferences table
    -- =====================================================
    EXECUTE format('
        CREATE TABLE %I.preferences (
            id SERIAL PRIMARY KEY,
            tenant_id INTEGER NOT NULL REFERENCES core.mst_tenants(id) ON DELETE CASCADE,
            department_id INTEGER NOT NULL REFERENCES %I.departments(id) ON DELETE CASCADE,
            resident_id INTEGER REFERENCES %I.residents(id) ON DELETE CASCADE,
            rotation_id INTEGER REFERENCES %I.rotations(id) ON DELETE CASCADE,
            academic_year VARCHAR(20),
            rank SMALLINT,
            weight NUMERIC(4,2),
            notes TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )', v_schema_name, v_schema_name, v_schema_name, v_schema_name);
    
    EXECUTE format('CREATE INDEX idx_preferences_tenant ON %I.preferences(tenant_id)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_preferences_department ON %I.preferences(department_id)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_preferences_resident ON %I.preferences(resident_id)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_preferences_rotation ON %I.preferences(rotation_id)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_preferences_academic_year ON %I.preferences(academic_year)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_preferences_rank ON %I.preferences(rank)', v_schema_name);
    
    -- Add unique constraint: one preference per resident-rotation-academic_year combination
    EXECUTE format('
        ALTER TABLE %I.preferences 
        ADD CONSTRAINT uq_preference_unique 
        UNIQUE (tenant_id, department_id, resident_id, rotation_id, academic_year)
    ', v_schema_name);
    
    -- =====================================================
    -- Create tenant_reports table
    -- =====================================================
    EXECUTE format('
        CREATE TABLE %I.reports (
            id SERIAL PRIMARY KEY,
            tenant_id INTEGER NOT NULL REFERENCES core.mst_tenants(id) ON DELETE CASCADE,
            department_id INTEGER NOT NULL REFERENCES %I.departments(id) ON DELETE CASCADE,
            schedule_run_id INTEGER REFERENCES %I.schedule_runs(id),
            run_id INTEGER REFERENCES %I.schedule_runs(id),
            report_type VARCHAR(50) NOT NULL,
            report_name VARCHAR(200) NOT NULL,
            file_name VARCHAR(255),
            report_format VARCHAR(20) CHECK (report_format IN (''PDF'', ''EXCEL'', ''CSV'', ''JSON'')),
            file_format VARCHAR(10),
            file_path VARCHAR(500),
            file_size_kb INTEGER,
            file_size_bytes BIGINT,
            status VARCHAR(20) DEFAULT ''PENDING'' CHECK (status IN (''PENDING'', ''GENERATING'', ''COMPLETED'', ''FAILED'')),
            generated_by INTEGER REFERENCES core.mst_users(id),
            generated_at TIMESTAMP,
            expires_at TIMESTAMP,
            download_count INTEGER DEFAULT 0,
            parameters JSONB DEFAULT ''{}'',
            error_message TEXT,
            metadata JSONB DEFAULT ''{}'',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )', v_schema_name, v_schema_name, v_schema_name, v_schema_name);
    
    EXECUTE format('CREATE INDEX idx_reports_tenant ON %I.reports(tenant_id)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_reports_department ON %I.reports(department_id)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_reports_run_id ON %I.reports(run_id)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_reports_type ON %I.reports(report_type)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_reports_status ON %I.reports(status)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_reports_generated ON %I.reports(generated_at)', v_schema_name);
    
    -- Grant necessary permissions
    EXECUTE format('GRANT USAGE ON SCHEMA %I TO CURRENT_USER', v_schema_name);
    EXECUTE format('GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA %I TO CURRENT_USER', v_schema_name);
    EXECUTE format('GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA %I TO CURRENT_USER', v_schema_name);
    
    -- Set default privileges for future objects
    EXECUTE format('ALTER DEFAULT PRIVILEGES IN SCHEMA %I GRANT ALL ON TABLES TO CURRENT_USER', v_schema_name);
    EXECUTE format('ALTER DEFAULT PRIVILEGES IN SCHEMA %I GRANT ALL ON SEQUENCES TO CURRENT_USER', v_schema_name);
    
    -- Create update timestamp triggers for tenant schema tables
    EXECUTE format('
        CREATE TRIGGER trg_departments_update_timestamp
        BEFORE UPDATE ON %I.departments
        FOR EACH ROW
        EXECUTE FUNCTION core.update_timestamp()', v_schema_name);
    
    EXECUTE format('
        CREATE TRIGGER trg_mst_chief_resident_update_timestamp
        BEFORE UPDATE ON %I.mst_chief_resident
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
    
    -- Create trigger to auto-seed default data when department is created
    -- Rules and rotations are department-specific, so they're seeded when department is created
    EXECUTE format('
        CREATE TRIGGER trg_seed_department_data
        AFTER INSERT ON %I.departments
        FOR EACH ROW
        WHEN (NEW.status = ''Active'')
        EXECUTE FUNCTION core.trigger_seed_department_data()', v_schema_name);
    
    RAISE NOTICE 'Tenant schema % created successfully with all tables', v_schema_name;
    RAISE NOTICE 'Default rules and rotations will be seeded automatically when departments are created';
    
END;
$$;

COMMENT ON FUNCTION core.create_tenant_schema IS 'Creates a new tenant schema and all tenant-specific tables';

-- =====================================================
-- 3.3 FUNCTION: Seed default rules and rotations for a department
-- =====================================================

CREATE OR REPLACE FUNCTION core.seed_default_department_data(p_tenant_id INTEGER, p_department_id INTEGER)
RETURNS VOID
LANGUAGE plpgsql
SECURITY DEFINER
AS $$
DECLARE
    v_schema_name VARCHAR;
    v_dept_id INTEGER;
BEGIN
    -- Get schema name
    v_schema_name := core.get_tenant_schema_name(p_tenant_id);
    
    -- Verify department exists
    EXECUTE format('SELECT id FROM %I.departments WHERE id = $1 AND tenant_id = $2', v_schema_name)
    INTO v_dept_id
    USING p_department_id, p_tenant_id;
    
    IF v_dept_id IS NULL THEN
        RAISE EXCEPTION 'Department % does not exist for tenant %', p_department_id, p_tenant_id;
    END IF;
    
    -- Seed rules and rotations for this department
    PERFORM core._seed_rules_for_department(v_schema_name, p_tenant_id, p_department_id);
    PERFORM core._seed_rotations_for_department(v_schema_name, p_tenant_id, p_department_id);
    
    RAISE NOTICE 'Default rules and rotations seeded for tenant %, department %', p_tenant_id, p_department_id;
END;
$$;

COMMENT ON FUNCTION core.seed_default_department_data IS 'Seeds default rules and rotations for a specific department in a tenant schema. Called automatically when a department is created.';

-- =====================================================
-- 3.4 FUNCTION: Seed default rules for a department
-- =====================================================

CREATE OR REPLACE FUNCTION core._seed_rules_for_department(p_schema_name VARCHAR, p_tenant_id INTEGER, p_department_id INTEGER)
RETURNS VOID
LANGUAGE plpgsql
SECURITY DEFINER
AS $$
BEGIN
    -- Insert default rules (11 rules total)
    EXECUTE format('
        INSERT INTO %I.rules (tenant_id, department_id, rule_code, rule_type, description, severity, parameters, active, created_at) VALUES
        -- R001: No consecutive ICU or Night blocks
        ($1, $2, ''R001'', ''Hard'', ''No consecutive ICU or Night blocks'', ''Critical'',
         ''{"max_consecutive": 1, "affected_codes": ["ICU", "ICUN", "HOSPN", "TELEN", "GMFN"]}''::jsonb, true, CURRENT_TIMESTAMP),
        -- R002: Maximum ICU blocks per year
        ($1, $2, ''R002'', ''Hard'', ''Maximum ICU blocks per year'', ''Critical'',
         ''{"max_blocks": 3, "icu_codes": ["ICU", "ICUN"]}''::jsonb, true, CURRENT_TIMESTAMP),
        -- R003: ACGME duty hour compliance
        ($1, $2, ''R003'', ''Hard'', ''ACGME duty hour compliance (≤80 hours/week)'', ''Critical'',
         ''{"max_hours_per_week": 80}''::jsonb, true, CURRENT_TIMESTAMP),
        -- R004: Minimum gap between vacation blocks
        ($1, $2, ''R004'', ''Hard'', ''Minimum gap between vacation blocks'', ''Major'',
         ''{"min_gap_weeks": 12, "vacation_codes": ["VAC", "VACATION"]}''::jsonb, true, CURRENT_TIMESTAMP),
        -- R007: Rotation capacity limits
        ($1, $2, ''R007'', ''Hard'', ''Rotation capacity limits (min/max residents)'', ''Critical'',
         ''{}''::jsonb, true, CURRENT_TIMESTAMP),
        -- R008: PGY-level eligibility for rotations
        ($1, $2, ''R008'', ''Hard'', ''PGY-level eligibility for rotations'', ''Critical'',
         ''{}''::jsonb, true, CURRENT_TIMESTAMP),
        -- R009: No night shifts before/after clinic blocks
        ($1, $2, ''R009'', ''Hard'', ''No night shifts before/after clinic blocks'', ''Major'',
         ''{"enabled": true, "clinic_codes": ["CLINIC", "AMB"], "night_codes": ["HOSPN", "TELEN", "GMFN", "ICUN"]}''::jsonb, true, CURRENT_TIMESTAMP),
        -- R010: Jeopardy coverage requirements per block
        ($1, $2, ''R010'', ''Hard'', ''Jeopardy coverage requirements per block'', ''Critical'',
         ''{"min_seniors": 3, "min_interns": 2, "jeopardy_codes": ["JEOP", "JEOPARDY"]}''::jsonb, true, CURRENT_TIMESTAMP),
        -- E001: Elective PGY eligibility
        ($1, $2, ''E001'', ''Hard'', ''Elective PGY eligibility'', ''Critical'',
         ''{}''::jsonb, true, CURRENT_TIMESTAMP),
        -- E002: Elective weekend coverage requirements
        ($1, $2, ''E002'', ''Hard'', ''Elective weekend coverage requirements'', ''Major'',
         ''{"weekend_required_codes": ["ID", "PULM"]}''::jsonb, true, CURRENT_TIMESTAMP),
        -- E003: Exclusive elective assignments (max 1 resident)
        ($1, $2, ''E003'', ''Hard'', ''Exclusive elective assignments (max 1 resident)'', ''Critical'',
         ''{"max_residents": 1, "exclusive_codes": ["CCM"]}''::jsonb, true, CURRENT_TIMESTAMP)
        ON CONFLICT (rule_code) DO NOTHING
    ', p_schema_name) USING p_tenant_id, p_department_id;
END;
$$;

-- =====================================================
-- 3.5 FUNCTION: Seed default rotations for a department
-- =====================================================

CREATE OR REPLACE FUNCTION core._seed_rotations_for_department(p_schema_name VARCHAR, p_tenant_id INTEGER, p_department_id INTEGER)
RETURNS VOID
LANGUAGE plpgsql
SECURITY DEFINER
AS $$
BEGIN
    -- Insert default rotations (30+ rotations)
    EXECUTE format('
        INSERT INTO %I.rotations (
            tenant_id, department_id, code, name, min_capacity, max_capacity, duration_weeks,
            eligible_pgy, duty_hours_per_week, is_elective, requires_weekend_coverage, 
            exclusive_rule, status, rules, min_required, max_allowed, created_at
        ) VALUES
        -- ICU Rotations
        ($1, $2, ''ICU'', ''Intensive Care Unit'', 2, 4, 4, ''[1,2,3]''::jsonb, 80, false, true, NULL, ''Active'',
         ''{"rule_codes": ["R001", "R002"], "max_blocks_per_year": 3}''::jsonb, NULL, 3, CURRENT_TIMESTAMP),
        ($1, $2, ''ICUN'', ''Intensive Care Unit - Night'', 1, 2, 4, ''[1,2,3]''::jsonb, 80, false, true, NULL, ''Active'',
         ''{"rule_codes": ["R001", "R002"], "max_blocks_per_year": 3}''::jsonb, NULL, 3, CURRENT_TIMESTAMP),
        -- Night Rotations
        ($1, $2, ''HOSPN'', ''Hospital Night Float'', 2, 4, 4, ''[1,2,3]''::jsonb, 80, false, true, NULL, ''Active'',
         ''{"rule_codes": ["R001", "R009"]}''::jsonb, NULL, NULL, CURRENT_TIMESTAMP),
        ($1, $2, ''TELEN'', ''Telemetry Night'', 1, 2, 4, ''[1,2,3]''::jsonb, 80, false, true, NULL, ''Active'',
         ''{"rule_codes": ["R001", "R009"]}''::jsonb, NULL, NULL, CURRENT_TIMESTAMP),
        ($1, $2, ''GMFN'', ''General Medicine Night Float'', 1, 3, 4, ''[1,2,3]''::jsonb, 80, false, true, NULL, ''Active'',
         ''{"rule_codes": ["R001", "R009"]}''::jsonb, NULL, NULL, CURRENT_TIMESTAMP),
        -- Clinic/Ambulatory
        ($1, $2, ''CLINIC'', ''Ambulatory Clinic'', 3, 8, 4, ''[1,2,3]''::jsonb, 40, false, false, NULL, ''Active'',
         ''{"rule_codes": ["R009"]}''::jsonb, NULL, NULL, CURRENT_TIMESTAMP),
        ($1, $2, ''AMB'', ''Ambulatory Medicine'', 2, 6, 4, ''[1,2,3]''::jsonb, 40, false, false, NULL, ''Active'',
         ''{"rule_codes": ["R009"]}''::jsonb, NULL, NULL, CURRENT_TIMESTAMP),
        -- Jeopardy
        ($1, $2, ''JEOP'', ''Jeopardy Coverage'', 3, 5, 4, ''[1,2,3]''::jsonb, 80, false, true, NULL, ''Active'',
         ''{"rule_codes": ["R010"], "min_seniors": 3, "min_interns": 2}''::jsonb, NULL, NULL, CURRENT_TIMESTAMP),
        -- Vacation
        ($1, $2, ''VAC'', ''Vacation'', 0, 999, 2, ''[1,2,3]''::jsonb, 0, false, false, NULL, ''Active'',
         ''{"rule_codes": ["R004"], "min_gap_weeks": 12}''::jsonb, NULL, NULL, CURRENT_TIMESTAMP),
        -- General Medicine
        ($1, $2, ''GMW'', ''General Medicine Ward'', 4, 8, 4, ''[1,2,3]''::jsonb, 70, false, true, NULL, ''Active'',
         NULL, NULL, NULL, CURRENT_TIMESTAMP),
        ($1, $2, ''CARD'', ''Cardiology'', 2, 4, 4, ''[1,2,3]''::jsonb, 70, false, false, NULL, ''Active'',
         NULL, NULL, NULL, CURRENT_TIMESTAMP),
        ($1, $2, ''ED'', ''Emergency Department'', 2, 4, 4, ''[1,2,3]''::jsonb, 70, false, true, NULL, ''Active'',
         NULL, NULL, NULL, CURRENT_TIMESTAMP),
        ($1, $2, ''NEPH'', ''Nephrology'', 1, 3, 4, ''[1,2,3]''::jsonb, 60, false, false, NULL, ''Active'',
         NULL, NULL, NULL, CURRENT_TIMESTAMP),
        ($1, $2, ''GI'', ''Gastroenterology'', 1, 3, 4, ''[1,2,3]''::jsonb, 60, false, false, NULL, ''Active'',
         NULL, NULL, NULL, CURRENT_TIMESTAMP),
        ($1, $2, ''HEMONC'', ''Hematology/Oncology'', 1, 3, 4, ''[1,2,3]''::jsonb, 60, false, false, NULL, ''Active'',
         NULL, NULL, NULL, CURRENT_TIMESTAMP),
        -- Electives with weekend coverage
        ($1, $2, ''ID'', ''Infectious Disease'', 1, 2, 4, ''[2,3]''::jsonb, 50, true, true, NULL, ''Active'',
         ''{"rule_codes": ["E001", "E002"], "requires_weekend_coverage": true}''::jsonb, NULL, NULL, CURRENT_TIMESTAMP),
        ($1, $2, ''PULM'', ''Pulmonary Medicine'', 1, 2, 4, ''[2,3]''::jsonb, 50, true, true, NULL, ''Active'',
         ''{"rule_codes": ["E001", "E002"], "requires_weekend_coverage": true}''::jsonb, NULL, NULL, CURRENT_TIMESTAMP),
        -- Exclusive Elective
        ($1, $2, ''CCM'', ''Critical Care Medicine'', 0, 1, 4, ''[2,3]''::jsonb, 80, true, false, ''E003'', ''Active'',
         ''{"rule_codes": ["E001", "E003"], "max_residents_per_block": 1}''::jsonb, NULL, NULL, CURRENT_TIMESTAMP),
        -- Other Electives
        ($1, $2, ''ENDO'', ''Endocrinology'', 0, 2, 4, ''[2,3]''::jsonb, 50, true, false, NULL, ''Active'',
         ''{"rule_codes": ["E001"]}''::jsonb, NULL, NULL, CURRENT_TIMESTAMP),
        ($1, $2, ''RHEUM'', ''Rheumatology'', 0, 2, 4, ''[2,3]''::jsonb, 50, true, false, NULL, ''Active'',
         ''{"rule_codes": ["E001"]}''::jsonb, NULL, NULL, CURRENT_TIMESTAMP),
        ($1, $2, ''DERM'', ''Dermatology'', 0, 2, 4, ''[2,3]''::jsonb, 40, true, false, NULL, ''Active'',
         ''{"rule_codes": ["E001"]}''::jsonb, NULL, NULL, CURRENT_TIMESTAMP),
        ($1, $2, ''NEURO'', ''Neurology'', 0, 2, 4, ''[2,3]''::jsonb, 60, true, false, NULL, ''Active'',
         ''{"rule_codes": ["E001"]}''::jsonb, NULL, NULL, CURRENT_TIMESTAMP),
        ($1, $2, ''RESEARCH'', ''Research'', 0, 5, 4, ''[2,3]''::jsonb, 40, true, false, NULL, ''Active'',
         ''{"rule_codes": ["E001"]}''::jsonb, NULL, NULL, CURRENT_TIMESTAMP),
        -- PGY-Specific
        ($1, $2, ''INTW'', ''Intern Ward'', 4, 8, 4, ''[1]''::jsonb, 70, false, true, NULL, ''Active'',
         ''{"rule_codes": ["R008"]}''::jsonb, NULL, NULL, CURRENT_TIMESTAMP),
        ($1, $2, ''SENW'', ''Senior Ward'', 2, 4, 4, ''[2,3]''::jsonb, 70, false, true, NULL, ''Active'',
         ''{"rule_codes": ["R008"]}''::jsonb, NULL, NULL, CURRENT_TIMESTAMP),
        ($1, $2, ''CONSULT'', ''Consult Service'', 1, 3, 4, ''[2,3]''::jsonb, 60, false, false, NULL, ''Active'',
         ''{"rule_codes": ["R008"]}''::jsonb, NULL, NULL, CURRENT_TIMESTAMP)
        ON CONFLICT (code) DO NOTHING
    ', p_schema_name) USING p_tenant_id, p_department_id;
END;
$$;

-- =====================================================
-- PART 4: TRIGGER FOR AUTOMATIC TENANT SCHEMA CREATION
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
-- 4.2 TRIGGER FUNCTION: Auto-seed default data when department is created
-- =====================================================

CREATE OR REPLACE FUNCTION core.trigger_seed_department_data()
RETURNS TRIGGER
LANGUAGE plpgsql
SECURITY DEFINER
AS $$
DECLARE
    v_schema_name VARCHAR;
BEGIN
    -- Only seed data for new active departments
    -- Rules and rotations are department-specific, so they're seeded when department is created
    IF TG_OP = 'INSERT' AND NEW.status = 'Active' THEN
        -- Get tenant schema name
        v_schema_name := core.get_tenant_schema_name(NEW.tenant_id);
        
        -- Verify schema exists
        IF EXISTS (SELECT 1 FROM information_schema.schemata WHERE schema_name = v_schema_name) THEN
            -- Seed default rules and rotations for this department
            PERFORM core.seed_default_department_data(NEW.tenant_id, NEW.id);
            RAISE NOTICE 'Default rules and rotations seeded for department % in tenant %', NEW.id, NEW.tenant_id;
        ELSE
            RAISE WARNING 'Tenant schema % does not exist, skipping default data seeding for department %', v_schema_name, NEW.id;
        END IF;
    END IF;
    
    RETURN NEW;
END;
$$;

COMMENT ON FUNCTION core.trigger_seed_department_data IS 'Trigger function to automatically seed default rules and rotations when a new department is created';

-- Note: The trigger will be created dynamically in the tenant schema creation function
-- This ensures it's created in the correct schema context

-- =====================================================
-- PART 5: UPDATE TIMESTAMP TRIGGER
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

-- Apply update timestamp trigger to all tables with updated_at in core schema
DO $$
DECLARE
    t RECORD;
BEGIN
    FOR t IN 
        SELECT table_schema, table_name
        FROM information_schema.columns 
        WHERE column_name = 'updated_at' 
        AND table_schema = 'core'
    LOOP
        EXECUTE format('
            DROP TRIGGER IF EXISTS trg_%I_update_timestamp ON %I.%I;
            CREATE TRIGGER trg_%I_update_timestamp
            BEFORE UPDATE ON %I.%I
            FOR EACH ROW
            EXECUTE FUNCTION core.update_timestamp();
        ', t.table_name, t.table_schema, t.table_name, t.table_name, t.table_schema, t.table_name);
    END LOOP;
END;
$$;

-- =====================================================
-- PART 6: HELPER FUNCTIONS AND VIEWS
-- =====================================================

-- =====================================================
-- 6.1 VIEW: List all tenant schemas
-- =====================================================

CREATE OR REPLACE VIEW core.vw_tenant_schemas AS
SELECT 
    t.id AS tenant_id,
    t.tenant_code,
    t.tenant_name,
    core.get_tenant_schema_name(t.id) AS schema_name,
    CASE 
        WHEN EXISTS (
            SELECT 1 
            FROM information_schema.schemata 
            WHERE schema_name = core.get_tenant_schema_name(t.id)
        ) THEN true 
        ELSE false 
    END AS schema_exists,
    t.status,
    t.created_at
FROM core.mst_tenants t
ORDER BY t.tenant_code;

COMMENT ON VIEW core.vw_tenant_schemas IS 'Lists all tenants with their corresponding schema names and existence status';

-- =====================================================
-- 6.2 FUNCTION: Create schemas for existing tenants
-- =====================================================

CREATE OR REPLACE FUNCTION core.create_schemas_for_existing_tenants()
RETURNS TABLE(tenant_id INTEGER, tenant_code VARCHAR, schema_name VARCHAR, success BOOLEAN, message TEXT)
LANGUAGE plpgsql
SECURITY DEFINER
AS $$
DECLARE
    v_tenant RECORD;
BEGIN
    FOR v_tenant IN
        SELECT id, tenant_code, tenant_name
        FROM core.mst_tenants
        WHERE status = 'ACTIVE'
        ORDER BY tenant_code
    LOOP
        BEGIN
            PERFORM core.create_tenant_schema(v_tenant.id);
            
            tenant_id := v_tenant.id;
            tenant_code := v_tenant.tenant_code;
            schema_name := core.get_tenant_schema_name(v_tenant.id);
            success := true;
            message := format('Schema created successfully for tenant %', v_tenant.tenant_name);
            RETURN NEXT;
        EXCEPTION WHEN OTHERS THEN
            tenant_id := v_tenant.id;
            tenant_code := v_tenant.tenant_code;
            schema_name := core.get_tenant_schema_name(v_tenant.id);
            success := false;
            message := SQLERRM;
            RETURN NEXT;
        END;
    END LOOP;
    
    RETURN;
END;
$$;

COMMENT ON FUNCTION core.create_schemas_for_existing_tenants IS 'Creates schemas for all existing active tenants (run once after migration)';

-- =====================================================
-- PART 7: INITIAL DATA (Optional - System Roles)
-- =====================================================

-- Insert default system roles
INSERT INTO core.mst_roles (role_code, role_name, description, role_level, is_system_role, permissions) VALUES
('PLATFORM_ADMIN', 'Platform Administrator', 'Full system access across all tenants', 'PLATFORM_ADMIN', true, 
 '["all:*"]'::jsonb),
('TENANT_ADMIN', 'Tenant Administrator', 'Full access within tenant', 'TENANT_ADMIN', true, 
 '["tenant:*", "hospital:*", "department:*", "program:*", "user:manage"]'::jsonb),
('PROGRAM_DIRECTOR', 'Program Director', 'Manage program schedules and residents', 'PROGRAM_DIRECTOR', true, 
 '["schedule:create", "schedule:edit", "schedule:publish", "resident:view", "resident:edit", "report:generate"]'::jsonb),
('COORDINATOR', 'Program Coordinator', 'Assist with scheduling and management', 'COORDINATOR', true, 
 '["schedule:view", "schedule:edit", "resident:view", "report:view"]'::jsonb),
('RESIDENT', 'Resident', 'View own schedule and submit preferences', 'RESIDENT', true, 
 '["schedule:view_own", "preference:submit", "evaluation:view_own"]'::jsonb),
('FACULTY', 'Faculty Member', 'View schedules and submit evaluations', 'FACULTY', true, 
 '["schedule:view", "evaluation:submit", "resident:view"]'::jsonb),
('VIEWER', 'Read-Only Viewer', 'View-only access', 'VIEWER', true, 
 '["schedule:view", "report:view"]'::jsonb)
ON CONFLICT (role_code) DO NOTHING;

-- Insert default platform configuration
INSERT INTO core.cfg_platform_config (config_key, config_value, data_type, category, description) VALUES
('max_login_attempts', '5', 'NUMBER', 'security', 'Maximum failed login attempts before lockout'),
('session_timeout_minutes', '60', 'NUMBER', 'security', 'Session timeout in minutes'),
('password_min_length', '8', 'NUMBER', 'security', 'Minimum password length'),
('enable_2fa', 'false', 'BOOLEAN', 'security', 'Enable two-factor authentication'),
('max_schedule_generation_time_seconds', '30', 'NUMBER', 'scheduling', 'Maximum time for schedule generation'),
('default_blocks_per_year', '26', 'NUMBER', 'scheduling', 'Default number of blocks per academic year'),
('acgme_max_hours_per_week', '80', 'NUMBER', 'compliance', 'ACGME maximum duty hours per week'),
('email_notifications_enabled', 'true', 'BOOLEAN', 'notifications', 'Enable email notifications')
ON CONFLICT (config_key) DO NOTHING;

-- =====================================================
-- VERIFICATION
-- =====================================================

-- Verify schemas exist
SELECT schema_name 
FROM information_schema.schemata 
WHERE schema_name IN ('public', 'core') 
ORDER BY schema_name;

-- Verify core tables
SELECT table_schema, table_name 
FROM information_schema.tables 
WHERE table_schema = 'core'
ORDER BY table_name;

-- =====================================================
-- END OF SCRIPT
-- =====================================================

-- Success message
DO $$
BEGIN
    RAISE NOTICE '=====================================================';
    RAISE NOTICE 'Database initialization complete!';
    RAISE NOTICE '=====================================================';
    RAISE NOTICE 'Schemas created: core';
    RAISE NOTICE 'Core tables created in core schema';
    RAISE NOTICE 'Trigger configured for automatic tenant schema creation';
    RAISE NOTICE '=====================================================';
    RAISE NOTICE 'Next steps:';
    RAISE NOTICE '1. Insert a tenant into core.mst_tenants';
    RAISE NOTICE '2. Tenant schema will be created automatically';
    RAISE NOTICE '3. Use core.vw_tenant_schemas to monitor tenant schemas';
    RAISE NOTICE '4. Use core.create_schemas_for_existing_tenants() for existing tenants';
    RAISE NOTICE '=====================================================';
END;
$$;

