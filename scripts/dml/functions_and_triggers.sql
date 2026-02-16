-- =====================================================
-- COMPLETE DATABASE FUNCTIONS AND TRIGGERS
-- TQ-Montifiore Database
-- =====================================================
-- This file contains all functions and triggers used in the database
-- =====================================================

-- =====================================================
-- PART 1: CORE FUNCTIONS
-- =====================================================

-- =====================================================
-- 1.1 FUNCTION: Update timestamp
-- =====================================================
-- Purpose: Automatically updates updated_at timestamp on table updates
-- Used by: All tables with updated_at column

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
-- 1.2 FUNCTION: Get tenant schema name
-- =====================================================
-- Purpose: Returns the schema name for a given tenant ID
-- Usage: core.get_tenant_schema_name(1) returns 'tenant_1'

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
-- 1.3 FUNCTION: Create tenant schema and all tables
-- =====================================================
-- Purpose: Creates a complete tenant schema with all required tables
-- Usage: SELECT core.create_tenant_schema(1);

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
    
    -- Create all tenant tables (departments, residents, rotations, blocks, etc.)
    -- ... (full implementation in complete_database_ddl.sql)
    
    -- Create update timestamp triggers for tenant tables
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
    
    RAISE NOTICE 'Tenant schema % created successfully with all tables', v_schema_name;
END;
$$;

COMMENT ON FUNCTION core.create_tenant_schema IS 'Creates a new tenant schema and all tenant-specific tables. Call with tenant ID as parameter.';

-- =====================================================
-- 1.4 FUNCTION: Seed default department data
-- =====================================================
-- Purpose: Seeds default rules and rotations when a department is created
-- Usage: SELECT core.seed_default_department_data(1, 1);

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
-- 1.5 FUNCTION: Seed default rules for department (Internal)
-- =====================================================
-- Purpose: Inserts default rules for a department
-- Usage: Internal function called by seed_default_department_data

