-- =====================================================
-- SEED DATA FOR MST_USERS TABLE
-- TQ-Montifiore Multi-Tenant Scheduling System
-- =====================================================
-- 
-- This script inserts default users into the core.mst_users table.
-- Run this after creating the database structure and roles.
--
-- Usage:
--   psql -U postgres -d database_name -f seed_mst_users.sql
--
-- Prerequisites:
--   - Tenant with id=1 must exist in core.mst_tenants
--   - Roles must exist in core.mst_roles (role_id 1 and 2)
--
-- Note: This script resets the sequence to start from 1.
-- Original IDs are remapped to sequential IDs (1-6).
-- =====================================================

-- Set the schema search path
SET search_path = core, public;

-- Reset the sequence to start from 1
SELECT setval('core.mst_users_id_seq', 1, false);


-- =====================================================
-- USER 1: Platform Admin 
-- =====================================================
INSERT INTO core.mst_users (
    id, tenant_id, username, email, password_hash, first_name, last_name, 
    phone, auth_provider, cognito_user_id, role_id, status, last_login, 
    failed_login_attempts, password_reset_token, password_reset_expires, 
    email_verified, two_factor_enabled, two_factor_secret, preferences, 
    metadata, created_at, updated_at, created_by, updated_by, 
    account_locked_until, avatar
) VALUES (
    1, null, 'platform_admin', 'platform.admin@system.com', 
    '$2b$12$YPLJ1sn.3NK0ZHo8.TjXsOQucgZQnuCA9YtVnGwxZdr0JBA2z8nyW', 
    'Platform', 'Admin', '+91XXXXXXXXXX', 'LOCAL', NULL, 1, 'ACTIVE', 
    '2025-11-24 06:42:50.540842', 0, NULL, NULL, true, false, NULL, 
    '{}'::jsonb, '{}'::jsonb, '2025-11-24 12:08:52.305347', 
    '2025-11-24 12:12:50.549564', null, null, NULL, NULL
)
ON CONFLICT (username) DO UPDATE SET
    tenant_id = EXCLUDED.tenant_id,
    email = EXCLUDED.email,
    password_hash = EXCLUDED.password_hash,
    first_name = EXCLUDED.first_name,
    last_name = EXCLUDED.last_name,
    phone = EXCLUDED.phone,
    auth_provider = EXCLUDED.auth_provider,
    cognito_user_id = EXCLUDED.cognito_user_id,
    role_id = EXCLUDED.role_id,
    status = EXCLUDED.status,
    last_login = EXCLUDED.last_login,
    failed_login_attempts = EXCLUDED.failed_login_attempts,
    password_reset_token = EXCLUDED.password_reset_token,
    password_reset_expires = EXCLUDED.password_reset_expires,
    email_verified = EXCLUDED.email_verified,
    two_factor_enabled = EXCLUDED.two_factor_enabled,
    two_factor_secret = EXCLUDED.two_factor_secret,
    preferences = EXCLUDED.preferences,
    metadata = EXCLUDED.metadata,
    updated_at = EXCLUDED.updated_at,
    created_by = EXCLUDED.created_by,
    updated_by = EXCLUDED.updated_by,
    account_locked_until = EXCLUDED.account_locked_until,
    avatar = EXCLUDED.avatar;

-- Platform Admin is system-wide and does not belong to tenant_users

