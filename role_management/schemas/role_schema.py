"""
Pydantic schemas for Role Management
"""
from typing import Optional, List
from datetime import datetime
from pydantic import BaseModel, Field, field_validator


class RoleCreate(BaseModel):
    """Schema for creating a new role"""
    role_code: str = Field(..., description="Unique role code (e.g., 'CUSTOM_ROLE')", max_length=30)
    role_name: str = Field(..., description="Human-readable role name", max_length=100)
    description: Optional[str] = Field(None, description="Role description")
    role_level: Optional[str] = Field(
        None,
        description="Role level (PLATFORM_ADMIN, TENANT_ADMIN, etc.)"
    )
    permissions: List[str] = Field(default_factory=list, description="List of permissions for this role")
    is_system_role: bool = Field(default=False, description="Whether this is a system role")

    @field_validator("role_code")
    @classmethod
    def validate_role_code(cls, v: str) -> str:
        """Validate role code format"""
        if not v or not v.strip():
            raise ValueError("role_code cannot be empty")
        # Convert to uppercase and replace spaces with underscores
        v = v.strip().upper().replace(" ", "_")
        if not v.replace("_", "").isalnum():
            raise ValueError("role_code must contain only alphanumeric characters and underscores")
        return v

    @field_validator("role_level")
    @classmethod
    def validate_role_level(cls, v: Optional[str]) -> Optional[str]:
        """Validate role level"""
        if v is None:
            return v
        allowed_levels = [
            "PLATFORM_ADMIN", "TENANT_ADMIN", "DEPARTMENT_ADMIN",
            "PROGRAM_DIRECTOR", "RESIDENT", "FACULTY", "VIEWER"
        ]
        if v.upper() not in allowed_levels:
            raise ValueError(f"role_level must be one of: {', '.join(allowed_levels)}")
        return v.upper()

    class Config:
        json_schema_extra = {
            "example": {
                "role_code": "CUSTOM_ROLE",
                "role_name": "Custom Role",
                "description": "A custom role for specific permissions",
                "role_level": "DEPARTMENT_ADMIN",
                "permissions": ["resident:read", "resident:update"],
                "is_system_role": False
            }
        }


class RoleUpdate(BaseModel):
    """Schema for updating a role"""
    role_name: Optional[str] = Field(None, description="Human-readable role name", max_length=100)
    description: Optional[str] = Field(None, description="Role description")
    role_level: Optional[str] = Field(
        None,
        description="Role level (PLATFORM_ADMIN, TENANT_ADMIN, etc.)"
    )
    permissions: Optional[List[str]] = Field(None, description="List of permissions for this role")
    is_system_role: Optional[bool] = Field(None, description="Whether this is a system role")

    @field_validator("role_level")
    @classmethod
    def validate_role_level(cls, v: Optional[str]) -> Optional[str]:
        """Validate role level"""
        if v is None:
            return v
        allowed_levels = [
            "PLATFORM_ADMIN", "TENANT_ADMIN", "DEPARTMENT_ADMIN",
            "PROGRAM_DIRECTOR", "RESIDENT", "FACULTY", "VIEWER"
        ]
        if v.upper() not in allowed_levels:
            raise ValueError(f"role_level must be one of: {', '.join(allowed_levels)}")
        return v.upper()

    class Config:
        json_schema_extra = {
            "example": {
                "role_name": "Updated Custom Role",
                "description": "Updated description",
                "permissions": ["resident:read", "resident:update", "resident:create"]
            }
        }


class RoleResponse(BaseModel):
    """Schema for role response"""
    id: int
    role_code: str
    role_name: str
    description: Optional[str]
    role_level: Optional[str]
    permissions: List[str]
    is_system_role: bool
    is_active: bool
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True
        json_schema_extra = {
            "example": {
                "id": 1,
                "role_code": "CUSTOM_ROLE",
                "role_name": "Custom Role",
                "description": "A custom role",
                "role_level": "DEPARTMENT_ADMIN",
                "permissions": ["resident:read", "resident:update"],
                "is_system_role": False,
                "is_active": True,
                "created_at": "2025-01-15T10:30:00Z",
                "updated_at": "2025-01-15T10:30:00Z"
            }
        }


class RoleFilterParams(BaseModel):
    """Schema for role filtering parameters"""
    status: Optional[str] = Field(None, description="Filter by status (ACTIVE/INACTIVE)")
    role_level: Optional[str] = Field(None, description="Filter by role level")
    is_system_role: Optional[bool] = Field(None, description="Filter by system role flag")
    search: Optional[str] = Field(None, description="Search term (role_code or role_name)")


class RoleListResponse(BaseModel):
    """Schema for paginated role list response"""
    items: List[RoleResponse]
    total: int
    page: int
    page_size: int
    total_pages: int

    class Config:
        json_schema_extra = {
            "example": {
                "items": [],
                "total": 0,
                "page": 1,
                "page_size": 10,
                "total_pages": 0
            }
        }


class UserRoleAssignRequest(BaseModel):
    """Schema for assigning a role to a user"""
    role_id: int = Field(..., description="Role ID to assign to the user")

    class Config:
        json_schema_extra = {
            "example": {
                "role_id": 1
            }
        }


class UserRoleResponse(BaseModel):
    """Schema for user role assignment response"""
    user_id: int
    role_id: int
    role_code: str
    role_name: str
    assigned_at: datetime

    class Config:
        from_attributes = True
        json_schema_extra = {
            "example": {
                "user_id": 1,
                "role_id": 1,
                "role_code": "CUSTOM_ROLE",
                "role_name": "Custom Role",
                "assigned_at": "2025-01-15T10:30:00Z"
            }
        }


class UserRoleListResponse(BaseModel):
    """Schema for user role list response"""
    user_id: int
    roles: List[UserRoleResponse]

    class Config:
        json_schema_extra = {
            "example": {
                "user_id": 1,
                "roles": []
            }
        }

