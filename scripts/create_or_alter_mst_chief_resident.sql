-- ============================================================================
-- Create or Alter mst_chief_resident Table
-- ============================================================================
-- This script creates the mst_chief_resident table if it doesn't exist,
-- or alters it to add missing columns if it already exists.
-- Works for all tenant schemas dynamically.
-- ============================================================================

DO $$
DECLARE
    v_schema_name TEXT;
    v_tenant_id INTEGER;
    v_table_exists BOOLEAN;
BEGIN
    -- Loop through all active tenants
    FOR v_tenant_id IN 
        SELECT id 
        FROM core.mst_tenants 
        WHERE status = 'ACTIVE'
    LOOP
        -- Generate schema name from tenant_id (format: tenant_1, tenant_2, etc.)
        v_schema_name := 'tenant_' || v_tenant_id::TEXT;
        
        -- Check if schema exists
        IF NOT EXISTS (
            SELECT 1 
            FROM information_schema.schemata 
            WHERE schema_name = v_schema_name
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
            -- Create table (NO user_id column - chief residents are independent of mst_users)
            RAISE NOTICE 'Creating mst_chief_resident table in schema %...', v_schema_name;
            
            EXECUTE format('
                CREATE TABLE %I.mst_chief_resident (
                    id SERIAL PRIMARY KEY,
                    tenant_id INTEGER NOT NULL REFERENCES core.mst_tenants(id) ON DELETE CASCADE,
                    dept_id INTEGER NOT NULL,
                    
                    -- Authentication fields (independent of mst_users)
                    username VARCHAR(50) NOT NULL,
                    email VARCHAR(100) NOT NULL,
                    password_hash VARCHAR(255),
                    
                    -- Personal information
                    first_name VARCHAR(50) NOT NULL,
                    last_name VARCHAR(50) NOT NULL,
                    phone VARCHAR(20),
                    
                    -- Status and activity
                    status VARCHAR(20) DEFAULT ''ACTIVE'' NOT NULL,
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
                    preferences JSONB DEFAULT ''{}'' NOT NULL,
                    metadata JSONB DEFAULT ''{}'' NOT NULL,
                    
                    -- Audit fields (usernames of admins, not user IDs)
                    assigned_by_username VARCHAR(50),
                    created_by_username VARCHAR(50),
                    updated_by_username VARCHAR(50),
                    
                    -- Timestamps
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    
                    -- Soft delete
                    is_deleted BOOLEAN DEFAULT false NOT NULL,
                    
                    -- Constraints
                    CONSTRAINT uq_chief_resident_username_tenant UNIQUE (username, tenant_id),
                    CONSTRAINT uq_chief_resident_email_tenant UNIQUE (email, tenant_id),
                    CONSTRAINT chk_chief_resident_status CHECK (status IN (''ACTIVE'', ''INACTIVE'', ''SUSPENDED'', ''DELETED'')),
                    CONSTRAINT chk_assigned_dates CHECK (assigned_to IS NULL OR assigned_to >= assigned_from)
                )', v_schema_name);
            
            -- Add foreign key to departments (if departments table exists)
            IF EXISTS (
                SELECT 1 
                FROM information_schema.tables 
                WHERE table_schema = v_schema_name 
                  AND table_name = 'departments'
            ) THEN
                EXECUTE format('
                    ALTER TABLE %I.mst_chief_resident 
                    ADD CONSTRAINT fk_chief_resident_dept 
                    FOREIGN KEY (dept_id) REFERENCES %I.departments(id) ON DELETE CASCADE', 
                    v_schema_name, v_schema_name);
            END IF;
            
            -- Create indexes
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
            
            -- Create partial unique index for active chief resident per department
            EXECUTE format('
                CREATE UNIQUE INDEX uq_active_chief_resident_per_dept 
                ON %I.mst_chief_resident(dept_id, is_active) 
                WHERE is_active = true AND is_deleted = false', v_schema_name);
            
            RAISE NOTICE 'Successfully created mst_chief_resident table in schema %', v_schema_name;
            
        ELSE
            -- Table exists - alter to add missing columns
            RAISE NOTICE 'Table mst_chief_resident exists in schema %, checking for missing columns...', v_schema_name;
            
            -- Add columns if they don't exist
            IF NOT EXISTS (
                SELECT 1 FROM information_schema.columns 
                WHERE table_schema = v_schema_name 
                  AND table_name = 'mst_chief_resident' 
                  AND column_name = 'tenant_id'
            ) THEN
                EXECUTE format('ALTER TABLE %I.mst_chief_resident ADD COLUMN tenant_id INTEGER REFERENCES core.mst_tenants(id) ON DELETE CASCADE', v_schema_name);
                EXECUTE format('ALTER TABLE %I.mst_chief_resident ALTER COLUMN tenant_id SET NOT NULL', v_schema_name);
                EXECUTE format('CREATE INDEX idx_chief_resident_tenant ON %I.mst_chief_resident(tenant_id)', v_schema_name);
            END IF;
            
            IF NOT EXISTS (
                SELECT 1 FROM information_schema.columns 
                WHERE table_schema = v_schema_name 
                  AND table_name = 'mst_chief_resident' 
                  AND column_name = 'username'
            ) THEN
                EXECUTE format('ALTER TABLE %I.mst_chief_resident ADD COLUMN username VARCHAR(50)', v_schema_name);
                EXECUTE format('ALTER TABLE %I.mst_chief_resident ALTER COLUMN username SET NOT NULL', v_schema_name);
                EXECUTE format('CREATE INDEX idx_chief_resident_username ON %I.mst_chief_resident(username)', v_schema_name);
            END IF;
            
            IF NOT EXISTS (
                SELECT 1 FROM information_schema.columns 
                WHERE table_schema = v_schema_name 
                  AND table_name = 'mst_chief_resident' 
                  AND column_name = 'email'
            ) THEN
                EXECUTE format('ALTER TABLE %I.mst_chief_resident ADD COLUMN email VARCHAR(100)', v_schema_name);
                EXECUTE format('ALTER TABLE %I.mst_chief_resident ALTER COLUMN email SET NOT NULL', v_schema_name);
                EXECUTE format('CREATE INDEX idx_chief_resident_email ON %I.mst_chief_resident(email)', v_schema_name);
            END IF;
            
            IF NOT EXISTS (
                SELECT 1 FROM information_schema.columns 
                WHERE table_schema = v_schema_name 
                  AND table_name = 'mst_chief_resident' 
                  AND column_name = 'password_hash'
            ) THEN
                EXECUTE format('ALTER TABLE %I.mst_chief_resident ADD COLUMN password_hash VARCHAR(255)', v_schema_name);
            END IF;
            
            IF NOT EXISTS (
                SELECT 1 FROM information_schema.columns 
                WHERE table_schema = v_schema_name 
                  AND table_name = 'mst_chief_resident' 
                  AND column_name = 'first_name'
            ) THEN
                EXECUTE format('ALTER TABLE %I.mst_chief_resident ADD COLUMN first_name VARCHAR(50) NOT NULL', v_schema_name);
            END IF;
            
            IF NOT EXISTS (
                SELECT 1 FROM information_schema.columns 
                WHERE table_schema = v_schema_name 
                  AND table_name = 'mst_chief_resident' 
                  AND column_name = 'last_name'
            ) THEN
                EXECUTE format('ALTER TABLE %I.mst_chief_resident ADD COLUMN last_name VARCHAR(50) NOT NULL', v_schema_name);
            END IF;
            
            IF NOT EXISTS (
                SELECT 1 FROM information_schema.columns 
                WHERE table_schema = v_schema_name 
                  AND table_name = 'mst_chief_resident' 
                  AND column_name = 'phone'
            ) THEN
                EXECUTE format('ALTER TABLE %I.mst_chief_resident ADD COLUMN phone VARCHAR(20)', v_schema_name);
            END IF;
            
            IF NOT EXISTS (
                SELECT 1 FROM information_schema.columns 
                WHERE table_schema = v_schema_name 
                  AND table_name = 'mst_chief_resident' 
                  AND column_name = 'preferences'
            ) THEN
                EXECUTE format('ALTER TABLE %I.mst_chief_resident ADD COLUMN preferences JSONB DEFAULT ''{}'' NOT NULL', v_schema_name);
            END IF;
            
            IF NOT EXISTS (
                SELECT 1 FROM information_schema.columns 
                WHERE table_schema = v_schema_name 
                  AND table_name = 'mst_chief_resident' 
                  AND column_name = 'metadata'
            ) THEN
                EXECUTE format('ALTER TABLE %I.mst_chief_resident ADD COLUMN metadata JSONB DEFAULT ''{}'' NOT NULL', v_schema_name);
            END IF;
            
            IF NOT EXISTS (
                SELECT 1 FROM information_schema.columns 
                WHERE table_schema = v_schema_name 
                  AND table_name = 'mst_chief_resident' 
                  AND column_name = 'assigned_by_username'
            ) THEN
                EXECUTE format('ALTER TABLE %I.mst_chief_resident ADD COLUMN assigned_by_username VARCHAR(50)', v_schema_name);
            END IF;
            
            IF NOT EXISTS (
                SELECT 1 FROM information_schema.columns 
                WHERE table_schema = v_schema_name 
                  AND table_name = 'mst_chief_resident' 
                  AND column_name = 'created_by_username'
            ) THEN
                EXECUTE format('ALTER TABLE %I.mst_chief_resident ADD COLUMN created_by_username VARCHAR(50)', v_schema_name);
            END IF;
            
            IF NOT EXISTS (
                SELECT 1 FROM information_schema.columns 
                WHERE table_schema = v_schema_name 
                  AND table_name = 'mst_chief_resident' 
                  AND column_name = 'updated_by_username'
            ) THEN
                EXECUTE format('ALTER TABLE %I.mst_chief_resident ADD COLUMN updated_by_username VARCHAR(50)', v_schema_name);
            END IF;
            
            IF NOT EXISTS (
                SELECT 1 FROM information_schema.columns 
                WHERE table_schema = v_schema_name 
                  AND table_name = 'mst_chief_resident' 
                  AND column_name = 'last_login'
            ) THEN
                EXECUTE format('ALTER TABLE %I.mst_chief_resident ADD COLUMN last_login TIMESTAMP', v_schema_name);
                EXECUTE format('CREATE INDEX idx_chief_resident_last_login ON %I.mst_chief_resident(last_login)', v_schema_name);
            END IF;
            
            IF NOT EXISTS (
                SELECT 1 FROM information_schema.columns 
                WHERE table_schema = v_schema_name 
                  AND table_name = 'mst_chief_resident' 
                  AND column_name = 'failed_login_attempts'
            ) THEN
                EXECUTE format('ALTER TABLE %I.mst_chief_resident ADD COLUMN failed_login_attempts INTEGER DEFAULT 0 NOT NULL', v_schema_name);
            END IF;
            
            IF NOT EXISTS (
                SELECT 1 FROM information_schema.columns 
                WHERE table_schema = v_schema_name 
                  AND table_name = 'mst_chief_resident' 
                  AND column_name = 'account_locked_until'
            ) THEN
                EXECUTE format('ALTER TABLE %I.mst_chief_resident ADD COLUMN account_locked_until TIMESTAMP', v_schema_name);
            END IF;
            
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
            
            IF NOT EXISTS (
                SELECT 1 FROM information_schema.columns 
                WHERE table_schema = v_schema_name 
                  AND table_name = 'mst_chief_resident' 
                  AND column_name = 'email_verified'
            ) THEN
                EXECUTE format('ALTER TABLE %I.mst_chief_resident ADD COLUMN email_verified BOOLEAN DEFAULT false NOT NULL', v_schema_name);
            END IF;
            
            IF NOT EXISTS (
                SELECT 1 FROM information_schema.columns 
                WHERE table_schema = v_schema_name 
                  AND table_name = 'mst_chief_resident' 
                  AND column_name = 'two_factor_enabled'
            ) THEN
                EXECUTE format('ALTER TABLE %I.mst_chief_resident ADD COLUMN two_factor_enabled BOOLEAN DEFAULT false NOT NULL', v_schema_name);
            END IF;
            
            IF NOT EXISTS (
                SELECT 1 FROM information_schema.columns 
                WHERE table_schema = v_schema_name 
                  AND table_name = 'mst_chief_resident' 
                  AND column_name = 'two_factor_secret'
            ) THEN
                EXECUTE format('ALTER TABLE %I.mst_chief_resident ADD COLUMN two_factor_secret VARCHAR(100)', v_schema_name);
            END IF;
            
            IF NOT EXISTS (
                SELECT 1 FROM information_schema.columns 
                WHERE table_schema = v_schema_name 
                  AND table_name = 'mst_chief_resident' 
                  AND column_name = 'is_deleted'
            ) THEN
                EXECUTE format('ALTER TABLE %I.mst_chief_resident ADD COLUMN is_deleted BOOLEAN DEFAULT false NOT NULL', v_schema_name);
                EXECUTE format('CREATE INDEX idx_chief_resident_is_deleted ON %I.mst_chief_resident(is_deleted)', v_schema_name);
            END IF;
            
            -- Remove user_id column if it exists (chief residents are independent of mst_users)
            IF EXISTS (
                SELECT 1 FROM information_schema.columns 
                WHERE table_schema = v_schema_name 
                  AND table_name = 'mst_chief_resident' 
                  AND column_name = 'user_id'
            ) THEN
                -- Drop any foreign key constraints on user_id first
                EXECUTE format('
                    ALTER TABLE %I.mst_chief_resident 
                    DROP CONSTRAINT IF EXISTS fk_chief_resident_user_id CASCADE', v_schema_name);
                EXECUTE format('
                    ALTER TABLE %I.mst_chief_resident 
                    DROP CONSTRAINT IF EXISTS mst_chief_resident_user_id_fkey CASCADE', v_schema_name);
                -- Drop any indexes on user_id
                EXECUTE format('DROP INDEX IF EXISTS %I.idx_chief_resident_user_id', v_schema_name);
                -- Drop the column
                EXECUTE format('ALTER TABLE %I.mst_chief_resident DROP COLUMN user_id', v_schema_name);
                RAISE NOTICE 'Removed user_id column from mst_chief_resident in schema % (chief residents are independent)', v_schema_name;
            END IF;
            
            -- Remove assigned_by column if it exists (we use assigned_by_username instead)
            IF EXISTS (
                SELECT 1 FROM information_schema.columns 
                WHERE table_schema = v_schema_name 
                  AND table_name = 'mst_chief_resident' 
                  AND column_name = 'assigned_by'
            ) THEN
                -- Drop any foreign key constraints on assigned_by first
                EXECUTE format('
                    ALTER TABLE %I.mst_chief_resident 
                    DROP CONSTRAINT IF EXISTS fk_chief_resident_assigned_by CASCADE', v_schema_name);
                EXECUTE format('
                    ALTER TABLE %I.mst_chief_resident 
                    DROP CONSTRAINT IF EXISTS mst_chief_resident_assigned_by_fkey CASCADE', v_schema_name);
                -- Drop any indexes on assigned_by
                EXECUTE format('DROP INDEX IF EXISTS %I.idx_chief_resident_assigned_by', v_schema_name);
                -- Drop the column
                EXECUTE format('ALTER TABLE %I.mst_chief_resident DROP COLUMN assigned_by', v_schema_name);
                RAISE NOTICE 'Removed assigned_by column from mst_chief_resident in schema % (using assigned_by_username instead)', v_schema_name;
            END IF;
            
            -- Remove created_by column if it exists (we use created_by_username instead)
            IF EXISTS (
                SELECT 1 FROM information_schema.columns 
                WHERE table_schema = v_schema_name 
                  AND table_name = 'mst_chief_resident' 
                  AND column_name = 'created_by'
            ) THEN
                -- Drop any foreign key constraints on created_by first
                EXECUTE format('
                    ALTER TABLE %I.mst_chief_resident 
                    DROP CONSTRAINT IF EXISTS fk_chief_resident_created_by CASCADE', v_schema_name);
                EXECUTE format('
                    ALTER TABLE %I.mst_chief_resident 
                    DROP CONSTRAINT IF EXISTS mst_chief_resident_created_by_fkey CASCADE', v_schema_name);
                -- Drop any indexes on created_by
                EXECUTE format('DROP INDEX IF EXISTS %I.idx_chief_resident_created_by', v_schema_name);
                -- Drop the column
                EXECUTE format('ALTER TABLE %I.mst_chief_resident DROP COLUMN created_by', v_schema_name);
                RAISE NOTICE 'Removed created_by column from mst_chief_resident in schema % (using created_by_username instead)', v_schema_name;
            END IF;
            
            -- Add missing core columns if they don't exist
            IF NOT EXISTS (
                SELECT 1 FROM information_schema.columns 
                WHERE table_schema = v_schema_name 
                  AND table_name = 'mst_chief_resident' 
                  AND column_name = 'dept_id'
            ) THEN
                EXECUTE format('ALTER TABLE %I.mst_chief_resident ADD COLUMN dept_id INTEGER NOT NULL', v_schema_name);
                EXECUTE format('CREATE INDEX idx_chief_resident_dept ON %I.mst_chief_resident(dept_id)', v_schema_name);
            END IF;
            
            IF NOT EXISTS (
                SELECT 1 FROM information_schema.columns 
                WHERE table_schema = v_schema_name 
                  AND table_name = 'mst_chief_resident' 
                  AND column_name = 'status'
            ) THEN
                EXECUTE format('ALTER TABLE %I.mst_chief_resident ADD COLUMN status VARCHAR(20) DEFAULT ''ACTIVE'' NOT NULL', v_schema_name);
                EXECUTE format('CREATE INDEX idx_chief_resident_status ON %I.mst_chief_resident(status)', v_schema_name);
            END IF;
            
            IF NOT EXISTS (
                SELECT 1 FROM information_schema.columns 
                WHERE table_schema = v_schema_name 
                  AND table_name = 'mst_chief_resident' 
                  AND column_name = 'is_active'
            ) THEN
                EXECUTE format('ALTER TABLE %I.mst_chief_resident ADD COLUMN is_active BOOLEAN NOT NULL DEFAULT true', v_schema_name);
                EXECUTE format('CREATE INDEX idx_chief_resident_is_active ON %I.mst_chief_resident(is_active)', v_schema_name);
            END IF;
            
            IF NOT EXISTS (
                SELECT 1 FROM information_schema.columns 
                WHERE table_schema = v_schema_name 
                  AND table_name = 'mst_chief_resident' 
                  AND column_name = 'assigned_from'
            ) THEN
                EXECUTE format('ALTER TABLE %I.mst_chief_resident ADD COLUMN assigned_from TIMESTAMP NOT NULL', v_schema_name);
                EXECUTE format('CREATE INDEX idx_chief_resident_assigned_from ON %I.mst_chief_resident(assigned_from)', v_schema_name);
            END IF;
            
            IF NOT EXISTS (
                SELECT 1 FROM information_schema.columns 
                WHERE table_schema = v_schema_name 
                  AND table_name = 'mst_chief_resident' 
                  AND column_name = 'assigned_to'
            ) THEN
                EXECUTE format('ALTER TABLE %I.mst_chief_resident ADD COLUMN assigned_to TIMESTAMP', v_schema_name);
                EXECUTE format('CREATE INDEX idx_chief_resident_assigned_to ON %I.mst_chief_resident(assigned_to)', v_schema_name);
            END IF;
            
            IF NOT EXISTS (
                SELECT 1 FROM information_schema.columns 
                WHERE table_schema = v_schema_name 
                  AND table_name = 'mst_chief_resident' 
                  AND column_name = 'remarks'
            ) THEN
                EXECUTE format('ALTER TABLE %I.mst_chief_resident ADD COLUMN remarks TEXT', v_schema_name);
            END IF;
            
            IF NOT EXISTS (
                SELECT 1 FROM information_schema.columns 
                WHERE table_schema = v_schema_name 
                  AND table_name = 'mst_chief_resident' 
                  AND column_name = 'created_at'
            ) THEN
                EXECUTE format('ALTER TABLE %I.mst_chief_resident ADD COLUMN created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP', v_schema_name);
            END IF;
            
            IF NOT EXISTS (
                SELECT 1 FROM information_schema.columns 
                WHERE table_schema = v_schema_name 
                  AND table_name = 'mst_chief_resident' 
                  AND column_name = 'updated_at'
            ) THEN
                EXECUTE format('ALTER TABLE %I.mst_chief_resident ADD COLUMN updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP', v_schema_name);
            END IF;
            
            -- Add constraints if they don't exist (only if required columns exist)
            IF NOT EXISTS (
                SELECT 1 FROM pg_constraint 
                WHERE conname = 'uq_chief_resident_username_tenant'
                AND conrelid = (v_schema_name || '.mst_chief_resident')::regclass
            ) THEN
                EXECUTE format('
                    ALTER TABLE %I.mst_chief_resident 
                    ADD CONSTRAINT uq_chief_resident_username_tenant 
                    UNIQUE (username, tenant_id)', v_schema_name);
            END IF;
            
            IF NOT EXISTS (
                SELECT 1 FROM pg_constraint 
                WHERE conname = 'uq_chief_resident_email_tenant'
                AND conrelid = (v_schema_name || '.mst_chief_resident')::regclass
            ) THEN
                EXECUTE format('
                    ALTER TABLE %I.mst_chief_resident 
                    ADD CONSTRAINT uq_chief_resident_email_tenant 
                    UNIQUE (email, tenant_id)', v_schema_name);
            END IF;
            
            -- Add status constraint only if status column exists
            IF EXISTS (
                SELECT 1 FROM information_schema.columns 
                WHERE table_schema = v_schema_name 
                  AND table_name = 'mst_chief_resident' 
                  AND column_name = 'status'
            ) AND NOT EXISTS (
                SELECT 1 FROM pg_constraint 
                WHERE conname = 'chk_chief_resident_status'
                AND conrelid = (v_schema_name || '.mst_chief_resident')::regclass
            ) THEN
                EXECUTE format('
                    ALTER TABLE %I.mst_chief_resident 
                    ADD CONSTRAINT chk_chief_resident_status 
                    CHECK (status IN (''ACTIVE'', ''INACTIVE'', ''SUSPENDED'', ''DELETED''))', v_schema_name);
            END IF;
            
            -- Add assigned dates constraint only if both columns exist
            IF EXISTS (
                SELECT 1 FROM information_schema.columns 
                WHERE table_schema = v_schema_name 
                  AND table_name = 'mst_chief_resident' 
                  AND column_name = 'assigned_from'
            ) AND EXISTS (
                SELECT 1 FROM information_schema.columns 
                WHERE table_schema = v_schema_name 
                  AND table_name = 'mst_chief_resident' 
                  AND column_name = 'assigned_to'
            ) AND NOT EXISTS (
                SELECT 1 FROM pg_constraint 
                WHERE conname = 'chk_assigned_dates'
                AND conrelid = (v_schema_name || '.mst_chief_resident')::regclass
            ) THEN
                EXECUTE format('
                    ALTER TABLE %I.mst_chief_resident 
                    ADD CONSTRAINT chk_assigned_dates 
                    CHECK (assigned_to IS NULL OR assigned_to >= assigned_from)', v_schema_name);
            END IF;
            
            -- Create missing indexes
            IF NOT EXISTS (
                SELECT 1 FROM pg_indexes 
                WHERE schemaname = v_schema_name 
                  AND tablename = 'mst_chief_resident' 
                  AND indexname = 'idx_chief_resident_tenant'
            ) THEN
                EXECUTE format('CREATE INDEX idx_chief_resident_tenant ON %I.mst_chief_resident(tenant_id)', v_schema_name);
            END IF;
            
            IF NOT EXISTS (
                SELECT 1 FROM pg_indexes 
                WHERE schemaname = v_schema_name 
                  AND tablename = 'mst_chief_resident' 
                  AND indexname = 'idx_chief_resident_dept'
            ) THEN
                EXECUTE format('CREATE INDEX idx_chief_resident_dept ON %I.mst_chief_resident(dept_id)', v_schema_name);
            END IF;
            
            IF NOT EXISTS (
                SELECT 1 FROM pg_indexes 
                WHERE schemaname = v_schema_name 
                  AND tablename = 'mst_chief_resident' 
                  AND indexname = 'idx_chief_resident_status'
            ) THEN
                EXECUTE format('CREATE INDEX idx_chief_resident_status ON %I.mst_chief_resident(status)', v_schema_name);
            END IF;
            
            IF NOT EXISTS (
                SELECT 1 FROM pg_indexes 
                WHERE schemaname = v_schema_name 
                  AND tablename = 'mst_chief_resident' 
                  AND indexname = 'idx_chief_resident_is_active'
            ) THEN
                EXECUTE format('CREATE INDEX idx_chief_resident_is_active ON %I.mst_chief_resident(is_active)', v_schema_name);
            END IF;
            
            IF NOT EXISTS (
                SELECT 1 FROM pg_indexes 
                WHERE schemaname = v_schema_name 
                  AND tablename = 'mst_chief_resident' 
                  AND indexname = 'idx_chief_resident_assigned_from'
            ) THEN
                EXECUTE format('CREATE INDEX idx_chief_resident_assigned_from ON %I.mst_chief_resident(assigned_from)', v_schema_name);
            END IF;
            
            IF NOT EXISTS (
                SELECT 1 FROM pg_indexes 
                WHERE schemaname = v_schema_name 
                  AND tablename = 'mst_chief_resident' 
                  AND indexname = 'idx_chief_resident_assigned_to'
            ) THEN
                EXECUTE format('CREATE INDEX idx_chief_resident_assigned_to ON %I.mst_chief_resident(assigned_to)', v_schema_name);
            END IF;
            
            IF NOT EXISTS (
                SELECT 1 FROM pg_indexes 
                WHERE schemaname = v_schema_name 
                  AND tablename = 'mst_chief_resident' 
                  AND indexname = 'uq_active_chief_resident_per_dept'
            ) THEN
                EXECUTE format('
                    CREATE UNIQUE INDEX uq_active_chief_resident_per_dept 
                    ON %I.mst_chief_resident(dept_id, is_active) 
                    WHERE is_active = true AND is_deleted = false', v_schema_name);
            END IF;
            
            RAISE NOTICE 'Successfully updated mst_chief_resident table in schema %', v_schema_name;
        END IF;
    END LOOP;
    
    RAISE NOTICE 'Script completed successfully';
END $$;