-- =====================================================
-- USER 2: Tenant Admin 
-- =====================================================
INSERT INTO core.mst_users (
    id, tenant_id, username, email, password_hash, first_name, last_name, 
    phone, auth_provider, cognito_user_id, role_id, status, last_login, 
    failed_login_attempts, password_reset_token, password_reset_expires, 
    email_verified, two_factor_enabled, two_factor_secret, preferences, 
    metadata, created_at, updated_at, created_by, updated_by, 
    account_locked_until, avatar
) VALUES (
    2, 1, 'tenant_admin', 'tenantadmin@montefiore.com', 
    '$2b$12$BQSkXsaiCzQX4eAYV3qKKeq91cgJga1yazUmEZxSBTqjrcVy0jSpS', 
    'Tenant', 'Admin', '+1234567890', 'LOCAL', NULL, 2, 'ACTIVE', 
    '2025-12-29 06:37:37.03113', 0, NULL, NULL, false, false, NULL, 
    '{}'::jsonb, '{}'::jsonb, '2025-12-22 09:55:01.621155', 
    '2025-12-29 12:07:37.035088', NULL, NULL, NULL, NULL
)
ON CONFLICT (username) DO UPDATE SET
    tenant_id = EXCLUDED.tenant_id,
    email = EXCLUDED.email,
    password_hash = EXCLUDED.password_hash,
    first_name = EXCLUDED.first_name,
    last_name = EXCLUDED.last_name,
    phone = EXCLUDED.phone,
    auth_provider = EXCLUDED.auth_provider,
    cognito_user_id = EXCLUDED.cognito_user_id,
    role_id = EXCLUDED.role_id,
    status = EXCLUDED.status,
    last_login = EXCLUDED.last_login,
    failed_login_attempts = EXCLUDED.failed_login_attempts,
    password_reset_token = EXCLUDED.password_reset_token,
    password_reset_expires = EXCLUDED.password_reset_expires,
    email_verified = EXCLUDED.email_verified,
    two_factor_enabled = EXCLUDED.two_factor_enabled,
    two_factor_secret = EXCLUDED.two_factor_secret,
    preferences = EXCLUDED.preferences,
    metadata = EXCLUDED.metadata,
    updated_at = EXCLUDED.updated_at,
    created_by = EXCLUDED.created_by,
    updated_by = EXCLUDED.updated_by,
    account_locked_until = EXCLUDED.account_locked_until,
    avatar = EXCLUDED.avatar;

-- Add Tenant Admin to tenant_1.tenant_users with default department
DO $$
DECLARE
    v_primary_dept INTEGER := NULL;
BEGIN
    -- Check if department 1 exists and use it as primary if it does
    SELECT id INTO v_primary_dept FROM tenant_1.departments WHERE id = 1 LIMIT 1;
    
    INSERT INTO tenant_1.tenant_users (
        core_user_id, tenant_id, department_ids, primary_department_id, created_at, updated_at
    ) VALUES (
        2, 1, ARRAY[1], v_primary_dept, '2025-12-22 09:55:01.621155', '2025-12-29 12:07:37.035088'
    )
    ON CONFLICT (core_user_id, tenant_id) DO UPDATE SET
        department_ids = EXCLUDED.department_ids,
        primary_department_id = EXCLUDED.primary_department_id,
        updated_at = EXCLUDED.updated_at;
    
    IF v_primary_dept IS NOT NULL THEN
        RAISE NOTICE 'Tenant admin added to tenant_users with department_ids=[1] and primary_department_id=1';
    ELSE
        RAISE NOTICE 'Tenant admin added to tenant_users with department_ids=[1] but primary_department_id=NULL (department 1 not yet created)';
    END IF;
END $$;

-- =====================================================
-- USER 3: Chief Resident (Department 1)
-- =====================================================
INSERT INTO core.mst_users (
    id, tenant_id, username, email, password_hash, first_name, last_name, 
    phone, auth_provider, cognito_user_id, role_id, status, last_login, 
    failed_login_attempts, password_reset_token, password_reset_expires, 
    email_verified, two_factor_enabled, two_factor_secret, preferences, 
    metadata, created_at, updated_at, created_by, updated_by, 
    account_locked_until, avatar
) VALUES (
    3, 1, 'chief_resident', 'chief_resident@montifore.com', 
    '$2b$12$BQSkXsaiCzQX4eAYV3qKKeq91cgJga1yazUmEZxSBTqjrcVy0jSpS', 
    'Chief', 'Resident', '+1234567890', 'LOCAL', NULL, 4, 'ACTIVE', 
    NULL, 0, NULL, NULL, false, false, NULL, 
    '{}'::jsonb, '{}'::jsonb, '2025-12-22 09:55:01.621155', 
    '2025-12-29 12:07:37.035088', NULL, NULL, NULL, NULL
)
ON CONFLICT (username) DO UPDATE SET
    tenant_id = EXCLUDED.tenant_id,
    email = EXCLUDED.email,
    password_hash = EXCLUDED.password_hash,
    first_name = EXCLUDED.first_name,
    last_name = EXCLUDED.last_name,
    phone = EXCLUDED.phone,
    auth_provider = EXCLUDED.auth_provider,
    cognito_user_id = EXCLUDED.cognito_user_id,
    role_id = EXCLUDED.role_id,
    status = EXCLUDED.status,
    last_login = EXCLUDED.last_login,
    failed_login_attempts = EXCLUDED.failed_login_attempts,
    password_reset_token = EXCLUDED.password_reset_token,
    password_reset_expires = EXCLUDED.password_reset_expires,
    email_verified = EXCLUDED.email_verified,
    two_factor_enabled = EXCLUDED.two_factor_enabled,
    two_factor_secret = EXCLUDED.two_factor_secret,
    preferences = EXCLUDED.preferences,
    metadata = EXCLUDED.metadata,
    updated_at = EXCLUDED.updated_at,
    created_by = EXCLUDED.created_by,
    updated_by = EXCLUDED.updated_by,
    account_locked_until = EXCLUDED.account_locked_until,
    avatar = EXCLUDED.avatar;

