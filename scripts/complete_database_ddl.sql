-- =====================================================
-- COMPLETE POSTGRESQL DDL - MULTI-TENANT SCHEDULING SYSTEM
-- PostgreSQL 15+
-- =====================================================
-- 
-- This script creates:
-- 1. Core schema with shared/global tables
-- 2. Functions for automatic tenant schema creation
-- 3. Triggers to auto-create tenant schemas on tenant creation
-- 4. All tables use INTEGER SERIAL PRIMARY KEY
-- 5. Comprehensive indexes, constraints, and triggers
-- 6. Idempotent - can be run multiple times safely
--
-- Usage:
--   psql -U postgres -d database_name -f complete_database_ddl.sql
--
-- To create a new tenant:
--   INSERT INTO core.mst_tenants (tenant_code, tenant_name, status) 
--   VALUES ('TENANT_CODE', 'Tenant Name', 'ACTIVE');
--   -- Schema will be created automatically via trigger
-- =====================================================

-- =====================================================
-- PART 1: EXTENSIONS AND SCHEMA SETUP
-- =====================================================

-- Create core schema for shared functional tables
CREATE SCHEMA IF NOT EXISTS core;
COMMENT ON SCHEMA core IS 'Shared functional tables including tenant registry, users, roles, and global settings';

-- Grant necessary permissions
GRANT USAGE ON SCHEMA core TO CURRENT_USER;
GRANT ALL PRIVILEGES ON SCHEMA core TO CURRENT_USER;

-- =====================================================
-- PART 2: CORE SCHEMA TABLES (Global/Shared)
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
    account_locked_until TIMESTAMP,
    password_reset_token VARCHAR(255),
    password_reset_expires TIMESTAMP,
    email_verified BOOLEAN DEFAULT false,
    two_factor_enabled BOOLEAN DEFAULT false,
    two_factor_secret VARCHAR(100),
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
-- 2.4 USER ACCESS CONTROL
-- =====================================================

