-- ============================================================================
-- Seed All Permissions into mst_roles table for all users
-- ============================================================================
-- This script seeds comprehensive permissions for all system roles in mst_roles.
-- Permissions are stored as JSONB arrays in the format: ["resource:action", ...]
-- 
-- Supported Roles:
-- 1. PLATFORM_ADMIN - Full system access across all tenants
-- 2. TENANT_ADMIN - Full access within tenant
-- 3. PROGRAM_DIRECTOR - Department-level scheduling management
-- 4. CHIEF_RESIDENT - Department lead (Note: Uses independent RBAC system)
-- 5. COORDINATOR - Operations support
-- 6. RESIDENT - Basic resident access
-- ============================================================================

BEGIN;

-- Verify table exists
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.tables 
        WHERE table_schema = 'core' 
        AND table_name = 'mst_roles'
    ) THEN
        RAISE EXCEPTION 'ERROR: Table core.mst_roles does not exist. Please run the DDL script first.';
    END IF;
END $$;

-- Fix constraint to include RESIDENT if it doesn't already
DO $$
DECLARE
    constraint_name_var TEXT;
BEGIN
    -- Find the constraint name (might be auto-generated)
    SELECT constraint_name INTO constraint_name_var
    FROM information_schema.table_constraints 
    WHERE constraint_schema = 'core' 
    AND table_name = 'mst_roles' 
    AND constraint_type = 'CHECK'
    AND constraint_name LIKE '%role_level%'
    LIMIT 1;
    
    -- Drop existing constraint if found
    IF constraint_name_var IS NOT NULL THEN
        EXECUTE format('ALTER TABLE core.mst_roles DROP CONSTRAINT IF EXISTS %I', constraint_name_var);
        RAISE NOTICE 'Dropped existing role_level constraint: %', constraint_name_var;
    END IF;
    
    -- Recreate constraint that includes RESIDENT
    ALTER TABLE core.mst_roles 
    ADD CONSTRAINT mst_roles_role_level_check 
    CHECK (role_level IS NULL OR role_level IN ('PLATFORM_ADMIN', 'TENANT_ADMIN', 'PROGRAM_DIRECTOR', 'CHIEF_RESIDENT', 'RESIDENT', 'COORDINATOR'));
    
    RAISE NOTICE 'Created/updated role_level constraint to include RESIDENT';
END $$;

-- Insert/Update all roles with comprehensive permissions
INSERT INTO core.mst_roles (role_code, role_name, description, role_level, is_system_role, permissions, is_active) VALUES

