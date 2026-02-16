"""
RBAC Middleware - FastAPI Dependencies
"""
from .dependencies import (
    extract_user_context_from_jwt,
    get_rbac_context,
    require_permission,
    require_role,
    require_operation,
    require_tenant_access,
    require_department_access,
)

__all__ = [
    "extract_user_context_from_jwt",
    "get_rbac_context",
    "require_permission",
    "require_role",
    "require_operation",
    "require_tenant_access",
    "require_department_access",
]

