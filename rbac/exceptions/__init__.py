"""
RBAC Exceptions
"""
from .rbac_exceptions import (
    RBACError,
    PermissionDeniedError,
    RoleNotAllowedError,
    TenantAccessDeniedError,
    DepartmentAccessDeniedError,
    OperationNotAllowedError,
)

__all__ = [
    "RBACError",
    "PermissionDeniedError",
    "RoleNotAllowedError",
    "TenantAccessDeniedError",
    "DepartmentAccessDeniedError",
    "OperationNotAllowedError",
]