-- 1. PLATFORM_ADMIN - Full platform access across all tenants
('PLATFORM_ADMIN', 'Platform Administrator', 'Full system access across all tenants', 'PLATFORM_ADMIN', true,
'[
    "tenant:create", "tenant:view_all", "tenant:view_own", "tenant:update", "tenant:delete_suspend",
    "tenant:manage_subscription", "tenant:view_stats_all", "tenant:cross_tenant_analytics",
    "department:create", "department:view_all_tenant", "department:view_own", "department:update",
    "department:delete", "department:configure_rules_hospital", "department:configure_rules_dept",
    "department:assign_program_director", "department:grant_cross_access", "department:view_stats_all",
    "user:create", "user:create_platform_admin", "user:create_tenant_admin", "user:create_program_director",
    "user:create_chief_resident", "user:create_coordinator", "user:view", "user:view_all_platform",
    "user:view_tenant", "user:view_department", "user:update", "user:update_all", "user:delete",
    "user:activate", "user:deactivate", "user:soft_delete", "user:deactivate_delete_all",
    "user:reset_password_any", "user:assign_roles", "user:manage", "user:manage_multi_department",
    "resident:create", "resident:create_conditional", "resident:read", "resident:view",
    "resident:view_all_dept", "resident:view_all_dept_with_permission", "resident:view_cross_dept",
    "resident:view_detail", "resident:update", "resident:update_all", "resident:update_all_bulk",
    "resident:update_limited", "resident:delete", "resident:deactivate", "resident:deactivate_with_approval",
    "resident:manage", "resident:manage_pgy", "resident:manage_cohort", "resident:manage_track",
    "resident:bulk_import", "resident:view_assignment_history", "resident:transfer_cross_dept",
    "resident:export", "resident:delete_soft",
    "rotation:create", "rotation:view", "rotation:view_all_dept", "rotation:view_cross_dept",
    "rotation:update", "rotation:update_conditional", "rotation:update_capacity", "rotation:configure_rules",
    "rotation:set_pgy_eligibility", "rotation:configure_weekend", "rotation:manage_elective",
    "rotation:set_constraints", "rotation:view_capacity", "rotation:deactivate", "rotation:cross_department_config",
    "block:create", "block:view", "block:view_all_dept", "block:view_cross_dept", "block:update",
    "block:update_dates", "block:update_dates_hospital_wide", "block:update_dates_with_approval",
    "block:define_params", "block:activate_deactivate", "block:configure_academic_year_dept",
    "block:configure_academic_year_hospital", "block:view_current",
    "schedule:initiate", "schedule:configure_algorithm", "schedule:set_preference_weights",
    "schedule:set_fairness_weights", "schedule:define_constraint_priorities", "schedule:view_status",
    "schedule:monitor_engine", "schedule:view_execution_cross_dept", "schedule:view_published",
    "schedule:view_history",
    "validation:run_checks", "validation:review_violations", "validation:review_violations_view",
    "validation:review_violations_cross_dept", "validation:run_conflict_detection", "validation:view_reports",
    "publish:publish_schedule", "publish:send_notifications", "publish:set_publication_dates",
    "publish:view_published",
    "override:edit_assignments", "override:edit_assignments_with_approval", "override:swap_assignments",
    "override:swap_assignments_with_approval", "override:resolve_conflicts", "override:resolve_conflicts_cross_dept",
    "override:override_algorithm", "override:suggest",
    "history:view_schedule", "history:compare_versions", "history:rollback", "history:view_run_history",
    "assignment:create_manual", "assignment:create_manual_with_approval", "assignment:update",
    "assignment:update_with_approval", "assignment:delete", "assignment:delete_with_approval",
    "assignment:swap", "assignment:swap_with_approval", "assignment:bulk",
    "assignment:view_all_dept", "assignment:view_all_dept_with_permission", "assignment:view_cross_dept",
    "assignment:view_cross_dept_with_permission", "assignment:view_by_block", "assignment:view_by_resident",
    "assignment:view_by_rotation", "assignment:search_filter", "assignment:request_changes",
    "assignment:cross_department_coord_with_approval",
    "role:create", "role:update", "role:view", "role:delete", "role:assign",
    "rule:configure_platform", "rule:configure_hospital", "rule:configure_department",
    "rule:set_parameters_platform", "rule:set_parameters_hospital", "rule:set_parameters_department",
    "rule:enable_disable_platform", "rule:enable_disable_hospital", "rule:enable_disable_department",
    "rule:define_severity", "rule:override_department", "rule:override_department_with_approval",
    "rule:view",
    "violation:view_dept", "violation:view_cross_dept", "violation:view_conflict_reports",
    "violation:view_status", "violation:resolve", "violation:mark_resolved", "violation:override",
    "violation:flag_for_review", "violation:add_comment", "violation:auto_resolve", "violation:view_history",
    "preference:create", "preference:read", "preference:update", "preference:delete",
    "preference:view_all_aggregated", "preference:view_individual", "preference:update_rankings",
    "preference:update_rankings_with_consent", "preference:bulk_import", "preference:configure_weights",
    "preference:manage_submission_periods", "preference:set_deadlines", "preference:view_stats",
    "preference:view_submission_status", "preference:send_reminders", "preference:submit_on_behalf",
    "preference:export",
    "report:generate_platform", "report:generate_hospital", "report:generate_department",
    "report:generate_department_with_permission", "report:generate_master_grid", "report:generate_compliance",
    "report:generate_individual_summary", "report:generate_individual_summary_basic",
    "report:generate_rotation_coverage", "report:generate_rotation_coverage_view_only",
    "report:generate_violation", "report:generate_fairness", "report:generate_custom",
    "report:generate_comparative", "report:generate_comparative_cross_dept", "report:generate_basic",
    "report:generate_basic_limited", "report:view_all", "report:view_hospital", "report:view_department",
    "report:view", "report:download", "report:schedule_automated", "report:configure_templates_hospital",
    "report:configure_templates_department", "report:export_data",
    "audit:view_platform", "audit:view_hospital", "audit:view_department", "audit:view_department_limited",
    "audit:view_own_activity", "audit:view_user_activity_all", "audit:view_user_activity_hospital",
    "audit:view_user_activity_department", "audit:track_user_activity_all", "audit:track_user_activity_hospital",
    "audit:track_user_activity_department", "audit:monitor_system_performance",
    "audit:monitor_system_usage_tenant", "audit:monitor_scheduling_performance",
    "audit:view_schedule_run_history", "audit:access_error_logs_platform", "audit:access_error_logs_department",
    "audit:access_debugging_info",
    "system:configure_aws", "system:configure_security_policies", "system:manage_api_rate_limits",
    "system:configure_branding", "system:configure_email_templates_platform",
    "system:configure_email_templates_tenant", "system:manage_feature_flags_platform",
    "system:manage_feature_flags_tenant"
]'::jsonb, true),

