"""
RBAC Constants
"""
from .permissions import (
    ROLE_PLATFORM_ADMIN,
    ROLE_TENANT_ADMIN,
    ROLE_PROGRAM_DIRECTOR,
    ROLE_CHIEF_RESIDENT,
    ROLE_RESIDENT,
    is_admin_role,
    can_manage_admins,
    get_role_level,
    has_higher_or_equal_role,
    organize_permissions_by_action,
    compress_permissions,
    decompress_permissions,
)

__all__ = [
    "ROLE_PLATFORM_ADMIN",
    "ROLE_TENANT_ADMIN",
    "ROLE_PROGRAM_DIRECTOR",
    "ROLE_CHIEF_RESIDENT",
    "ROLE_RESIDENT",
    "is_admin_role",
    "can_manage_admins",
    "get_role_level",
    "has_higher_or_equal_role",
    "organize_permissions_by_action",
    "compress_permissions",
    "decompress_permissions",
]

