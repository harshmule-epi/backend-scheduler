"""
RBAC-specific exceptions
"""
from fastapi import HTTPException, status


class RBACError(Exception):
    """Base exception for RBAC errors"""
    pass


class PermissionDeniedError(HTTPException):
    """Raised when user lacks required permission"""
    
    def __init__(self, permission: str, detail: str = None):
        super().__init__(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=detail or f"Permission denied: {permission}"
        )
        self.permission = permission


class RoleNotAllowedError(HTTPException):
    """Raised when user's role is not allowed for the operation"""
    
    def __init__(self, role: str, allowed_roles: list = None, detail: str = None):
        roles_str = ", ".join(allowed_roles) if allowed_roles else "required roles"
        super().__init__(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=detail or f"Role '{role}' is not allowed. Required: {roles_str}"
        )
        self.role = role
        self.allowed_roles = allowed_roles


class TenantAccessDeniedError(HTTPException):
    """Raised when user tries to access a different tenant"""
    
    def __init__(self, user_tenant_id: int, requested_tenant_id: int, detail: str = None):
        super().__init__(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=detail or f"Access denied: Cannot access tenant {requested_tenant_id}. Your tenant: {user_tenant_id}"
        )
        self.user_tenant_id = user_tenant_id
        self.requested_tenant_id = requested_tenant_id


class DepartmentAccessDeniedError(HTTPException):
    """Raised when user tries to access a different department"""
    
    def __init__(self, user_dept_id: int = None, requested_dept_id: int = None, detail: str = None):
        super().__init__(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=detail or f"Access denied: Cannot access department {requested_dept_id}"
        )
        self.user_dept_id = user_dept_id
        self.requested_dept_id = requested_dept_id


class OperationNotAllowedError(HTTPException):
    """Raised when user tries to perform an operation they're not allowed to"""
    
    def __init__(self, operation: str, detail: str = None):
        super().__init__(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=detail or f"Operation not allowed: {operation}"
        )
        self.operation = operation