-- 2. TENANT_ADMIN - Full access within tenant
('TENANT_ADMIN', 'Tenant Administrator', 'Full access within tenant scope', 'TENANT_ADMIN', true,
'[
    "tenant:view_own", "tenant:update", "tenant:manage_subscription", "tenant:view_stats_own",
    "department:create", "department:view_all_tenant", "department:view_own", "department:update",
    "department:delete", "department:configure_rules_hospital", "department:assign_program_director",
    "department:grant_cross_access", "department:view_stats_all",
    "user:create_program_director", "user:create_chief_resident", "user:create_coordinator",
    "user:view_tenant", "user:view_department", "user:update_tenant", "user:reset_password_tenant",
    "user:assign_roles_tenant", "user:manage_multi_department", "user:deactivate_delete_tenant",
    "resident:create_conditional", "resident:view_all_dept_with_permission", "resident:view_cross_dept",
    "resident:view_detail", "resident:update_all_bulk", "resident:view_assignment_history",
    "resident:deactivate_with_approval", "resident:export", "resident:transfer_cross_dept",
    "rotation:view_all_dept", "rotation:view_cross_dept", "rotation:update_conditional",
    "rotation:view_capacity", "rotation:cross_department_config",
    "block:view_all_dept", "block:view_cross_dept", "block:update_dates_hospital_wide",
    "block:configure_academic_year_hospital", "block:view_current",
    "schedule:view_status", "schedule:view_execution_cross_dept",
    "validation:review_violations_cross_dept", "validation:view_reports",
    "publish:view_published",
    "override:edit_assignments_with_approval", "override:swap_assignments_with_approval",
    "override:resolve_conflicts_cross_dept",
    "history:view_schedule", "history:view_run_history",
    "assignment:create_manual_with_approval", "assignment:update_with_approval",
    "assignment:delete_with_approval", "assignment:swap_with_approval",
    "assignment:view_all_dept_with_permission", "assignment:view_cross_dept_with_permission",
    "assignment:view_by_block", "assignment:view_by_resident", "assignment:view_by_rotation",
    "assignment:search_filter", "assignment:cross_department_coord_with_approval",
    "rule:configure_hospital", "rule:set_parameters_hospital", "rule:enable_disable_hospital",
    "rule:override_department_with_approval", "rule:view",
    "violation:view_dept", "violation:view_cross_dept", "violation:view_conflict_reports",
    "violation:view_status", "violation:view_history",
    "preference:create", "preference:read", "preference:update", "preference:delete",
    "preference:view_all_aggregated", "preference:view_individual", "preference:view_stats",
    "preference:view_submission_status", "preference:export", "preference:configure_weights",
    "preference:manage_submission_periods", "preference:set_deadlines", "preference:send_reminders",
    "preference:submit_on_behalf", "preference:update_rankings_with_consent",
    "report:generate_hospital", "report:generate_department_with_permission", "report:generate_compliance",
    "report:generate_individual_summary", "report:generate_rotation_coverage", "report:generate_violation",
    "report:generate_fairness", "report:generate_custom", "report:generate_comparative_cross_dept",
    "report:view_hospital", "report:download", "report:configure_templates_hospital", "report:export_data",
    "audit:view_hospital", "audit:view_department", "audit:view_own_activity",
    "audit:view_user_activity_hospital", "audit:track_user_activity_hospital",
    "audit:monitor_system_usage_tenant", "audit:view_schedule_run_history",
    "audit:access_error_logs_department",
    "system:configure_branding", "system:configure_email_templates_tenant", "system:manage_feature_flags_tenant"
]'::jsonb, true),

