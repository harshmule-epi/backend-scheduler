"""
Request schemas for user management APIs
"""
from pydantic import BaseModel, EmailStr, Field, validator
from typing import Optional, List
from datetime import datetime


class InitialAdminRegisterRequest(BaseModel):
    """Request schema for initial admin registration"""
    tenant_id: int = Field(..., description="Tenant ID for the admin user")
    username: str = Field(..., min_length=3, max_length=50, description="Username")
    email: EmailStr = Field(..., description="Email address")
    password: str = Field(..., min_length=8, description="Password (min 8 characters)")
    first_name: str = Field(..., min_length=1, max_length=50, description="First name")
    last_name: str = Field(..., min_length=1, max_length=50, description="Last name")
    phone: Optional[str] = Field(None, max_length=20, description="Phone number")
    avatar: Optional[str] = Field(None, description="Base64-encoded profile image")
    role_code: str = Field(..., description="Role code (e.g., TENANT_ADMIN, CHIEF_RESIDENT, RESIDENT)")
    
    class Config:
        json_schema_extra = {
            "example": {
                "tenant_id": 1,
                "username": "admin",
                "email": "admin@hospital.com",
                "password": "SecurePass123!",
                "first_name": "John",
                "last_name": "Doe",
                "phone": "+1234567890",
                "role_code":"TENANT_ADMIN"
            }
        }


class UserCreateRequest(BaseModel):
    """Request schema for creating a user (unified registration)"""
    username: str = Field(..., min_length=3, max_length=50, description="Username")
    email: EmailStr = Field(..., description="Email address")
    password: str = Field(..., min_length=8, description="Password (min 8 characters)")
    first_name: str = Field(..., min_length=1, max_length=50, description="First name")
    last_name: str = Field(..., min_length=1, max_length=50, description="Last name")
    phone: Optional[str] = Field(None, max_length=20, description="Phone number")
    avatar: Optional[str] = Field(None, description="Base64-encoded profile image")
    role_code: str = Field(..., description="Role code (e.g., TENANT_ADMIN, CHIEF_RESIDENT, RESIDENT)")
    department_ids: Optional[List[int]] = Field(None, description="Department IDs as list (required for CHIEF_RESIDENT, e.g., [1, 2, 3])")
    tenant_id: Optional[int] = Field(None, description="Tenant ID (defaults to requester's tenant)")
    # Resident-specific fields
    pgy_level: Optional[int] = Field(None, ge=1, le=7, description="PGY level (1-7, required for RESIDENT role)")
    cohort: Optional[str] = Field(None, description="Cohort (A, B, C, or D, for RESIDENT role)")
    track: Optional[str] = Field(None, max_length=50, description="Track (for RESIDENT role)")
    
    @validator("role_code")
    def validate_role_code(cls, v):
        allowed_roles = [
            "PLATFORM_ADMIN",
            "TENANT_ADMIN",
            "CHIEF_RESIDENT",
            "PROGRAM_DIRECTOR",
            "RESIDENT"
        ]
        if v not in allowed_roles:
            raise ValueError(
                f"Role must be one of: {', '.join(allowed_roles)}. "
                "Note: CHIEF_RESIDENT is managed separately and cannot be created as a user."
            )
        return v
    
    @validator("cohort")
    def validate_cohort(cls, v):
        """Validate cohort is A, B, C, or D if provided"""
        if v is not None and v.upper() not in ["A", "B", "C", "D"]:
            raise ValueError("cohort must be one of: A, B, C, D")
        return v.upper() if v else None
    
    @validator("pgy_level")
    def validate_pgy_level_for_resident(cls, v, values):
        """Validate pgy_level is provided for RESIDENT role"""
        if values.get("role_code") == "RESIDENT" and v is None:
            raise ValueError("pgy_level is required for RESIDENT role")
        return v
    
    @validator("department_ids")
    def validate_department_for_resident(cls, v, values):
        """Validate department_ids is provided for RESIDENT role"""
        if values.get("role_code") == "RESIDENT" and v is None:
            raise ValueError("department_ids is required for RESIDENT role")
        return v
    
    class Config:
        json_schema_extra = {
            "example": {
                "username": "jdoe",
                "email": "jdoe@hospital.com",
                "password": "SecurePass123!",
                "first_name": "Jane",
                "last_name": "Doe",
                "phone": "+1234567890",
                "role_code": "RESIDENT",
                "department_id": 1,
                "pgy_level": 1,
                "cohort": "A",
                "track": "Categorical"
            }
        }


