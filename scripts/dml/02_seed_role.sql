-- =====================================================
-- DML Script: Seed core.mst_roles
-- Role Data from Production Database
-- =====================================================

-- Insert roles for tenant_id = 1 (Montefiore)
-- Note: All roles have tenant_id = 1 as per the CSV data

-- 1. PLATFORM_ADMIN
INSERT INTO core.mst_roles (tenant_id, role_code, role_name, description, role_level, is_system_role, permissions, is_active, created_at, updated_at)
VALUES (
    1,
    'PLATFORM_ADMIN',
    'Platform Administrator',
    'Full system access across all tenants',
    'PLATFORM_ADMIN',
    true,
    '["all:*"]'::jsonb,
    true,
    '2025-12-12 11:32:12.385643'::timestamp,
    '2025-12-19 10:05:44.919146'::timestamp
)
ON CONFLICT (role_code) DO UPDATE SET
    role_name = EXCLUDED.role_name,
    description = EXCLUDED.description,
    role_level = EXCLUDED.role_level,
    permissions = EXCLUDED.permissions,
    updated_at = EXCLUDED.updated_at;

-- 2. TENANT_ADMIN
INSERT INTO core.mst_roles (tenant_id, role_code, role_name, description, role_level, is_system_role, permissions, is_active, created_at, updated_at)
VALUES (
    1,
    'TENANT_ADMIN',
    'Tenant Administrator',
    'Full access within tenant scope',
    'TENANT_ADMIN',
    true,
    '["tenant:view_own", "tenant:update", "tenant:manage_subscription", "tenant:view_stats_own", "department:create", "department:view_all_tenant", "department:view_own", "department:update", "department:delete", "department:configure_rules_hospital", "department:assign_program_director", "department:grant_cross_access", "department:view_stats_all", "user:create_program_director", "user:create_chief_resident", "user:create_coordinator", "user:view_tenant", "user:view_department", "user:update_tenant", "user:reset_password_tenant", "user:assign_roles_tenant", "user:manage_multi_department", "user:deactivate_delete_tenant", "resident:create_conditional", "resident:view_all_dept_with_permission", "resident:view_cross_dept", "resident:view_detail", "resident:update_all_bulk", "resident:view_assignment_history", "resident:deactivate_with_approval", "resident:export", "resident:transfer_cross_dept", "rotation:view_all_dept", "rotation:view_cross_dept", "rotation:update_conditional", "rotation:view_capacity", "rotation:cross_department_config", "block:view_all_dept", "block:view_cross_dept", "block:update_dates_hospital_wide", "block:configure_academic_year_hospital", "block:view_current", "schedule:view_status", "schedule:view_execution_cross_dept", "validation:review_violations_cross_dept", "validation:view_reports", "publish:view_published", "override:edit_assignments_with_approval", "override:swap_assignments_with_approval", "override:resolve_conflicts_cross_dept", "history:view_schedule", "history:view_run_history", "assignment:create_manual_with_approval", "assignment:update_with_approval", "assignment:delete_with_approval", "assignment:swap_with_approval", "assignment:view_all_dept_with_permission", "assignment:view_cross_dept_with_permission", "assignment:view_by_block", "assignment:view_by_resident", "assignment:view_by_rotation", "assignment:search_filter", "assignment:cross_department_coord_with_approval", "rule:configure_hospital", "rule:set_parameters_hospital", "rule:enable_disable_hospital", "rule:override_department_with_approval", "rule:view", "violation:view_dept", "violation:view_cross_dept", "violation:view_conflict_reports", "violation:view_status", "violation:view_history", "preference:create", "preference:read", "preference:update", "preference:delete", "preference:view_all_aggregated", "preference:view_individual", "preference:view_stats", "preference:view_submission_status", "preference:export", "preference:configure_weights", "preference:manage_submission_periods", "preference:set_deadlines", "preference:send_reminders", "preference:submit_on_behalf", "preference:update_rankings_with_consent", "report:generate_hospital", "report:generate_department_with_permission", "report:generate_compliance", "report:generate_individual_summary", "report:generate_rotation_coverage", "report:generate_violation", "report:generate_fairness", "report:generate_custom", "report:generate_comparative_cross_dept", "report:view_hospital", "report:download", "report:configure_templates_hospital", "report:export_data", "audit:view_hospital", "audit:view_department", "audit:view_own_activity", "audit:view_user_activity_hospital", "audit:track_user_activity_hospital", "audit:monitor_system_usage_tenant", "audit:view_schedule_run_history", "audit:access_error_logs_department", "system:configure_branding", "system:configure_email_templates_tenant", "system:manage_feature_flags_tenant"]'::jsonb,
    true,
    '2025-12-12 11:32:12.385643'::timestamp,
    '2025-12-18 17:56:11.180308'::timestamp
)
ON CONFLICT (role_code) DO UPDATE SET
    role_name = EXCLUDED.role_name,
    description = EXCLUDED.description,
    role_level = EXCLUDED.role_level,
    permissions = EXCLUDED.permissions,
    updated_at = EXCLUDED.updated_at;

