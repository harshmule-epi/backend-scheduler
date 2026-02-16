"""
Permission definitions and constants for RBAC system
Based on Access Control Matrix - Sheet3.csv
"""
import base64
import json
import zlib
from typing import Any

# =====================================================
# ROLE CODES (from Access Control Matrix)
# =====================================================
ROLE_PLATFORM_ADMIN = "PLATFORM_ADMIN"
ROLE_TENANT_ADMIN = "TENANT_ADMIN"
ROLE_PROGRAM_DIRECTOR = "PROGRAM_DIRECTOR"
ROLE_CHIEF_RESIDENT = "CHIEF_RESIDENT"
ROLE_RESIDENT = "RESIDENT"

# Legacy/alias role codes (for backward compatibility)
# DEPRECATED: ROLE_HOSPITAL_ADMIN removed - use ROLE_TENANT_ADMIN instead
ROLE_DEPARTMENT_ADMIN = "CHIEF_RESIDENT"  # Department Admin is equivalent to Chief Resident

# =====================================================
# PERMISSION STRINGS (format: resource:action)
# Organized by module from Access Control Matrix
# =====================================================

# TENANT MANAGEMENT
PERMISSION_TENANT_CREATE = "tenant:create"
PERMISSION_TENANT_VIEW_ALL = "tenant:view_all"
PERMISSION_TENANT_VIEW_OWN = "tenant:view_own"
PERMISSION_TENANT_UPDATE = "tenant:update"
PERMISSION_TENANT_DELETE_SUSPEND = "tenant:delete_suspend"
PERMISSION_TENANT_MANAGE_SUBSCRIPTION = "tenant:manage_subscription"
PERMISSION_TENANT_VIEW_STATS_ALL = "tenant:view_stats_all"
PERMISSION_TENANT_VIEW_STATS_OWN = "tenant:view_stats_own"
PERMISSION_TENANT_CROSS_TENANT_ANALYTICS = "tenant:cross_tenant_analytics"

# DEPARTMENT MANAGEMENT
PERMISSION_DEPARTMENT_CREATE = "department:create"
PERMISSION_DEPARTMENT_VIEW_ALL_TENANT = "department:view_all_tenant"
PERMISSION_DEPARTMENT_VIEW_OWN = "department:view_own"
PERMISSION_DEPARTMENT_UPDATE = "department:update"
PERMISSION_DEPARTMENT_DELETE = "department:delete"
PERMISSION_DEPARTMENT_CONFIGURE_RULES_HOSPITAL = "department:configure_rules_hospital"
PERMISSION_DEPARTMENT_CONFIGURE_RULES_DEPT = "department:configure_rules_dept"
PERMISSION_DEPARTMENT_ASSIGN_PROGRAM_DIRECTOR = "department:assign_program_director"
PERMISSION_DEPARTMENT_GRANT_CROSS_ACCESS = "department:grant_cross_access"
PERMISSION_DEPARTMENT_VIEW_STATS_ALL = "department:view_stats_all"
PERMISSION_DEPARTMENT_VIEW_STATS_OWN = "department:view_stats_own"

# USER MANAGEMENT
# Generic permission constants (for use in route decorators)
PERMISSION_USER_CREATE = "user:create"
PERMISSION_USER_UPDATE = "user:update"
PERMISSION_USER_VIEW = "user:view"
PERMISSION_USER_ACTIVATE = "user:activate"
PERMISSION_USER_DEACTIVATE = "user:deactivate"
PERMISSION_USER_SOFT_DELETE = "user:soft_delete"

PERMISSION_USER_PROFILE_VIEW = "user:profile_view"