class UserUpdateRequest(BaseModel):
    """Request schema for full user update"""
    username: Optional[str] = Field(None, min_length=3, max_length=50, description="Username")
    email: Optional[EmailStr] = Field(None, description="Email address")
    first_name: Optional[str] = Field(None, min_length=1, max_length=50, description="First name")
    last_name: Optional[str] = Field(None, min_length=1, max_length=50, description="Last name")
    phone: Optional[str] = Field(None, max_length=20, description="Phone number")
    avatar: Optional[str] = Field(None, description="Base64-encoded profile image")
    role_code: Optional[str] = Field(None, description="Role code")
    department_ids: Optional[List[int]] = Field(None, description="Department IDs (list)")
    
    @validator("role_code")
    def validate_role_code(cls, v):
        if v is None:
            return v
        allowed_roles = [
            "PLATFORM_ADMIN",
            "TENANT_ADMIN",
            "PROGRAM_DIRECTOR",
            "CHIEF_RESIDENT",
            "RESIDENT",
            "FACULTY",
            "VIEWER"
        ]
        if v not in allowed_roles:
            raise ValueError(f"Role must be one of: {', '.join(allowed_roles)}")
        return v
    
    class Config:
        json_schema_extra = {
            "example": {
                "username": "jdoe_updated",
                "email": "jdoe.updated@hospital.com",
                "first_name": "Jane",
                "last_name": "Smith",
                "phone": "+1234567890",
                "role_code": "RESIDENT",
                "department_ids": [1, 2]
            }
        }


class UserPatchRequest(BaseModel):
    """Request schema for partial user update"""
    username: Optional[str] = Field(None, min_length=3, max_length=50)
    email: Optional[EmailStr] = None
    first_name: Optional[str] = Field(None, min_length=1, max_length=50)
    last_name: Optional[str] = Field(None, min_length=1, max_length=50)
    phone: Optional[str] = Field(None, max_length=20)
    avatar: Optional[str] = Field(None, description="Base64-encoded profile image")
    role_code: Optional[str] = None
    department_id: Optional[int] = None
    
    @validator("role_code")
    def validate_role_code(cls, v):
        if v is None:
            return v
        allowed_roles = [
            "PLATFORM_ADMIN",
            "TENANT_ADMIN",
            "PROGRAM_DIRECTOR",
            "CHIEF_RESIDENT",
            "RESIDENT",
            "RESIDENT",
            "FACULTY",
            "VIEWER"
        ]
        if v not in allowed_roles:
            raise ValueError(f"Role must be one of: {', '.join(allowed_roles)}")
        return v


class UserListQueryParams(BaseModel):
    """Query parameters for listing users"""
    page: int = Field(1, ge=1, description="Page number")
    page_size: int = Field(10, ge=1, le=100, description="Items per page")
    status: Optional[str] = Field(None, description="Filter by status (ACTIVE, INACTIVE, SUSPENDED, DELETED)")
    role_code: Optional[str] = Field(None, description="Filter by role code")
    department_id: Optional[int] = Field(None, description="Filter by department ID")
    search: Optional[str] = Field(None, description="Search term (username, email, first_name, last_name)")
    tenant_id: Optional[int] = Field(None, description="Filter by tenant ID (defaults to requester's tenant)")


class GrantAccessRequest(BaseModel):
    """Request schema for granting user access"""
    access_level: str = Field(..., description="Access level (PLATFORM, TENANT, HOSPITAL, DEPARTMENT, PROGRAM)")
    tenant_id: Optional[int] = Field(None, description="Tenant ID (required for TENANT, HOSPITAL, DEPARTMENT, PROGRAM)")
    hospital_id: Optional[int] = Field(None, description="Hospital ID (required for HOSPITAL, DEPARTMENT, PROGRAM)")
    department_id: Optional[int] = Field(None, description="Department ID (required for DEPARTMENT, PROGRAM)")
    program_id: Optional[int] = Field(None, description="Program ID (required for PROGRAM)")
    permissions: Optional[List[str]] = Field(default=[], description="Custom permissions (JSON array)")
    is_primary: bool = Field(False, description="Whether this is the primary access")
    expires_at: Optional[datetime] = Field(None, description="Access expiration date (optional)")
    
    @validator("access_level")
    def validate_access_level(cls, v):
        allowed_levels = ["PLATFORM", "TENANT", "HOSPITAL", "DEPARTMENT", "PROGRAM"]
        if v not in allowed_levels:
            raise ValueError(f"Access level must be one of: {', '.join(allowed_levels)}")
        return v
    
    class Config:
        json_schema_extra = {
            "example": {
                "access_level": "DEPARTMENT",
                "tenant_id": 1,
                "department_id": 5,
                "permissions": ["schedule:view", "schedule:edit"],
                "is_primary": True
            }
        }


class RevokeAccessRequest(BaseModel):
    """Request schema for revoking user access"""
    access_id: Optional[int] = Field(None, description="Specific access control ID to revoke")
    user_id: Optional[int] = Field(None, description="User ID (if revoking all access for user)")
    access_level: Optional[str] = Field(None, description="Access level to revoke")
    reason: Optional[str] = Field(None, max_length=500, description="Reason for revocation")
    
    class Config:
        json_schema_extra = {
            "example": {
                "access_id": 1,
                "reason": "User transferred to different department"
            }
        }


