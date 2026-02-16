"""
Data models and schemas for RBAC context
"""
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field


class UserContext(BaseModel):
    """User context extracted from JWT token"""
    user_id: int
    email: str
    username: str
    tenant_id: int
    tenant_name: Optional[str] = None
    department_ids: Optional[int] = None
    department_name: Optional[str] = None
    role: str  # role_code
    role_level: Optional[str] = None
    permissions: List[str] = Field(default_factory=list)
    auth_provider: str = "LOCAL"
    login_type: Optional[str] = None  # "TENANT_ADMIN", "CHIEF_ADMIN", or None for other roles
    
    class Config:
        from_attributes = True


class RBACContext(BaseModel):
    """Complete RBAC context for request authorization"""
    user: UserContext
    requested_tenant_id: Optional[int] = None
    requested_department_id: Optional[int] = None
    requested_user_id: Optional[int] = None  # For user management operations
    operation: Optional[str] = None  # create, update, delete, activate, etc.
    resource: Optional[str] = None  # user, department, etc.
    
    class Config:
        from_attributes = True
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for logging/debugging"""
        return {
            "user_id": self.user.user_id,
            "role": self.user.role,
            "tenant_id": self.user.tenant_id,
            "department_id": self.user.department_id,
            "requested_tenant_id": self.requested_tenant_id,
            "requested_department_id": self.requested_department_id,
            "requested_user_id": self.requested_user_id,
            "operation": self.operation,
            "resource": self.resource,
        }