# Specific permission constants (for granular access control)
PERMISSION_USER_CREATE_PLATFORM_ADMIN = "user:create_platform_admin"
PERMISSION_USER_CREATE_TENANT_ADMIN = "user:create_tenant_admin"
PERMISSION_USER_CREATE_PROGRAM_DIRECTOR = "user:create_program_director"
PERMISSION_USER_CREATE_CHIEF_RESIDENT = "user:create_chief_resident"
PERMISSION_USER_CREATE_RESIDENT = "user:create_resident"
PERMISSION_USER_VIEW_ALL_PLATFORM = "user:view_all_platform"
PERMISSION_USER_VIEW_TENANT = "user:view_tenant"
PERMISSION_USER_VIEW_DEPARTMENT = "user:view_department"
PERMISSION_USER_UPDATE_ALL = "user:update_all"
PERMISSION_USER_UPDATE_TENANT = "user:update_tenant"
PERMISSION_USER_UPDATE_DEPT = "user:update_dept"
PERMISSION_USER_RESET_PASSWORD_ANY = "user:reset_password_any"
PERMISSION_USER_RESET_PASSWORD_TENANT = "user:reset_password_tenant"
PERMISSION_USER_RESET_PASSWORD_DEPT = "user:reset_password_dept"
PERMISSION_USER_ASSIGN_ROLES = "user:assign_roles"
PERMISSION_USER_ASSIGN_ROLES_TENANT = "user:assign_roles_tenant"
PERMISSION_USER_ASSIGN_ROLES_DEPT_LIMITED = "user:assign_roles_dept_limited"
PERMISSION_USER_MANAGE_MULTI_DEPARTMENT = "user:manage_multi_department"
PERMISSION_USER_DEACTIVATE_DELETE_ALL = "user:deactivate_delete_all"
PERMISSION_USER_DEACTIVATE_DELETE_TENANT = "user:deactivate_delete_tenant"
PERMISSION_USER_DEACTIVATE_DELETE_DEPT = "user:deactivate_delete_dept"

# RESIDENT MANAGEMENT
PERMISSION_RESIDENT_CREATE = "resident:create"
PERMISSION_RESIDENT_CREATE_CONDITIONAL = "resident:create_conditional"
PERMISSION_RESIDENT_VIEW_ALL_DEPT = "resident:view_all_dept"
PERMISSION_RESIDENT_VIEW_ALL_DEPT_WITH_PERMISSION = "resident:view_all_dept_with_permission"
PERMISSION_RESIDENT_VIEW_CROSS_DEPT = "resident:view_cross_dept"
PERMISSION_RESIDENT_VIEW_DETAIL = "resident:view_detail"
PERMISSION_RESIDENT_UPDATE_ALL = "resident:update_all"
PERMISSION_RESIDENT_UPDATE_ALL_BULK = "resident:update_all_bulk"
PERMISSION_RESIDENT_UPDATE_LIMITED = "resident:update_limited"
PERMISSION_RESIDENT_UPDATE_EMAIL_PHONE = "resident:update_email_phone"
PERMISSION_RESIDENT_UPDATE_CONTACT_INFO = "resident:update_contact_info"
PERMISSION_RESIDENT_MANAGE_PGY = "resident:manage_pgy"
PERMISSION_RESIDENT_MANAGE_COHORT = "resident:manage_cohort"
PERMISSION_RESIDENT_MANAGE_TRACK = "resident:manage_track"
PERMISSION_RESIDENT_BULK_IMPORT = "resident:bulk_import"
PERMISSION_RESIDENT_VIEW_ASSIGNMENT_HISTORY = "resident:view_assignment_history"
PERMISSION_RESIDENT_DEACTIVATE = "resident:deactivate"
PERMISSION_RESIDENT_DEACTIVATE_WITH_APPROVAL = "resident:deactivate_with_approval"
PERMISSION_RESIDENT_DELETE_PERMANENT = "resident:delete_permanent"
PERMISSION_RESIDENT_DELETE_SOFT = "resident:delete_soft"
PERMISSION_RESIDENT_EXPORT = "resident:export"
PERMISSION_RESIDENT_TRANSFER_CROSS_DEPT = "resident:transfer_cross_dept"

