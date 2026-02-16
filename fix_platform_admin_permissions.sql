-- =====================================================
-- Fix PLATFORM_ADMIN Permissions
-- This script ensures PLATFORM_ADMIN has "all:*" permission
-- =====================================================

-- Check current permissions
SELECT 
    role_code,
    role_name,
    permissions,
    is_active,
    is_system_role
FROM core.mst_roles
WHERE role_code = 'PLATFORM_ADMIN';

-- Update PLATFORM_ADMIN to have "all:*" permission if missing
UPDATE core.mst_roles
SET 
    permissions = '["all:*"]'::jsonb,
    updated_at = CURRENT_TIMESTAMP
WHERE role_code = 'PLATFORM_ADMIN'
  AND (
    -- Update if permissions is NULL
    permissions IS NULL
    -- Or if permissions doesn't contain "all:*"
    OR NOT (permissions @> '["all:*"]'::jsonb)
    -- Or if permissions is an empty array
    OR jsonb_array_length(COALESCE(permissions, '[]'::jsonb)) = 0
  );

-- Verify the update
SELECT 
    role_code,
    role_name,
    permissions,
    jsonb_array_length(permissions) as permission_count,
    is_active
FROM core.mst_roles
WHERE role_code = 'PLATFORM_ADMIN';

-- Expected result: permissions should be ["all:*"]