-- 3. PROGRAM_DIRECTOR - Department-level scheduling management
('PROGRAM_DIRECTOR', 'Program Director', 'Manage program schedules and residents', 'PROGRAM_DIRECTOR', true,
'[
    "tenant:view_own",
    "department:view_own", "department:update", "department:configure_rules_dept", "department:view_stats_own",
    "user:create_chief_resident", "user:create_coordinator", "user:view_department", "user:update_dept",
    "user:reset_password_dept", "user:assign_roles_dept_limited", "user:deactivate_delete_dept",
    "resident:create", "resident:view_all_dept", "resident:view_detail", "resident:update_all",
    "resident:update_limited", "resident:manage_pgy", "resident:manage_cohort", "resident:manage_track",
    "resident:bulk_import", "resident:view_assignment_history", "resident:deactivate",
    "resident:delete_soft", "resident:export",
    "rotation:create", "rotation:view_all_dept", "rotation:update", "rotation:update_capacity",
    "rotation:configure_rules", "rotation:set_pgy_eligibility", "rotation:configure_weekend",
    "rotation:manage_elective", "rotation:set_constraints", "rotation:view_capacity", "rotation:deactivate",
    "block:create", "block:view_all_dept", "block:update_dates", "block:define_params",
    "block:activate_deactivate", "block:configure_academic_year_dept", "block:view_current",
    "schedule:initiate", "schedule:configure_algorithm", "schedule:set_preference_weights",
    "schedule:set_fairness_weights", "schedule:define_constraint_priorities", "schedule:view_status",
    "validation:run_checks", "validation:review_violations", "validation:run_conflict_detection",
    "validation:view_reports",
    "publish:publish_schedule", "publish:send_notifications", "publish:set_publication_dates",
    "publish:view_published",
    "override:edit_assignments", "override:swap_assignments", "override:resolve_conflicts",
    "override:override_algorithm",
    "history:view_schedule", "history:compare_versions", "history:rollback", "history:view_run_history",
    "assignment:create_manual", "assignment:update", "assignment:delete", "assignment:swap",
    "assignment:bulk", "assignment:view_all_dept", "assignment:view_by_block", "assignment:view_by_resident",
    "assignment:view_by_rotation", "assignment:search_filter",
    "rule:configure_department", "rule:set_parameters_department", "rule:enable_disable_department",
    "rule:define_severity", "rule:view",
    "violation:view_dept", "violation:view_conflict_reports", "violation:view_status",
    "violation:resolve", "violation:mark_resolved", "violation:override", "violation:add_comment",
    "violation:auto_resolve", "violation:view_history",
    "preference:create", "preference:read", "preference:update", "preference:delete",
    "preference:view_individual", "preference:update_rankings_with_consent",
    "preference:configure_weights", "preference:manage_submission_periods", "preference:set_deadlines",
    "preference:view_stats", "preference:view_submission_status", "preference:send_reminders",
    "preference:export",
    "report:generate_department", "report:generate_master_grid", "report:generate_compliance",
    "report:generate_individual_summary", "report:generate_rotation_coverage_view_only",
    "report:generate_violation", "report:generate_fairness", "report:generate_custom",
    "report:view_department", "report:download", "report:schedule_automated",
    "report:configure_templates_department", "report:export_data",
    "audit:view_department", "audit:view_own_activity", "audit:view_user_activity_department",
    "audit:track_user_activity_department", "audit:monitor_scheduling_performance",
    "audit:view_schedule_run_history", "audit:access_error_logs_department"
]'::jsonb, true),

-- 4. CHIEF_RESIDENT - Department lead (Note: Uses independent RBAC system, this is for reference)
('CHIEF_RESIDENT', 'Chief Resident', 'Department-level lead with limited editing rights. Uses independent RBAC system.', 'CHIEF_RESIDENT', true,
'[
    "tenant:view_own",
    "department:view_own",
    "user:view_department",
    "resident:view_all_dept", "resident:view_detail", "resident:update_limited",
    "resident:view_assignment_history",
    "rotation:view_all_dept", "rotation:view_capacity",
    "block:view_all_dept", "block:view_current",
    "schedule:view_status", "schedule:view_published", "schedule:view_history",
    "validation:review_violations", "validation:view_reports",
    "publish:view_published",
    "override:suggest",
    "history:view_schedule",
    "assignment:view_all_dept", "assignment:view_by_block", "assignment:view_by_resident",
    "assignment:view_by_rotation", "assignment:search_filter", "assignment:request_changes",
    "rule:view",
    "violation:view_dept", "violation:view_conflict_reports", "violation:view_status",
    "violation:flag_for_review", "violation:add_comment",
    "preference:read", "preference:create", "preference:update", "preference:delete",
    "preference:view_all_aggregated", "preference:view_individual", "preference:view_stats",
    "preference:view_submission_status", "preference:export", "preference:send_reminders",
    "report:generate_basic_limited", "report:generate_individual_summary_basic",
    "report:view", "report:download",
    "audit:view_department_limited", "audit:view_own_activity"
]'::jsonb, true),