# ROTATION MANAGEMENT
PERMISSION_ROTATION_CREATE = "rotation:create"
PERMISSION_ROTATION_VIEW_ALL_DEPT = "rotation:view_all_dept"
PERMISSION_ROTATION_VIEW_CROSS_DEPT = "rotation:view_cross_dept"
PERMISSION_ROTATION_UPDATE = "rotation:update"
PERMISSION_ROTATION_UPDATE_CONDITIONAL = "rotation:update_conditional"
PERMISSION_ROTATION_UPDATE_LIMITED = "rotation:update_limited"
PERMISSION_ROTATION_UPDATE_CAPACITY = "rotation:update_capacity"
PERMISSION_ROTATION_CONFIGURE_RULES = "rotation:configure_rules"
PERMISSION_ROTATION_SET_PGY_ELIGIBILITY = "rotation:set_pgy_eligibility"
PERMISSION_ROTATION_CONFIGURE_WEEKEND = "rotation:configure_weekend"
PERMISSION_ROTATION_MANAGE_ELECTIVE = "rotation:manage_elective"
PERMISSION_ROTATION_SET_CONSTRAINTS = "rotation:set_constraints"
PERMISSION_ROTATION_VIEW_CAPACITY = "rotation:view_capacity"
PERMISSION_ROTATION_DEACTIVATE = "rotation:deactivate"
PERMISSION_ROTATION_CROSS_DEPARTMENT_CONFIG = "rotation:cross_department_config"

# BLOCK MANAGEMENT
PERMISSION_BLOCK_CREATE = "block:create"
PERMISSION_BLOCK_VIEW_ALL_DEPT = "block:view_all_dept"
PERMISSION_BLOCK_VIEW_CROSS_DEPT = "block:view_cross_dept"
PERMISSION_BLOCK_UPDATE_DATES = "block:update_dates"
PERMISSION_BLOCK_UPDATE_DATES_HOSPITAL_WIDE = "block:update_dates_hospital_wide"
PERMISSION_BLOCK_UPDATE_DATES_WITH_APPROVAL = "block:update_dates_with_approval"
PERMISSION_BLOCK_DEFINE_PARAMS = "block:define_params"
PERMISSION_BLOCK_ACTIVATE_DEACTIVATE = "block:activate_deactivate"
PERMISSION_BLOCK_CONFIGURE_ACADEMIC_YEAR_HOSPITAL = "block:configure_academic_year_hospital"
PERMISSION_BLOCK_CONFIGURE_ACADEMIC_YEAR_DEPT = "block:configure_academic_year_dept"
PERMISSION_BLOCK_VIEW_CURRENT = "block:view_current"

# SCHEDULE GENERATION
PERMISSION_SCHEDULE_INITIATE = "schedule:initiate"
PERMISSION_SCHEDULE_CONFIGURE_ALGORITHM = "schedule:configure_algorithm"
PERMISSION_SCHEDULE_SET_PREFERENCE_WEIGHTS = "schedule:set_preference_weights"
PERMISSION_SCHEDULE_SET_FAIRNESS_WEIGHTS = "schedule:set_fairness_weights"
PERMISSION_SCHEDULE_DEFINE_CONSTRAINT_PRIORITIES = "schedule:define_constraint_priorities"
PERMISSION_SCHEDULE_VIEW_STATUS = "schedule:view_status"
PERMISSION_SCHEDULE_MONITOR_ENGINE = "schedule:monitor_engine"
PERMISSION_SCHEDULE_VIEW_EXECUTION_CROSS_DEPT = "schedule:view_execution_cross_dept"

# SCHEDULE VALIDATION
PERMISSION_VALIDATION_RUN_CHECKS = "validation:run_checks"
PERMISSION_VALIDATION_REVIEW_VIOLATIONS_VIEW = "validation:review_violations_view"
PERMISSION_VALIDATION_REVIEW_VIOLATIONS_CROSS_DEPT = "validation:review_violations_cross_dept"
PERMISSION_VALIDATION_REVIEW_VIOLATIONS = "validation:review_violations"
PERMISSION_VALIDATION_RUN_CONFLICT_DETECTION = "validation:run_conflict_detection"
PERMISSION_VALIDATION_VIEW_REPORTS = "validation:view_reports"

