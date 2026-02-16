-- =====================================================
-- Complete Role Seed Data for core.mst_roles
-- Based on rbac/constants/permissions.py
-- =====================================================

-- Insert all system roles with complete permissions
INSERT INTO core.mst_roles (role_code, role_name, description, role_level, is_system_role, permissions) VALUES

-- 1. PLATFORM_ADMIN - Full system access across all tenants
('PLATFORM_ADMIN', 'Platform Administrator', 'Full system access across all tenants', 'PLATFORM_ADMIN', true, 
 '["user:create", "user:update", "user:delete", "user:activate", "user:deactivate", "user:soft_delete", "user:view", "user:manage", "tenant:manage", "department:manage", "program:manage", "audit:read", "audit:write", "audit:export", "resident:create", "resident:read", "resident:update", "resident:delete", "resident:manage", "preference:create", "preference:read", "preference:update", "preference:delete", "preference:manage", "role:create", "role:update", "role:view", "role:delete", "role:assign"]'::jsonb),

-- 2. TENANT_ADMIN - Full access within tenant
('TENANT_ADMIN', 'Tenant Administrator', 'Full access within tenant', 'TENANT_ADMIN', true, 
 '["user:create", "user:update", "user:delete", "user:activate", "user:deactivate", "user:soft_delete", "user:view", "user:manage", "department:manage", "program:manage", "audit:read", "audit:write", "audit:export", "resident:create", "resident:read", "resident:update", "resident:delete", "resident:manage", "preference:create", "preference:read", "preference:update", "preference:delete", "preference:manage", "role:create", "role:update", "role:view", "role:delete", "role:assign"]'::jsonb),

-- 3. HOSPITAL_ADMIN - Hospital-level administrator
('HOSPITAL_ADMIN', 'Hospital Administrator', 'Hospital-level administrator with full access within hospital', 'HOSPITAL_ADMIN', true, 
 '["user:create", "user:update", "user:delete", "user:activate", "user:deactivate", "user:soft_delete", "user:view", "user:manage", "department:manage", "program:manage", "audit:read", "audit:export", "resident:create", "resident:read", "resident:update", "resident:delete", "resident:manage", "preference:create", "preference:read", "preference:update", "preference:delete", "preference:manage", "role:create", "role:update", "role:view", "role:delete", "role:assign"]'::jsonb),

-- 4. DEPARTMENT_ADMIN (Chief) - Can only manage their department
('DEPARTMENT_ADMIN', 'Department Administrator (Chief)', 'Department-level administrator (Chief Resident) - can only manage their department', 'DEPARTMENT_ADMIN', true, 
 '["user:create", "user:update", "user:activate", "user:deactivate", "user:view", "resident:create", "resident:read", "resident:update", "resident:delete", "preference:create", "preference:read", "preference:update", "preference:delete"]'::jsonb),

-- 5. PROGRAM_DIRECTOR - Manage program schedules and residents
('PROGRAM_DIRECTOR', 'Program Director', 'Manage program schedules and residents', 'PROGRAM_DIRECTOR', true, 
 '["user:create", "user:update", "user:view", "resident:create", "resident:read", "resident:update", "preference:create", "preference:read", "preference:update"]'::jsonb),

-- 6. COORDINATOR - Assist with scheduling and management
('COORDINATOR', 'Program Coordinator', 'Assist with scheduling and management', 'COORDINATOR', true, 
 '["resident:read", "resident:update", "preference:read", "preference:update"]'::jsonb),

-- 7. RESIDENT - View own schedule and submit preferences
('RESIDENT', 'Resident', 'View own schedule and submit preferences', 'RESIDENT', true, 
 '["preference:create", "preference:read", "preference:update"]'::jsonb),

-- 8. FACULTY - View schedules and submit evaluations
('FACULTY', 'Faculty Member', 'View schedules and submit evaluations', 'FACULTY', true, 
 '["resident:read", "preference:read"]'::jsonb),

-- 9. VIEWER - Read-only access
('VIEWER', 'Read-Only Viewer', 'View-only access to schedules and reports', 'VIEWER', true, 
 '["resident:read", "preference:read"]'::jsonb)

ON CONFLICT (role_code) DO UPDATE
SET 
    role_name = EXCLUDED.role_name,
    description = EXCLUDED.description,
    role_level = EXCLUDED.role_level,
    permissions = EXCLUDED.permissions,
    is_system_role = EXCLUDED.is_system_role,
    updated_at = CURRENT_TIMESTAMP;

-- Verify roles were inserted
SELECT role_code, role_name, role_level, is_system_role, 
       jsonb_array_length(permissions) as permission_count
FROM core.mst_roles
ORDER BY 
    CASE role_level
        WHEN 'PLATFORM_ADMIN' THEN 1
        WHEN 'TENANT_ADMIN' THEN 2
        WHEN 'HOSPITAL_ADMIN' THEN 3
        WHEN 'DEPARTMENT_ADMIN' THEN 4
        WHEN 'PROGRAM_DIRECTOR' THEN 5
        WHEN 'COORDINATOR' THEN 6
        WHEN 'FACULTY' THEN 7
        WHEN 'RESIDENT' THEN 8
        WHEN 'VIEWER' THEN 9
    END;

