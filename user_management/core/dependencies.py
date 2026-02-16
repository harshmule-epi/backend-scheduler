"""
FastAPI dependencies for user management
"""
from typing import Optional
from fastapi import Depends, Path, Query
from sqlalchemy.orm import Session

from config.database import get_db
from rbac.middleware.dependencies import (
    extract_user_context_from_jwt,
    get_rbac_context,
    require_permission,
    require_operation,
)
from rbac.schema import UserContext, RBACContext
from rbac.constants.permissions import (
    PERMISSION_USER_CREATE,
    PERMISSION_USER_UPDATE,
    PERMISSION_USER_VIEW,
    PERMISSION_USER_ACTIVATE,
    PERMISSION_USER_DEACTIVATE,
    PERMISSION_USER_SOFT_DELETE,
)


def get_user_context() -> UserContext:
    """Get user context from JWT (dependency)"""
    return Depends(extract_user_context_from_jwt)


# Note: Path parameters should be extracted in route handlers, not in dependency functions
# The RBAC context is updated in the route handlers themselves

def require_user_create_permission():
    """Require user:create permission"""
    return Depends(require_permission(PERMISSION_USER_CREATE, "user"))


def require_user_update_permission():
    """Require user:update permission"""
    return Depends(require_permission(PERMISSION_USER_UPDATE, "user"))


def require_user_view_permission():
    """Require user:view permission"""
    return Depends(require_permission(PERMISSION_USER_VIEW, "user"))


def require_user_activate_permission():
    """Require user:activate permission"""
    return Depends(require_operation("activate", "user"))


def require_user_deactivate_permission():
    """Require user:deactivate permission"""
    return Depends(require_operation("deactivate", "user"))


def require_user_delete_permission():
    """Require user:soft_delete permission"""
    return Depends(require_operation("soft_delete", "user"))