# SCHEDULE PUBLISHING
PERMISSION_PUBLISH_PUBLISH_SCHEDULE = "publish:publish_schedule"
PERMISSION_PUBLISH_SEND_NOTIFICATIONS = "publish:send_notifications"
PERMISSION_PUBLISH_SET_PUBLICATION_DATES = "publish:set_publication_dates"
PERMISSION_PUBLISH_VIEW_PUBLISHED = "publish:view_published"

# MANUAL SCHEDULE OVERRIDES
PERMISSION_OVERRIDE_EDIT_ASSIGNMENTS = "override:edit_assignments"
PERMISSION_OVERRIDE_EDIT_ASSIGNMENTS_WITH_APPROVAL = "override:edit_assignments_with_approval"
PERMISSION_OVERRIDE_SWAP_ASSIGNMENTS = "override:swap_assignments"
PERMISSION_OVERRIDE_SWAP_ASSIGNMENTS_WITH_APPROVAL = "override:swap_assignments_with_approval"
PERMISSION_OVERRIDE_SWAP_ASSIGNMENTS_REQUEST_ONLY = "override:swap_assignments_request_only"
PERMISSION_OVERRIDE_RESOLVE_CONFLICTS = "override:resolve_conflicts"
PERMISSION_OVERRIDE_RESOLVE_CONFLICTS_CROSS_DEPT = "override:resolve_conflicts_cross_dept"
PERMISSION_OVERRIDE_OVERRIDE_ALGORITHM = "override:override_algorithm"
PERMISSION_OVERRIDE_SUGGEST = "override:suggest"

# SCHEDULE HISTORY
PERMISSION_HISTORY_VIEW_SCHEDULE = "history:view_schedule"
PERMISSION_HISTORY_COMPARE_VERSIONS = "history:compare_versions"
PERMISSION_HISTORY_ROLLBACK = "history:rollback"
PERMISSION_HISTORY_VIEW_RUN_HISTORY = "history:view_run_history"

# ASSIGNMENT MANAGEMENT
PERMISSION_ASSIGNMENT_CREATE_MANUAL = "assignment:create_manual"
PERMISSION_ASSIGNMENT_CREATE_MANUAL_WITH_APPROVAL = "assignment:create_manual_with_approval"
PERMISSION_ASSIGNMENT_UPDATE = "assignment:update"
PERMISSION_ASSIGNMENT_UPDATE_WITH_APPROVAL = "assignment:update_with_approval"
PERMISSION_ASSIGNMENT_DELETE = "assignment:delete"
PERMISSION_ASSIGNMENT_DELETE_WITH_APPROVAL = "assignment:delete_with_approval"
PERMISSION_ASSIGNMENT_SWAP = "assignment:swap"
PERMISSION_ASSIGNMENT_SWAP_WITH_APPROVAL = "assignment:swap_with_approval"
PERMISSION_ASSIGNMENT_SWAP_REQUEST_ONLY = "assignment:swap_request_only"
PERMISSION_ASSIGNMENT_BULK = "assignment:bulk"
PERMISSION_ASSIGNMENT_VIEW_ALL_DEPT = "assignment:view_all_dept"
PERMISSION_ASSIGNMENT_VIEW_ALL_DEPT_WITH_PERMISSION = "assignment:view_all_dept_with_permission"
PERMISSION_ASSIGNMENT_VIEW_CROSS_DEPT = "assignment:view_cross_dept"
PERMISSION_ASSIGNMENT_VIEW_CROSS_DEPT_WITH_PERMISSION = "assignment:view_cross_dept_with_permission"
PERMISSION_ASSIGNMENT_VIEW_BY_BLOCK = "assignment:view_by_block"
PERMISSION_ASSIGNMENT_VIEW_BY_RESIDENT = "assignment:view_by_resident"
PERMISSION_ASSIGNMENT_VIEW_BY_ROTATION = "assignment:view_by_rotation"
PERMISSION_ASSIGNMENT_SEARCH_FILTER = "assignment:search_filter"
PERMISSION_ASSIGNMENT_REQUEST_CHANGES = "assignment:request_changes"
PERMISSION_ASSIGNMENT_CROSS_DEPARTMENT_COORD = "assignment:cross_department_coord"
PERMISSION_ASSIGNMENT_CROSS_DEPARTMENT_COORD_WITH_APPROVAL = "assignment:cross_department_coord_with_approval"