-- 5. COORDINATOR - Operations support
('COORDINATOR', 'Program Coordinator', 'Assist with resident data, preferences, and reporting', 'COORDINATOR', true,
'[
    "tenant:view_own",
    "department:view_own",
    "user:view_department",
    "resident:create", "resident:view_all_dept", "resident:view_detail", "resident:update_all",
    "resident:update_contact_info", "resident:manage_pgy", "resident:manage_cohort",
    "resident:manage_track", "resident:bulk_import", "resident:view_assignment_history",
    "resident:deactivate_with_approval",
    "rotation:view_all_dept", "rotation:view_capacity",
    "block:view_all_dept", "block:update_dates_with_approval", "block:view_current",
    "schedule:view_status",
    "validation:view_reports",
    "publish:view_published",
    "assignment:view_all_dept", "assignment:view_by_block", "assignment:view_by_resident",
    "assignment:view_by_rotation", "assignment:search_filter",
    "preference:create", "preference:read", "preference:update", "preference:delete",
    "preference:view_individual", "preference:submit_on_behalf", "preference:update_rankings",
    "preference:bulk_import", "preference:view_stats",
    "preference:view_submission_status", "preference:send_reminders", "preference:export",
    "report:generate_basic_limited", "report:view", "report:download",
    "audit:view_own_activity"
]'::jsonb, true),

-- 6. RESIDENT - Basic resident access
('RESIDENT', 'Resident', 'View own schedule and submit preferences', 'RESIDENT', true,
'[
    "tenant:view_own",
    "department:view_own",
    "resident:view_detail",
    "rotation:view_all_dept", "rotation:view_capacity",
    "block:view_all_dept", "block:view_current",
    "schedule:view_status", "schedule:view_published",
    "publish:view_published",
    "history:view_schedule",
    "assignment:view_by_resident",
    "preference:create", "preference:read", "preference:update", "preference:delete",
    "preference:view_individual",
    "report:generate_individual_summary_basic", "report:view", "report:download",
    "audit:view_own_activity"
]'::jsonb, true)

ON CONFLICT (role_code) DO UPDATE
SET 
    role_name = EXCLUDED.role_name,
    description = EXCLUDED.description,
    role_level = EXCLUDED.role_level,
    permissions = EXCLUDED.permissions,
    is_system_role = EXCLUDED.is_system_role,
    is_active = EXCLUDED.is_active,
    updated_at = CURRENT_TIMESTAMP;

-- Verify insertion/update was successful
DO $$
DECLARE
    inserted_count INTEGER;
BEGIN
    SELECT COUNT(*) INTO inserted_count
    FROM core.mst_roles
    WHERE is_system_role = true
        AND role_code IN ('PLATFORM_ADMIN', 'TENANT_ADMIN', 'PROGRAM_DIRECTOR', 'CHIEF_RESIDENT', 'COORDINATOR', 'RESIDENT');
    
    IF inserted_count = 0 THEN
        RAISE EXCEPTION 'ERROR: No roles were inserted! Check for errors above.';
    ELSIF inserted_count < 6 THEN
        RAISE WARNING 'WARNING: Only % roles found, expected 6. Some roles may be missing.', inserted_count;
    ELSE
        RAISE NOTICE 'SUCCESS: All 6 roles inserted/updated successfully';
    END IF;
END $$;

COMMIT;

-- Final verification query - Show all roles with permission counts
SELECT 
    role_code, 
    role_name, 
    role_level, 
    is_system_role,
    is_active,
    jsonb_array_length(permissions) as permission_count,
    created_at,
    updated_at
FROM core.mst_roles
WHERE is_system_role = true
    AND role_code IN ('PLATFORM_ADMIN', 'TENANT_ADMIN', 'PROGRAM_DIRECTOR', 'CHIEF_RESIDENT', 'COORDINATOR', 'RESIDENT')
ORDER BY 
    CASE role_level
        WHEN 'PLATFORM_ADMIN' THEN 1
        WHEN 'TENANT_ADMIN' THEN 2
        WHEN 'PROGRAM_DIRECTOR' THEN 3
        WHEN 'CHIEF_RESIDENT' THEN 4
        WHEN 'COORDINATOR' THEN 5
        WHEN 'RESIDENT' THEN 6
    END;

