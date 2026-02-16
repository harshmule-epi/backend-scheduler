"""
Pydantic schemas for authentication requests and responses
"""
from pydantic import BaseModel, EmailStr, Field, model_validator
from typing import Optional, List, Dict, Any
from datetime import datetime


# Request Schemas
class LoginRequest(BaseModel):
    """Login request schema"""
    email: EmailStr = Field(..., description="User email address")
    password: str = Field(..., min_length=1, description="User password")
    tenant_subdomain: Optional[str] = Field(None, description="Tenant subdomain (optional if tenant_id provided)")
    tenant_id: Optional[int] = Field(None, description="Tenant ID (optional if subdomain provided)")
    # Note: `login_type` removed - login will auto-detect user table


class RegisterRequest(BaseModel):
    """User registration request schema"""
    email: EmailStr
    password: str = Field(..., min_length=8)
    username: Optional[str] = None
    first_name: str
    last_name: str
    phone: Optional[str] = None
    tenant_id: int
    role_id: Optional[int] = None  # Optional if role_code provided
    role_code: Optional[str] = None  # Optional if role_id provided
    department_ids: Optional[List[int]] = None


class RefreshTokenRequest(BaseModel):
    """Refresh token request schema"""
    refresh_token: str = Field(..., description="JWT refresh token")


class PasswordResetRequest(BaseModel):
    """Password reset request schema"""
    username: str = Field(..., min_length=1, description="User username")
    tenant_subdomain: Optional[str] = None
    tenant_id: Optional[int] = None
    # Note: `login_type` removed - system will search user tables and resolve conflicts automatically


class PasswordResetConfirmRequest(BaseModel):
    """Password reset confirmation schema"""
    token: str = Field(..., description="Password reset token")
    new_password: str = Field(..., min_length=8, description="New password")
    confirm_password: str = Field(..., min_length=8, description="Confirm new password")
    tenant_id: Optional[int] = None
    
    @model_validator(mode='after')
    def validate_passwords_match(self):
        """Validate that new_password and confirm_password match"""
        if self.new_password != self.confirm_password:
            raise ValueError("New password and confirm password do not match")
        return self


class ChangePasswordRequest(BaseModel):
    """Change password request schema"""
    password_change_type: str = Field(..., description="Password change type: 'change' for logged-in user, 'reset' for forgot password flow")
    old_password: Optional[str] = Field(None, min_length=1, description="Current password (required for 'change' type, not required for 'reset' type)")
    new_password: str = Field(..., min_length=8, description="New password (min 8 characters)")
    confirm_password: str = Field(..., min_length=8, description="Confirm new password")
    
    @model_validator(mode='after')
    def validate_password_change_type(self):
        """Validate that old_password is provided when password_change_type is 'change'"""
        if self.password_change_type not in ['change', 'reset']:
            raise ValueError("password_change_type must be either 'change' or 'reset'")
        
        if self.password_change_type == 'change' and not self.old_password:
            raise ValueError("old_password is required when password_change_type is 'change'")
        
        return self


# Response Schemas
class UserInfo(BaseModel):
    """User information in response"""
    id: int
    email: str
    username: str
    first_name: str
    last_name: str
    role: str
    permissions: List[str]
    tenant_id: int
    tenant_name: str
    department_ids: Optional[List[int]] = None
    department_name: Optional[str] = None
    departments: Optional[List[Dict[str, Any]]] = None
    user_type: Optional[str] = None  # "Tenant Admin", "Resident", "Chief Resident"


class LoginResponse(BaseModel):
    """Login response schema"""
    success: bool = True
    access_token: str
    refresh_token: str
    expires_in: int
    token_type: str = "Bearer"
    user: UserInfo
    meta: Optional[Dict[str, Any]] = None


class RegisterResponse(BaseModel):
    """Registration response schema"""
    success: bool = True
    message: str
    user_id: int
    email: str


class RefreshTokenResponse(BaseModel):
    """Refresh token response schema"""
    success: bool = True
    access_token: str
    expires_in: int
    token_type: str = "Bearer"


class PasswordResetResponse(BaseModel):
    """Password reset response schema"""
    success: bool = True
    message: str


class VerifyResetTokenResponse(BaseModel):
    """Verify reset token response schema"""
    success: bool
    valid: bool
    message: str


class ChangePasswordResponse(BaseModel):
    """Change password response schema"""
    success: bool = True
    message: str


class LogoutResponse(BaseModel):
    """Logout response schema"""
    success: bool = True
    message: str


class ContextResponse(BaseModel):
    """Get context response schema"""
    success: bool = True
    user_id: int
    email: str
    username: str
    tenant_id: int
    tenant_name: str
    department_ids: Optional[List[int]] = None
    department_name: Optional[str] = None
    role: str
    permissions: List[str]
    auth_provider: str


class ErrorResponse(BaseModel):
    """Error response schema"""
    success: bool = False
    message: str
    error_code: Optional[str] = None
    details: Optional[Dict[str, Any]] = None


# Chief Resident specific schemas
class ChiefResidentLoginRequest(LoginRequest):
    """Login request for Chief Residents (reuse tenant resolution fields)"""
    pass


class ChiefResidentProfile(BaseModel):
    """Minimal profile returned to Chief Residents"""
    id: int
    name: str
    email: EmailStr
    role: str
    tenant_id: Optional[int] = None
    department_ids: Optional[List[int]] = None
    permissions: List[str] = Field(default_factory=list)
    expires_at: datetime


class ChiefResidentLoginResponse(BaseModel):
    """Chief Resident login response with tokens and minimal profile"""
    success: bool = True
    access_token: str
    refresh_token: Optional[str] = None
    token_type: str = "Bearer"
    expires_in: int
    profile: ChiefResidentProfile


class ChiefResidentRefreshResponse(BaseModel):
    """Refresh response for Chief Resident"""
    success: bool = True
    access_token: str
    token_type: str = "Bearer"
    expires_in: int
    expires_at: datetime


class ChiefResidentSessionResponse(BaseModel):
    """Session info for Chief Resident /me endpoints"""
    success: bool = True
    profile: ChiefResidentProfile