class UserProfileUpdateRequest(BaseModel):
    """Request schema for updating user profile"""
    first_name: Optional[str] = Field(None, min_length=1, max_length=50, description="First name")
    last_name: Optional[str] = Field(None, min_length=1, max_length=50, description="Last name")
    phone: Optional[str] = Field(None, max_length=20, description="Phone number")
    email: Optional[EmailStr] = Field(None, description="Email address")
    avatar: Optional[str] = Field(None, description="Base64-encoded profile image")
    
    class Config:
        json_schema_extra = {
            "example": {
                "first_name": "Jane",
                "last_name": "Smith",
                "phone": "+1234567890",
                "email": "jane.smith@hospital.com"
            }
        }


class UserPreferencesRequest(BaseModel):
    """Request schema for updating user preferences"""
    preferences: dict = Field(..., description="User preferences (JSON object)")
    
    class Config:
        json_schema_extra = {
            "example": {
                "preferences": {
                    "theme": "dark",
                    "language": "en",
                    "notifications": {
                        "email": True,
                        "sms": False,
                        "push": True
                    },
                    "timezone": "America/New_York"
                }
            }
        }


class UserSettingsRequest(BaseModel):
    """Request schema for updating user settings"""
    settings: dict = Field(..., description="User settings (JSON object)")
    
    class Config:
        json_schema_extra = {
            "example": {
                "settings": {
                    "two_factor_enabled": True,
                    "email_notifications": True,
                    "session_timeout": 60
                }
            }
        }


class ChiefResidentRegisterRequest(BaseModel):
    """Request schema for registering a chief resident (public endpoint)"""
    tenant_id: int = Field(..., description="Tenant ID")
    username: str = Field(..., min_length=3, max_length=50, description="Username")
    email: EmailStr = Field(..., description="Email address (unique per tenant)")
    password: str = Field(..., min_length=8, description="Password (min 8 characters)")
    first_name: str = Field(..., min_length=1, max_length=50, description="First name")
    last_name: str = Field(..., min_length=1, max_length=50, description="Last name")
    phone: Optional[str] = Field(None, max_length=20, description="Phone number")
    department_id: int = Field(..., description="Department ID")
    assigned_from: datetime = Field(..., description="Assignment start date")
    assigned_to: Optional[datetime] = Field(None, description="Assignment end date (optional)")
    remarks: Optional[str] = Field(None, description="Additional remarks")
    
    @validator("assigned_to")
    def validate_assigned_dates(cls, v: Optional[datetime], values: dict) -> Optional[datetime]:
        """Validate assigned_to is after assigned_from"""
        if v is not None and "assigned_from" in values:
            if v < values["assigned_from"]:
                raise ValueError("assigned_to must be after or equal to assigned_from")
        return v
    
    class Config:
        json_schema_extra = {
            "example": {
                "tenant_id": 1,
                "username": "chief_resident1",
                "email": "chief.resident@hospital.com",
                "password": "SecurePass123!",
                "first_name": "Jane",
                "last_name": "Smith",
                "phone": "+1234567890",
                "department_id": 1,
                "assigned_from": "2025-01-01T00:00:00Z",
                "assigned_to": "2025-12-31T23:59:59Z",
                "remarks": "Chief Resident for Internal Medicine"
            }
        }


class RegistrationRequest(BaseModel):
    """Unified public registration request.

    Supports tenant admin and chief resident registration via a single API.
    Public registration does not allow arbitrary roles; only `TENANT_ADMIN`
    and `CHIEF_RESIDENT` are permitted here. Other roles must use
    authenticated user creation APIs.
    """
    role_code: str = Field(..., description="Role code to register (TENANT_ADMIN or CHIEF_RESIDENT)")
    tenant_id: int = Field(..., description="Tenant ID")
    username: str = Field(..., min_length=3, max_length=50, description="Username")
    email: EmailStr = Field(..., description="Email address")
    password: str = Field(..., min_length=8, description="Password (min 8 characters)")
    first_name: str = Field(..., min_length=1, max_length=50, description="First name")
    last_name: str = Field(..., min_length=1, max_length=50, description="Last name")
    phone: Optional[str] = Field(None, max_length=20, description="Phone number")
    avatar: Optional[str] = Field(None, description="Base64-encoded profile image")

    # Chief resident specific fields (required when role_code == CHIEF_RESIDENT)
    department_ids: Optional[List[int]] = Field(None, description="Department IDs as list (required for CHIEF_RESIDENT, e.g., [1, 2, 3])")
    assigned_from: Optional[datetime] = Field(None, description="Assignment start date (CHIEF_RESIDENT)")
    assigned_to: Optional[datetime] = Field(None, description="Assignment end date (CHIEF_RESIDENT)")
    remarks: Optional[str] = Field(None, description="Remarks (CHIEF_RESIDENT)")

    @validator("role_code")
    def validate_role_code(cls, v):
        allowed = ["TENANT_ADMIN", "CHIEF_RESIDENT"]
        if v not in allowed:
            raise ValueError(f"Public registration only supports roles: {', '.join(allowed)}")
        return v

    @validator("assigned_to")
    def validate_assigned_dates(cls, v: Optional[datetime], values: dict) -> Optional[datetime]:
        if v is not None and values.get("assigned_from") and v < values.get("assigned_from"):
            raise ValueError("assigned_to must be after or equal to assigned_from")
        return v

