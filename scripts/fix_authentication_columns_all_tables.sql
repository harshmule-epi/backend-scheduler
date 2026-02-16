-- =====================================================
-- Migration Script: Fix Authentication Columns for All User Tables
-- Ensures mst_users, mst_chief_resident, and residents tables
-- have consistent authentication-related columns
-- =====================================================

-- =====================================================
-- 1. Fix core.mst_users table
-- =====================================================

DO $$
BEGIN
    -- Add avatar column if missing
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns 
        WHERE table_schema = 'core' 
        AND table_name = 'mst_users' 
        AND column_name = 'avatar'
    ) THEN
        ALTER TABLE core.mst_users ADD COLUMN avatar TEXT;
        RAISE NOTICE 'Added avatar column to core.mst_users';
    END IF;
    
    -- Add preferences column if missing
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns 
        WHERE table_schema = 'core' 
        AND table_name = 'mst_users' 
        AND column_name = 'preferences'
    ) THEN
        ALTER TABLE core.mst_users ADD COLUMN preferences JSONB DEFAULT '{}'::jsonb NOT NULL;
        RAISE NOTICE 'Added preferences column to core.mst_users';
    END IF;
    
    -- Add metadata column if missing
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns 
        WHERE table_schema = 'core' 
        AND table_name = 'mst_users' 
        AND column_name = 'metadata'
    ) THEN
        ALTER TABLE core.mst_users ADD COLUMN metadata JSONB DEFAULT '{}'::jsonb NOT NULL;
        RAISE NOTICE 'Added metadata column to core.mst_users';
    END IF;
END $$;

-- Add comments
COMMENT ON COLUMN core.mst_users.avatar IS 'Base64-encoded profile image or URL';
COMMENT ON COLUMN core.mst_users.preferences IS 'User preferences stored as JSON';
COMMENT ON COLUMN core.mst_users.metadata IS 'Additional metadata stored as JSON';

-- =====================================================
-- 2. Fix tenant_X.mst_chief_resident tables
-- =====================================================

DO $$
DECLARE
    v_schema_name TEXT;
    v_tenant_record RECORD;
