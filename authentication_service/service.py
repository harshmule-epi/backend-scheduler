"""
Authentication Service
Business logic layer for authentication operations
"""
import logging
from typing import Dict, Any, Optional, List
from sqlalchemy.orm import Session
from fastapi import Request

from config.database import get_db
from models.user import User
from models.tenant import Tenant
from authentication_service.provider_factory import get_auth_provider
from utils.audit_logger import log_auth_event
from audit_service.schemas import ActionType
from rbac.schema import UserContext
from authentication_service.exceptions import (
    AuthenticationError,
    InvalidTokenError,
    ValidationError,
    DuplicateUserError,
    AccountLockedError,
    AccountDisabledError
)
from authentication_service.schemas import (
    LoginRequest,
    RegisterRequest,
    RefreshTokenRequest,
    PasswordResetRequest,
    PasswordResetConfirmRequest,
    ChangePasswordRequest
)
from rbac.constants.permissions import decompress_permissions


class AuthenticationService:
    """
    Authentication service business logic layer.
    Coordinates between API endpoints and authentication providers.
    """
    
    def __init__(self, db: Session):
        self.db = db
    
    def _get_client_ip(self, request: Optional[Request] = None) -> str:
        """Extract client IP address from request"""
        if request:
            # Try to get real IP from proxy headers
            forwarded_for = request.headers.get("X-Forwarded-For")
            if forwarded_for:
                return forwarded_for.split(",")[0].strip()
            return request.client.host if request.client else "unknown"
        return "unknown"
    
    def _get_user_agent(self, request: Optional[Request] = None) -> str:
        """Extract user agent from request"""
        if request:
            return request.headers.get("User-Agent", "unknown")
        return "unknown"
    
    def _build_user_context(self, user_id: Optional[int], tenant_id: Optional[int]) -> Optional[UserContext]:
        """Build UserContext from user_id and tenant_id"""
        if not user_id:
            return None
        
        user = self.db.query(User).filter(User.id == user_id).first()
        if not user:
            return None
        
        return UserContext(
            user_id=user.id,
            email=user.email,
            username=user.username,
            tenant_id=tenant_id or user.tenant_id,
            department_id=None,  # Will be set if available
            role=user.role.role_code if user.role else None,
            permissions=[],
            auth_provider=user.auth_provider
        )
    
    def _get_permissions_by_login_type(
        self,
        login_type: str,
        user_role: str,
        user_id: int,
        tenant_id: int
    ) -> List[str]:
        """
        Fetch role-based permissions corresponding to the login type.
        
        Args:
            login_type: Login type ('admin', 'chief_resident', or 'resident')
            user_role: User's actual role code from database
            user_id: User ID
            tenant_id: Tenant ID
            
        Returns:
            List of permission strings
        """
        from models.role import Role
        from rbac.core.tenant_rbac import TenantRBAC
        from rbac.core.role_hierarchy import RoleHierarchy
        from rbac.constants.permissions import organize_permissions_by_action
        
        permissions = []
        
        if login_type == "admin":
            # For admin, fetch TENANT_ADMIN permissions
            role = self.db.query(Role).filter(
                Role.role_code == "TENANT_ADMIN",
                Role.is_active == True
            ).first()
            if role and role.permissions:
                perms = role.permissions if isinstance(role.permissions, list) else []
                permissions = organize_permissions_by_action(perms)
        
        elif login_type == "chief_resident":
            # For chief_resident, fetch tenant-scoped role permissions
            tenant_rbac = TenantRBAC(self.db)
            permissions = tenant_rbac.get_permissions("CHIEF_RESIDENT", tenant_id)
        
        elif login_type == "resident":
            # For resident, prefer tenant-scoped role permissions
            tenant_rbac = TenantRBAC(self.db)
            if user_role:
                perms = tenant_rbac.get_permissions(user_role, tenant_id)
                if perms:
                    permissions = organize_permissions_by_action(perms)
                else:
                    # Fallback to core role or role hierarchy
                    role = self.db.query(Role).filter(
                        Role.role_code == user_role,
                        Role.is_active == True
                    ).first()
                    if role and role.permissions:
                        perms = role.permissions if isinstance(role.permissions, list) else []
                        permissions = organize_permissions_by_action(perms)
                    else:
                        role_hierarchy = RoleHierarchy(self.db)
                        permissions = role_hierarchy.get_role_permissions(user_role, self.db)
        
        return permissions
    
    def login(self, login_data: LoginRequest, request: Optional[Request] = None) -> Dict[str, Any]:
        """
        Authenticate user and return tokens.
        
        Args:
            login_data: Login request data
            request: FastAPI request object for IP/user agent
            
        Returns:
            Login response with tokens and user info
        """
        # Resolve tenant
        tenant = None
        if login_data.tenant_id:
            tenant = self.db.query(Tenant).filter(Tenant.id == login_data.tenant_id).first()
        elif login_data.tenant_subdomain:
            tenant = self.db.query(Tenant).filter(Tenant.domain == login_data.tenant_subdomain).first()
        
        if not tenant:
            log_auth_event(
                db=self.db,
                user_context=None,
                action_type=ActionType.AUTH_FAILED,
                description=f"Login attempt with invalid tenant: {login_data.email}",
                request=request,
                success=False,
                error_message="Invalid tenant"
            )
            raise AuthenticationError("Invalid credentials")
        
        # Note: login_type parameter removed; tenant resolution above suffices
        
        # Validate tenant_id if provided
        if login_data.tenant_id:
            if tenant.id != login_data.tenant_id:
                log_auth_event(
                    db=self.db,
                    user_context=None,
                    action_type=ActionType.AUTH_FAILED,
                    description=f"Login attempt with mismatched tenant_id: {login_data.email}",
                    request=request,
                    success=False,
                    error_message="Invalid tenant_id"
                )
                raise AuthenticationError("Invalid credentials")
        
        # Decrypt password if it's encrypted (frontend sends encrypted passwords)
        # Try RSA decryption first (if configured), then Fernet, then assume plain text
        plain_password = login_data.password
        import logging
        logger = logging.getLogger(__name__)

        # Check if password looks encrypted (long base64 string > 200 chars)
        logger.info(f"Password decryption: password_length={len(login_data.password)}, email={login_data.email}")
        
        if len(login_data.password) > 200:
            # Try RSA decryption first (most common for frontend)
            try:
                from config.settings import settings
                import os
                has_rsa_key = (
                    (hasattr(settings, 'RSA_PRIVATE_KEY_PATH') and settings.RSA_PRIVATE_KEY_PATH) or
                    (hasattr(settings, 'RSA_PRIVATE_KEY_PEM') and settings.RSA_PRIVATE_KEY_PEM) or
                    os.getenv('RSA_PRIVATE_KEY_PATH') or
                    os.getenv('RSA_PRIVATE_KEY_PEM')
                )
                
                logger.info(f"RSA key check: has_rsa_key={has_rsa_key}")
                
                if has_rsa_key:
                    try:
                        from utils.rsa_crypto import decrypt_password, RSACryptoError
                        plain_password = decrypt_password(login_data.password)
                        logger.info(f"Password decrypted using RSA: decrypted_length={len(plain_password)}")
                    except RSACryptoError as e:
                        logger.warning(f"RSA decryption failed, trying Fernet: {str(e)}")
                        # Fall through to Fernet decryption
                    except ImportError:
                        logger.warning("RSA crypto module not available, trying Fernet")
                        # Fall through to Fernet decryption
            except Exception as rsa_error:
                logger.warning(f"RSA decryption check failed: {str(rsa_error)}")
            
            # If RSA didn't work, try Fernet decryption
            if plain_password == login_data.password:
                try:
                    from utils.auth_service import AuthService
                    auth_service = AuthService()
                    plain_password = auth_service.decrypt_password(login_data.password)
                    logger.info(f"Password decrypted using Fernet: decrypted_length={len(plain_password)}")
                except Exception as fernet_error:
                    logger.warning(f"Fernet decryption failed (assuming plain text): {str(fernet_error)}")
                    # Keep password as-is (assume it's already plain text)
        else:
            # Password is short, assume it's already plain text
            logger.info("Password is short, assuming plain text")
        
        # Get provider (for HYBRID mode, we'll need user_id, but for login we don't have it yet)
        # So we'll use LOCAL for login and check user's provider after lookup
        provider = get_auth_provider(self.db)
        
        try:
            # Perform login with decrypted password
            # Note: The decrypted password is passed as-is to existing bcrypt validation logic
            result = provider.login(
                username=login_data.email,
                password=plain_password,  # Use decrypted password
                tenant_id=tenant.id
            )
            
            # Additional validation: Check if user exists under the given tenant
            # This is already validated in provider.login(), but we add explicit check here
            user_id = result["user"]["id"]
            user_role = result["user"].get("role", "")
            user_type = result["user"].get("user_type", "")
            
            # For chief residents and residents, they don't exist in mst_users
            # Only check mst_users for regular users (USER type)
            logger.info(f"Login successful: user_id={user_id}, user_role={user_role}, user_type={user_type}")
            
            if user_type not in ["Chief Resident", "Resident"]:
                user = self.db.query(User).filter(
                    User.id == user_id,
                    User.tenant_id == tenant.id
                ).first()
                # If user_type is USER but user not found in mst_users, that's an error
                if not user:
                    logger.warning(f"User not found in mst_users: user_id={user_id}, user_type={user_type}")
                    raise AuthenticationError("Invalid credentials")
            
            # Note: login_type removed; provider returns appropriate permissions for the user
            
            # Build user context for audit logging
            user_context = self._build_user_context(result["user"]["id"], tenant.id)
            
            # Log successful login
            log_auth_event(
                db=self.db,
                user_context=user_context,
                action_type=ActionType.AUTH_LOGIN,
                user_id=result["user"]["id"],
                description=f"User logged in: {login_data.email}",
                request=request,
                success=True
            )
            
            return result
            
        except (AuthenticationError, AccountLockedError, AccountDisabledError) as e:
            # Log failed login
            log_auth_event(
                db=self.db,
                user_context=None,
                action_type=ActionType.AUTH_FAILED,
                description=f"Login failed: {login_data.email}",
                request=request,
                success=False,
                error_message=str(e),
                metadata={"tenant_id": tenant.id if tenant else None}
            )
            raise
    
    def register(self, register_data: RegisterRequest, created_by: int, request: Optional[Request] = None) -> Dict[str, Any]:
        """
        Register a new user.
        
        Args:
            register_data: Registration request data
            created_by: ID of user creating this account
            request: FastAPI request object
            
        Returns:
            Registration response
        """
        # Get provider
        provider = get_auth_provider(self.db)
        
        # Decrypt RSA-encrypted password
        # The frontend encrypts passwords using RSA public key (JSEncrypt, PKCS#1 v1.5)
        # We decrypt here before passing to bcrypt hashing
        try:
            from utils.rsa_crypto import decrypt_password, RSACryptoError
            
            # Decrypt the encrypted password
            plain_password = decrypt_password(register_data.password)
        except RSACryptoError as e:
            # Generic error for security - don't expose crypto errors
            creator_context = self._build_user_context(created_by, register_data.tenant_id)
            log_user_operation(
                db=self.db,
                user_context=creator_context,
                action_type=ActionType.CREATE,
                description=f"User registration failed - decryption error: {register_data.email}",
                request=request,
                success=False,
                error_message="Invalid password format"
            )
            raise ValidationError("Invalid password format")
        except Exception as e:
            # Catch any unexpected errors during decryption
            creator_context = self._build_user_context(created_by, register_data.tenant_id)
            log_user_operation(
                db=self.db,
                user_context=creator_context,
                action_type=ActionType.CREATE,
                description=f"User registration failed - unexpected error: {register_data.email}",
                request=request,
                success=False,
                error_message="Invalid password format"
            )
            raise ValidationError("Invalid password format")
        
        # Resolve role_id from role_code if provided
        role_id = register_data.role_id
        if not role_id and register_data.role_code:
            from models.role import Role
            role = self.db.query(Role).filter(
                Role.role_code == register_data.role_code,
                Role.is_active == True
            ).first()
            if not role:
                raise ValidationError(f"Invalid role_code: {register_data.role_code}")
            role_id = role.id
        elif not role_id:
            raise ValidationError("Either role_id or role_code must be provided")
        
        # Prepare user data with decrypted password
        user_data = {
            "email": register_data.email,
            "password": plain_password,  # Use decrypted password
            "username": register_data.username or register_data.email,
            "first_name": register_data.first_name,
            "last_name": register_data.last_name,
            "phone": register_data.phone,
            "tenant_id": register_data.tenant_id,
            "role_id": role_id,
            "department_ids": register_data.department_ids,
            "created_by": created_by
        }
        
        try:
            result = provider.register(user_data)
            
            # Build user context for audit logging
            creator_context = self._build_user_context(created_by, register_data.tenant_id)
            
            # Log user creation
            from utils.audit_logger import log_user_operation
            log_user_operation(
                db=self.db,
                user_context=creator_context,
                action_type=ActionType.CREATE,
                user_id=result["user_id"],
                new_value={"email": register_data.email, "username": register_data.username},
                description=f"User registered: {register_data.email}",
                request=request,
                success=True,
                metadata={"created_by": created_by}
            )
            
            return result
            
        except (ValidationError, DuplicateUserError) as e:
            creator_context = self._build_user_context(created_by, register_data.tenant_id)
            log_user_operation(
                db=self.db,
                user_context=creator_context,
                action_type=ActionType.CREATE,
                description=f"User registration failed: {register_data.email}",
                request=request,
                success=False,
                error_message=str(e)
            )
            raise
    
    def refresh_token(self, refresh_data: RefreshTokenRequest, request: Optional[Request] = None) -> Dict[str, Any]:
        """
        Refresh access token using refresh token.
        
        Args:
            refresh_data: Refresh token request data
            request: FastAPI request object
            
        Returns:
            New access token
        """
        # Decode refresh token to get user_id and tenant_id
        from jose import jwt
        from config.settings import settings
        
        try:
            payload = jwt.decode(
                refresh_data.refresh_token,
                settings.JWT_SECRET_KEY,
                algorithms=[settings.JWT_ALGORITHM]
            )
            user_id = int(payload.get("sub"))
            tenant_id = payload.get("tenant_id")
        except Exception as e:
            raise InvalidTokenError("Invalid refresh token")
        
        # Get provider (check user's auth_provider for HYBRID mode)
        provider = get_auth_provider(self.db, user_id=user_id)
        
        try:
            result = provider.refresh_token(
                refresh_token=refresh_data.refresh_token,
                user_id=user_id,
                tenant_id=tenant_id
            )
            
            # Build user context for audit logging
            user_context = self._build_user_context(user_id, tenant_id)
            
            # Log token refresh
            log_auth_event(
                db=self.db,
                user_context=user_context,
                action_type="TOKEN_REFRESHED",
                user_id=user_id,
                description="Access token refreshed",
                request=request,
                success=True
            )
            
            return result
            
        except InvalidTokenError as e:
            user_context = self._build_user_context(user_id, tenant_id)
            log_auth_event(
                db=self.db,
                user_context=user_context,
                action_type="TOKEN_REFRESH_FAILED",
                user_id=user_id,
                description=f"Token refresh failed",
                request=request,
                success=False,
                error_message=str(e)
            )
            raise
    
    def logout(self, token: str, user_id: int, tenant_id: int, request: Optional[Request] = None) -> Dict[str, Any]:
        """
        Logout user and revoke tokens.
        
        Works for all user types: Tenant Admin (USER), Chief Resident, and Resident.
        
        Args:
            token: Access token to revoke
            user_id: User ID (reference_id from token - could be from mst_users, mst_chief_resident, or residents)
            tenant_id: Tenant ID
            request: FastAPI request object
            
        Returns:
            Logout response
        """
        from jose import jwt
        from config.settings import settings
        from datetime import datetime
        
        # Decode token to get token_id (jti) and user_type
        try:
            # Decode without verification to get claims even if expired
            payload = jwt.decode(
                token,
                settings.JWT_SECRET_KEY,
                algorithms=[settings.JWT_ALGORITHM],
                options={"verify_signature": False, "verify_exp": False}
            )
            token_id = payload.get("jti")
            # Get user_type from token (USER, CHIEF_RESIDENT, or RESIDENT)
            user_type = payload.get("user_type") or "USER"
        except Exception:
            token_id = None
            user_type = "USER"
        
        # Get provider (skip user lookup for non-USER types to avoid FK issues)
        # For USER type, we can safely query mst_users
        # For CHIEF_RESIDENT and RESIDENT, skip user lookup
        if user_type == "USER":
            provider = get_auth_provider(self.db, user_id=user_id)
        else:
            # For Chief Residents and Residents, use default provider without user lookup
            provider = get_auth_provider(self.db, user_id=None)
        
        # Revoke access token
        if token_id:
            provider.revoke_token(token_id, user_id, tenant_id, reason="LOGOUT")
        
        # Revoke all refresh tokens for this user
        # Filter by both user_id and user_type to ensure we revoke the correct tokens
        from config.settings import settings
        if settings.REVOKE_REFRESH_ON_LOGOUT:
            from models.refresh_token import RefreshToken
            self.db.query(RefreshToken).filter(
                RefreshToken.user_id == user_id,
                RefreshToken.user_type == user_type,
                RefreshToken.is_active == True
            ).update({
                "is_active": False,
                "revoked_at": datetime.utcnow(),
                "revocation_reason": "LOGOUT"
            })
            self.db.commit()
        
        # Build user context for audit logging (only for USER type)
        # For Chief Residents and Residents, skip user context building
        user_context = None
        if user_type == "USER":
            user_context = self._build_user_context(user_id, tenant_id)
        
        # Log logout (user_context may be None for non-USER types)
        log_auth_event(
            db=self.db,
            user_context=user_context,
            action_type=ActionType.AUTH_LOGOUT,
            user_id=user_id,
            description=f"User logged out (type: {user_type})",
            request=request,
            success=True
        )
        
        return {
            "success": True,
            "message": "Logged out successfully"
        }
    
    def reset_password(self, reset_data: PasswordResetRequest, request: Optional[Request] = None) -> Dict[str, Any]:
        """
        Initiate password reset process.
        
        Supports all user types: Tenant Admin (USER), Chief Resident, and Resident.
        Checks username/email in appropriate tables based on user type.
        
        Args:
            reset_data: Password reset request data (contains username)
            request: FastAPI request object
            
        Returns:
            Password reset response (always success for security)
        """
        from sqlalchemy import text
        import logging
        
        logger = logging.getLogger(__name__)
        
        # Resolve tenant
        tenant = None
        if reset_data.tenant_id:
            tenant = self.db.query(Tenant).filter(Tenant.id == reset_data.tenant_id).first()
        elif reset_data.tenant_subdomain:
            tenant = self.db.query(Tenant).filter(Tenant.domain == reset_data.tenant_subdomain).first()
        
        if not tenant:
            # Still return success to prevent enumeration
            return {
                "success": True,
                "message": "If username exists, reset instructions sent"
            }
        
        # Try to find user in appropriate table(s) based on login_type
        user = None
        user_type = None
        user_email = None
        user_id = None
        schema_name = f"tenant_{tenant.id}"
        matches = []
        
        # Check all tables and detect conflicts (auto-detect user type)
        # 1. Check mst_users table (Tenant Admin)
        try:
            user = self.db.query(User).filter(
                User.username == reset_data.username,
                User.tenant_id == tenant.id
            ).first()
            
            if user:
                matches.append(("USER", user.id, user.email))
        except Exception as e:
            logger.error(f"Error checking mst_users table: {e}")
            self.db.rollback()
        
        # 2. Check mst_chief_resident table (Chief Resident)
        try:
            result = self.db.execute(
                text(f"""
                    SELECT id, email, username, status 
                    FROM {schema_name}.mst_chief_resident 
                    WHERE username = :username 
                    AND tenant_id = :tenant_id
                    AND (is_deleted IS NULL OR is_deleted = false)
                """),
                {"username": reset_data.username, "tenant_id": tenant.id}
            ).first()
            
            if result:
                matches.append(("CHIEF_RESIDENT", result.id, result.email))
        except Exception as e:
            logger.error(f"Error checking mst_chief_resident table: {e}")
            self.db.rollback()
        
        # 3. Check residents table (Resident)
        try:
            result = self.db.execute(
                text(f"""
                    SELECT id, email, username, status 
                    FROM {schema_name}.residents 
                    WHERE username = :username 
                    AND tenant_id = :tenant_id
                    AND (is_deleted IS NULL OR is_deleted = false)
                """),
                {"username": reset_data.username, "tenant_id": tenant.id}
            ).first()
            
            if result:
                matches.append(("RESIDENT", result.id, result.email))
        except Exception as e:
            logger.error(f"Error checking residents table: {e}")
            self.db.rollback()
        
        # Handle matches
        if len(matches) == 0:
            # No matches found - rollback any failed transaction before logging
            self.db.rollback()
            
            # Log password reset request attempt (even if user doesn't exist)
            try:
                log_auth_event(
                    db=self.db,
                    user_context=None,
                    action_type="PASSWORD_RESET_REQUESTED",
                    user_id=None,
                    description=f"Password reset requested for username: {reset_data.username} (user not found)",
                    request=request,
                    success=True
                )
            except Exception as e:
                logger.error(f"Failed to log audit event for non-existent user: {e}")
            
            return {
                "success": True,
                "message": "If username exists, reset instructions sent"
            }
        elif len(matches) == 1:
            # Single match - use it
            user_type, user_id, user_email = matches[0]
        else:
            # Multiple matches found - prioritize USER, then CHIEF_RESIDENT, then RESIDENT
            priority_order = ["USER", "CHIEF_RESIDENT", "RESIDENT"]
            for priority_type in priority_order:
                for match_type, match_id, match_email in matches:
                    if match_type == priority_type:
                        user_type, user_id, user_email = match_type, match_id, match_email
                        break
                if user_type:
                    break
            
            # Log warning about username conflict
            logger.warning(
                f"Username '{reset_data.username}' found in multiple tables for tenant {tenant.id}. "
                f"Using {user_type}. Consider providing login_type parameter. "
                f"Matches: {[m[0] for m in matches]}"
            )
        
        # Get provider (skip user lookup for non-USER types)
        if user_type == "USER":
            provider = get_auth_provider(self.db, user_id=user_id)
        else:
            provider = get_auth_provider(self.db, user_id=None)
        
        # Call provider's reset_password method with user_type information
        try:
            result = provider.reset_password(
                email=user_email,
                tenant_id=tenant.id,
                user_id=user_id,
                user_type=user_type,
                username=reset_data.username
            )
        except Exception as e:
            logger.error(f"Error during password reset for user {reset_data.username}: {e}")
            self.db.rollback()
            return {
                "success": True,
                "message": "If username exists, reset instructions sent"
            }
        
        # Log password reset request (only build context for USER type)
        user_context = None
        if user_type == "USER":
            try:
                user_context = self._build_user_context(user_id, tenant.id)
            except Exception as e:
                logger.error(f"Error building user context: {e}")
        
        try:
            log_auth_event(
                db=self.db,
                user_context=user_context,
                action_type="PASSWORD_RESET_REQUESTED",
                user_id=user_id,
                description=f"Password reset requested for username: {reset_data.username} (type: {user_type})",
                request=request,
                success=True
            )
        except Exception as e:
            logger.error(f"Failed to log audit event for password reset: {e}")
            # Don't fail the password reset if audit logging fails
        
        return result

    def verify_reset_token(self, token: str) -> Dict[str, Any]:
        """
        Verify password reset token validity.
        
        Args:
            token: Plain text reset token
            
        Returns:
            Verification response with valid status
        """
        # Get provider (use default provider for token verification)
        provider = get_auth_provider(self.db)
        
        result = provider.verify_reset_token(token)
        
        return result
    
    def change_password(self, change_data: ChangePasswordRequest, user_id: int, tenant_id: int, request: Optional[Request] = None) -> Dict[str, Any]:
        """
        Change user password (for logged-in users only).
        
        Supports all user types: Tenant Admin (USER), Chief Resident, and Resident.
        This method REQUIRES JWT authentication.
        It validates the old password before allowing the change.
        
        Args:
            change_data: Change password request data (password_change_type must be 'change')
            user_id: User ID from JWT token (reference_id)
            tenant_id: Tenant ID from JWT token
            request: FastAPI request object
            
        Returns:
            Change password response
        """
        from jose import jwt
        from config.settings import settings
        
        # Ensure this is only used for logged-in users (password_change_type must be 'change')
        if change_data.password_change_type != "change":
            raise ValidationError("This endpoint is only for logged-in users. Use /password/reset for forgot password flow.")
        
        # Extract user_type from JWT token in Authorization header
        user_type = "USER"  # Default
        if request:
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
                    user_type = payload.get("user_type") or "USER"
                except Exception:
                    pass
        
        # Get provider (skip user lookup for non-USER types)
        if user_type == "USER":
            provider = get_auth_provider(self.db, user_id=user_id)
        else:
            provider = get_auth_provider(self.db, user_id=None)
        
        try:
            # Decrypt RSA-encrypted passwords
            # The frontend encrypts passwords using RSA public key (JSEncrypt, PKCS#1 v1.5)
            # We decrypt here before passing to bcrypt verification/hashing
            try:
                from utils.rsa_crypto import decrypt_password, RSACryptoError
                
                # Decrypt old password
                plain_old_password = decrypt_password(change_data.old_password) if change_data.old_password else None
                
                # Decrypt new password
                plain_new_password = decrypt_password(change_data.new_password)
                
                # Decrypt confirm password for comparison
                plain_confirm_password = decrypt_password(change_data.confirm_password)
            except RSACryptoError as e:
                # Generic error for security - don't expose crypto errors
                user_context = self._build_user_context(user_id, tenant_id)
                log_auth_event(
                    db=self.db,
                    user_context=user_context,
                    action_type="PASSWORD_CHANGE_FAILED",
                    user_id=user_id,
                    description=f"Password change failed - decryption error",
                    request=request,
                    success=False,
                    error_message="Invalid password format"
                )
                raise ValidationError("Invalid password format")
            except Exception as e:
                # Catch any unexpected errors during decryption
                user_context = self._build_user_context(user_id, tenant_id)
                log_auth_event(
                    db=self.db,
                    user_context=user_context,
                    action_type="PASSWORD_CHANGE_FAILED",
                    user_id=user_id,
                    description=f"Password change failed - unexpected error",
                    request=request,
                    success=False,
                    error_message="Invalid password format"
                )
                raise ValidationError("Invalid password format")
            
            # Validate confirm password matches new password (using decrypted passwords)
            if plain_new_password != plain_confirm_password:
                raise ValidationError("New password and confirm password do not match")
            
            # Validate old password is provided
            if not plain_old_password:
                raise ValidationError("old_password is required for logged-in users")
            
            result = provider.change_password(
                user_id=user_id,
                old_password=plain_old_password,  # Use decrypted password
                new_password=plain_new_password,  # Use decrypted password
                tenant_id=tenant_id,
                password_change_type="change",  # Force to 'change' for this endpoint
                user_type=user_type  # Pass user_type to provider
            )
            
            # Revoke all user tokens after password change
            from models.refresh_token import RefreshToken
            from datetime import datetime
            from config.settings import settings
            
            # Blacklist current access token if provided
            # Revoke all refresh tokens (filter by both user_id and user_type)
            self.db.query(RefreshToken).filter(
                RefreshToken.user_id == user_id,
                RefreshToken.user_type == user_type,
                RefreshToken.is_active == True
            ).update({
                "is_active": False,
                "revoked_at": datetime.utcnow(),
                "revocation_reason": "PASSWORD_CHANGED"
            })
            self.db.commit()
            
            # Build user context for audit logging
            user_context = self._build_user_context(user_id, tenant_id)
            
            # Log password change
            log_auth_event(
                db=self.db,
                user_context=user_context,
                action_type="PASSWORD_CHANGED",
                user_id=user_id,
                description="User changed password",
                request=request,
                success=True
            )
            
            return result
            
        except (AuthenticationError, ValidationError) as e:
            user_context = self._build_user_context(user_id, tenant_id)
            log_auth_event(
                db=self.db,
                user_context=user_context,
                action_type="PASSWORD_CHANGE_FAILED",
                user_id=user_id,
                description=f"Password change failed",
                request=request,
                success=False,
                error_message=str(e)
            )
            raise
    
    def reset_password_with_token(self, reset_data: PasswordResetConfirmRequest, request: Optional[Request] = None) -> Dict[str, Any]:
        """
        Reset password using reset token (for forgot password flow).
        
        Supports all user types: Tenant Admin (USER), Chief Resident, and Resident.
        This method does NOT require JWT authentication.
        It uses the reset token to authenticate the user.
        
        Args:
            reset_data: Password reset confirmation data (contains token and new password)
            request: FastAPI request object
            
        Returns:
            Reset password response
        """
        import hashlib
        from datetime import datetime
        from sqlalchemy import text
        from models.password_reset_token import PasswordResetToken
        from models.user import User
        
        # Hash the provided token
        token_hash = hashlib.sha256(reset_data.token.encode()).hexdigest()
        
        # Find token in database
        reset_token_record = self.db.query(PasswordResetToken).filter(
            PasswordResetToken.token_hash == token_hash
        ).first()
        
        if not reset_token_record:
            raise InvalidTokenError("Invalid or expired reset token")
        
        # Check if token is already used
        if reset_token_record.is_used:
            raise InvalidTokenError("Reset token has already been used")
        
        # Check if token is expired
        if datetime.utcnow() > reset_token_record.expires_at:
            raise InvalidTokenError("Reset token has expired")
        
        # Get user_id and tenant_id from token record
        user_id = reset_token_record.user_id
        tenant_id = reset_token_record.tenant_id or reset_data.tenant_id
        
        # Determine user_type by checking which table contains this user_id
        user_type = "USER"  # Default
        schema_name = f"tenant_{tenant_id}"
        
        # Check if user exists in mst_users
        user = self.db.query(User).filter(User.id == user_id).first()
        if not user:
            # Check mst_chief_resident table
            try:
                result = self.db.execute(
                    text(f"""
                        SELECT id FROM {schema_name}.mst_chief_resident 
                        WHERE id = :user_id AND tenant_id = :tenant_id
                    """),
                    {"user_id": user_id, "tenant_id": tenant_id}
                ).first()
                if result:
                    user_type = "CHIEF_RESIDENT"
            except Exception:
                pass
            
            # Check residents table
            if user_type == "USER":
                try:
                    result = self.db.execute(
                        text(f"""
                            SELECT id FROM {schema_name}.residents 
                            WHERE id = :user_id AND tenant_id = :tenant_id
                        """),
                        {"user_id": user_id, "tenant_id": tenant_id}
                    ).first()
                    if result:
                        user_type = "RESIDENT"
                except Exception:
                    pass
        
        # Get provider (skip user lookup for non-USER types)
        if user_type == "USER":
            provider = get_auth_provider(self.db, user_id=user_id)
        else:
            provider = get_auth_provider(self.db, user_id=None)
        
        try:
            # Decrypt RSA-encrypted passwords
            # The frontend encrypts passwords using RSA public key (JSEncrypt, PKCS#1 v1.5)
            # We decrypt here before passing to bcrypt hashing
            try:
                from utils.rsa_crypto import decrypt_password, RSACryptoError
                
                # Decrypt new password
                plain_new_password = decrypt_password(reset_data.new_password)
                
                # Decrypt confirm password for comparison
                plain_confirm_password = decrypt_password(reset_data.confirm_password)
            except RSACryptoError as e:
                # Generic error for security - don't expose crypto errors
                user_context = None
                if user_type == "USER":
                    user_context = self._build_user_context(user_id, tenant_id)
                log_auth_event(
                    db=self.db,
                    user_context=user_context,
                    action_type="PASSWORD_RESET_FAILED",
                    user_id=user_id,
                    description=f"Password reset failed - decryption error",
                    request=request,
                    success=False,
                    error_message="Invalid password format"
                )
                raise ValidationError("Invalid password format")
            except Exception as e:
                # Catch any unexpected errors during decryption
                user_context = None
                if user_type == "USER":
                    user_context = self._build_user_context(user_id, tenant_id)
                log_auth_event(
                    db=self.db,
                    user_context=user_context,
                    action_type="PASSWORD_RESET_FAILED",
                    user_id=user_id,
                    description=f"Password reset failed - unexpected error",
                    request=request,
                    success=False,
                    error_message="Invalid password format"
                )
                raise ValidationError("Invalid password format")
            
            # Validate confirm password matches new password (using decrypted passwords)
            if plain_new_password != plain_confirm_password:
                raise ValidationError("New password and confirm password do not match")
            
            # Reset password using the provider (password_change_type='reset' means no old password check)
            result = provider.change_password(
                user_id=user_id,
                old_password=None,  # No old password for reset flow
                new_password=plain_new_password,  # Use decrypted password
                tenant_id=tenant_id,
                password_change_type="reset",
                user_type=user_type  # Pass user_type to provider
            )
            
            # Mark token as used
            reset_token_record.is_used = True
            reset_token_record.used_at = datetime.utcnow()
            self.db.commit()
            
            # Revoke all user tokens after password reset (filter by both user_id and user_type)
            from models.refresh_token import RefreshToken
            self.db.query(RefreshToken).filter(
                RefreshToken.user_id == user_id,
                RefreshToken.user_type == user_type,
                RefreshToken.is_active == True
            ).update({
                "is_active": False,
                "revoked_at": datetime.utcnow(),
                "revocation_reason": "PASSWORD_CHANGED"
            })
            self.db.commit()
            
            # Build user context for audit logging (only for USER type)
            user_context = None
            if user_type == "USER":
                user_context = self._build_user_context(user_id, tenant_id)
            
            # Log password reset
            log_auth_event(
                db=self.db,
                user_context=user_context,
                action_type="PASSWORD_RESET",
                user_id=user_id,
                description=f"User reset password using reset token (type: {user_type})",
                request=request,
                success=True
            )
            
            return result
            
        except (AuthenticationError, ValidationError) as e:
            user_context = None
            if user_type == "USER":
                user_context = self._build_user_context(user_id, tenant_id)
            log_auth_event(
                db=self.db,
                user_context=user_context,
                action_type="PASSWORD_RESET_FAILED",
                user_id=user_id,
                description=f"Password reset failed",
                request=request,
                success=False,
                error_message=str(e)
            )
            raise
    
    def get_context(self, token: str) -> Dict[str, Any]:
        """
        Get current authentication context from token.
        
        Args:
            token: JWT access token
            
        Returns:
            User context information
        """
        from jose import jwt
        from config.settings import settings
        
        # Get provider (we'll use LOCAL for token validation)
        provider = get_auth_provider(self.db)
        
        # Validate token
        payload = provider.validate_token(token)
        
        return {
            "success": True,
            "user_id": int(payload.get("sub")),
            "email": payload.get("email"),
            "username": payload.get("username"),
            "tenant_id": payload.get("tenant_id"),
            "tenant_name": payload.get("tenant_name"),
            "department_ids": payload.get("department_ids"),
            "department_name": payload.get("department_name"),
            "role": payload.get("role"),
            "permissions": decompress_permissions(
                payload.get("permissions_compact") or payload.get("permissions")
            ),
            "auth_provider": payload.get("auth_provider", "LOCAL")
        }

