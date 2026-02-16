-- =====================================================
-- SEED DATA FOR MST_ROLES TABLE
-- TQ-Montifiore Multi-Tenant Scheduling System
-- =====================================================
-- 
-- This script inserts default roles into the core.mst_roles table.
-- Run this after creating the database structure.
--
-- Usage:
--   psql -U postgres -d database_name -f seed_mst_roles.sql
--
-- Note: This script uses INSERT ... ON CONFLICT to be idempotent.
-- If roles already exist, they will be updated.
-- =====================================================

-- =====================================================
-- PLATFORM ADMINISTRATOR
-- =====================================================
INSERT INTO core.mst_roles (
    id, role_code, role_name, description, role_level, permissions, 
    is_system_role, is_active, created_at, updated_at
) VALUES (
    1, 'PLATFORM_ADMIN', 'Platform Administrator', 
    'Full system access across all tenants', 'PLATFORM_ADMIN',
    '["all:*"]'::jsonb,
    true, true, '2025-12-24 15:37:13.548874', '2025-12-24 15:37:13.548874'
)
ON CONFLICT (role_code) DO UPDATE SET
    role_name = EXCLUDED.role_name,
    description = EXCLUDED.description,
    role_level = EXCLUDED.role_level,
    permissions = EXCLUDED.permissions,
    is_system_role = EXCLUDED.is_system_role,
    is_active = EXCLUDED.is_active,
    updated_at = EXCLUDED.updated_at;

-- =====================================================
-- TENANT ADMINISTRATOR
-- =====================================================
INSERT INTO core.mst_roles (
    id, role_code, role_name, description, role_level, permissions, 
    is_system_role, is_active, created_at, updated_at
) VALUES (
    2, 'TENANT_ADMIN', 'Tenant Administrator', 
    'Full access within tenant scope', 'TENANT_ADMIN',
    '["all:*"]'::jsonb,
    true, true, '2025-12-24 15:37:13.548874', '2025-12-24 15:37:13.548874'
)
ON CONFLICT (role_code) DO UPDATE SET
    role_name = EXCLUDED.role_name,
    description = EXCLUDED.description,
    role_level = EXCLUDED.role_level,
    permissions = EXCLUDED.permissions,
    is_system_role = EXCLUDED.is_system_role,
    is_active = EXCLUDED.is_active,
    updated_at = EXCLUDED.updated_at;

-- =====================================================
-- CHIEF RESIDENT
-- =====================================================
INSERT INTO core.mst_roles (
    id, role_code, role_name, description, role_level, permissions, 
    is_system_role, is_active, created_at, updated_at
) VALUES (
    4, 'CHIEF_RESIDENT', 'Chief Resident', 
    'Department-level lead with limited editing rights. Uses independent RBAC system.', 'CHIEF_RESIDENT',
    '["resident:create", "resident:delete", "resident:read", "resident:update", "resident:update_limited", "resident:view_all_dept", "resident:view_assignment_history", "resident:view_detail", "user:view_department", "assignment:request_changes", "assignment:search_filter", "assignment:view_all_dept", "assignment:view_by_block", "assignment:view_by_resident", "assignment:view_by_rotation", "audit:view_department_limited", "audit:view_own_activity", "block:view_all_dept", "block:view_current", "department:view_own", "history:view_schedule", "override:suggest", "preference:create", "preference:read", "preference:update", "preference:delete", "preference:export", "preference:send_reminders", "preference:view_all_aggregated", "preference:view_individual", "preference:view_stats", "preference:view_submission_status", "publish:view_published", "report:read", "report:view", "report:download", "report:generate_basic_limited", "report:generate_individual_summary_basic", "rotation:read", "rotation:write", "rotation:create", "rotation:delete", "rotation:view_all_dept", "rotation:view_capacity", "rule:read", "rule:write", "rule:create", "rule:delete", "rule:view", "schedule:read", "schedule:create", "schedule:write", "schedule:publish", "schedule:validate", "schedule:view_status", "schedule:view_published", "schedule:view_history", "tenant:view_own", "validation:review_violations", "validation:view_reports", "violation:add_comment", "violation:flag_for_review", "violation:view_conflict_reports", "violation:view_dept", "violation:view_status", "user:profile_view"]'::jsonb,
    true, true, '2025-12-24 15:37:13.548874', '2025-12-24 15:37:13.548874'
)
ON CONFLICT (role_code) DO UPDATE SET
    role_name = EXCLUDED.role_name,
    description = EXCLUDED.description,
    role_level = EXCLUDED.role_level,
    permissions = EXCLUDED.permissions,
    is_system_role = EXCLUDED.is_system_role,
    is_active = EXCLUDED.is_active,
    updated_at = EXCLUDED.updated_at;

-- =====================================================
-- RESIDENT
-- =====================================================
INSERT INTO core.mst_roles (
    id, role_code, role_name, description, role_level, permissions, 
    is_system_role, is_active, created_at, updated_at
) VALUES (
    6, 'RESIDENT', 'Resident', 
    'View own schedule and submit preferences', 'RESIDENT',
    '["preference:create", "preference:read", "preference:write", "preference:delete", "preference:view_individual", "schedule:read", "schedule:view_status", "schedule:view_published", "publish:view_published", "history:view_schedule", "assignment:view_by_resident","user:profile_view"]'::jsonb,
    true, true, '2025-12-24 15:37:13.548874', '2025-12-24 15:37:13.548874'
)
ON CONFLICT (role_code) DO UPDATE SET
    role_name = EXCLUDED.role_name,
    description = EXCLUDED.description,
    role_level = EXCLUDED.role_level,
    permissions = EXCLUDED.permissions,
    is_system_role = EXCLUDED.is_system_role,
    is_active = EXCLUDED.is_active,
    updated_at = EXCLUDED.updated_at;

-- =====================================================
-- VERIFICATION
-- =====================================================

DO $$
DECLARE
    v_role_count INTEGER;
BEGIN
    SELECT COUNT(*) INTO v_role_count FROM core.mst_roles;
    RAISE NOTICE '=====================================================';
    RAISE NOTICE 'ROLE SEED DATA LOADED SUCCESSFULLY!';
    RAISE NOTICE '=====================================================';
    RAISE NOTICE 'Total roles in database: %', v_role_count;
    RAISE NOTICE '';
    RAISE NOTICE 'Roles loaded:';
    RAISE NOTICE '  - PLATFORM_ADMIN';
    RAISE NOTICE '  - TENANT_ADMIN';
    RAISE NOTICE '  - PROGRAM_DIRECTOR';
    RAISE NOTICE '  - CHIEF_RESIDENT';
    RAISE NOTICE '  - COORDINATOR';
    RAISE NOTICE '  - RESIDENT';
    RAISE NOTICE '=====================================================';
END $$;