# ROLE MANAGEMENT
PERMISSION_ROLE_CREATE = "role:create"
PERMISSION_ROLE_UPDATE = "role:update"
PERMISSION_ROLE_VIEW = "role:view"
PERMISSION_ROLE_DELETE = "role:delete"
PERMISSION_ROLE_ASSIGN = "role:assign"

# RULE CONFIGURATION
PERMISSION_RULE_CONFIGURE_PLATFORM = "rule:configure_platform"
PERMISSION_RULE_CONFIGURE_HOSPITAL = "rule:configure_hospital"
PERMISSION_RULE_CONFIGURE_DEPARTMENT = "rule:configure_department"
PERMISSION_RULE_SET_PARAMETERS_PLATFORM = "rule:set_parameters_platform"
PERMISSION_RULE_SET_PARAMETERS_HOSPITAL = "rule:set_parameters_hospital"
PERMISSION_RULE_SET_PARAMETERS_DEPARTMENT = "rule:set_parameters_department"
PERMISSION_RULE_ENABLE_DISABLE_PLATFORM = "rule:enable_disable_platform"
PERMISSION_RULE_ENABLE_DISABLE_HOSPITAL = "rule:enable_disable_hospital"
PERMISSION_RULE_ENABLE_DISABLE_DEPARTMENT = "rule:enable_disable_department"
PERMISSION_RULE_DEFINE_SEVERITY = "rule:define_severity"
PERMISSION_RULE_OVERRIDE_DEPARTMENT = "rule:override_department"
PERMISSION_RULE_OVERRIDE_DEPARTMENT_WITH_APPROVAL = "rule:override_department_with_approval"
PERMISSION_RULE_VIEW = "rule:view"

# VIOLATION MANAGEMENT
PERMISSION_VIOLATION_VIEW_DEPT = "violation:view_dept"
PERMISSION_VIOLATION_VIEW_CROSS_DEPT = "violation:view_cross_dept"
PERMISSION_VIOLATION_VIEW_CONFLICT_REPORTS = "violation:view_conflict_reports"
PERMISSION_VIOLATION_VIEW_STATUS = "violation:view_status"
PERMISSION_VIOLATION_RESOLVE = "violation:resolve"
PERMISSION_VIOLATION_MARK_RESOLVED = "violation:mark_resolved"
PERMISSION_VIOLATION_OVERRIDE = "violation:override"
PERMISSION_VIOLATION_FLAG_FOR_REVIEW = "violation:flag_for_review"
PERMISSION_VIOLATION_ADD_COMMENT = "violation:add_comment"
PERMISSION_VIOLATION_AUTO_RESOLVE = "violation:auto_resolve"
PERMISSION_VIOLATION_VIEW_HISTORY = "violation:view_history"

# PREFERENCE MANAGEMENT
# Generic permission constants for preference CRUD
PERMISSION_PREFERENCE_CREATE = "preference:create"
PERMISSION_PREFERENCE_READ = "preference:read"
PERMISSION_PREFERENCE_UPDATE = "preference:update"
PERMISSION_PREFERENCE_DELETE = "preference:delete"

# Specific/advanced preference permissions
PERMISSION_PREFERENCE_VIEW_ALL_AGGREGATED = "preference:view_all_aggregated"
PERMISSION_PREFERENCE_VIEW_INDIVIDUAL = "preference:view_individual"
PERMISSION_PREFERENCE_SUBMIT_ON_BEHALF = "preference:submit_on_behalf"
PERMISSION_PREFERENCE_UPDATE_RANKINGS = "preference:update_rankings"
PERMISSION_PREFERENCE_UPDATE_RANKINGS_WITH_CONSENT = "preference:update_rankings_with_consent"
PERMISSION_PREFERENCE_BULK_IMPORT = "preference:bulk_import"
PERMISSION_PREFERENCE_CONFIGURE_WEIGHTS = "preference:configure_weights"
PERMISSION_PREFERENCE_MANAGE_SUBMISSION_PERIODS = "preference:manage_submission_periods"
PERMISSION_PREFERENCE_SET_DEADLINES = "preference:set_deadlines"
PERMISSION_PREFERENCE_VIEW_STATS = "preference:view_stats"
PERMISSION_PREFERENCE_VIEW_SUBMISSION_STATUS = "preference:view_submission_status"
PERMISSION_PREFERENCE_SEND_REMINDERS = "preference:send_reminders"
PERMISSION_PREFERENCE_EXPORT = "preference:export"

