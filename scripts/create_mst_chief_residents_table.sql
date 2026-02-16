-- =====================================================
-- Create mst_chief_residents Table
-- =====================================================
-- This script creates the mst_chief_residents table in all tenant schemas.
-- It can be run safely multiple times (idempotent).
-- 
-- The table stores chief resident information with:
-- - Full user authentication fields (username, email, password_hash)
-- - Department assignment tracking (dept_id, assigned_from, assigned_to)
-- - Complete audit trail (created_by, updated_by, timestamps)
-- - Soft delete support (is_deleted flag)
-- - Security features (failed_login_attempts, account locking)
-- =====================================================

DO $$
DECLARE
    v_tenant_id INTEGER;
    v_schema_name TEXT;
    v_table_exists BOOLEAN;
    v_trigger_exists BOOLEAN;
BEGIN
    -- Loop through all active tenants
    FOR v_tenant_id IN
        SELECT id FROM core.mst_tenants WHERE status = 'ACTIVE'
    LOOP
        v_schema_name := 'tenant_' || v_tenant_id;
        
        -- Check if schema exists
        IF NOT EXISTS (
            SELECT 1 FROM information_schema.schemata WHERE schema_name = v_schema_name
        ) THEN
            RAISE NOTICE 'Schema % does not exist, skipping...', v_schema_name;
            CONTINUE;
        END IF;
        
        -- Check if table already exists
        SELECT EXISTS (
            SELECT 1 
            FROM information_schema.tables 
            WHERE table_schema = v_schema_name 
            AND table_name = 'mst_chief_residents'
        ) INTO v_table_exists;
        
        IF v_table_exists THEN
            RAISE NOTICE 'Table mst_chief_residents already exists in schema %, skipping...', v_schema_name;
            CONTINUE;
        END IF;
        
        RAISE NOTICE 'Creating mst_chief_residents table in schema %...', v_schema_name;
        
        -- Create the table
        EXECUTE format('
            CREATE TABLE %I.mst_chief_residents (
                -- Primary Key
                id SERIAL PRIMARY KEY,
                
                -- Multi-tenant fields
                tenant_id INTEGER NOT NULL REFERENCES core.mst_tenants(id) ON DELETE CASCADE,
                dept_id INTEGER NOT NULL REFERENCES %I.departments(id) ON DELETE CASCADE,
                dept_name VARCHAR(100),
                
                -- Authentication fields
                username VARCHAR(50) NOT NULL,
                email VARCHAR(100) NOT NULL,
                password_hash VARCHAR(255),
                
                -- Personal information
                first_name VARCHAR(50) NOT NULL,
                last_name VARCHAR(50) NOT NULL,
                phone VARCHAR(20),
                
                -- Status and activity
                status VARCHAR(20) DEFAULT ''ACTIVE'' CHECK (status IN (''ACTIVE'', ''INACTIVE'', ''SUSPENDED'', ''DELETED'')),
                is_active BOOLEAN DEFAULT true,
                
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
                
                -- Audit fields
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                created_by INTEGER REFERENCES core.mst_users(id),
                updated_by INTEGER REFERENCES core.mst_users(id),
                
                -- Soft delete
                is_deleted BOOLEAN DEFAULT false,
                
                -- Constraints
                CONSTRAINT uq_chief_residents_username_tenant UNIQUE (username, tenant_id),
                CONSTRAINT uq_chief_residents_email_tenant UNIQUE (email, tenant_id),
                CONSTRAINT chk_assigned_dates CHECK (assigned_to IS NULL OR assigned_to >= assigned_from)
            )', v_schema_name, v_schema_name);
        
        -- Create indexes for performance
        EXECUTE format('CREATE INDEX idx_chief_residents_tenant ON %I.mst_chief_residents(tenant_id)', v_schema_name);
        EXECUTE format('CREATE INDEX idx_chief_residents_dept ON %I.mst_chief_residents(dept_id)', v_schema_name);
        EXECUTE format('CREATE INDEX idx_chief_residents_username ON %I.mst_chief_residents(username)', v_schema_name);
        EXECUTE format('CREATE INDEX idx_chief_residents_email ON %I.mst_chief_residents(email)', v_schema_name);
        EXECUTE format('CREATE INDEX idx_chief_residents_status ON %I.mst_chief_residents(status)', v_schema_name);
        EXECUTE format('CREATE INDEX idx_chief_residents_is_active ON %I.mst_chief_residents(is_active)', v_schema_name);
        EXECUTE format('CREATE INDEX idx_chief_residents_assigned_from ON %I.mst_chief_residents(assigned_from)', v_schema_name);
        EXECUTE format('CREATE INDEX idx_chief_residents_assigned_to ON %I.mst_chief_residents(assigned_to)', v_schema_name);
        EXECUTE format('CREATE INDEX idx_chief_residents_last_login ON %I.mst_chief_residents(last_login)', v_schema_name);
        EXECUTE format('CREATE INDEX idx_chief_residents_created_by ON %I.mst_chief_residents(created_by)', v_schema_name);
        EXECUTE format('CREATE INDEX idx_chief_residents_updated_by ON %I.mst_chief_residents(updated_by)', v_schema_name);
        EXECUTE format('CREATE INDEX idx_chief_residents_is_deleted ON %I.mst_chief_residents(is_deleted)', v_schema_name);
        
        -- Composite index for active chief residents per department
        EXECUTE format('CREATE INDEX idx_chief_residents_dept_active ON %I.mst_chief_residents(dept_id, is_active) WHERE is_active = true AND is_deleted = false', v_schema_name);
        
        -- Check if update timestamp trigger function exists
        IF NOT EXISTS (
            SELECT 1 FROM pg_proc p
            JOIN pg_namespace n ON p.pronamespace = n.oid
            WHERE n.nspname = ''core''
            AND p.proname = ''update_timestamp''
        ) THEN
            -- Create the trigger function if it doesn't exist
            CREATE OR REPLACE FUNCTION core.update_timestamp()
            RETURNS TRIGGER AS $func$
            BEGIN
                NEW.updated_at = CURRENT_TIMESTAMP;
                RETURN NEW;
            END;
            $func$ LANGUAGE plpgsql;
        END IF;
        
        -- Check if update timestamp trigger already exists
        SELECT EXISTS (
            SELECT 1 
            FROM pg_trigger 
            WHERE tgname = ''trg_mst_chief_residents_update_timestamp''
            AND tgrelid = (v_schema_name || ''.mst_chief_residents'')::regclass
        ) INTO v_trigger_exists;
        
        -- Create update timestamp trigger if it doesn't exist
        IF NOT v_trigger_exists THEN
            EXECUTE format('
                CREATE TRIGGER trg_mst_chief_residents_update_timestamp
                BEFORE UPDATE ON %I.mst_chief_residents
                FOR EACH ROW
                EXECUTE FUNCTION core.update_timestamp()', v_schema_name);
        END IF;
        
        -- Add table comment
        EXECUTE format('
            COMMENT ON TABLE %I.mst_chief_residents IS 
            ''Chief residents master table. Stores chief resident user accounts with authentication, department assignments, and audit trail.''', v_schema_name);
        
        -- Add column comments
        EXECUTE format('COMMENT ON COLUMN %I.mst_chief_residents.id IS ''Primary key''', v_schema_name);
        EXECUTE format('COMMENT ON COLUMN %I.mst_chief_residents.tenant_id IS ''Tenant ID - references core.mst_tenants''', v_schema_name);
        EXECUTE format('COMMENT ON COLUMN %I.mst_chief_residents.dept_id IS ''Department ID - references departments table in tenant schema''', v_schema_name);
        EXECUTE format('COMMENT ON COLUMN %I.mst_chief_residents.dept_name IS ''Department name (denormalized for performance)''', v_schema_name);
        EXECUTE format('COMMENT ON COLUMN %I.mst_chief_residents.username IS ''Unique username per tenant''', v_schema_name);
        EXECUTE format('COMMENT ON COLUMN %I.mst_chief_residents.email IS ''Unique email per tenant''', v_schema_name);
        EXECUTE format('COMMENT ON COLUMN %I.mst_chief_residents.password_hash IS ''Hashed password (bcrypt/argon2)''', v_schema_name);
        EXECUTE format('COMMENT ON COLUMN %I.mst_chief_residents.assigned_from IS ''Start date of chief resident assignment''', v_schema_name);
        EXECUTE format('COMMENT ON COLUMN %I.mst_chief_residents.assigned_to IS ''End date of chief resident assignment (NULL for current)''', v_schema_name);
        EXECUTE format('COMMENT ON COLUMN %I.mst_chief_residents.account_locked_until IS ''Timestamp when account lockout expires''', v_schema_name);
        EXECUTE format('COMMENT ON COLUMN %I.mst_chief_residents.is_deleted IS ''Soft delete flag - true if record is deleted''', v_schema_name);
        
        RAISE NOTICE 'Successfully created mst_chief_residents table in schema %', v_schema_name;
        
    END LOOP;
    
    RAISE NOTICE '=====================================================';
    RAISE NOTICE 'Migration completed!';
    RAISE NOTICE '=====================================================';
    
EXCEPTION WHEN OTHERS THEN
    RAISE EXCEPTION 'Error during migration: %', SQLERRM;
END $$;

-- Verify the table was created in all tenant schemas
SELECT 
    table_schema,
    table_name,
    (SELECT COUNT(*)::INTEGER 
     FROM information_schema.columns 
     WHERE table_schema = t.table_schema 
     AND table_name = t.table_name) AS column_count
FROM information_schema.tables t
WHERE table_name = 'mst_chief_residents'
  AND table_schema LIKE 'tenant_%'
ORDER BY table_schema;

-- Display table structure for verification
DO $$
DECLARE
    v_schema_name TEXT;
    v_tenant_id INTEGER;
    v_rec RECORD;
BEGIN
    FOR v_tenant_id IN
        SELECT id FROM core.mst_tenants WHERE status = 'ACTIVE' LIMIT 1
    LOOP
        v_schema_name := 'tenant_' || v_tenant_id;
        
        IF EXISTS (
            SELECT 1 FROM information_schema.tables 
            WHERE table_schema = v_schema_name 
            AND table_name = 'mst_chief_residents'
        ) THEN
            RAISE NOTICE '=====================================================';
            RAISE NOTICE 'Table structure for %.mst_chief_residents:', v_schema_name;
            RAISE NOTICE '=====================================================';
            
            FOR v_rec IN
                SELECT 
                    column_name,
                    data_type,
                    character_maximum_length,
                    is_nullable,
                    column_default
                FROM information_schema.columns
                WHERE table_schema = v_schema_name
                AND table_name = 'mst_chief_residents'
                ORDER BY ordinal_position
            LOOP
                RAISE NOTICE '  %: % % (nullable: %, default: %)', 
                    v_rec.column_name,
                    v_rec.data_type,
                    COALESCE('(' || v_rec.character_maximum_length::TEXT || ')', ''),
                    v_rec.is_nullable,
                    COALESCE(v_rec.column_default, 'none');
            END LOOP;
        END IF;
    END LOOP;
END $$;

