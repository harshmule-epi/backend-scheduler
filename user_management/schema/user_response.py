"""
Response schemas for user management APIs
"""
from pydantic import BaseModel, EmailStr
from typing import Optional, List
from datetime import datetime


class UserResponse(BaseModel):
    """Response schema for user data"""
    id: int
    tenant_id: int
    username: str
    email: EmailStr
    first_name: str
    last_name: str
    phone: Optional[str]
    avatar: Optional[str]
    role_id: Optional[int]
    role_code: Optional[str]
    role_name: Optional[str]
    status: str
    department_ids: Optional[List[int]]
    auth_provider: str
    email_verified: bool
    two_factor_enabled: bool
    last_login: Optional[datetime]
    created_at: datetime
    updated_at: datetime
    created_by: Optional[int]
    updated_by: Optional[int]
    
    class Config:
        from_attributes = True
        json_schema_extra = {
            "example": {
                "id": 1,
                "tenant_id": 1,
                "username": "jdoe",
                "email": "jdoe@hospital.com",
                "first_name": "Jane",
                "last_name": "Doe",
                "phone": "+1234567890",
                "role_id": 3,
                "role_code": "PROGRAM_DIRECTOR",
                "role_name": "Program Director",
                "status": "ACTIVE",
                "department_ids": [1, 2, 3],
                "auth_provider": "LOCAL",
                "email_verified": False,
                "two_factor_enabled": False,
                "last_login": None,
                "created_at": "2024-01-01T00:00:00",
                "updated_at": "2024-01-01T00:00:00",
                "created_by": 1,
                "updated_by": None
            }
        }


class UserListResponse(BaseModel):
    """Response schema for paginated user list"""
    items: List[UserResponse]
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


class UserStatusResponse(BaseModel):
    """Response schema for user status operations"""
    id: int
    status: str
    message: str
    
    class Config:
        json_schema_extra = {
            "example": {
                "id": 1,
                "status": "ACTIVE",
                "message": "User activated successfully"
            }
        }


class UserAccessControlResponse(BaseModel):
    """Response schema for user access control"""
    id: int
    user_id: int
    tenant_id: int
    hospital_id: Optional[int]
    department_id: Optional[int]
    program_id: Optional[int]
    access_level: str
    permissions: List[str]
    is_primary: bool
    status: str
    granted_by: Optional[int]
    granted_at: datetime
    expires_at: Optional[datetime]
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True
        json_schema_extra = {
            "example": {
                "id": 1,
                "user_id": 1,
                "tenant_id": 1,
                "hospital_id": None,
                "department_id": 5,
                "program_id": None,
                "access_level": "DEPARTMENT",
                "permissions": ["schedule:view", "schedule:edit"],
                "is_primary": True,
                "status": "ACTIVE",
                "granted_by": 2,
                "granted_at": "2024-01-01T00:00:00",
                "expires_at": None,
                "created_at": "2024-01-01T00:00:00",
                "updated_at": "2024-01-01T00:00:00"
            }
        }


class UserAccessControlListResponse(BaseModel):
    """Response schema for list of access controls"""
    items: List[UserAccessControlResponse]
    total: int
    
    class Config:
        json_schema_extra = {
            "example": {
                "items": [],
                "total": 0
            }
        }


class PermissionCheckResponse(BaseModel):
    """Response schema for permission check"""
    user_id: int
    has_permission: bool
    permission: str
    access_level: Optional[str]
    message: str
    
    class Config:
        json_schema_extra = {
            "example": {
                "user_id": 1,
                "has_permission": True,
                "permission": "schedule:edit",
                "access_level": "DEPARTMENT",
                "message": "User has permission"
            }
        }


class UserProfileResponse(BaseModel):
    """Response schema for user profile"""
    id: int
    username: str
    email: EmailStr
    first_name: str
    last_name: str
    phone: Optional[str]
    avatar: Optional[str]
    role_code: Optional[str]
    role_name: Optional[str]
    status: str
    email_verified: bool
    two_factor_enabled: bool
    last_login: Optional[datetime]
    preferences: Optional[dict]
    settings: Optional[dict]
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True
        json_schema_extra = {
            "example": {
                "id": 1,
                "username": "jdoe",
                "email": "jdoe@hospital.com",
                "first_name": "Jane",
                "last_name": "Doe",
                "phone": "+1234567890",
                "role_code": "PROGRAM_DIRECTOR",
                "role_name": "Program Director",
                "status": "ACTIVE",
                "email_verified": False,
                "two_factor_enabled": False,
                "last_login": None,
                "preferences": {"theme": "dark"},
                "settings": {"email_notifications": True},
                "created_at": "2024-01-01T00:00:00",
                "updated_at": "2024-01-01T00:00:00"
            }
        }