# REPORTING
PERMISSION_REPORT_GENERATE_PLATFORM = "report:generate_platform"
PERMISSION_REPORT_GENERATE_HOSPITAL = "report:generate_hospital"
PERMISSION_REPORT_GENERATE_DEPARTMENT = "report:generate_department"
PERMISSION_REPORT_GENERATE_DEPARTMENT_WITH_PERMISSION = "report:generate_department_with_permission"
PERMISSION_REPORT_GENERATE_MASTER_GRID = "report:generate_master_grid"
PERMISSION_REPORT_GENERATE_COMPLIANCE = "report:generate_compliance"
PERMISSION_REPORT_GENERATE_INDIVIDUAL_SUMMARY = "report:generate_individual_summary"
PERMISSION_REPORT_GENERATE_INDIVIDUAL_SUMMARY_BASIC = "report:generate_individual_summary_basic"
PERMISSION_REPORT_GENERATE_ROTATION_COVERAGE = "report:generate_rotation_coverage"
PERMISSION_REPORT_GENERATE_ROTATION_COVERAGE_VIEW_ONLY = "report:generate_rotation_coverage_view_only"
PERMISSION_REPORT_GENERATE_VIOLATION = "report:generate_violation"
PERMISSION_REPORT_GENERATE_FAIRNESS = "report:generate_fairness"
PERMISSION_REPORT_GENERATE_CUSTOM = "report:generate_custom"
PERMISSION_REPORT_GENERATE_COMPARATIVE = "report:generate_comparative"
PERMISSION_REPORT_GENERATE_COMPARATIVE_CROSS_DEPT = "report:generate_comparative_cross_dept"
PERMISSION_REPORT_GENERATE_BASIC = "report:generate_basic"
PERMISSION_REPORT_GENERATE_BASIC_LIMITED = "report:generate_basic_limited"
PERMISSION_REPORT_VIEW_ALL = "report:view_all"
PERMISSION_REPORT_VIEW_HOSPITAL = "report:view_hospital"
PERMISSION_REPORT_VIEW_DEPARTMENT = "report:view_department"
PERMISSION_REPORT_VIEW = "report:view"
PERMISSION_REPORT_DOWNLOAD = "report:download"
PERMISSION_REPORT_SCHEDULE_AUTOMATED = "report:schedule_automated"
PERMISSION_REPORT_CONFIGURE_TEMPLATES_HOSPITAL = "report:configure_templates_hospital"
PERMISSION_REPORT_CONFIGURE_TEMPLATES_DEPARTMENT = "report:configure_templates_department"
PERMISSION_REPORT_EXPORT_DATA = "report:export_data"

