-- =====================================================
-- Migration Script: Populate auth_identity from existing users
-- =====================================================
-- This script migrates existing authentication data from:
-- 1. core.mst_users (ADMIN login type)
-- 2. tenant_{id}.mst_chief_resident (CHIEF_RESIDENT login type)
-- 3. tenant_{id}.residents (RESIDENT login type)
-- 
-- To the central auth_identity table
-- =====================================================

DO $$
DECLARE
    v_tenant RECORD;
    v_schema_name VARCHAR;
    v_count INTEGER;
BEGIN
    -- =====================================================
    -- Step 1: Migrate ADMIN users from mst_users
    -- =====================================================
    RAISE NOTICE 'Migrating ADMIN users from mst_users...';
    
    INSERT INTO core.auth_identity (
        login_type,
        reference_id,
        username,
        password_hash,
        tenant_id,
        is_active,
        last_login,
        failed_login_attempts,
        account_locked_until,
        created_at,
        updated_at
    )
    SELECT 
        'ADMIN'::core.login_type_enum,
        u.id,
        COALESCE(u.username, u.email),
        u.password_hash,
        u.tenant_id,
        CASE WHEN u.status = 'ACTIVE' THEN true ELSE false END,
        u.last_login,
        COALESCE(u.failed_login_attempts, 0),
        u.account_locked_until,
        u.created_at,
        u.updated_at
    FROM core.mst_users u
    WHERE u.password_hash IS NOT NULL
      AND NOT EXISTS (
          SELECT 1 
          FROM core.auth_identity ai 
          WHERE ai.login_type = 'ADMIN' 
            AND ai.reference_id = u.id 
            AND ai.tenant_id = u.tenant_id
      )
    ON CONFLICT (login_type, username, tenant_id) DO NOTHING;
    
    GET DIAGNOSTICS v_count = ROW_COUNT;
    RAISE NOTICE 'Migrated % ADMIN users', v_count;
    
    -- =====================================================
    -- Step 2: Migrate CHIEF_RESIDENT users from tenant schemas
    -- =====================================================
    RAISE NOTICE 'Migrating CHIEF_RESIDENT users from tenant schemas...';
    
    FOR v_tenant IN 
        SELECT id, tenant_name 
        FROM core.mst_tenants 
        WHERE status = 'ACTIVE'
    LOOP
        v_schema_name := 'tenant_' || v_tenant.id;
        
        -- Check if schema exists
        IF EXISTS (
            SELECT 1 
            FROM information_schema.schemata 
            WHERE schema_name = v_schema_name
        ) THEN
            -- Check if mst_chief_resident table exists
            IF EXISTS (
                SELECT 1 
                FROM information_schema.tables 
                WHERE table_schema = v_schema_name 
                  AND table_name = 'mst_chief_resident'
            ) THEN
                -- Check if password_hash column exists
                IF EXISTS (
                    SELECT 1 
                    FROM information_schema.columns 
                    WHERE table_schema = v_schema_name 
                      AND table_name = 'mst_chief_resident'
                      AND column_name = 'password_hash'
                ) THEN
                    EXECUTE format('
                        INSERT INTO core.auth_identity (
                            login_type,
                            reference_id,
                            username,
                            password_hash,
                            tenant_id,
                            is_active,
                            last_login,
                            failed_login_attempts,
                            account_locked_until,
                            created_at,
                            updated_at
                        )
                        SELECT 
                            ''CHIEF_RESIDENT''::core.login_type_enum,
                            cr.id,
                            cr.username,
                            cr.password_hash,
                            cr.tenant_id,
                            CASE WHEN cr.status = ''ACTIVE'' AND cr.is_active = true THEN true ELSE false END,
                            cr.last_login,
                            COALESCE(cr.failed_login_attempts, 0),
                            cr.account_locked_until,
                            COALESCE(cr.created_at, CURRENT_TIMESTAMP),
                            COALESCE(cr.updated_at, CURRENT_TIMESTAMP)
                        FROM %I.mst_chief_resident cr
                        WHERE cr.password_hash IS NOT NULL
                          AND NOT EXISTS (
                              SELECT 1 
                              FROM core.auth_identity ai 
                              WHERE ai.login_type = ''CHIEF_RESIDENT'' 
                                AND ai.reference_id = cr.id 
                                AND ai.tenant_id = cr.tenant_id
                          )
                        ON CONFLICT (login_type, username, tenant_id) DO NOTHING
                    ', v_schema_name);
                    
                    GET DIAGNOSTICS v_count = ROW_COUNT;
                    RAISE NOTICE 'Migrated % CHIEF_RESIDENT users from tenant % (%)', v_count, v_tenant.id, v_tenant.tenant_name;
                ELSE
                    RAISE NOTICE 'Skipping tenant % - password_hash column does not exist in mst_chief_resident', v_tenant.id;
                END IF;
            ELSE
                RAISE NOTICE 'Skipping tenant % - mst_chief_resident table does not exist', v_tenant.id;
            END IF;
        ELSE
            RAISE NOTICE 'Skipping tenant % - schema % does not exist', v_tenant.id, v_schema_name;
        END IF;
    END LOOP;
    
    -- =====================================================
    -- Step 3: Migrate RESIDENT users from tenant schemas
    -- =====================================================
    RAISE NOTICE 'Migrating RESIDENT users from tenant schemas...';
    
    FOR v_tenant IN 
        SELECT id, tenant_name 
        FROM core.mst_tenants 
        WHERE status = 'ACTIVE'
    LOOP
        v_schema_name := 'tenant_' || v_tenant.id;
        
        -- Check if schema exists
        IF EXISTS (
            SELECT 1 
            FROM information_schema.schemata 
            WHERE schema_name = v_schema_name
        ) THEN
            -- Check if residents table exists
            IF EXISTS (
                SELECT 1 
                FROM information_schema.tables 
                WHERE table_schema = v_schema_name 
                  AND table_name = 'residents'
            ) THEN
                -- Check if password_hash column exists
                IF EXISTS (
                    SELECT 1 
                    FROM information_schema.columns 
                    WHERE table_schema = v_schema_name 
                      AND table_name = 'residents'
                      AND column_name = 'password_hash'
                ) THEN
                    -- Check which auth-related columns exist and build dynamic SELECT clause
                    DECLARE
                        v_has_last_login BOOLEAN;
                        v_has_failed_attempts BOOLEAN;
                        v_has_account_locked BOOLEAN;
                        v_has_created_at BOOLEAN;
                        v_has_updated_at BOOLEAN;
                        v_last_login_expr TEXT;
                        v_failed_attempts_expr TEXT;
                        v_account_locked_expr TEXT;
                        v_created_at_expr TEXT;
                        v_updated_at_expr TEXT;
                        v_query TEXT;
                    BEGIN
                        -- Check for last_login column
                        SELECT EXISTS (
                            SELECT 1 
                            FROM information_schema.columns 
                            WHERE table_schema = v_schema_name 
                              AND table_name = 'residents'
                              AND column_name = 'last_login'
                        ) INTO v_has_last_login;
                        
                        -- Check for failed_login_attempts column
                        SELECT EXISTS (
                            SELECT 1 
                            FROM information_schema.columns 
                            WHERE table_schema = v_schema_name 
                              AND table_name = 'residents'
                              AND column_name = 'failed_login_attempts'
                        ) INTO v_has_failed_attempts;
                        
                        -- Check for account_locked_until column
                        SELECT EXISTS (
                            SELECT 1 
                            FROM information_schema.columns 
                            WHERE table_schema = v_schema_name 
                              AND table_name = 'residents'
                              AND column_name = 'account_locked_until'
                        ) INTO v_has_account_locked;
                        
                        -- Check for created_at column
                        SELECT EXISTS (
                            SELECT 1 
                            FROM information_schema.columns 
                            WHERE table_schema = v_schema_name 
                              AND table_name = 'residents'
                              AND column_name = 'created_at'
                        ) INTO v_has_created_at;
                        
                        -- Check for updated_at column
                        SELECT EXISTS (
                            SELECT 1 
                            FROM information_schema.columns 
                            WHERE table_schema = v_schema_name 
                              AND table_name = 'residents'
                              AND column_name = 'updated_at'
                        ) INTO v_has_updated_at;
                        
                        -- Build expressions for each column
                        v_last_login_expr := CASE WHEN v_has_last_login THEN 'r.last_login' ELSE 'NULL' END;
                        v_failed_attempts_expr := CASE WHEN v_has_failed_attempts THEN 'COALESCE(r.failed_login_attempts, 0)' ELSE '0' END;
                        v_account_locked_expr := CASE WHEN v_has_account_locked THEN 'r.account_locked_until' ELSE 'NULL' END;
                        v_created_at_expr := CASE WHEN v_has_created_at THEN 'r.created_at' ELSE 'CURRENT_TIMESTAMP' END;
                        v_updated_at_expr := CASE WHEN v_has_updated_at THEN 'r.updated_at' ELSE 'CURRENT_TIMESTAMP' END;
                        
                        -- Build and execute dynamic query using string concatenation
                        v_query := '
                            INSERT INTO core.auth_identity (
                                login_type,
                                reference_id,
                                username,
                                password_hash,
                                tenant_id,
                                is_active,
                                last_login,
                                failed_login_attempts,
                                account_locked_until,
                                created_at,
                                updated_at
                            )
                            SELECT 
                                ''RESIDENT''::core.login_type_enum,
                                r.id,
                                r.email,
                                r.password_hash,
                                r.tenant_id,
                                CASE WHEN r.status = ''Active'' THEN true ELSE false END,
                                ' || v_last_login_expr || ',
                                ' || v_failed_attempts_expr || ',
                                ' || v_account_locked_expr || ',
                                ' || v_created_at_expr || ',
                                ' || v_updated_at_expr || '
                            FROM ' || quote_ident(v_schema_name) || '.residents r
                            WHERE r.password_hash IS NOT NULL
                              AND NOT EXISTS (
                                  SELECT 1 
                                  FROM core.auth_identity ai 
                                  WHERE ai.login_type = ''RESIDENT'' 
                                    AND ai.reference_id = r.id 
                                    AND ai.tenant_id = r.tenant_id
                              )
                            ON CONFLICT (login_type, username, tenant_id) DO NOTHING
                        ';
                        
                        EXECUTE v_query;
                        
                        GET DIAGNOSTICS v_count = ROW_COUNT;
                        RAISE NOTICE 'Migrated % RESIDENT users from tenant % (%)', v_count, v_tenant.id, v_tenant.tenant_name;
                    END;
                ELSE
                    RAISE NOTICE 'Skipping tenant % - password_hash column does not exist in residents table', v_tenant.id;
                END IF;
            ELSE
                RAISE NOTICE 'Skipping tenant % - residents table does not exist', v_tenant.id;
            END IF;
        ELSE
            RAISE NOTICE 'Skipping tenant % - schema % does not exist', v_tenant.id, v_schema_name;
        END IF;
    END LOOP;
    
    RAISE NOTICE 'Migration completed successfully!';
END $$;

-- =====================================================
-- Verification Query
-- =====================================================
-- Run this to verify the migration:
-- SELECT 
--     login_type,
--     COUNT(*) as count,
--     COUNT(DISTINCT tenant_id) as tenant_count
-- FROM core.auth_identity
-- GROUP BY login_type;

