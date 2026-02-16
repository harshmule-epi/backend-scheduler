"""
Custom exceptions for user management service
"""
from typing import Optional
from fastapi import HTTPException, status


class UserManagementError(HTTPException):
    """Base exception for user management errors"""
    pass


class UserNotFoundError(UserManagementError):
    """User not found exception"""
    def __init__(self, user_id: int):
        super().__init__(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"User with ID {user_id} not found"
        )


class UserAlreadyExistsError(UserManagementError):
    """User already exists exception"""
    def __init__(self, field: str, value: str):
        super().__init__(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"User with {field} '{value}' already exists"
        )


class InitialAdminExistsError(UserManagementError):
    """Initial admin already exists for tenant"""
    def __init__(self, tenant_id: int):
        super().__init__(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Initial admin user already exists for tenant {tenant_id}"
        )


class InvalidRoleError(UserManagementError):
    """Invalid role assignment exception"""
    def __init__(self, role_code: str, reason: str = ""):
        detail = f"Invalid role '{role_code}'"
        if reason:
            detail += f": {reason}"
        super().__init__(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=detail
        )


class RoleHierarchyError(UserManagementError):
    """Role hierarchy violation exception"""
    def __init__(self, manager_role: str, target_role: str, detail: Optional[str] = None):
        if detail:
            error_detail = detail
        else:
            error_detail = f"Role '{manager_role}' cannot manage users with role '{target_role}'"
        super().__init__(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=error_detail
        )


class TenantMismatchError(UserManagementError):
    """Tenant mismatch exception"""
    def __init__(self, user_tenant_id: int, requested_tenant_id: int):
        super().__init__(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"User belongs to tenant {user_tenant_id}, but requested tenant is {requested_tenant_id}"
        )


class DepartmentAccessError(UserManagementError):
    """Department access denied exception"""
    def __init__(self, user_dept_id: int, requested_dept_id: int):
        super().__init__(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"User department {user_dept_id} cannot access department {requested_dept_id}"
        )


class UserStatusError(UserManagementError):
    """User status operation error"""
    def __init__(self, message: str):
        super().__init__(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=message
        )

