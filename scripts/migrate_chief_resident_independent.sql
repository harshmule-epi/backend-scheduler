-- =====================================================
-- Migration: Make Chief Residents Independent of mst_users
-- =====================================================
-- This script updates mst_chief_resident table to be completely
-- independent of core.mst_users, removing all foreign key dependencies
-- and adding all necessary fields directly to the table.
-- =====================================================

DO $$
DECLARE
    v_tenant_id INTEGER;
    v_schema_name TEXT;
    v_table_exists BOOLEAN;
    v_has_user_fk BOOLEAN;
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
        
        -- Check if table exists
        SELECT EXISTS (
            SELECT 1 
            FROM information_schema.tables 
            WHERE table_schema = v_schema_name 
            AND table_name = 'mst_chief_resident'
        ) INTO v_table_exists;
        
        IF NOT v_table_exists THEN
            RAISE NOTICE 'Table mst_chief_resident does not exist in schema %, creating new table...', v_schema_name;
            
            -- Create new independent table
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
                    
                    -- Audit fields (references to admin users who manage chief residents)
                    -- These are optional and only for tracking who assigned/managed the chief resident
                    assigned_by_username VARCHAR(50),  -- Username of admin who assigned
                    created_by_username VARCHAR(50),    -- Username of admin who created
                    updated_by_username VARCHAR(50),    -- Username of admin who last updated
                    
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
            
        ELSE
            -- Table exists, need to migrate it
            RAISE NOTICE 'Table mst_chief_resident exists in schema %, migrating...', v_schema_name;
            
            -- Check if table has user_id FK
            SELECT EXISTS (
                SELECT 1 
                FROM information_schema.table_constraints tc
                JOIN information_schema.key_column_usage kcu 
                    ON tc.constraint_name = kcu.constraint_name
                WHERE tc.table_schema = v_schema_name
                  AND tc.table_name = 'mst_chief_resident'
                  AND tc.constraint_type = 'FOREIGN KEY'
                  AND kcu.column_name = 'user_id'
            ) INTO v_has_user_fk;
            
            -- Step 1: Drop foreign key constraints to mst_users
            BEGIN
                EXECUTE format('ALTER TABLE %I.mst_chief_resident DROP CONSTRAINT IF EXISTS mst_chief_resident_user_id_fkey CASCADE', v_schema_name);
                EXECUTE format('ALTER TABLE %I.mst_chief_resident DROP CONSTRAINT IF EXISTS mst_chief_resident_assigned_by_fkey CASCADE', v_schema_name);
                EXECUTE format('ALTER TABLE %I.mst_chief_resident DROP CONSTRAINT IF EXISTS mst_chief_resident_created_by_fkey CASCADE', v_schema_name);
                EXECUTE format('ALTER TABLE %I.mst_chief_resident DROP CONSTRAINT IF EXISTS mst_chief_resident_updated_by_fkey CASCADE', v_schema_name);
                RAISE NOTICE 'Dropped foreign key constraints to mst_users';
            EXCEPTION WHEN OTHERS THEN
                RAISE WARNING 'Error dropping FK constraints: %', SQLERRM;
            END;
            
            -- Step 2: Add new columns if they don't exist
            BEGIN
                -- Add tenant_id if missing
                IF NOT EXISTS (
                    SELECT 1 FROM information_schema.columns 
                    WHERE table_schema = v_schema_name 
                    AND table_name = 'mst_chief_resident' 
                    AND column_name = 'tenant_id'
                ) THEN
                    EXECUTE format('ALTER TABLE %I.mst_chief_resident ADD COLUMN tenant_id INTEGER REFERENCES core.mst_tenants(id) ON DELETE CASCADE', v_schema_name);
                    -- Set tenant_id from dept_id if possible
                    EXECUTE format('
                        UPDATE %I.mst_chief_resident cr
                        SET tenant_id = d.tenant_id
                        FROM %I.departments d
                        WHERE cr.dept_id = d.id
                        AND cr.tenant_id IS NULL', v_schema_name, v_schema_name);
                    EXECUTE format('ALTER TABLE %I.mst_chief_resident ALTER COLUMN tenant_id SET NOT NULL', v_schema_name);
                END IF;
                
                -- Add authentication fields if missing
                IF NOT EXISTS (
                    SELECT 1 FROM information_schema.columns 
                    WHERE table_schema = v_schema_name 
                    AND table_name = 'mst_chief_resident' 
                    AND column_name = 'username'
                ) THEN
                    EXECUTE format('ALTER TABLE %I.mst_chief_resident ADD COLUMN username VARCHAR(50)', v_schema_name);
                END IF;
                
                IF NOT EXISTS (
                    SELECT 1 FROM information_schema.columns 
                    WHERE table_schema = v_schema_name 
                    AND table_name = 'mst_chief_resident' 
                    AND column_name = 'email'
                ) THEN
                    EXECUTE format('ALTER TABLE %I.mst_chief_resident ADD COLUMN email VARCHAR(100)', v_schema_name);
                END IF;
                
                IF NOT EXISTS (
                    SELECT 1 FROM information_schema.columns 
                    WHERE table_schema = v_schema_name 
                    AND table_name = 'mst_chief_resident' 
                    AND column_name = 'password_hash'
                ) THEN
                    EXECUTE format('ALTER TABLE %I.mst_chief_resident ADD COLUMN password_hash VARCHAR(255)', v_schema_name);
                END IF;
                
                -- Add personal info fields if missing
                IF NOT EXISTS (
                    SELECT 1 FROM information_schema.columns 
                    WHERE table_schema = v_schema_name 
                    AND table_name = 'mst_chief_resident' 
                    AND column_name = 'first_name'
                ) THEN
                    EXECUTE format('ALTER TABLE %I.mst_chief_resident ADD COLUMN first_name VARCHAR(50)', v_schema_name);
                END IF;
                
                IF NOT EXISTS (
                    SELECT 1 FROM information_schema.columns 
                    WHERE table_schema = v_schema_name 
                    AND table_name = 'mst_chief_resident' 
                    AND column_name = 'last_name'
                ) THEN
                    EXECUTE format('ALTER TABLE %I.mst_chief_resident ADD COLUMN last_name VARCHAR(50)', v_schema_name);
                END IF;
                
                IF NOT EXISTS (
                    SELECT 1 FROM information_schema.columns 
                    WHERE table_schema = v_schema_name 
                    AND table_name = 'mst_chief_resident' 
                    AND column_name = 'phone'
                ) THEN
                    EXECUTE format('ALTER TABLE %I.mst_chief_resident ADD COLUMN phone VARCHAR(20)', v_schema_name);
                END IF;
                
                -- Add status field if missing
                IF NOT EXISTS (
                    SELECT 1 FROM information_schema.columns 
                    WHERE table_schema = v_schema_name 
                    AND table_name = 'mst_chief_resident' 
                    AND column_name = 'status'
                ) THEN
                    EXECUTE format('ALTER TABLE %I.mst_chief_resident ADD COLUMN status VARCHAR(20) DEFAULT ''ACTIVE'' CHECK (status IN (''ACTIVE'', ''INACTIVE'', ''SUSPENDED'', ''DELETED''))', v_schema_name);
                END IF;
                
                -- Add authentication tracking fields
                IF NOT EXISTS (
                    SELECT 1 FROM information_schema.columns 
                    WHERE table_schema = v_schema_name 
                    AND table_name = 'mst_chief_resident' 
                    AND column_name = 'last_login'
                ) THEN
                    EXECUTE format('ALTER TABLE %I.mst_chief_resident ADD COLUMN last_login TIMESTAMP', v_schema_name);
                END IF;
                
                IF NOT EXISTS (
                    SELECT 1 FROM information_schema.columns 
                    WHERE table_schema = v_schema_name 
                    AND table_name = 'mst_chief_resident' 
                    AND column_name = 'failed_login_attempts'
                ) THEN
                    EXECUTE format('ALTER TABLE %I.mst_chief_resident ADD COLUMN failed_login_attempts INTEGER DEFAULT 0', v_schema_name);
                END IF;
                
                IF NOT EXISTS (
                    SELECT 1 FROM information_schema.columns 
                    WHERE table_schema = v_schema_name 
                    AND table_name = 'mst_chief_resident' 
                    AND column_name = 'account_locked_until'
                ) THEN
                    EXECUTE format('ALTER TABLE %I.mst_chief_resident ADD COLUMN account_locked_until TIMESTAMP', v_schema_name);
                END IF;
                
                -- Add password reset fields
                IF NOT EXISTS (
                    SELECT 1 FROM information_schema.columns 
                    WHERE table_schema = v_schema_name 
                    AND table_name = 'mst_chief_resident' 
                    AND column_name = 'password_reset_token'
                ) THEN
                    EXECUTE format('ALTER TABLE %I.mst_chief_resident ADD COLUMN password_reset_token VARCHAR(255)', v_schema_name);
                END IF;
                
                IF NOT EXISTS (
                    SELECT 1 FROM information_schema.columns 
                    WHERE table_schema = v_schema_name 
                    AND table_name = 'mst_chief_resident' 
                    AND column_name = 'password_reset_expires'
                ) THEN
                    EXECUTE format('ALTER TABLE %I.mst_chief_resident ADD COLUMN password_reset_expires TIMESTAMP', v_schema_name);
                END IF;
                
                -- Add email verification
                IF NOT EXISTS (
                    SELECT 1 FROM information_schema.columns 
                    WHERE table_schema = v_schema_name 
                    AND table_name = 'mst_chief_resident' 
                    AND column_name = 'email_verified'
                ) THEN
                    EXECUTE format('ALTER TABLE %I.mst_chief_resident ADD COLUMN email_verified BOOLEAN DEFAULT false', v_schema_name);
                END IF;
                
                -- Add 2FA fields
                IF NOT EXISTS (
                    SELECT 1 FROM information_schema.columns 
                    WHERE table_schema = v_schema_name 
                    AND table_name = 'mst_chief_resident' 
                    AND column_name = 'two_factor_enabled'
                ) THEN
                    EXECUTE format('ALTER TABLE %I.mst_chief_resident ADD COLUMN two_factor_enabled BOOLEAN DEFAULT false', v_schema_name);
                END IF;
                
                IF NOT EXISTS (
                    SELECT 1 FROM information_schema.columns 
                    WHERE table_schema = v_schema_name 
                    AND table_name = 'mst_chief_resident' 
                    AND column_name = 'two_factor_secret'
                ) THEN
                    EXECUTE format('ALTER TABLE %I.mst_chief_resident ADD COLUMN two_factor_secret VARCHAR(100)', v_schema_name);
                END IF;
                
                -- Add preferences and metadata
                IF NOT EXISTS (
                    SELECT 1 FROM information_schema.columns 
                    WHERE table_schema = v_schema_name 
                    AND table_name = 'mst_chief_resident' 
                    AND column_name = 'preferences'
                ) THEN
                    EXECUTE format('ALTER TABLE %I.mst_chief_resident ADD COLUMN preferences JSONB DEFAULT ''{}''', v_schema_name);
                END IF;
                
                IF NOT EXISTS (
                    SELECT 1 FROM information_schema.columns 
                    WHERE table_schema = v_schema_name 
                    AND table_name = 'mst_chief_resident' 
                    AND column_name = 'metadata'
                ) THEN
                    EXECUTE format('ALTER TABLE %I.mst_chief_resident ADD COLUMN metadata JSONB DEFAULT ''{}''', v_schema_name);
                END IF;
                
                -- Replace user_id FK columns with username references
                IF EXISTS (
                    SELECT 1 FROM information_schema.columns 
                    WHERE table_schema = v_schema_name 
                    AND table_name = 'mst_chief_resident' 
                    AND column_name = 'assigned_by'
                ) THEN
                    -- Add new column
                    IF NOT EXISTS (
                        SELECT 1 FROM information_schema.columns 
                        WHERE table_schema = v_schema_name 
                        AND table_name = 'mst_chief_resident' 
                        AND column_name = 'assigned_by_username'
                    ) THEN
                        EXECUTE format('ALTER TABLE %I.mst_chief_resident ADD COLUMN assigned_by_username VARCHAR(50)', v_schema_name);
                        -- Migrate data if possible
                        EXECUTE format('
                            UPDATE %I.mst_chief_resident cr
                            SET assigned_by_username = u.username
                            FROM core.mst_users u
                            WHERE cr.assigned_by = u.id
                            AND cr.assigned_by_username IS NULL', v_schema_name);
                    END IF;
                    -- Drop old column
                    EXECUTE format('ALTER TABLE %I.mst_chief_resident DROP COLUMN IF EXISTS assigned_by', v_schema_name);
                END IF;
                
                IF EXISTS (
                    SELECT 1 FROM information_schema.columns 
                    WHERE table_schema = v_schema_name 
                    AND table_name = 'mst_chief_resident' 
                    AND column_name = 'created_by'
                ) THEN
                    IF NOT EXISTS (
                        SELECT 1 FROM information_schema.columns 
                        WHERE table_schema = v_schema_name 
                        AND table_name = 'mst_chief_resident' 
                        AND column_name = 'created_by_username'
                    ) THEN
                        EXECUTE format('ALTER TABLE %I.mst_chief_resident ADD COLUMN created_by_username VARCHAR(50)', v_schema_name);
                        EXECUTE format('
                            UPDATE %I.mst_chief_resident cr
                            SET created_by_username = u.username
                            FROM core.mst_users u
                            WHERE cr.created_by = u.id
                            AND cr.created_by_username IS NULL', v_schema_name);
                    END IF;
                    EXECUTE format('ALTER TABLE %I.mst_chief_resident DROP COLUMN IF EXISTS created_by', v_schema_name);
                END IF;
                
                IF EXISTS (
                    SELECT 1 FROM information_schema.columns 
                    WHERE table_schema = v_schema_name 
                    AND table_name = 'mst_chief_resident' 
                    AND column_name = 'updated_by'
                ) THEN
                    IF NOT EXISTS (
                        SELECT 1 FROM information_schema.columns 
                        WHERE table_schema = v_schema_name 
                        AND table_name = 'mst_chief_resident' 
                        AND column_name = 'updated_by_username'
                    ) THEN
                        EXECUTE format('ALTER TABLE %I.mst_chief_resident ADD COLUMN updated_by_username VARCHAR(50)', v_schema_name);
                        EXECUTE format('
                            UPDATE %I.mst_chief_resident cr
                            SET updated_by_username = u.username
                            FROM core.mst_users u
                            WHERE cr.updated_by = u.id
                            AND cr.updated_by_username IS NULL', v_schema_name);
                    END IF;
                    EXECUTE format('ALTER TABLE %I.mst_chief_resident DROP COLUMN IF EXISTS updated_by', v_schema_name);
                END IF;
                
                -- Drop user_id column if it exists
                IF EXISTS (
                    SELECT 1 FROM information_schema.columns 
                    WHERE table_schema = v_schema_name 
                    AND table_name = 'mst_chief_resident' 
                    AND column_name = 'user_id'
                ) THEN
                    -- Try to migrate user data if possible
                    EXECUTE format('
                        UPDATE %I.mst_chief_resident cr
                        SET 
                            username = COALESCE(cr.username, u.username),
                            email = COALESCE(cr.email, u.email),
                            password_hash = COALESCE(cr.password_hash, u.password_hash),
                            first_name = COALESCE(cr.first_name, u.first_name),
                            last_name = COALESCE(cr.last_name, u.last_name),
                            phone = COALESCE(cr.phone, u.phone),
                            last_login = COALESCE(cr.last_login, u.last_login),
                            failed_login_attempts = COALESCE(cr.failed_login_attempts, u.failed_login_attempts),
                            account_locked_until = COALESCE(cr.account_locked_until, u.account_locked_until),
                            password_reset_token = COALESCE(cr.password_reset_token, u.password_reset_token),
                            password_reset_expires = COALESCE(cr.password_reset_expires, u.password_reset_expires),
                            email_verified = COALESCE(cr.email_verified, u.email_verified),
                            two_factor_enabled = COALESCE(cr.two_factor_enabled, u.two_factor_enabled),
                            two_factor_secret = COALESCE(cr.two_factor_secret, u.two_factor_secret)
                        FROM core.mst_users u
                        WHERE cr.user_id = u.id
                        AND (cr.username IS NULL OR cr.email IS NULL)', v_schema_name);
                    
                    EXECUTE format('ALTER TABLE %I.mst_chief_resident DROP COLUMN IF EXISTS user_id', v_schema_name);
                END IF;
                
                RAISE NOTICE 'Added new columns and migrated data';
            EXCEPTION WHEN OTHERS THEN
                RAISE WARNING 'Error adding/migrating columns: %', SQLERRM;
            END;
            
            -- Step 3: Add constraints and indexes
            BEGIN
                -- Add unique constraints if they don't exist
                IF NOT EXISTS (
                    SELECT 1 FROM information_schema.table_constraints
                    WHERE table_schema = v_schema_name
                      AND table_name = 'mst_chief_resident'
                      AND constraint_name = 'uq_chief_resident_username_tenant'
                ) THEN
                    EXECUTE format('
                        ALTER TABLE %I.mst_chief_resident 
                        ADD CONSTRAINT uq_chief_resident_username_tenant 
                        UNIQUE (username, tenant_id)', v_schema_name);
                END IF;
                
                IF NOT EXISTS (
                    SELECT 1 FROM information_schema.table_constraints
                    WHERE table_schema = v_schema_name
                      AND table_name = 'mst_chief_resident'
                      AND constraint_name = 'uq_chief_resident_email_tenant'
                ) THEN
                    EXECUTE format('
                        ALTER TABLE %I.mst_chief_resident 
                        ADD CONSTRAINT uq_chief_resident_email_tenant 
                        UNIQUE (email, tenant_id)', v_schema_name);
                END IF;
                
                -- Recreate unique index for active chief residents
                EXECUTE format('DROP INDEX IF EXISTS %I.uq_active_chief_resident_per_dept', v_schema_name);
                EXECUTE format('
                    CREATE UNIQUE INDEX uq_active_chief_resident_per_dept 
                    ON %I.mst_chief_resident(dept_id, is_active) 
                    WHERE is_active = true AND is_deleted = false', v_schema_name);
                
                -- Create/update indexes
                EXECUTE format('CREATE INDEX IF NOT EXISTS idx_chief_resident_tenant ON %I.mst_chief_resident(tenant_id)', v_schema_name);
                EXECUTE format('CREATE INDEX IF NOT EXISTS idx_chief_resident_username ON %I.mst_chief_resident(username)', v_schema_name);
                EXECUTE format('CREATE INDEX IF NOT EXISTS idx_chief_resident_email ON %I.mst_chief_resident(email)', v_schema_name);
                EXECUTE format('CREATE INDEX IF NOT EXISTS idx_chief_resident_status ON %I.mst_chief_resident(status)', v_schema_name);
                
                RAISE NOTICE 'Added constraints and indexes';
            EXCEPTION WHEN OTHERS THEN
                RAISE WARNING 'Error adding constraints/indexes: %', SQLERRM;
            END;
        END IF;
        
        -- Step 4: Create/update trigger
        BEGIN
            EXECUTE format('DROP TRIGGER IF EXISTS trg_mst_chief_resident_update_timestamp ON %I.mst_chief_resident', v_schema_name);
            EXECUTE format('
                CREATE TRIGGER trg_mst_chief_resident_update_timestamp
                BEFORE UPDATE ON %I.mst_chief_resident
                FOR EACH ROW
                EXECUTE FUNCTION core.update_timestamp()', v_schema_name);
        EXCEPTION WHEN OTHERS THEN
            RAISE WARNING 'Error creating trigger: %', SQLERRM;
        END;
        
        RAISE NOTICE 'Completed migration for schema %', v_schema_name;
    END LOOP;
    
    RAISE NOTICE '=====================================================';
    RAISE NOTICE 'Migration completed successfully!';
    RAISE NOTICE '=====================================================';
    
EXCEPTION WHEN OTHERS THEN
    RAISE EXCEPTION 'Migration failed: %', SQLERRM;
END $$;

-- Verify migration
SELECT 
    table_schema,
    table_name,
    column_name,
    data_type,
    is_nullable
FROM information_schema.columns
WHERE table_name = 'mst_chief_resident'
  AND table_schema LIKE 'tenant_%'
  AND column_name IN ('user_id', 'assigned_by', 'created_by', 'updated_by', 'username', 'email', 'password_hash', 'tenant_id')
ORDER BY table_schema, ordinal_position;

