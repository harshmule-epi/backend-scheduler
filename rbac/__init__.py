"""
Reusable RBAC (Role-Based Access Control) Middleware/Dependency Service Layer

This module provides a comprehensive RBAC system that can be imported and used
across all microservices in the scheduling system.

Usage:
    from rbac.middleware import require_permission, require_role
    from rbac.schema import RBACContext
    
    @router.post("/users")
    async def create_user(
        rbac_context: RBACContext = Depends(require_permission("user:create")),
        db: Session = Depends(get_db)
    ):
        # User has permission to create users
        ...
"""

from rbac.schema import RBACContext, UserContext
from rbac.exceptions import (
    RBACError,
    PermissionDeniedError,
    RoleNotAllowedError,
    TenantAccessDeniedError,
    DepartmentAccessDeniedError,
    OperationNotAllowedError
)
from rbac.middleware import (
    get_rbac_context,
    require_permission,
    require_role,
    require_operation,
    require_tenant_access,
    require_department_access,
    extract_user_context_from_jwt,
)
from rbac.core import RBACService, RoleHierarchy, get_role_hierarchy

__all__ = [
    # Models
    "RBACContext",
    "UserContext",
    # Exceptions
    "RBACError",
    "PermissionDeniedError",
    "RoleNotAllowedError",
    "TenantAccessDeniedError",
    "DepartmentAccessDeniedError",
    "OperationNotAllowedError",
    # Middleware/Dependencies
    "get_rbac_context",
    "require_permission",
    "require_role",
    "require_operation",
    "require_tenant_access",
    "require_department_access",
    "extract_user_context_from_jwt",
    # Services
    "RBACService",
    "RoleHierarchy",
    "get_role_hierarchy",
]