BEGIN
    -- Loop through all tenant schemas
    FOR v_tenant_record IN 
        SELECT id, tenant_code 
        FROM core.mst_tenants 
        WHERE status = 'ACTIVE'
    LOOP
        v_schema_name := 'tenant_' || v_tenant_record.id;
        
        -- Check if schema exists
        IF EXISTS (
            SELECT 1 FROM information_schema.schemata 
            WHERE schema_name = v_schema_name
        ) THEN
            -- Check if mst_chief_resident table exists
            IF EXISTS (
                SELECT 1 FROM information_schema.tables 
                WHERE table_schema = v_schema_name 
                AND table_name = 'mst_chief_resident'
            ) THEN
                -- Add avatar column if missing
                IF NOT EXISTS (
                    SELECT 1 FROM information_schema.columns 
                    WHERE table_schema = v_schema_name 
                    AND table_name = 'mst_chief_resident' 
                    AND column_name = 'avatar'
                ) THEN
                    EXECUTE format('ALTER TABLE %I.mst_chief_resident ADD COLUMN avatar TEXT', v_schema_name);
                    RAISE NOTICE 'Added avatar column to %.mst_chief_resident', v_schema_name;
                END IF;
                
                -- Add auth_provider column if missing
                IF NOT EXISTS (
                    SELECT 1 FROM information_schema.columns 
                    WHERE table_schema = v_schema_name 
                    AND table_name = 'mst_chief_resident' 
                    AND column_name = 'auth_provider'
                ) THEN
                    EXECUTE format('ALTER TABLE %I.mst_chief_resident ADD COLUMN auth_provider VARCHAR(30) DEFAULT ''LOCAL'' NOT NULL', v_schema_name);
                    EXECUTE format('ALTER TABLE %I.mst_chief_resident ADD CONSTRAINT chk_chief_resident_auth_provider CHECK (auth_provider IN (''LOCAL'', ''AWS_COGNITO'', ''SAML'', ''OAUTH''))', v_schema_name);
                    RAISE NOTICE 'Added auth_provider column to %.mst_chief_resident', v_schema_name;
                END IF;
                
                -- Add cognito_user_id column if missing
                IF NOT EXISTS (
                    SELECT 1 FROM information_schema.columns 
                    WHERE table_schema = v_schema_name 
                    AND table_name = 'mst_chief_resident' 
                    AND column_name = 'cognito_user_id'
                ) THEN
                    EXECUTE format('ALTER TABLE %I.mst_chief_resident ADD COLUMN cognito_user_id VARCHAR(100)', v_schema_name);
                    RAISE NOTICE 'Added cognito_user_id column to %.mst_chief_resident', v_schema_name;
                END IF;
                
                -- Ensure preferences column exists and has default
                IF EXISTS (
                    SELECT 1 FROM information_schema.columns 
                    WHERE table_schema = v_schema_name 
                    AND table_name = 'mst_chief_resident' 
                    AND column_name = 'preferences'
                ) THEN
                    -- Update default if NULL
                    EXECUTE format('UPDATE %I.mst_chief_resident SET preferences = ''{}''::jsonb WHERE preferences IS NULL', v_schema_name);
                    EXECUTE format('ALTER TABLE %I.mst_chief_resident ALTER COLUMN preferences SET DEFAULT ''{}''::jsonb', v_schema_name);
                    EXECUTE format('ALTER TABLE %I.mst_chief_resident ALTER COLUMN preferences SET NOT NULL', v_schema_name);
                END IF;
                
                -- Ensure metadata column exists and has default
                IF EXISTS (
                    SELECT 1 FROM information_schema.columns 
                    WHERE table_schema = v_schema_name 
                    AND table_name = 'mst_chief_resident' 
                    AND column_name = 'metadata'
                ) THEN
                    -- Update default if NULL
                    EXECUTE format('UPDATE %I.mst_chief_resident SET metadata = ''{}''::jsonb WHERE metadata IS NULL', v_schema_name);
                    EXECUTE format('ALTER TABLE %I.mst_chief_resident ALTER COLUMN metadata SET DEFAULT ''{}''::jsonb', v_schema_name);
                    EXECUTE format('ALTER TABLE %I.mst_chief_resident ALTER COLUMN metadata SET NOT NULL', v_schema_name);
                END IF;
            END IF;
        END IF;
    END LOOP;
END $$;

-- =====================================================
-- 3. Fix tenant_X.residents tables
-- =====================================================

DO $$
DECLARE
    v_schema_name TEXT;
    v_tenant_record RECORD;