# AUDIT & MONITORING
PERMISSION_AUDIT_VIEW_PLATFORM = "audit:view_platform"
PERMISSION_AUDIT_VIEW_HOSPITAL = "audit:view_hospital"
PERMISSION_AUDIT_VIEW_DEPARTMENT = "audit:view_department"
PERMISSION_AUDIT_VIEW_DEPARTMENT_LIMITED = "audit:view_department_limited"
PERMISSION_AUDIT_VIEW_OWN_ACTIVITY = "audit:view_own_activity"
PERMISSION_AUDIT_VIEW_USER_ACTIVITY_ALL = "audit:view_user_activity_all"
PERMISSION_AUDIT_VIEW_USER_ACTIVITY_HOSPITAL = "audit:view_user_activity_hospital"
PERMISSION_AUDIT_VIEW_USER_ACTIVITY_DEPARTMENT = "audit:view_user_activity_department"
PERMISSION_AUDIT_TRACK_USER_ACTIVITY_ALL = "audit:track_user_activity_all"
PERMISSION_AUDIT_TRACK_USER_ACTIVITY_HOSPITAL = "audit:track_user_activity_hospital"
PERMISSION_AUDIT_TRACK_USER_ACTIVITY_DEPARTMENT = "audit:track_user_activity_department"
PERMISSION_AUDIT_MONITOR_SYSTEM_PERFORMANCE = "audit:monitor_system_performance"
PERMISSION_AUDIT_MONITOR_SYSTEM_USAGE_TENANT = "audit:monitor_system_usage_tenant"
PERMISSION_AUDIT_MONITOR_SCHEDULING_PERFORMANCE = "audit:monitor_scheduling_performance"
PERMISSION_AUDIT_VIEW_SCHEDULE_RUN_HISTORY = "audit:view_schedule_run_history"
PERMISSION_AUDIT_ACCESS_ERROR_LOGS_PLATFORM = "audit:access_error_logs_platform"
PERMISSION_AUDIT_ACCESS_ERROR_LOGS_DEPARTMENT = "audit:access_error_logs_department"
PERMISSION_AUDIT_ACCESS_DEBUGGING_INFO = "audit:access_debugging_info"

# SYSTEM CONFIGURATION
PERMISSION_SYSTEM_CONFIGURE_AWS = "system:configure_aws"
PERMISSION_SYSTEM_CONFIGURE_SECURITY_POLICIES = "system:configure_security_policies"
PERMISSION_SYSTEM_MANAGE_API_RATE_LIMITS = "system:manage_api_rate_limits"
PERMISSION_SYSTEM_CONFIGURE_BRANDING = "system:configure_branding"
PERMISSION_SYSTEM_CONFIGURE_EMAIL_TEMPLATES_PLATFORM = "system:configure_email_templates_platform"
PERMISSION_SYSTEM_CONFIGURE_EMAIL_TEMPLATES_TENANT = "system:configure_email_templates_tenant"
PERMISSION_SYSTEM_MANAGE_FEATURE_FLAGS_PLATFORM = "system:manage_feature_flags_platform"
PERMISSION_SYSTEM_MANAGE_FEATURE_FLAGS_TENANT = "system:manage_feature_flags_tenant"

# =====================================================
# OPERATION CONSTANTS (for operation permission checks)
# =====================================================
OPERATION_CREATE = "create"
OPERATION_UPDATE = "update"
OPERATION_DELETE = "delete"
OPERATION_ACTIVATE = "activate"
OPERATION_DEACTIVATE = "deactivate"
OPERATION_SOFT_DELETE = "soft_delete"

# =====================================================
# ROLE HIERARCHY LEVELS (higher = more privilege)
# =====================================================
ROLE_HIERARCHY_LEVELS = {
    ROLE_PLATFORM_ADMIN: 10,
    ROLE_TENANT_ADMIN: 9,
    ROLE_PROGRAM_DIRECTOR: 6,
    ROLE_CHIEF_RESIDENT: 4,
    ROLE_RESIDENT: 5,
}

# =====================================================
# DEFAULT PERMISSIONS PER ROLE
# All permissions must be fetched dynamically from database tables.
# No hard-coded permissions are allowed.
# =====================================================
ROLE_PERMISSIONS = {
    ROLE_PLATFORM_ADMIN: [],  # Load from database
    ROLE_TENANT_ADMIN: [],  # Load from database
    ROLE_PROGRAM_DIRECTOR: [],  # Load from database
    ROLE_CHIEF_RESIDENT: [],  # Load from Chief Resident permissions table (NOT from mst_roles)
    ROLE_RESIDENT: [],  # Load from database
}

# =====================================================
# HELPER FUNCTIONS
# =====================================================
def get_role_level(role_code: str) -> int:
    """Get hierarchy level of a role (higher = more privilege)"""
    return ROLE_HIERARCHY_LEVELS.get(role_code, 0)

def has_higher_or_equal_role(role1: str, role2: str) -> bool:
    """Check if role1 has higher or equal privilege than role2"""
    return get_role_level(role1) >= get_role_level(role2)