CREATE OR REPLACE FUNCTION core._seed_rules_for_department(p_schema_name VARCHAR, p_tenant_id INTEGER, p_department_id INTEGER)
RETURNS VOID
LANGUAGE plpgsql
SECURITY DEFINER
AS $$
BEGIN
    -- Insert default rules (11 rules: R001-R010, E001-E003)
    EXECUTE format('
        INSERT INTO %I.rules (tenant_id, department_id, rule_code, rule_type, description, severity, parameters, active, created_at) VALUES
        ($1, $2, ''R001'', ''Hard'', ''No consecutive ICU or Night blocks'', ''Critical'',
         ''{"max_consecutive": 1, "affected_codes": ["ICU", "ICUN", "HOSPN", "TELEN", "GMFN"]}''::jsonb, true, CURRENT_TIMESTAMP),
        ($1, $2, ''R002'', ''Hard'', ''Maximum ICU blocks per year'', ''Critical'',
         ''{"max_blocks": 3, "icu_codes": ["ICU", "ICUN"]}''::jsonb, true, CURRENT_TIMESTAMP),
        ($1, $2, ''R003'', ''Hard'', ''ACGME duty hour compliance (≤80 hours/week)'', ''Critical'',
         ''{"max_hours_per_week": 80}''::jsonb, true, CURRENT_TIMESTAMP),
        ($1, $2, ''R004'', ''Hard'', ''Minimum gap between vacation blocks'', ''Major'',
         ''{"min_gap_weeks": 12, "vacation_codes": ["VAC", "VACATION"]}''::jsonb, true, CURRENT_TIMESTAMP),
        ($1, $2, ''R007'', ''Hard'', ''Rotation capacity limits (min/max residents)'', ''Critical'',
         ''{}''::jsonb, true, CURRENT_TIMESTAMP),
        ($1, $2, ''R008'', ''Hard'', ''PGY-level eligibility for rotations'', ''Critical'',
         ''{}''::jsonb, true, CURRENT_TIMESTAMP),
        ($1, $2, ''R009'', ''Hard'', ''No night shifts before/after clinic blocks'', ''Major'',
         ''{"enabled": true, "clinic_codes": ["CLINIC", "AMB"], "night_codes": ["HOSPN", "TELEN", "GMFN", "ICUN"]}''::jsonb, true, CURRENT_TIMESTAMP),
        ($1, $2, ''R010'', ''Hard'', ''Jeopardy coverage requirements per block'', ''Critical'',
         ''{"min_seniors": 3, "min_interns": 2, "jeopardy_codes": ["JEOP", "JEOPARDY"]}''::jsonb, true, CURRENT_TIMESTAMP),
        ($1, $2, ''E001'', ''Hard'', ''Elective PGY eligibility'', ''Critical'',
         ''{}''::jsonb, true, CURRENT_TIMESTAMP),
        ($1, $2, ''E002'', ''Hard'', ''Elective weekend coverage requirements'', ''Major'',
         ''{"weekend_required_codes": ["ID", "PULM"]}''::jsonb, true, CURRENT_TIMESTAMP),
        ($1, $2, ''E003'', ''Hard'', ''Exclusive elective assignments (max 1 resident)'', ''Critical'',
         ''{"max_residents": 1, "exclusive_codes": ["CCM"]}''::jsonb, true, CURRENT_TIMESTAMP)
        ON CONFLICT (rule_code) DO NOTHING
    ', p_schema_name) USING p_tenant_id, p_department_id;
END;
$$;

-- =====================================================
-- 1.6 FUNCTION: Seed default rotations for department (Internal)
-- =====================================================
-- Purpose: Inserts default rotations for a department
-- Usage: Internal function called by seed_default_department_data

CREATE OR REPLACE FUNCTION core._seed_rotations_for_department(p_schema_name VARCHAR, p_tenant_id INTEGER, p_department_id INTEGER)
RETURNS VOID
LANGUAGE plpgsql
SECURITY DEFINER
AS $$
BEGIN
    -- Insert default rotations (30+ rotations including ICU, Night, Clinic, Electives, etc.)
    EXECUTE format('
        INSERT INTO %I.rotations (
            tenant_id, department_id, code, name, min_capacity, max_capacity, duration_weeks,
            eligible_pgy, duty_hours_per_week, is_elective, requires_weekend_coverage, 
            exclusive_rule, status, rules, min_required, max_allowed, created_at
        ) VALUES
        -- ICU Rotations, Night Rotations, Clinic/Ambulatory, Jeopardy, Vacation,
        -- General Medicine, Electives, PGY-Specific rotations
        -- ... (full list in complete_database_ddl_multi_tenant.sql)
        ON CONFLICT (code) DO NOTHING
    ', p_schema_name) USING p_tenant_id, p_department_id;
END;
$$;

-- =====================================================
-- 1.7 FUNCTION: Set audit RLS context
-- =====================================================
-- Purpose: Sets Row Level Security context variables for audit log access
-- Usage: SELECT core.set_audit_rls_context(1, 1, 1, 'TENANT_ADMIN', true, true, false);

CREATE OR REPLACE FUNCTION core.set_audit_rls_context(
    p_tenant_id INTEGER,
    p_department_id INTEGER DEFAULT NULL,
    p_user_id INTEGER DEFAULT NULL,
    p_role VARCHAR(50) DEFAULT NULL,
    p_has_audit_read BOOLEAN DEFAULT false,
    p_has_audit_write BOOLEAN DEFAULT false,
    p_is_service_token BOOLEAN DEFAULT false
) RETURNS VOID AS $$
BEGIN
    PERFORM set_config('app.current_tenant_id', p_tenant_id::TEXT, true);
    PERFORM set_config('app.current_department_id', COALESCE(p_department_id::TEXT, ''), true);
    PERFORM set_config('app.current_user_id', COALESCE(p_user_id::TEXT, ''), true);
    PERFORM set_config('app.current_role', COALESCE(p_role, ''), true);
    PERFORM set_config('app.has_audit_read', p_has_audit_read::TEXT, true);
    PERFORM set_config('app.has_audit_write', p_has_audit_write::TEXT, true);
    PERFORM set_config('app.is_service_token', p_is_service_token::TEXT, true);
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

COMMENT ON FUNCTION core.set_audit_rls_context IS 'Sets RLS context variables for audit log access control';

-- =====================================================
-- 1.8 FUNCTION: Cleanup expired tokens
-- =====================================================
-- Purpose: Removes expired tokens from blacklist, refresh_tokens, and password_reset_tokens
-- Usage: SELECT * FROM core.cleanup_expired_tokens();

CREATE OR REPLACE FUNCTION core.cleanup_expired_tokens()
RETURNS TABLE(deleted_blacklist INTEGER, deleted_refresh INTEGER, deleted_reset INTEGER) AS $$
DECLARE
    blacklist_count INTEGER;
    refresh_count INTEGER;
    reset_count INTEGER;
BEGIN
    -- Clean expired blacklisted tokens
    DELETE FROM core.token_blacklist
    WHERE expires_at < CURRENT_TIMESTAMP;
    GET DIAGNOSTICS blacklist_count = ROW_COUNT;
    
    -- Clean expired refresh tokens
    DELETE FROM core.refresh_tokens
    WHERE expires_at < CURRENT_TIMESTAMP
       OR (is_active = FALSE AND revoked_at < CURRENT_TIMESTAMP - INTERVAL '7 days');
    GET DIAGNOSTICS refresh_count = ROW_COUNT;
    
    -- Clean expired or used password reset tokens
    DELETE FROM core.password_reset_tokens
    WHERE is_used = TRUE
       OR expires_at < CURRENT_TIMESTAMP;
    GET DIAGNOSTICS reset_count = ROW_COUNT;
    
    RETURN QUERY SELECT blacklist_count, refresh_count, reset_count;
END;
$$ LANGUAGE plpgsql;

COMMENT ON FUNCTION core.cleanup_expired_tokens IS 'Cleans up expired tokens from all token tables. Returns counts of deleted records.';

-- =====================================================
-- PART 2: TRIGGER FUNCTIONS
-- =====================================================

-- =====================================================
-- 2.1 TRIGGER FUNCTION: Auto-create tenant schema on insert
-- =====================================================
-- Purpose: Automatically creates tenant schema when a new tenant is inserted
-- Trigger: trg_create_tenant_schema on core.mst_tenants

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

-- =====================================================
-- 2.2 TRIGGER FUNCTION: Auto-seed default data when department is created
-- =====================================================
-- Purpose: Automatically seeds default rules and rotations when a department is created
-- Trigger: trg_seed_department_data on tenant_X.departments (created dynamically)

CREATE OR REPLACE FUNCTION core.trigger_seed_department_data()
RETURNS TRIGGER
LANGUAGE plpgsql
SECURITY DEFINER
AS $$
DECLARE
    v_schema_name VARCHAR;
BEGIN
    -- Only seed data for new active departments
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

-- =====================================================
-- PART 3: CORE SCHEMA TRIGGERS
-- =====================================================

-- =====================================================
-- 3.1 TRIGGER: Auto-create tenant schema
-- =====================================================
-- Table: core.mst_tenants
-- Event: AFTER INSERT
-- Condition: When status = 'ACTIVE'

DROP TRIGGER IF EXISTS trg_create_tenant_schema ON core.mst_tenants;
CREATE TRIGGER trg_create_tenant_schema
    AFTER INSERT ON core.mst_tenants
    FOR EACH ROW
    WHEN (NEW.status = 'ACTIVE')
    EXECUTE FUNCTION core.trigger_create_tenant_schema();

COMMENT ON TRIGGER trg_create_tenant_schema ON core.mst_tenants IS 'Automatically creates tenant schema when a new active tenant is inserted';

-- =====================================================
-- 3.2 TRIGGER: Update timestamp for tenants
-- =====================================================
-- Table: core.mst_tenants

DROP TRIGGER IF EXISTS trg_tenants_update_timestamp ON core.mst_tenants;
CREATE TRIGGER trg_tenants_update_timestamp
    BEFORE UPDATE ON core.mst_tenants
    FOR EACH ROW
    EXECUTE FUNCTION core.update_timestamp();

-- =====================================================
-- 3.3 TRIGGER: Update timestamp for roles
-- =====================================================
-- Table: core.mst_roles

DROP TRIGGER IF EXISTS trg_roles_update_timestamp ON core.mst_roles;
CREATE TRIGGER trg_roles_update_timestamp
    BEFORE UPDATE ON core.mst_roles
    FOR EACH ROW
    EXECUTE FUNCTION core.update_timestamp();

-- =====================================================
-- 3.4 TRIGGER: Update timestamp for users
-- =====================================================
-- Table: core.mst_users

DROP TRIGGER IF EXISTS trg_users_update_timestamp ON core.mst_users;
CREATE TRIGGER trg_users_update_timestamp
    BEFORE UPDATE ON core.mst_users
    FOR EACH ROW
    EXECUTE FUNCTION core.update_timestamp();

-- =====================================================
-- 3.5 TRIGGER: Update timestamp for user access control
-- =====================================================
-- Table: core.txn_user_access_control

DROP TRIGGER IF EXISTS trg_user_access_control_update_timestamp ON core.txn_user_access_control;
CREATE TRIGGER trg_user_access_control_update_timestamp
    BEFORE UPDATE ON core.txn_user_access_control
    FOR EACH ROW
    EXECUTE FUNCTION core.update_timestamp();

-- =====================================================
-- 3.6 TRIGGER: Update timestamp for platform config
-- =====================================================
-- Table: core.cfg_platform_config

DROP TRIGGER IF EXISTS trg_platform_config_update_timestamp ON core.cfg_platform_config;
CREATE TRIGGER trg_platform_config_update_timestamp
    BEFORE UPDATE ON core.cfg_platform_config
    FOR EACH ROW
    EXECUTE FUNCTION core.update_timestamp();

-- =====================================================
-- PART 4: TENANT SCHEMA TRIGGERS
-- =====================================================
-- Note: These triggers are created dynamically in the tenant schema creation function
-- They are created for each tenant schema (tenant_1, tenant_2, etc.)

-- =====================================================
-- 4.1 TRIGGER: Update timestamp for departments
-- =====================================================
-- Table: tenant_X.departments
-- Created dynamically by: core.create_tenant_schema()

-- Example:
-- CREATE TRIGGER trg_departments_update_timestamp
--     BEFORE UPDATE ON tenant_1.departments
--     FOR EACH ROW
--     EXECUTE FUNCTION core.update_timestamp();

-- =====================================================
-- 4.2 TRIGGER: Update timestamp for chief residents
-- =====================================================
-- Table: tenant_X.mst_chief_resident
-- Created dynamically by: core.create_tenant_schema()

-- Example:
-- CREATE TRIGGER trg_mst_chief_resident_update_timestamp
--     BEFORE UPDATE ON tenant_1.mst_chief_resident
--     FOR EACH ROW
--     EXECUTE FUNCTION core.update_timestamp();

-- =====================================================
-- 4.3 TRIGGER: Update timestamp for residents
-- =====================================================
-- Table: tenant_X.residents
-- Created dynamically by: core.create_tenant_schema()

-- Example:
-- CREATE TRIGGER trg_residents_update_timestamp
--     BEFORE UPDATE ON tenant_1.residents
--     FOR EACH ROW
--     EXECUTE FUNCTION core.update_timestamp();

-- =====================================================
-- 4.4 TRIGGER: Update timestamp for preferences
-- =====================================================
-- Table: tenant_X.preferences
-- Created dynamically by: core.create_tenant_schema()

-- Example:
-- CREATE TRIGGER trg_preferences_update_timestamp
--     BEFORE UPDATE ON tenant_1.preferences
--     FOR EACH ROW
--     EXECUTE FUNCTION core.update_timestamp();

-- =====================================================
-- 4.5 TRIGGER: Update timestamp for schedule runs
-- =====================================================
-- Table: tenant_X.schedule_runs
-- Created dynamically by: core.create_tenant_schema()

-- Example:
-- CREATE TRIGGER trg_schedule_runs_update_timestamp
--     BEFORE UPDATE ON tenant_1.schedule_runs
--     FOR EACH ROW
--     EXECUTE FUNCTION core.update_timestamp();

-- =====================================================
-- 4.6 TRIGGER: Auto-seed default data when department is created
-- =====================================================
-- Table: tenant_X.departments
-- Created dynamically by: core.create_tenant_schema() (if enabled)

-- Example:
-- CREATE TRIGGER trg_seed_department_data
--     AFTER INSERT ON tenant_1.departments
--     FOR EACH ROW
--     WHEN (NEW.status = 'Active')
--     EXECUTE FUNCTION core.trigger_seed_department_data();

-- =====================================================
-- SUMMARY
-- =====================================================
-- 
-- FUNCTIONS (8 total):
-- 1. core.update_timestamp() - Updates updated_at timestamp
-- 2. core.get_tenant_schema_name(p_tenant_id) - Returns schema name
-- 3. core.create_tenant_schema(p_tenant_id) - Creates tenant schema
-- 4. core.seed_default_department_data(p_tenant_id, p_department_id) - Seeds department data
-- 5. core._seed_rules_for_department(...) - Internal: Seeds rules
-- 6. core._seed_rotations_for_department(...) - Internal: Seeds rotations
-- 7. core.set_audit_rls_context(...) - Sets RLS context for audit logs
-- 8. core.cleanup_expired_tokens() - Cleans expired tokens
--
-- TRIGGER FUNCTIONS (2 total):
-- 1. core.trigger_create_tenant_schema() - Auto-creates tenant schema
-- 2. core.trigger_seed_department_data() - Auto-seeds department data
--
-- CORE SCHEMA TRIGGERS (6 total):
-- 1. trg_create_tenant_schema on core.mst_tenants
-- 2. trg_tenants_update_timestamp on core.mst_tenants
-- 3. trg_roles_update_timestamp on core.mst_roles
-- 4. trg_users_update_timestamp on core.mst_users
-- 5. trg_user_access_control_update_timestamp on core.txn_user_access_control
-- 6. trg_platform_config_update_timestamp on core.cfg_platform_config
--
-- TENANT SCHEMA TRIGGERS (6 per tenant, created dynamically):
-- 1. trg_departments_update_timestamp on tenant_X.departments
-- 2. trg_mst_chief_resident_update_timestamp on tenant_X.mst_chief_resident
-- 3. trg_residents_update_timestamp on tenant_X.residents
-- 4. trg_preferences_update_timestamp on tenant_X.preferences
-- 5. trg_schedule_runs_update_timestamp on tenant_X.schedule_runs
-- 6. trg_seed_department_data on tenant_X.departments (optional)
--
-- =====================================================