BEGIN
    -- Loop through all tenant schemas
    FOR v_tenant_record IN 
        SELECT id, tenant_code 
        FROM core.mst_tenants 
        WHERE status = 'ACTIVE'
    LOOP
        v_schema_name := 'tenant_' || v_tenant_record.id;
        
        -- Check if schema exists
        IF EXISTS (
            SELECT 1 FROM information_schema.schemata 
            WHERE schema_name = v_schema_name
        ) THEN
            -- Check if residents table exists
            IF EXISTS (
                SELECT 1 FROM information_schema.tables 
                WHERE table_schema = v_schema_name 
                AND table_name = 'residents'
            ) THEN
                -- Add avatar column if missing
                IF NOT EXISTS (
                    SELECT 1 FROM information_schema.columns 
                    WHERE table_schema = v_schema_name 
                    AND table_name = 'residents' 
                    AND column_name = 'avatar'
                ) THEN
                    EXECUTE format('ALTER TABLE %I.residents ADD COLUMN avatar TEXT', v_schema_name);
                    RAISE NOTICE 'Added avatar column to %.residents', v_schema_name;
                END IF;
                
                -- Add phone column if missing
                IF NOT EXISTS (
                    SELECT 1 FROM information_schema.columns 
                    WHERE table_schema = v_schema_name 
                    AND table_name = 'residents' 
                    AND column_name = 'phone'
                ) THEN
                    EXECUTE format('ALTER TABLE %I.residents ADD COLUMN phone VARCHAR(20)', v_schema_name);
                    RAISE NOTICE 'Added phone column to %.residents', v_schema_name;
                END IF;
                
                -- Add auth_provider column if missing
                IF NOT EXISTS (
                    SELECT 1 FROM information_schema.columns 
                    WHERE table_schema = v_schema_name 
                    AND table_name = 'residents' 
                    AND column_name = 'auth_provider'
                ) THEN
                    EXECUTE format('ALTER TABLE %I.residents ADD COLUMN auth_provider VARCHAR(30) DEFAULT ''LOCAL'' NOT NULL', v_schema_name);
                    EXECUTE format('ALTER TABLE %I.residents ADD CONSTRAINT chk_residents_auth_provider CHECK (auth_provider IN (''LOCAL'', ''AWS_COGNITO'', ''SAML'', ''OAUTH''))', v_schema_name);
                    RAISE NOTICE 'Added auth_provider column to %.residents', v_schema_name;
                END IF;
                
                -- Add cognito_user_id column if missing
                IF NOT EXISTS (
                    SELECT 1 FROM information_schema.columns 
                    WHERE table_schema = v_schema_name 
                    AND table_name = 'residents' 
                    AND column_name = 'cognito_user_id'
                ) THEN
                    EXECUTE format('ALTER TABLE %I.residents ADD COLUMN cognito_user_id VARCHAR(100)', v_schema_name);
                    RAISE NOTICE 'Added cognito_user_id column to %.residents', v_schema_name;
                END IF;
                
                -- Add password_reset_token column if missing
                IF NOT EXISTS (
                    SELECT 1 FROM information_schema.columns 
                    WHERE table_schema = v_schema_name 
                    AND table_name = 'residents' 
                    AND column_name = 'password_reset_token'
                ) THEN
                    EXECUTE format('ALTER TABLE %I.residents ADD COLUMN password_reset_token VARCHAR(255)', v_schema_name);
                    RAISE NOTICE 'Added password_reset_token column to %.residents', v_schema_name;
                END IF;
                
                -- Add password_reset_expires column if missing
                IF NOT EXISTS (
                    SELECT 1 FROM information_schema.columns 
                    WHERE table_schema = v_schema_name 
                    AND table_name = 'residents' 
                    AND column_name = 'password_reset_expires'
                ) THEN
                    EXECUTE format('ALTER TABLE %I.residents ADD COLUMN password_reset_expires TIMESTAMP', v_schema_name);
                    RAISE NOTICE 'Added password_reset_expires column to %.residents', v_schema_name;
                END IF;
                
                -- Add email_verified column if missing
                IF NOT EXISTS (
                    SELECT 1 FROM information_schema.columns 
                    WHERE table_schema = v_schema_name 
                    AND table_name = 'residents' 
                    AND column_name = 'email_verified'
                ) THEN
                    EXECUTE format('ALTER TABLE %I.residents ADD COLUMN email_verified BOOLEAN DEFAULT false NOT NULL', v_schema_name);
                    RAISE NOTICE 'Added email_verified column to %.residents', v_schema_name;
                END IF;
                
                -- Add two_factor_enabled column if missing
                IF NOT EXISTS (
                    SELECT 1 FROM information_schema.columns 
                    WHERE table_schema = v_schema_name 
                    AND table_name = 'residents' 
                    AND column_name = 'two_factor_enabled'
                ) THEN
                    EXECUTE format('ALTER TABLE %I.residents ADD COLUMN two_factor_enabled BOOLEAN DEFAULT false NOT NULL', v_schema_name);
                    RAISE NOTICE 'Added two_factor_enabled column to %.residents', v_schema_name;
                END IF;
                
                -- Add two_factor_secret column if missing
                IF NOT EXISTS (
                    SELECT 1 FROM information_schema.columns 
                    WHERE table_schema = v_schema_name 
                    AND table_name = 'residents' 
                    AND column_name = 'two_factor_secret'
                ) THEN
                    EXECUTE format('ALTER TABLE %I.residents ADD COLUMN two_factor_secret VARCHAR(100)', v_schema_name);
                    RAISE NOTICE 'Added two_factor_secret column to %.residents', v_schema_name;
                END IF;
                
                -- Ensure preferences column exists and has default
                IF EXISTS (
                    SELECT 1 FROM information_schema.columns 
                    WHERE table_schema = v_schema_name 
                    AND table_name = 'residents' 
                    AND column_name = 'preferences'
                ) THEN
                    -- Update default if NULL
                    EXECUTE format('UPDATE %I.residents SET preferences = ''{}''::jsonb WHERE preferences IS NULL', v_schema_name);
                ELSE
                    -- Add preferences column if it doesn't exist
                    EXECUTE format('ALTER TABLE %I.residents ADD COLUMN preferences JSONB DEFAULT ''{}''::jsonb', v_schema_name);
                    RAISE NOTICE 'Added preferences column to %.residents', v_schema_name;
                END IF;
                
                -- Add metadata column if missing
                IF NOT EXISTS (
                    SELECT 1 FROM information_schema.columns 
                    WHERE table_schema = v_schema_name 
                    AND table_name = 'residents' 
                    AND column_name = 'metadata'
                ) THEN
                    EXECUTE format('ALTER TABLE %I.residents ADD COLUMN metadata JSONB DEFAULT ''{}''::jsonb', v_schema_name);
                    RAISE NOTICE 'Added metadata column to %.residents', v_schema_name;
                END IF;
                
                -- Ensure password_hash, last_login, failed_login_attempts, account_locked_until exist
                -- (These should already exist from previous migrations, but check anyway)
                IF NOT EXISTS (
                    SELECT 1 FROM information_schema.columns 
                    WHERE table_schema = v_schema_name 
                    AND table_name = 'residents' 
                    AND column_name = 'password_hash'
                ) THEN
                    EXECUTE format('ALTER TABLE %I.residents ADD COLUMN password_hash VARCHAR(255)', v_schema_name);
                    RAISE NOTICE 'Added password_hash column to %.residents', v_schema_name;
                END IF;
                
                IF NOT EXISTS (
                    SELECT 1 FROM information_schema.columns 
                    WHERE table_schema = v_schema_name 
                    AND table_name = 'residents' 
                    AND column_name = 'last_login'
                ) THEN
                    EXECUTE format('ALTER TABLE %I.residents ADD COLUMN last_login TIMESTAMP', v_schema_name);
                    RAISE NOTICE 'Added last_login column to %.residents', v_schema_name;
                END IF;
                
                IF NOT EXISTS (
                    SELECT 1 FROM information_schema.columns 
                    WHERE table_schema = v_schema_name 
                    AND table_name = 'residents' 
                    AND column_name = 'failed_login_attempts'
                ) THEN
                    EXECUTE format('ALTER TABLE %I.residents ADD COLUMN failed_login_attempts INTEGER DEFAULT 0 NOT NULL', v_schema_name);
                    RAISE NOTICE 'Added failed_login_attempts column to %.residents', v_schema_name;
                END IF;
                
                IF NOT EXISTS (
                    SELECT 1 FROM information_schema.columns 
                    WHERE table_schema = v_schema_name 
                    AND table_name = 'residents' 
                    AND column_name = 'account_locked_until'
                ) THEN
                    EXECUTE format('ALTER TABLE %I.residents ADD COLUMN account_locked_until TIMESTAMP', v_schema_name);
                    RAISE NOTICE 'Added account_locked_until column to %.residents', v_schema_name;
                END IF;
            END IF;
        END IF;
    END LOOP;
END $$;

-- =====================================================
-- Summary
-- =====================================================

DO $$
BEGIN
    RAISE NOTICE '========================================';
    RAISE NOTICE 'Migration Complete!';
    RAISE NOTICE 'All authentication columns have been added to:';
    RAISE NOTICE '  - core.mst_users';
    RAISE NOTICE '  - tenant_X.mst_chief_resident';
    RAISE NOTICE '  - tenant_X.residents';
    RAISE NOTICE '========================================';
END $$;

