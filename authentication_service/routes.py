"""
Authentication API Routes
FastAPI router for authentication endpoints
"""
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session
from typing import Optional
from datetime import datetime
import logging

from config.database import get_db
from authentication_service.service import AuthenticationService
from authentication_service.schemas import (
    LoginRequest,
    LoginResponse,
    RegisterRequest,
    RegisterResponse,
    RefreshTokenRequest,
    RefreshTokenResponse,
    PasswordResetRequest,
    PasswordResetResponse,
    PasswordResetConfirmRequest,
    VerifyResetTokenResponse,
    ChangePasswordRequest,
    ChangePasswordResponse,
    LogoutResponse,
    ContextResponse,
    ErrorResponse,
)
from authentication_service.exceptions import InvalidTokenError
from authentication_service.exceptions import (
    AuthenticationError,
    InvalidTokenError,
    ValidationError,
    DuplicateUserError,
    AccountLockedError,
    AccountDisabledError
)
from authentication_service.middleware import get_current_user_id
from config.settings import settings
from jose import jwt
from rbac.middleware.dependencies import (
    require_role,
    security,
)
from rbac.schema import RBACContext


logger = logging.getLogger(__name__)


router = APIRouter(prefix="/auth", tags=["Authentication"])


def get_auth_service(db: Session = Depends(get_db)) -> AuthenticationService:
    """Dependency to get authentication service"""
    return AuthenticationService(db)


@router.post("/login", response_model=LoginResponse, status_code=status.HTTP_200_OK)
async def login(
    login_data: LoginRequest,
    request: Request,
    auth_service: AuthenticationService = Depends(get_auth_service)
):
    """
    Authenticate user and return JWT tokens.
    
    Supports three login types via the `login_type` parameter:
    - **admin**: Validates credentials from mst_users table (TENANT_ADMIN role)
    - **resident**: Validates credentials from tenant-specific residents table
    - **chief_resident**: Validates credentials from mst_chief_resident table
    
    Request parameters:
    - **email**: User email address
    - **password**: User password
    - **tenant_subdomain**: Tenant subdomain (optional if tenant_id provided)
    - **tenant_id**: Tenant ID (required if login_type provided, optional if subdomain provided)
    - **login_type**: Login type - 'admin', 'resident', or 'chief_resident' (optional)
    
    Returns access token, refresh token, and user information.
    """
    try:
        result = auth_service.login(login_data, request)
        return LoginResponse(**result)
    except (AuthenticationError, AccountLockedError, AccountDisabledError) as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(e)
        )
    except ValidationError as e:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(e)
        )


@router.post("/register", response_model=RegisterResponse, status_code=status.HTTP_201_CREATED)
async def register(
    register_data: RegisterRequest,
    request: Request,
    current_user_id: int = Depends(get_current_user_id),  # Requires authentication
    auth_service: AuthenticationService = Depends(get_auth_service)
):
    """
    Register a new user.
    
    Requires authentication (admin user).
    
    - **email**: User email address
    - **password**: User password (min 8 characters)
    - **first_name**: First name
    - **last_name**: Last name
    - **tenant_id**: Tenant ID
    - **role_id**: Role ID
    - **department_id**: Optional department ID
    
    Returns new user ID and confirmation.
    """
    try:
        result = auth_service.register(register_data, current_user_id, request)
        return RegisterResponse(**result)
    except DuplicateUserError as e:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(e)
        )
    except ValidationError as e:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(e)
        )
    except AuthenticationError as e:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(e)
        )


@router.post("/refresh", response_model=RefreshTokenResponse, status_code=status.HTTP_200_OK)
async def refresh_token(
    refresh_data: RefreshTokenRequest,
    request: Request,
    auth_service: AuthenticationService = Depends(get_auth_service)
):
    """
    Refresh access token using refresh token.
    
    Works for all user types (admin, resident, chief_resident).
    The refresh token contains user_type information to maintain proper context.
    
    - **refresh_token**: JWT refresh token
    
    Returns new access token with same user context.
    """
    try:
        result = auth_service.refresh_token(refresh_data, request)
        return RefreshTokenResponse(**result)
    except InvalidTokenError as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(e)
        )


@router.post("/logout", response_model=LogoutResponse, status_code=status.HTTP_200_OK)
async def logout(
    request: Request,
    current_user_id: int = Depends(get_current_user_id),
    auth_service: AuthenticationService = Depends(get_auth_service)
):
    """
    Logout user and revoke tokens.
    
    Works for all user types (admin, resident, chief_resident).
    Requires authentication via Bearer token.
    
    Revokes the current access token and optionally all refresh tokens.
    """
    from jose import jwt
    from config.settings import settings
    
    # Extract token from header
    authorization = request.headers.get("Authorization")
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authorization header required"
        )
    
    token = authorization.split(" ")[1]
    
    # Get tenant_id from token
    try:
        payload = jwt.decode(
            token,
            settings.JWT_SECRET_KEY,
            algorithms=[settings.JWT_ALGORITHM],
            options={"verify_signature": False, "verify_exp": False}
        )
        tenant_id = payload.get("tenant_id")
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token"
        )
    
    try:
        result = auth_service.logout(token, current_user_id, tenant_id, request)
        return LogoutResponse(**result)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )


@router.post("/forgot-password", response_model=PasswordResetResponse, status_code=status.HTTP_200_OK)
async def forgot_password(
    reset_data: PasswordResetRequest,
    request: Request,
    auth_service: AuthenticationService = Depends(get_auth_service)
):
    """
    Request password reset.
    
    Supports all user types: Tenant Admin, Chief Resident, and Resident.
    
    - **username**: User username
    - **tenant_subdomain**: Tenant subdomain (optional)
    - **tenant_id**: Tenant ID (optional)
    - **login_type**: Login type - 'admin', 'chief_resident', or 'resident' (optional but recommended)
    
    **Important**: If the same username exists in multiple tables (mst_users, mst_chief_resident, residents),
    you MUST provide the `login_type` parameter to specify which table to check. Otherwise, the system
    will prioritize USER > CHIEF_RESIDENT > RESIDENT and log a warning.
    
    The system will retrieve the registered email linked to the provided username
    and send password reset instructions to that email.
    
    Always returns success to prevent username enumeration.
    """
    try:
        result = auth_service.reset_password(reset_data, request)
        return PasswordResetResponse(**result)
    except Exception as e:
        # Always return success for security
        return PasswordResetResponse(
            success=True,
            message="If email exists, reset instructions sent"
        )


@router.get("/verify-reset-token", response_model=VerifyResetTokenResponse, status_code=status.HTTP_200_OK)
async def verify_reset_token(
    token: str,
    auth_service: AuthenticationService = Depends(get_auth_service)
):
    """
    Verify password reset token validity.
    
    Checks if the reset token is:
    - Valid (hash matches)
    - Not expired
    - Not already used
    
    - **token**: Password reset token from email link
    
    Returns valid status so UI can show Reset Password Screen.
    """
    try:
        result = auth_service.verify_reset_token(token)
        return VerifyResetTokenResponse(**result)
    except Exception as e:
        return VerifyResetTokenResponse(
            success=True,
            valid=False,
            message="Invalid or expired reset token"
        )


@router.post("/password/reset", response_model=ChangePasswordResponse, status_code=status.HTTP_200_OK)
async def reset_password(
    reset_data: PasswordResetConfirmRequest,
    request: Request,
    auth_service: AuthenticationService = Depends(get_auth_service)
):
    """
    Reset password using reset token (Forget Password Flow).
    
    NO Authentication Required - Uses reset token as authentication.
    
    Validations:
    1. Validates reset token (valid, not expired, not used)
    2. Validates new password strength (min 8 chars, uppercase, lowercase, digit, special char)
    3. Ensures new password matches confirm password
    4. Logs the password reset attempt
    
    - **token**: Password reset token from email link
    - **new_password**: New password (min 8 characters, must contain uppercase, lowercase, digit, special char)
    - **confirm_password**: Confirm new password (must match new_password)
    
    After password reset, all existing tokens are revoked.
    """
    try:
        result = auth_service.reset_password_with_token(reset_data, request)
        return ChangePasswordResponse(**result)
    except InvalidTokenError as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(e)
        )
    except (AuthenticationError, ValidationError) as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )


@router.post("/password/change", response_model=ChangePasswordResponse, status_code=status.HTTP_200_OK)
async def change_password(
    change_data: ChangePasswordRequest,
    request: Request,
    current_user_id: int = Depends(get_current_user_id),
    auth_service: AuthenticationService = Depends(get_auth_service)
):
    """
    Change password (Logged-in User).
    
    YES Authentication Required - Uses Authorization: Bearer <JWT> header.
    
    Validates old password → update → save.
    
    Validations:
    1. Validates new password strength (min 8 chars, uppercase, lowercase, digit, special char)
    2. Verifies old password is correct
    3. Ensures new password matches confirm password
    4. Ensures new password is different from old password
    5. Logs the password change attempt
    
    - **password_change_type**: Must be 'change' (for logged-in users only)
    - **old_password**: Current password (required)
    - **new_password**: New password (min 8 characters, must contain uppercase, lowercase, digit, special char)
    - **confirm_password**: Confirm new password (must match new_password)
    
    After password change, all existing tokens are revoked.
    """
    from jose import jwt
    from config.settings import settings
    
    # Get tenant_id from token
    authorization = request.headers.get("Authorization")
    if authorization and authorization.startswith("Bearer "):
        token = authorization.split(" ")[1]
        try:
            payload = jwt.decode(
                token,
                settings.JWT_SECRET_KEY,
                algorithms=[settings.JWT_ALGORITHM],
                options={"verify_signature": False, "verify_exp": False}
            )
            tenant_id = payload.get("tenant_id")
        except Exception:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token"
            )
    else:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authorization required"
        )
    
    try:
        result = auth_service.change_password(change_data, current_user_id, tenant_id, request)
        return ChangePasswordResponse(**result)
    except (AuthenticationError, ValidationError) as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )


# @router.get("/context", response_model=ContextResponse, status_code=status.HTTP_200_OK)
# async def get_context(
#     request: Request,
#     auth_service: AuthenticationService = Depends(get_auth_service)
# ):
#     """
#     Get current authentication context.
    
#     Requires authentication.
    
#     Returns user, tenant, and department information from JWT token.
#     """
#     authorization = request.headers.get("Authorization")
#     if not authorization or not authorization.startswith("Bearer "):
#         raise HTTPException(
#             status_code=status.HTTP_401_UNAUTHORIZED,
#             detail="Authorization header required"
#         )
    
#     token = authorization.split(" ")[1]
    
#     try:
#         result = auth_service.get_context(token)
#         return ContextResponse(**result)
#     except InvalidTokenError as e:
#         raise HTTPException(
#             status_code=status.HTTP_401_UNAUTHORIZED,
#             detail=str(e)
#         )