-- 3. PROGRAM_DIRECTOR
INSERT INTO core.mst_roles (tenant_id, role_code, role_name, description, role_level, is_system_role, permissions, is_active, created_at, updated_at)
VALUES (
    1,
    'PROGRAM_DIRECTOR',
    'Program Director',
    'Manage program schedules and residents',
    'PROGRAM_DIRECTOR',
    true,
    '["tenant:view_own", "department:view_own", "department:update", "department:configure_rules_dept", "department:view_stats_own", "user:create_chief_resident", "user:create_coordinator", "user:view_department", "user:update_dept", "user:reset_password_dept", "user:assign_roles_dept_limited", "user:deactivate_delete_dept", "resident:create", "resident:view_all_dept", "resident:view_detail", "resident:update_all", "resident:update_limited", "resident:manage_pgy", "resident:manage_cohort", "resident:manage_track", "resident:bulk_import", "resident:view_assignment_history", "resident:deactivate", "resident:delete_soft", "resident:export", "rotation:create", "rotation:view_all_dept", "rotation:update", "rotation:update_capacity", "rotation:configure_rules", "rotation:set_pgy_eligibility", "rotation:configure_weekend", "rotation:manage_elective", "rotation:set_constraints", "rotation:view_capacity", "rotation:deactivate", "block:create", "block:view_all_dept", "block:update_dates", "block:define_params", "block:activate_deactivate", "block:configure_academic_year_dept", "block:view_current", "schedule:initiate", "schedule:configure_algorithm", "schedule:set_preference_weights", "schedule:set_fairness_weights", "schedule:define_constraint_priorities", "schedule:view_status", "validation:run_checks", "validation:review_violations", "validation:run_conflict_detection", "validation:view_reports", "publish:publish_schedule", "publish:send_notifications", "publish:set_publication_dates", "publish:view_published", "override:edit_assignments", "override:swap_assignments", "override:resolve_conflicts", "override:override_algorithm", "history:view_schedule", "history:compare_versions", "history:rollback", "history:view_run_history", "assignment:create_manual", "assignment:update", "assignment:delete", "assignment:swap", "assignment:bulk", "assignment:view_all_dept", "assignment:view_by_block", "assignment:view_by_resident", "assignment:view_by_rotation", "assignment:search_filter", "rule:configure_department", "rule:set_parameters_department", "rule:enable_disable_department", "rule:define_severity", "rule:view", "violation:view_dept", "violation:view_conflict_reports", "violation:view_status", "violation:resolve", "violation:mark_resolved", "violation:override", "violation:add_comment", "violation:auto_resolve", "violation:view_history", "preference:create", "preference:read", "preference:update", "preference:delete", "preference:view_individual", "preference:update_rankings_with_consent", "preference:configure_weights", "preference:manage_submission_periods", "preference:set_deadlines", "preference:view_stats", "preference:view_submission_status", "preference:send_reminders", "preference:export", "report:generate_department", "report:generate_master_grid", "report:generate_compliance", "report:generate_individual_summary", "report:generate_rotation_coverage_view_only", "report:generate_violation", "report:generate_fairness", "report:generate_custom", "report:view_department", "report:download", "report:schedule_automated", "report:configure_templates_department", "report:export_data", "audit:view_department", "audit:view_own_activity", "audit:view_user_activity_department", "audit:track_user_activity_department", "audit:monitor_scheduling_performance", "audit:view_schedule_run_history", "audit:access_error_logs_department"]'::jsonb,
    true,
    '2025-12-12 11:32:12.385643'::timestamp,
    '2025-12-18 17:56:11.180308'::timestamp
)
ON CONFLICT (role_code) DO UPDATE SET
    role_name = EXCLUDED.role_name,
    description = EXCLUDED.description,
    role_level = EXCLUDED.role_level,
    permissions = EXCLUDED.permissions,
    updated_at = EXCLUDED.updated_at;