CREATE TABLE IF NOT EXISTS core.txn_user_access_control (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES core.mst_users(id) ON DELETE CASCADE,
    tenant_id INTEGER NOT NULL REFERENCES core.mst_tenants(id) ON DELETE CASCADE,
    department_id INTEGER,
    access_level VARCHAR(20) NOT NULL CHECK (access_level IN ('TENANT', 'DEPARTMENT', 'RESIDENT')),
    permissions JSONB DEFAULT '[]',
    granted_by INTEGER REFERENCES core.mst_users(id),
    granted_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    expires_at TIMESTAMP,
    status VARCHAR(20) DEFAULT 'ACTIVE' CHECK (status IN ('ACTIVE', 'REVOKED', 'EXPIRED')),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_user_access_user ON core.txn_user_access_control(user_id);
CREATE INDEX IF NOT EXISTS idx_user_access_tenant ON core.txn_user_access_control(tenant_id);
CREATE INDEX IF NOT EXISTS idx_user_access_department ON core.txn_user_access_control(department_id);
CREATE INDEX IF NOT EXISTS idx_user_access_status ON core.txn_user_access_control(status);
CREATE INDEX IF NOT EXISTS idx_user_access_level ON core.txn_user_access_control(access_level);

COMMENT ON TABLE core.txn_user_access_control IS 'User access control - grants additional permissions beyond role-based permissions';

-- =====================================================
-- 2.5 PLATFORM CONFIGURATION
-- =====================================================

CREATE TABLE IF NOT EXISTS core.cfg_platform_config (
    id SERIAL PRIMARY KEY,
    config_key VARCHAR(100) UNIQUE NOT NULL,
    config_value JSONB NOT NULL,
    description TEXT,
    is_encrypted BOOLEAN DEFAULT false,
    is_tenant_specific BOOLEAN DEFAULT false,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_by INTEGER REFERENCES core.mst_users(id)
);

CREATE INDEX IF NOT EXISTS idx_platform_config_key ON core.cfg_platform_config(config_key);
CREATE INDEX IF NOT EXISTS idx_platform_config_tenant_specific ON core.cfg_platform_config(is_tenant_specific);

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
CREATE INDEX IF NOT EXISTS idx_audit_category ON core.txn_audit_logs(action_category);

COMMENT ON TABLE core.txn_audit_logs IS 'Complete audit trail of system actions';

-- =====================================================
-- PART 3: UTILITY FUNCTIONS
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
-- PART 4: TENANT SCHEMA CREATION FUNCTION
-- =====================================================

-- =====================================================
-- 4.1 FUNCTION: Create tenant schema and all tables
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
            program_director_id INTEGER REFERENCES core.mst_users(id),
            configuration JSONB DEFAULT ''{}'',
            status VARCHAR(20) DEFAULT ''Active'' CHECK (status IN (''Active'', ''Inactive'')),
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
    -- Create mst_chief_resident table (INDEPENDENT of mst_users)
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
    
    -- =====================================================
    -- Create residents table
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
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )', v_schema_name, v_schema_name);
    
    EXECUTE format('CREATE INDEX idx_rotations_tenant ON %I.rotations(tenant_id)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_rotations_department ON %I.rotations(department_id)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_rotations_code ON %I.rotations(code)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_rotations_status ON %I.rotations(status)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_rotations_elective ON %I.rotations(is_elective)', v_schema_name);
    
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
    EXECUTE format('CREATE INDEX idx_blocks_dates ON %I.blocks(start_date, end_date)', v_schema_name);
    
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
            status VARCHAR(20) NOT NULL DEFAULT ''INITIATED'' CHECK (status IN (''INITIATED'', ''RUNNING'', ''COMPLETED'', ''FAILED'', ''CANCELLED'')),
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
    EXECUTE format('CREATE INDEX idx_schedule_runs_published ON %I.schedule_runs(published)', v_schema_name);
    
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
    EXECUTE format('CREATE INDEX idx_assignments_status ON %I.assignments(status)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_assignments_validation ON %I.assignments(validation_status)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_assignments_schedule_resident_block ON %I.assignments(schedule_run_id, resident_id, block_id)', v_schema_name);
    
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
    EXECUTE format('CREATE INDEX idx_rules_type ON %I.rules(rule_type)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_rules_severity ON %I.rules(severity)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_rules_active ON %I.rules(active)', v_schema_name);
    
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
    EXECUTE format('CREATE INDEX idx_violations_department ON %I.violations(department_id)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_violations_schedule_run ON %I.violations(schedule_run_id)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_violations_assignment ON %I.violations(assignment_id)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_violations_rule ON %I.violations(rule_id)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_violations_resident ON %I.violations(resident_id)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_violations_block ON %I.violations(block_id)', v_schema_name);
    EXECUTE format('CREATE INDEX idx_violations_severity ON %I.violations(severity)', v_schema_name);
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
            rank SMALLINT,
            weight NUMERIC(4,2),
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
    EXECUTE format('CREATE INDEX idx_preferences_rank ON %I.preferences(rank)', v_schema_name);
    
    -- =====================================================
    -- Create reports table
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
    
    -- =====================================================
    -- Create update timestamp triggers
    -- =====================================================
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
-- PART 5: AUTOMATIC TENANT SCHEMA CREATION TRIGGER
-- =====================================================

-- =====================================================
-- 5.1 TRIGGER FUNCTION: Auto-create tenant schema on insert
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
-- PART 6: CREATE UPDATE TIMESTAMP TRIGGERS FOR CORE TABLES
-- =====================================================

-- Create triggers for core schema tables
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
-- PART 7: VERIFICATION AND SUMMARY
-- =====================================================

DO $$
DECLARE
    v_core_tables INTEGER;
    v_functions INTEGER;
    v_triggers INTEGER;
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
    
    RAISE NOTICE '=====================================================';
    RAISE NOTICE 'Database DDL Setup Complete!';
    RAISE NOTICE '=====================================================';
    RAISE NOTICE 'Core schema tables created: %', v_core_tables;
    RAISE NOTICE 'Core functions created: %', v_functions;
    RAISE NOTICE 'Core triggers created: %', v_triggers;
    RAISE NOTICE '';
    RAISE NOTICE 'To create a new tenant, run:';
    RAISE NOTICE '  INSERT INTO core.mst_tenants (tenant_code, tenant_name, status)';
    RAISE NOTICE '  VALUES (''TENANT_CODE'', ''Tenant Name'', ''ACTIVE'');';
    RAISE NOTICE '';
    RAISE NOTICE 'The tenant schema will be created automatically via trigger.';
    RAISE NOTICE '=====================================================';
END $$;