def is_admin_role(role_code: str) -> bool:
    """Check if a role is an admin role"""
    return role_code in [ROLE_PLATFORM_ADMIN, ROLE_TENANT_ADMIN]

def can_manage_admins(role_code: str) -> bool:
    """Check if a role can manage admin users"""
    return role_code == ROLE_PLATFORM_ADMIN

# ======================================================
# ADMIN ROLE LISTS (for role validation)
# =====================================================
# Roles that are considered admin roles
ADMIN_ROLES = [
    ROLE_PLATFORM_ADMIN,
    ROLE_TENANT_ADMIN,
]

# Roles that can manage other admin roles
ADMIN_MANAGEMENT_ROLES = [
    ROLE_PLATFORM_ADMIN,
]

# =====================================================
# PERMISSION ORGANIZATION
# =====================================================

def organize_permissions_by_action(permissions: list[str]) -> list[str]:
    """
    Organize permissions array by action type: read -> write -> create -> delete.
    
    Args:
        permissions: List of permission strings (format: resource:action)
        
    Returns:
        List of permissions sorted by action type (read, write, create, delete), then alphabetically
    """
    def get_action_priority(perm: str) -> int:
        """Get priority for sorting: lower number = higher priority"""
        if ":" not in perm:
            return 999  # Unknown format, put at end
        
        action = perm.split(":", 1)[1]
        
        # Check for action patterns - order: read -> write -> create -> delete
        if action == "read" or any(action.startswith(prefix) for prefix in ["view", "read", "get", "list", "see", "show", "display"]):
            return 1  # read permissions first
        elif action == "write" or any(action.startswith(prefix) for prefix in ["update", "edit", "modify", "set", "configure", "write", "change", "alter"]):
            return 2  # write permissions second
        elif action == "create" or any(action.startswith(prefix) for prefix in ["create", "add", "new", "insert", "register", "generate"]):
            return 3  # create permissions third
        elif action == "delete" or any(action.startswith(prefix) for prefix in ["delete", "remove", "deactivate", "soft_delete", "destroy"]):
            return 4  # delete permissions fourth
        else:
            return 5  # other permissions (manage, publish, download, etc.) last
    
    # Sort by priority, then alphabetically within same priority
    return sorted(permissions, key=lambda p: (get_action_priority(p), p))


def _normalize_permissions(permissions: list[str]) -> list[str]:
    """
    Deduplicate and order permissions so token payloads stay compact and predictable.
    Keeps only string entries and orders them read → write → create → delete.
    """
    if not permissions:
        return []

    unique_permissions = []
    seen = set()
    for perm in permissions:
        if not isinstance(perm, str):
            continue
        if perm in seen:
            continue
        seen.add(perm)
        unique_permissions.append(perm)

    return organize_permissions_by_action(unique_permissions)


def compress_permissions(permissions: list[str]) -> str:
    """
    Compress permission list for storage in JWT.

    Returns a URL-safe base64 string of the zlib-compressed JSON array.
    """
    ordered = _normalize_permissions(permissions)
    if not ordered:
        return ""

    json_bytes = json.dumps(ordered, separators=(",", ":")).encode("utf-8")
    compressed = zlib.compress(json_bytes)
    return base64.urlsafe_b64encode(compressed).decode("ascii")


def decompress_permissions(data: Any) -> list[str]:
    """
    Expand a compressed permission claim back into an ordered list.

    Accepts either the compressed string produced by compress_permissions
    or a raw list (for backward compatibility with existing tokens).
    """
    if data is None:
        return []

    if isinstance(data, list):
        return _normalize_permissions(data)

    if not isinstance(data, str) or data == "":
        return []

    try:
        raw_bytes = base64.urlsafe_b64decode(data.encode("ascii"))
        decompressed = zlib.decompress(raw_bytes)
        permissions = json.loads(decompressed.decode("utf-8"))
        if isinstance(permissions, list):
            return _normalize_permissions([p for p in permissions if isinstance(p, str)])
    except Exception:
        # On any decoding issue, default to empty to avoid trust in malformed tokens
        return []

    return []