-- 4. CHIEF_RESIDENT
INSERT INTO core.mst_roles (tenant_id, role_code, role_name, description, role_level, is_system_role, permissions, is_active, created_at, updated_at)
VALUES (
    1,
    'CHIEF_RESIDENT',
    'Chief Resident',
    'Department-level lead with limited editing rights. Uses independent RBAC system.',
    'CHIEF_RESIDENT',
    true,
    '["tenant:view_own", "department:view_own", "user:view_department", "resident:view_all_dept", "resident:view_detail", "resident:update_limited", "resident:view_assignment_history", "rotation:view_all_dept", "rotation:view_capacity", "block:view_all_dept", "block:view_current", "schedule:view_status", "schedule:view_published", "schedule:view_history", "validation:review_violations", "validation:view_reports", "publish:view_published", "override:suggest", "history:view_schedule", "assignment:view_all_dept", "assignment:view_by_block", "assignment:view_by_resident", "assignment:view_by_rotation", "assignment:search_filter", "assignment:request_changes", "rule:view", "violation:view_dept", "violation:view_conflict_reports", "violation:view_status", "violation:flag_for_review", "violation:add_comment", "preference:read", "preference:create", "preference:update", "preference:delete", "preference:view_all_aggregated", "preference:view_individual", "preference:view_stats", "preference:view_submission_status", "preference:export", "preference:send_reminders", "report:generate_basic_limited", "report:generate_individual_summary_basic", "report:view", "report:download", "audit:view_department_limited", "audit:view_own_activity"]'::jsonb,
    true,
    '2025-12-12 11:32:12.385643'::timestamp,
    '2025-12-18 17:56:11.180308'::timestamp
)
ON CONFLICT (role_code) DO UPDATE SET
    role_name = EXCLUDED.role_name,
    description = EXCLUDED.description,
    role_level = EXCLUDED.role_level,
    permissions = EXCLUDED.permissions,
    updated_at = EXCLUDED.updated_at;

-- 5. RESIDENT (Note: CSV shows role_code='RESIDENT' but role_name='Program Coordinator' and role_level='COORDINATOR')
INSERT INTO core.mst_roles (tenant_id, role_code, role_name, description, role_level, is_system_role, permissions, is_active, created_at, updated_at)
VALUES (
    1,
    'RESIDENT',
    'Program Coordinator',
    'Assist with resident data, preferences, and reporting',
    'COORDINATOR',
    true,
    '["tenant:view_own", "department:view_own", "user:view_department", "resident:create", "resident:view_all_dept", "resident:view_detail", "resident:update_all", "resident:update_contact_info", "resident:manage_pgy", "resident:manage_cohort", "resident:manage_track", "resident:bulk_import", "resident:view_assignment_history", "resident:deactivate_with_approval", "rotation:view_all_dept", "rotation:view_capacity", "block:view_all_dept", "block:update_dates_with_approval", "block:view_current", "schedule:view_status", "validation:view_reports", "publish:view_published", "assignment:view_all_dept", "assignment:view_by_block", "assignment:view_by_resident", "assignment:view_by_rotation", "assignment:search_filter", "preference:create", "preference:read", "preference:update", "preference:delete", "preference:view_individual", "preference:submit_on_behalf", "preference:update_rankings", "preference:bulk_import", "preference:view_stats", "preference:view_submission_status", "preference:send_reminders", "preference:export", "report:generate_basic_limited", "report:view", "report:download", "audit:view_own_activity"]'::jsonb,
    true,
    '2025-12-12 11:32:12.385643'::timestamp,
    '2025-12-18 17:56:11.180308'::timestamp
)
ON CONFLICT (role_code) DO UPDATE SET
    role_name = EXCLUDED.role_name,
    description = EXCLUDED.description,
    role_level = EXCLUDED.role_level,
    permissions = EXCLUDED.permissions,
    updated_at = EXCLUDED.updated_at;