-- Add Chief Resident to tenant_1.tenant_users for department 1
DO $$
DECLARE
    v_primary_dept INTEGER := NULL;
BEGIN
    -- Check if department 1 exists and use it as primary if it does
    SELECT id INTO v_primary_dept FROM tenant_1.departments WHERE id = 1 LIMIT 1;
    
    INSERT INTO tenant_1.tenant_users (
        core_user_id, tenant_id, department_ids, primary_department_id, created_at, updated_at
    ) VALUES (
        3, 1, ARRAY[1], v_primary_dept, '2025-12-22 09:55:01.621155', '2025-12-29 12:07:37.035088'
    )
    ON CONFLICT (core_user_id, tenant_id) DO UPDATE SET
        department_ids = EXCLUDED.department_ids,
        primary_department_id = EXCLUDED.primary_department_id,
        updated_at = EXCLUDED.updated_at;
    
    IF v_primary_dept IS NOT NULL THEN
        RAISE NOTICE 'Chief resident added to tenant_users with department_ids=[1] and primary_department_id=1';
    ELSE
        RAISE NOTICE 'Chief resident added to tenant_users with department_ids=[1] but primary_department_id=NULL (department 1 not yet created)';
    END IF;
END $$;

-- Update sequence to continue from the highest ID
SELECT setval('core.mst_users_id_seq', (SELECT COALESCE(MAX(id), 1) FROM core.mst_users), true);

-- =====================================================
-- VERIFICATION
-- =====================================================

DO $$
DECLARE
    v_user_count INTEGER;
    v_by_role RECORD;
    v_user_record RECORD;
BEGIN
    SELECT COUNT(*) INTO v_user_count FROM core.mst_users;
    
    RAISE NOTICE '=====================================================';
    RAISE NOTICE 'USER SEED DATA LOADED SUCCESSFULLY!';
    RAISE NOTICE '=====================================================';
    RAISE NOTICE 'Total users: %', v_user_count;
    RAISE NOTICE '';
    RAISE NOTICE 'Users by role:';
    
    FOR v_by_role IN 
        SELECT r.role_name, COUNT(u.id) as count
        FROM core.mst_roles r
        LEFT JOIN core.mst_users u ON u.role_id = r.id
        WHERE r.id IN (1, 2)
        GROUP BY r.id, r.role_name
        ORDER BY r.id
    LOOP
        RAISE NOTICE '  %: % users', v_by_role.role_name, v_by_role.count;
    END LOOP;
    
    RAISE NOTICE '';
    RAISE NOTICE 'Users loaded:';
    
    FOR v_user_record IN 
        SELECT id, username, email, first_name, last_name, status, role_id
        FROM core.mst_users 
        ORDER BY id
    LOOP
        RAISE NOTICE '  [%] % (%) - %', 
            v_user_record.id,
            v_user_record.username, 
            v_user_record.email,
            v_user_record.status;
    END LOOP;
    
    RAISE NOTICE '';
    RAISE NOTICE 'Sequence reset to start from 1';
    RAISE NOTICE 'Current sequence value: %', currval('core.mst_users_id_seq');
    RAISE NOTICE '=====================================================';
END $$;

