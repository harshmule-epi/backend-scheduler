"""
User Service - Business logic for user management
"""
from typing import Optional, List, Dict, Any
from datetime import datetime
import logging
from sqlalchemy.orm import Session
from sqlalchemy import and_, text

from models.user import User
from models.role import Role
from models.user_access_control import UserAccessControl
from user_management.repository.user_repository import UserRepository
from user_management.service.role_validator import RoleValidator
from user_management.core.exceptions import (
    UserNotFoundError,
    UserAlreadyExistsError,
    InvalidRoleError,
    UserStatusError,
    RoleHierarchyError,
)
from authentication_service.exceptions import ValidationError
from user_management.utils.security import hash_password, validate_password_strength
from rbac.schema import UserContext, RBACContext
from rbac.core.service import RBACService
from utils.audit_logger import log_user_operation
from audit_service.schemas import ActionType
from fastapi import Request
from rbac.constants.permissions import (
    ROLE_PLATFORM_ADMIN,
    ROLE_TENANT_ADMIN,
    ROLE_CHIEF_RESIDENT,
)


def get_tenant_schema_name(tenant_id: int) -> str:
    """Get tenant schema name from tenant ID"""
    return f"tenant_{tenant_id}"


def set_tenant_schema_context_sync(db: Session, tenant_id: int) -> None:
    """Set PostgreSQL search_path to tenant schema for synchronous session"""
    schema_name = get_tenant_schema_name(tenant_id)
    db.execute(text(f"SET search_path TO {schema_name}, core, public"))


class UserService:
    """Service for user management operations"""
    
    def __init__(self, db: Session):
        self.db = db
        self.repository = UserRepository(db)
        self.role_validator = RoleValidator(db)
        self.rbac_service = RBACService(db)
    
    def register_initial_admin(
        self,
        tenant_id: int,
        username: str,
        email: str,
        password: str,
        first_name: str,
        last_name: str,
        phone: Optional[str] = None,
        avatar: Optional[str] = None,
        
    ) -> User:
        """
        Register an admin user for a tenant (public endpoint, no authentication required).
        Uses unified registration process:
        1. Creates entry in core.mst_users
        2. Creates entry in tenant-specific tenant_users table
        
        Rules:
        - Allows multiple admins per tenant
        - Creates user with TENANT_ADMIN role
        - Uses bcrypt for password hashing
        - No JWT authentication required
        
        Args:
            tenant_id: Tenant ID
            username: Username
            email: Email address
            password: Plain text password
            first_name: First name
            last_name: Last name
            phone: Optional phone number
            avatar: Optional avatar URL
            
        Returns:
            Created user
            
        Raises:
            UserAlreadyExistsError: If username/email already exists
            InvalidRoleError: If TENANT_ADMIN role not found
        """
        from sqlalchemy import text
        
        # Check if tenant exists
        tenant = self.repository.get_tenant(tenant_id)
        if not tenant:
            raise UserNotFoundError(tenant_id)  # Reuse exception for tenant
        
        # Check if username or email already exists
        if self.repository.get_by_username(username):
            raise UserAlreadyExistsError("username", username)
        
        if self.repository.get_by_email(email):
            raise UserAlreadyExistsError("email", email)
        
        # Get TENANT_ADMIN role
        role = self.repository.get_role_by_code(ROLE_TENANT_ADMIN)
        if not role:
            raise InvalidRoleError(ROLE_TENANT_ADMIN, "Role not found in system")
        
        # Decrypt RSA-encrypted password (if RSA is configured)
        # The frontend encrypts passwords using RSA public key (JSEncrypt, PKCS#1 v1.5)
        # We decrypt here before passing to bcrypt hashing
        plain_password = password  # Default to using password as-is
        import os
        import logging
        
        # Check if RSA key is configured
        from config.settings import settings
        has_rsa_key = (
            (hasattr(settings, 'RSA_PRIVATE_KEY_PATH') and settings.RSA_PRIVATE_KEY_PATH) or
            (hasattr(settings, 'RSA_PRIVATE_KEY_PEM') and settings.RSA_PRIVATE_KEY_PEM) or
            os.getenv('RSA_PRIVATE_KEY_PATH') or
            os.getenv('RSA_PRIVATE_KEY_PEM')
        )
        
        # If password looks encrypted (long base64 string) but RSA is not configured, that's an error
        if len(password) > 200 and not has_rsa_key:
            logger = logging.getLogger(__name__)
            logger.error(f"RSA-encrypted password received but RSA key not configured for initial admin registration: {email}")
            raise ValueError("RSA private key not configured. Cannot decrypt encrypted password.")
        
        if has_rsa_key:
            try:
                from utils.rsa_crypto import decrypt_password, RSACryptoError
                plain_password = decrypt_password(password)
            except RSACryptoError as e:
                # Generic error for security - don't expose crypto errors
                logger = logging.getLogger(__name__)
                logger.error(f"RSA decryption failed for initial admin registration: {email}: {str(e)}")
                raise ValueError("Invalid password format")
            except Exception as e:
                # Catch any unexpected errors during decryption
                logger = logging.getLogger(__name__)
                logger.error(f"Unexpected error during RSA decryption for initial admin registration: {email}: {str(e)}")
                raise ValueError("Invalid password format")
        
        # Validate password strength (on decrypted password)
        is_valid, error_msg = validate_password_strength(plain_password)
        if not is_valid:
            raise ValueError(f"Invalid password format: {error_msg}")
        
        # Hash password (use plain_password, not the original encrypted password)
        password_hash = hash_password(plain_password)
        
        # Create user in core.mst_users
        user_data = {
            "tenant_id": tenant_id,
            "username": username,
            "email": email,
            "password_hash": password_hash,
            "first_name": first_name,
            "last_name": last_name,
            "phone": phone,
            "avatar": avatar,
            "role_id": role.id,
            "status": "ACTIVE",
            "auth_provider": "LOCAL",
            "email_verified": False,
            "two_factor_enabled": False,
        }
        
        user = self.repository.create(user_data)
        self.db.flush()  # Flush to get the user ID
        
        # Get tenant schema name
        schema_name = get_tenant_schema_name(tenant_id)
        
        # Get tenant-specific role_id from tenant_X.roles table
        tenant_role_result = self.db.execute(
            text(f"""
                SELECT id FROM {schema_name}.roles
                WHERE tenant_id = :tenant_id
                  AND role_code = :role_code
                  AND is_active = true
                LIMIT 1
            """),
            {"tenant_id": tenant_id, "role_code": ROLE_TENANT_ADMIN}
        ).first()
        
        if not tenant_role_result:
            raise InvalidRoleError(
                ROLE_TENANT_ADMIN,
                f"Tenant-specific role not found in {schema_name}.roles table"
            )
        
        tenant_role_id = tenant_role_result[0]
        
        # Create entry in tenant_users table
        self.db.execute(
            text(f"""
                INSERT INTO {schema_name}.tenant_users
                (core_user_id, tenant_id, role_id, status, created_at, updated_at)
                VALUES
                (:core_user_id, :tenant_id, :role_id, 'ACTIVE', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
            """),
            {
                "core_user_id": user.id,
                "tenant_id": tenant_id,
                "role_id": tenant_role_id
            }
        )
        
        self.db.commit()
        self.db.refresh(user)
        
        return user
    
    def create_user(
        self,
        user_context: UserContext,
        username: str,
        email: str,
        password: str,
        first_name: str,
        last_name: str,
        phone: Optional[str],
        role_code: str,
        department_ids: Optional[List[int]] = None,
        tenant_id: Optional[int] = None,
        avatar: Optional[str] = None,
        # Resident-specific fields
        pgy_level: Optional[int] = None,
        cohort: Optional[str] = None,
        track: Optional[str] = None
    ) -> User:
        """
        Unified user registration method that creates:
        1. Entry in core.mst_users
        2. Entry in tenant-specific tenant_users table
        3. Entry in tenant-specific residents table (if role is RESIDENT)
        
        Args:
            user_context: Current user context from JWT
            username: Username
            email: Email address
            password: Plain text password
            first_name: First name
            last_name: Last name
            phone: Optional phone number
            role_code: Role code to assign (TENANT_ADMIN, CHIEF_RESIDENT, RESIDENT)
            department_id: Optional department ID
            tenant_id: Optional tenant ID (defaults to user's tenant)
            avatar: Optional avatar URL
            pgy_level: Optional PGY level (required for RESIDENT role)
            cohort: Optional cohort (A, B, C, D) for RESIDENT role
            track: Optional track for RESIDENT role
            
        Returns:
            Created user
            
        Raises:
            Various exceptions for validation errors
        """
        from sqlalchemy import text
        from rbac.constants.permissions import ROLE_RESIDENT
        
        # Determine tenant ID
        target_tenant_id = tenant_id or user_context.tenant_id
        
        # BLOCK PLATFORM_ADMIN creation - Only system can create Platform Admins
        if role_code == ROLE_PLATFORM_ADMIN:
            raise RoleHierarchyError(
                manager_role=user_context.role,
                target_role=ROLE_PLATFORM_ADMIN,
                detail="Creating Platform Admin users is not allowed. Platform Admin accounts can only be created through system-level operations."
            )
        
        # Validate role assignment
        self.role_validator.validate_role_assignment(
            manager_role=user_context.role,
            target_role_code=role_code
        )
        
        # Check if username or email already exists
        if self.repository.get_by_username(username, target_tenant_id):
            raise UserAlreadyExistsError("username", username)
        
        if self.repository.get_by_email(email, target_tenant_id):
            raise UserAlreadyExistsError("email", email)
        
        # Get core role
        role = self.repository.get_role_by_code(role_code)
        if not role:
            raise InvalidRoleError(role_code, "Role not found in system")
        
        # Allow CHIEF_RESIDENT to be created as a regular user (stored in core.mst_users and tenant_users)
        
        # Validate resident-specific fields
        if role_code == ROLE_RESIDENT:
            if not pgy_level:
                raise InvalidRoleError(
                    role_code,
                    "pgy_level is required for RESIDENT role"
                )
            if pgy_level < 1 or pgy_level > 7:
                raise ValidationError("pgy_level must be between 1 and 7")
            if not department_ids:
                raise InvalidRoleError(
                    role_code,
                    "department_id is required for RESIDENT role"
                )
        
       # Decrypt RSA-encrypted password if configured
        plain_password = password
        import os
        import logging
        logger = logging.getLogger(__name__)
        from config.settings import settings
        has_rsa_key = (
            (hasattr(settings, 'RSA_PRIVATE_KEY_PATH') and settings.RSA_PRIVATE_KEY_PATH) or
            (hasattr(settings, 'RSA_PRIVATE_KEY_PEM') and settings.RSA_PRIVATE_KEY_PEM) or
            os.getenv('RSA_PRIVATE_KEY_PATH') or
            os.getenv('RSA_PRIVATE_KEY_PEM')
        )

        if len(password) > 200 and not has_rsa_key:
            logger.error(f"RSA-encrypted password received but RSA key not configured for registration: {email}")
            raise ValueError("RSA private key not configured. Cannot decrypt encrypted password.")

        if has_rsa_key:
            try:
                from utils.rsa_crypto import decrypt_password, RSACryptoError
                plain_password = decrypt_password(password)
            except RSACryptoError:
                logger.error(f"RSA decryption failed for registration: {email}")
                raise ValueError("Invalid password format")
            except Exception:
                logger.error(f"Unexpected error during RSA decryption for registration: {email}")
                raise ValueError("Invalid password format")

        # Validate password strength
        is_valid, error_msg = validate_password_strength(plain_password)
        if not is_valid:
            raise ValueError(f"Invalid password format: {error_msg}")

        # Hash password
        password_hash = hash_password(plain_password)
        
        # Create user in core.mst_users
        user_data = {
            "tenant_id": target_tenant_id,
            "username": username,
            "email": email,
            "password_hash": password_hash,
            "first_name": first_name,
            "last_name": last_name,
            "phone": phone,
            "avatar": avatar,
            "role_id": role.id,
            "status": "ACTIVE",
            "auth_provider": "LOCAL",
            "email_verified": False,
            "two_factor_enabled": False,
            "created_by": user_context.user_id,
        }
        
        user = self.repository.create(user_data)
        self.db.flush()  # Flush to get the user ID
        
        # Get tenant schema name
        schema_name = get_tenant_schema_name(target_tenant_id)
        
        # Get tenant-specific role_id from tenant_X.roles table
        tenant_role_result = self.db.execute(
            text(f"""
                SELECT id FROM {schema_name}.roles
                WHERE tenant_id = :tenant_id
                  AND role_code = :role_code
                  AND is_active = true
                LIMIT 1
            """),
            {"tenant_id": target_tenant_id, "role_code": role_code}
        ).first()
        
        if not tenant_role_result:
            raise InvalidRoleError(
                role_code,
                f"Tenant-specific role not found in {schema_name}.roles table"
            )
        
        tenant_role_id = tenant_role_result[0]
        
        # Create entry in tenant_users table
        tenant_user_data = {
            "core_user_id": user.id,
            "tenant_id": target_tenant_id,
            "role_id": tenant_role_id,
            "status": "ACTIVE",
            "created_by": user_context.user_id,
        }
        
        # Add department_ids and primary_department_id for any role that provides them
        dept_ids_to_save = None
        primary_dept_to_save = None
        if department_ids:
            # Save department_ids for any role that provides them (not restricted to specific roles)
            dept_ids_to_save = department_ids if isinstance(department_ids, list) else [department_ids]
            primary_dept_to_save = dept_ids_to_save[0] if dept_ids_to_save else None
            tenant_user_data["department_ids"] = dept_ids_to_save
            tenant_user_data["primary_department_id"] = primary_dept_to_save
        
        # Add resident-specific fields if role is RESIDENT
        pgy_level_to_save = None
        cohort_to_save = None
        track_to_save = None
        if role_code == ROLE_RESIDENT:
            pgy_level_to_save = pgy_level
            if cohort:
                cohort_to_save = cohort.upper()
            if track:
                track_to_save = track
            tenant_user_data["pgy_level"] = pgy_level_to_save
            tenant_user_data["cohort"] = cohort_to_save
            tenant_user_data["track"] = track_to_save
        
        # Insert into tenant_users using raw SQL
        self.db.execute(
            text(f"""
                INSERT INTO {schema_name}.tenant_users
                (core_user_id, tenant_id, role_id, department_ids, primary_department_id, pgy_level, cohort, track, status, created_by, created_at, updated_at)
                VALUES
                (:core_user_id, :tenant_id, :role_id, :department_ids, :primary_department_id, :pgy_level, :cohort, :track, :status, :created_by, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
            """),
            {
                "core_user_id": tenant_user_data["core_user_id"],
                "tenant_id": tenant_user_data["tenant_id"],
                "role_id": tenant_user_data["role_id"],
                "department_ids": dept_ids_to_save,
                "primary_department_id": primary_dept_to_save,
                "pgy_level": pgy_level_to_save,
                "cohort": cohort_to_save,
                "track": track_to_save,
                "status": tenant_user_data["status"],
                "created_by": tenant_user_data["created_by"]
            }
        )
        
        # If role is RESIDENT, also create entry in residents table
        if role_code == ROLE_RESIDENT:
            self.db.execute(
                text(f"""
                    INSERT INTO {schema_name}.residents
                    (core_user_id, tenant_id, department_id, pgy_level, cohort, track, status, created_at, updated_at)
                    VALUES
                    (:core_user_id, :tenant_id, :department_id, :pgy_level, :cohort, :track, 'Active', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
                """),
                {
                    "core_user_id": user.id,
                    "tenant_id": target_tenant_id,
                    "department_id": department_ids,
                    "pgy_level": pgy_level,
                    "cohort": cohort.upper() if cohort else None,
                    "track": track
                }
            )
        
        self.db.commit()
        self.db.refresh(user)
        
        return user
    
    def get_user(
        self,
        user_context: UserContext,
        user_id: int
    ) -> User:
        """
        Get user by ID with RBAC validation.
        
        Args:
            user_context: Current user context
            user_id: User ID to retrieve
            
        Returns:
            User object
            
        Raises:
            UserNotFoundError: If user not found
        """
        user = self.repository.get_by_id(user_id)
        
        if not user:
            raise UserNotFoundError(user_id)
        
        # RBAC validation is done in the route via dependencies
        # But we can add additional checks here if needed
        
        return user
    
    def list_users(
        self,
        user_context: UserContext,
        page: int = 1,
        page_size: int = 10,
        status: Optional[str] = None,
        role_code: Optional[str] = None,
        department_ids: Optional[List[int]] = None,
        search: Optional[str] = None,
        tenant_id: Optional[int] = None
    ) -> tuple[List[User], int]:
        """
        List users with filters and pagination.
        
        Args:
            user_context: Current user context
            page: Page number
            page_size: Items per page
            status: Filter by status
            role_code: Filter by role code
            department_id: Filter by department ID
            search: Search term
            tenant_id: Filter by tenant ID
            
        Returns:
            Tuple of (users list, total count)
        """
        # Determine tenant ID
        target_tenant_id = tenant_id or user_context.tenant_id
        
        # For department-scoped roles, enforce department filter
        if user_context.role in [ROLE_CHIEF_RESIDENT, "CHIEF_RESIDENT"]:
            if user_context.department_ids:
                # Force department filter to user's departments
                # department_ids is already Optional[List[int]], so use directly
                if not department_ids:
                    department_ids = user_context.department_ids
        
        users, total = self.repository.list_users(
            tenant_id=target_tenant_id,
            department_ids=department_ids,
            status=status,
            role_code=role_code,
            search=search,
            page=page,
            page_size=page_size
        )
        
        return users, total
    
    def update_user(
        self,
        user_context: UserContext,
        user_id: int,
        update_data: Dict[str, Any],
        request: Optional[Request] = None
    ) -> User:
        """
        Full update of user.
        
        Args:
            user_context: Current user context
            user_id: User ID to update
            update_data: Dictionary of fields to update
            
        Returns:
            Updated user
            
        Raises:
            UserNotFoundError: If user not found
            Various validation errors
        """
        logger = logging.getLogger(__name__)
        logger.info(f"[SERVICE_UPDATE_USER] Starting user update: user_id={user_id}, requester_id={user_context.user_id}, requester_role={user_context.role}")
        logger.debug(f"[SERVICE_UPDATE_USER] Update fields: {list(update_data.keys())}")
        
        user = self.repository.get_by_id(user_id)
        
        if not user:
            logger.error(f"[SERVICE_UPDATE_USER] User not found: user_id={user_id}")
            raise UserNotFoundError(user_id)
        
        logger.info(f"[SERVICE_UPDATE_USER] Target user found: id={user.id}, email={user.email}, role={user.role.role_code if user.role else 'None'}")
        
        # Check if this is a self-update
        is_self_update = user_context.user_id == user_id
        logger.info(f"[SERVICE_UPDATE_USER] Self-update check: is_self_update={is_self_update}")
        
        # Capture old value for audit log
        old_value = {
            "email": user.email,
            "username": user.username,
            "status": user.status,
            "role_id": user.role_id,
            "role_code": user.role.role_code if user.role else None
        }
        
        # Validate user management permission
        logger.debug(f"[SERVICE_UPDATE_USER] Validating user management permission: manager_role={user_context.role}, target_role={user.role.role_code if user.role else 'None'}")
        self.role_validator.validate_user_management(
            manager_role=user_context.role,
            target_user=user
        )
        logger.info(f"[SERVICE_UPDATE_USER] User management permission validated")
        
        # Validate role change if provided
        if "role_code" in update_data and update_data["role_code"]:
            logger.info(f"[SERVICE_UPDATE_USER] Validating role change: new_role={update_data['role_code']}")
            self.role_validator.validate_role_assignment(
                manager_role=user_context.role,
                target_role_code=update_data["role_code"],
                target_user=user
            )
            logger.info(f"[SERVICE_UPDATE_USER] Role assignment validated")
            
            # Get role and set role_id
            role = self.repository.get_role_by_code(update_data["role_code"])
            if not role:
                logger.error(f"[SERVICE_UPDATE_USER] Role not found: role_code={update_data['role_code']}")
                raise InvalidRoleError(update_data["role_code"], "Role not found")
            
            update_data["role_id"] = role.id
        
        # Update username/email uniqueness if changed
        if "username" in update_data and update_data["username"]:
            logger.debug(f"[SERVICE_UPDATE_USER] Checking username uniqueness: username={update_data['username']}")
            existing = self.repository.get_by_username(update_data["username"], user.tenant_id)
            if existing and existing.id != user_id:
                logger.error(f"[SERVICE_UPDATE_USER] Username already exists: username={update_data['username']}")
                raise UserAlreadyExistsError("username", update_data["username"])
        
        if "email" in update_data and update_data["email"]:
            logger.debug(f"[SERVICE_UPDATE_USER] Checking email uniqueness: email={update_data['email']}")
            existing = self.repository.get_by_email(update_data["email"], user.tenant_id)
            if existing and existing.id != user_id:
                logger.error(f"[SERVICE_UPDATE_USER] Email already exists: email={update_data['email']}")
                raise UserAlreadyExistsError("email", update_data["email"])
        
        # Update departments if provided (now using department_ids list)
        if "department_ids" in update_data:
            dept_ids = update_data.pop("department_ids")
            logger.info(f"[SERVICE_UPDATE_USER] Processing department_ids: user_id={user.id}, dept_ids={dept_ids}")
            # Ensure dept_ids is a list
            if not isinstance(dept_ids, list):
                dept_ids = [dept_ids] if dept_ids else []
            
            # Update tenant_users table with new department_ids (even if empty list)
            try:
                from tenant_management.repository.tenant_user_repository import TenantUserRepository
                tenant_repo = TenantUserRepository(self.db, user.tenant_id)
                success = tenant_repo.update_departments(
                    core_user_id=user.id,
                    department_ids=dept_ids
                )
                if not success:
                    logger.error(f"[SERVICE_UPDATE_USER] Failed to update departments - user not found in tenant_users")
                    raise ValueError(f"User not found in tenant schema for tenant_id={user.tenant_id}")
                logger.info(f"[SERVICE_UPDATE_USER] Departments updated in tenant_users: dept_ids={dept_ids}")
            except Exception as e:
                logger.error(f"[SERVICE_UPDATE_USER] Failed to update tenant_users departments: {str(e)}", exc_info=True)
                raise
        
        # Handle legacy department_id (singular) for backward compatibility
        if "department_id" in update_data:
            dept_id = update_data.pop("department_id")
            if dept_id:
                logger.info(f"[SERVICE_UPDATE_USER] Updating primary department (legacy): user_id={user.id}, dept_id={dept_id}")
                self.repository.set_user_department(
                    user_id=user.id,
                    tenant_id=user.tenant_id,
                    department_id=dept_id,
                    granted_by=user_context.user_id
                )
                logger.info(f"[SERVICE_UPDATE_USER] Primary department updated")
        
        # Set updated_by
        update_data["updated_by"] = user_context.user_id
        logger.debug(f"[SERVICE_UPDATE_USER] Final update data: {update_data}")
        
        try:
            # Update user
            logger.info(f"[SERVICE_UPDATE_USER] Performing database update")
            user = self.repository.update(user, update_data)
            self.db.commit()
            self.db.refresh(user)
            logger.info(f"[SERVICE_UPDATE_USER] Database update committed and refreshed")
            
            # Capture new value for audit log
            new_value = {
                "email": user.email,
                "username": user.username,
                "status": user.status,
                "role_id": user.role_id,
                "role_code": user.role.role_code if user.role else None
            }
            
            logger.debug(f"[SERVICE_UPDATE_USER] Changes made: old={old_value}, new={new_value}")
            
            # Log successful update
            log_user_operation(
                db=self.db,
                user_context=user_context,
                action_type=ActionType.UPDATE,
                user_id=user_id,
                old_value=old_value,
                new_value=new_value,
                description=f"User updated: {user.email}",
                request=request,
                success=True
            )
            logger.info(f"[SERVICE_UPDATE_USER] Update completed successfully: user_id={user_id}")
            
            return user
        except Exception as e:
            logger.error(f"[SERVICE_UPDATE_USER] Update failed: user_id={user_id}, error={str(e)}", exc_info=True)
            # Log failed update
            log_user_operation(
                db=self.db,
                user_context=user_context,
                action_type=ActionType.UPDATE,
                user_id=user_id,
                description=f"User update failed: {user.email}",
                request=request,
                success=False,
                error_message=str(e)
            )
            raise
    
    def patch_user(
        self,
        user_context: UserContext,
        user_id: int,
        patch_data: Dict[str, Any]
    ) -> User:
        """
        Partial update of user.
        
        Same as update_user but only updates provided fields.
        """
        return self.update_user(user_context, user_id, patch_data)
    
    def activate_user(
        self,
        user_context: UserContext,
        user_id: int,
        request: Optional[Request] = None
    ) -> User:
        """
        Activate a user.
        
        Args:
            user_context: Current user context
            user_id: User ID to activate
            
        Returns:
            Updated user
            
        Raises:
            UserNotFoundError: If user not found
            UserStatusError: If user cannot be activated
        """
        user = self.repository.get_by_id(user_id)
        
        if not user:
            raise UserNotFoundError(user_id)
        
        # Validate user management permission
        self.role_validator.validate_user_management(
            manager_role=user_context.role,
            target_user=user
        )
        
        if user.status == "ACTIVE":
            raise UserStatusError("User is already active")
        
        if user.status == "DELETED":
            raise UserStatusError("Cannot activate a deleted user")
        
        old_value = {"status": user.status}
        
        try:
            user = self.repository.update(user, {
                "status": "ACTIVE",
                "updated_by": user_context.user_id
            })
            
            self.db.commit()
            self.db.refresh(user)
            
            new_value = {"status": user.status}
            
            # Log activation
            log_user_operation(
                db=self.db,
                user_context=user_context,
                action_type=ActionType.UPDATE,  # Status change
                user_id=user_id,
                old_value=old_value,
                new_value=new_value,
                description=f"User activated: {user.email}",
                request=request,
                success=True,
                metadata={"action": "activate"}
            )
            
            return user
        except Exception as e:
            log_user_operation(
                db=self.db,
                user_context=user_context,
                action_type=ActionType.UPDATE,
                user_id=user_id,
                description=f"User activation failed: {user.email}",
                request=request,
                success=False,
                error_message=str(e)
            )
            raise
    
    def deactivate_user(
        self,
        user_context: UserContext,
        user_id: int,
        request: Optional[Request] = None
    ) -> User:
        """
        Deactivate a user.
        
        Args:
            user_context: Current user context
            user_id: User ID to deactivate
            
        Returns:
            Updated user
            
        Raises:
            UserNotFoundError: If user not found
            UserStatusError: If user cannot be deactivated
        """
        user = self.repository.get_by_id(user_id)
        
        if not user:
            raise UserNotFoundError(user_id)
        
        # Validate user management permission
        self.role_validator.validate_user_management(
            manager_role=user_context.role,
            target_user=user
        )
        
        if user.status == "INACTIVE":
            raise UserStatusError("User is already inactive")
        
        if user.status == "DELETED":
            raise UserStatusError("Cannot deactivate a deleted user")
        
        old_value = {"status": user.status}
        
        try:
            user = self.repository.update(user, {
                "status": "INACTIVE",
                "updated_by": user_context.user_id
            })
            
            self.db.commit()
            self.db.refresh(user)
            
            new_value = {"status": user.status}
            
            # Log deactivation
            log_user_operation(
                db=self.db,
                user_context=user_context,
                action_type=ActionType.UPDATE,  # Status change
                user_id=user_id,
                old_value=old_value,
                new_value=new_value,
                description=f"User deactivated: {user.email}",
                request=request,
                success=True,
                metadata={"action": "deactivate"}
            )
            
            return user
        except Exception as e:
            log_user_operation(
                db=self.db,
                user_context=user_context,
                action_type=ActionType.UPDATE,
                user_id=user_id,
                description=f"User deactivation failed: {user.email}",
                request=request,
                success=False,
                error_message=str(e)
            )
            raise
    
    def delete_user(
        self,
        user_context: UserContext,
        user_id: int,
        request: Optional[Request] = None
    ) -> None:
        """
        Soft delete a user (set status to DELETED).
        
        Args:
            user_context: Current user context
            user_id: User ID to delete
            
        Raises:
            UserNotFoundError: If user not found
        """
        user = self.repository.get_by_id(user_id)
        
        if not user:
            raise UserNotFoundError(user_id)
        
        # Validate user management permission
        self.role_validator.validate_user_management(
            manager_role=user_context.role,
            target_user=user
        )
        
        # Soft delete
        self.repository.delete(user)
        self.db.commit()
    
    # ============================================================================
    # USER ACCESS CONTROL METHODS
    # ============================================================================
    
    def grant_access(
        self,
        user_context: UserContext,
        user_id: int,
        access_level: str,
        tenant_id: Optional[int] = None,
        hospital_id: Optional[int] = None,
        department_id: Optional[int] = None,
        program_id: Optional[int] = None,
        permissions: Optional[List[str]] = None,
        is_primary: bool = False,
        expires_at: Optional[datetime] = None
    ) -> UserAccessControl:
        """
        Grant access to a user.
        
        Args:
            user_context: Current user context
            user_id: User ID to grant access to
            access_level: Access level (PLATFORM, TENANT, HOSPITAL, DEPARTMENT, PROGRAM)
            tenant_id: Tenant ID
            hospital_id: Hospital ID
            department_id: Department ID
            program_id: Program ID
            permissions: Custom permissions
            is_primary: Whether this is primary access
            expires_at: Expiration date
            
        Returns:
            Created UserAccessControl
        """
        # Get target user
        target_user = self.repository.get_by_id(user_id)
        if not target_user:
            raise UserNotFoundError(user_id)
        
        # Determine tenant_id
        target_tenant_id = tenant_id or user_context.tenant_id
        
        # Validate access level requirements
        if access_level in ["TENANT", "HOSPITAL", "DEPARTMENT", "PROGRAM"] and not target_tenant_id:
            raise ValueError(f"tenant_id is required for {access_level} access level")
        
        if access_level in ["HOSPITAL", "DEPARTMENT", "PROGRAM"] and not hospital_id:
            raise ValueError(f"hospital_id is required for {access_level} access level")
        
        if access_level in ["DEPARTMENT", "PROGRAM"] and not department_id:
            raise ValueError(f"department_id is required for {access_level} access level")
        
        if access_level == "PROGRAM" and not program_id:
            raise ValueError("program_id is required for PROGRAM access level")
        
        # If setting as primary, revoke existing primary access
        if is_primary:
            existing_primary = self.db.query(UserAccessControl).filter(
                and_(
                    UserAccessControl.user_id == user_id,
                    UserAccessControl.is_primary == True,
                    UserAccessControl.status == "ACTIVE"
                )
            ).all()
            
            for access in existing_primary:
                access.is_primary = False
        
        # Create access control
        access_control = UserAccessControl(
            user_id=user_id,
            tenant_id=target_tenant_id,
            hospital_id=hospital_id,
            department_id=department_id,
            program_id=program_id,
            access_level=access_level,
            permissions=permissions or [],
            is_primary=is_primary,
            status="ACTIVE",
            granted_by=user_context.user_id,
            expires_at=expires_at
        )
        
        self.db.add(access_control)
        self.db.commit()
        self.db.refresh(access_control)
        
        return access_control
    
    def revoke_access(
        self,
        user_context: UserContext,
        access_id: Optional[int] = None,
        user_id: Optional[int] = None,
        access_level: Optional[str] = None
    ) -> int:
        """
        Revoke user access.
        
        Args:
            user_context: Current user context
            access_id: Specific access control ID to revoke
            user_id: User ID (if revoking all access)
            access_level: Access level to revoke
            
        Returns:
            Number of access controls revoked
        """
        from models.user_access_control import UserAccessControl
        
        query = self.db.query(UserAccessControl)
        
        if access_id:
            query = query.filter(UserAccessControl.id == access_id)
        elif user_id:
            query = query.filter(UserAccessControl.user_id == user_id)
            if access_level:
                query = query.filter(UserAccessControl.access_level == access_level)
        else:
            raise ValueError("Either access_id or user_id must be provided")
        
        # Filter to active access only
        query = query.filter(UserAccessControl.status == "ACTIVE")
        
        access_controls = query.all()
        
        for access in access_controls:
            access.status = "REVOKED"
            access.is_primary = False
        
        self.db.commit()
        
        return len(access_controls)
    
    def get_user_access_controls(
        self,
        user_context: UserContext,
        user_id: int
    ) -> List[UserAccessControl]:
        """
        Get all access controls for a user.
        
        Args:
            user_context: Current user context
            user_id: User ID
            
        Returns:
            List of UserAccessControl
        """
        from models.user_access_control import UserAccessControl
        
        # Verify user exists
        user = self.repository.get_by_id(user_id)
        if not user:
            raise UserNotFoundError(user_id)
        
        # Get all access controls for user
        access_controls = self.db.query(UserAccessControl).filter(
            UserAccessControl.user_id == user_id
        ).order_by(
            UserAccessControl.is_primary.desc(),
            UserAccessControl.granted_at.desc()
        ).all()
        
        return access_controls
    
    def check_permission(
        self,
        user_context: UserContext,
        user_id: int,
        permission: str
    ) -> dict:
        """
        Check if user has a specific permission.
        
        Args:
            user_context: Current user context
            user_id: User ID to check
            permission: Permission to check (e.g., "schedule:edit")
            
        Returns:
            Dictionary with permission check result
        """
        from models.user_access_control import UserAccessControl
        
        # Get user
        user = self.repository.get_by_id(user_id)
        if not user:
            raise UserNotFoundError(user_id)
        
        # Get active access controls
        access_controls = self.db.query(UserAccessControl).filter(
            and_(
                UserAccessControl.user_id == user_id,
                UserAccessControl.status == "ACTIVE"
            )
        ).all()
        
        # Check permissions in access controls
        for access in access_controls:
            if permission in (access.permissions or []):
                return {
                    "has_permission": True,
                    "access_level": access.access_level,
                    "message": f"User has permission via {access.access_level} access"
                }
        
        # Check role-based permissions via RBAC
        from rbac.core.role_hierarchy import get_role_hierarchy
        role_hierarchy = get_role_hierarchy()
        
        if user.role:
            has_perm = role_hierarchy.has_permission(
                role_code=user.role.role_code,
                permission=permission
            )
            
            if has_perm:
                return {
                    "has_permission": True,
                    "access_level": None,
                    "message": f"User has permission via role {user.role.role_code}"
                }
        
        return {
            "has_permission": False,
            "access_level": None,
            "message": "User does not have this permission"
        }
    
    # ============================================================================
    # USER PROFILE MANAGEMENT METHODS
    # ============================================================================
    
    def update_profile(
        self,
        user_context: UserContext,
        user_id: int,
        first_name: Optional[str] = None,
        last_name: Optional[str] = None,
        phone: Optional[str] = None,
        email: Optional[str] = None,
        avatar: Optional[str] = None
    ) -> User:
        """
        Update user profile.
        
        Args:
            user_context: Current user context
            user_id: User ID to update
            first_name: First name
            last_name: Last name
            phone: Phone number
            email: Email address
            
        Returns:
            Updated user
        """
        user = self.repository.get_by_id(user_id)
        if not user:
            raise UserNotFoundError(user_id)
        
        # Users can only update their own profile unless they have admin permissions
        if user_id != user_context.user_id:
            # Check if user has permission to update other users
            self.role_validator.validate_user_management(
                manager_role=user_context.role,
                target_user=user
            )
        
        update_data = {}
        
        if first_name is not None:
            update_data["first_name"] = first_name
        if last_name is not None:
            update_data["last_name"] = last_name
        if phone is not None:
            update_data["phone"] = phone
        if email is not None:
            # Check email uniqueness
            existing = self.repository.get_by_email(email, user.tenant_id)
            if existing and existing.id != user_id:
                raise UserAlreadyExistsError("email", email)
            update_data["email"] = email
        if avatar is not None:
            update_data["avatar"] = avatar
        
        if update_data:
            update_data["updated_by"] = user_context.user_id
            user = self.repository.update(user, update_data)
            self.db.commit()
            self.db.refresh(user)
        
        return user
    
    def update_preferences(
        self,
        user_context: UserContext,
        user_id: int,
        preferences: dict
    ) -> User:
        """
        Update user preferences.
        
        Args:
            user_context: Current user context
            user_id: User ID
            preferences: Preferences dictionary
            
        Returns:
            Updated user
        """
        user = self.repository.get_by_id(user_id)
        if not user:
            raise UserNotFoundError(user_id)
        
        # Users can only update their own preferences
        if user_id != user_context.user_id:
            raise ValueError("Users can only update their own preferences")
        
        # Store preferences in metadata or a separate preferences field
        # For now, we'll use a JSON field if available, otherwise store in metadata
        if hasattr(user, 'preferences'):
            user.preferences = preferences
        elif hasattr(user, 'metadata'):
            if not user.metadata:
                user.metadata = {}
            user.metadata['preferences'] = preferences
        
        user.updated_by = user_context.user_id
        self.db.commit()
        self.db.refresh(user)
        
        return user
    
    def update_settings(
        self,
        user_context: UserContext,
        user_id: int,
        settings: dict
    ) -> User:
        """
        Update user settings.
        
        Args:
            user_context: Current user context
            user_id: User ID
            settings: Settings dictionary
            
        Returns:
            Updated user
        """
        user = self.repository.get_by_id(user_id)
        if not user:
            raise UserNotFoundError(user_id)
        
        # Users can only update their own settings
        if user_id != user_context.user_id:
            raise ValueError("Users can only update their own settings")
        
        # Update specific settings fields if they exist
        if "two_factor_enabled" in settings and hasattr(user, 'two_factor_enabled'):
            user.two_factor_enabled = settings["two_factor_enabled"]
        
        if "email_notifications" in settings:
            # Store in metadata or separate field
            if hasattr(user, 'metadata'):
                if not user.metadata:
                    user.metadata = {}
                user.metadata['email_notifications'] = settings["email_notifications"]
        
        user.updated_by = user_context.user_id
        self.db.commit()
        self.db.refresh(user)
        
        return user
    
    def get_profile(
        self,
        user_context: UserContext,
        user_id: int
    ) -> User:
        """
        Get user profile with preferences and settings.
        
        Args:
            user_context: Current user context
            user_id: User ID
            
        Returns:
            User object
        """
        user = self.repository.get_by_id(user_id)
        if not user:
            raise UserNotFoundError(user_id)
        
        # Users can view their own profile, or admins can view any profile
        if user_id != user_context.user_id:
            # Check if user has permission to view other users
            self.role_validator.validate_user_management(
                manager_role=user_context.role,
                target_user=user
            )
        
        return user
    
    # def register_chief_resident(
    #     self,
    #     tenant_id: int,
    #     username: str,
    #     email: str,
    #     password: str,
    #     first_name: str,
    #     last_name: str,
    #     department_id: int,
    #     assigned_from: datetime,
    #     assigned_to: Optional[datetime] = None,
    #     phone: Optional[str] = None,
    #     remarks: Optional[str] = None,
    #     request: Optional[Request] = None,
    #     user_context: Optional[UserContext] = None
    # ) -> ChiefResident:
    #     """
    #     Register a new chief resident in tenant schema (public endpoint, no auth required).
        
    #     Args:
    #         tenant_id: Tenant ID
    #         username: Username (unique per tenant)
    #         email: Email address (unique per tenant)
    #         password: Plain text password
    #         first_name: First name
    #         last_name: Last name
    #         department_id: Department ID
    #         assigned_from: Assignment start date
    #         assigned_to: Optional assignment end date
    #         phone: Optional phone number
    #         remarks: Optional remarks
    #         request: FastAPI request object for audit logging
    #         user_context: Optional user context for audit logging (if available)
            
    #     Returns:
    #         Created chief resident
            
    #     Raises:
    #         UserAlreadyExistsError: If username/email already exists
    #         UserNotFoundError: If department not found
    #         ValidationError: If assigned_to is before assigned_from
    #     """
        
    #     # Set tenant schema context
    #     set_tenant_schema_context_sync(self.db, tenant_id)
        
    #     # Check if username already exists in tenant (both in chief_resident table and auth_identity)
    #     existing_username = self.db.query(ChiefResident).filter(
    #         and_(
    #             ChiefResident.username == username,
    #             ChiefResident.tenant_id == tenant_id,
    #             ChiefResident.is_deleted == False
    #         )
    #     ).first()
    #     if existing_username:
    #         raise UserAlreadyExistsError("username", username)
        
    #     # Also check auth_identity for existing username (to catch orphaned entries)
    #     from models.auth_identity import AuthIdentity, LoginType
    #     existing_auth_username = self.db.query(AuthIdentity).filter(
    #         and_(
    #             AuthIdentity.username == username,
    #             AuthIdentity.tenant_id == tenant_id,
    #             AuthIdentity.login_type == LoginType.CHIEF_RESIDENT
    #         )
    #     ).first()
    #     if existing_auth_username:
    #         # If auth_identity exists, check if it points to a valid chief resident
    #         schema_name = get_tenant_schema_name(tenant_id)
    #         if existing_auth_username.reference_id:
    #             existing_cr_check = self.db.execute(
    #                 text(f"""
    #                     SELECT id FROM {schema_name}.mst_chief_resident
    #                     WHERE id = :id AND (is_deleted IS NULL OR is_deleted = false)
    #                 """),
    #                 {"id": existing_auth_username.reference_id}
    #             ).first()
    #             if existing_cr_check:
    #                 # Username exists and points to a valid chief resident - reject
    #                 raise UserAlreadyExistsError("username", username)
    #         # If auth_identity exists but doesn't point to a valid chief resident,
    #         # we'll update it later (orphaned entry cleanup)
        
    #     # Check if email already exists in tenant
    #     existing_email = self.db.query(ChiefResident).filter(
    #         and_(
    #             ChiefResident.email == email,
    #             ChiefResident.tenant_id == tenant_id,
    #             ChiefResident.is_deleted == False
    #         )
    #     ).first()
    #     if existing_email:
    #         raise UserAlreadyExistsError("email", email)
        
    #     # Verify department exists (in tenant schema)
    #     from models.department import Department
    #     from fastapi import HTTPException, status
    #     # text is already imported at the top of the file
        
    #     # Set tenant schema context to query department
    #     schema_name = get_tenant_schema_name(tenant_id)
    #     self.db.execute(text(f"SET search_path TO {schema_name}, core, public"))
        
    #     # Use raw SQL query with explicit schema qualification to ensure we query the correct schema
    #     # This is more reliable than relying on search_path alone
    #     result = self.db.execute(
    #         text(f"""
    #             SELECT id 
    #             FROM {schema_name}.departments
    #             WHERE id = :dept_id 
    #               AND tenant_id = :tenant_id 
    #               AND status = 'ACTIVE'
    #         """),
    #         {"dept_id": department_id, "tenant_id": tenant_id}
    #     ).first()
        
    #     if not result:
    #         # Try to verify the schema exists and has the table
    #         schema_check = self.db.execute(
    #             text(f"""
    #                 SELECT EXISTS (
    #                     SELECT 1 
    #                     FROM information_schema.tables 
    #                     WHERE table_schema = '{schema_name}' 
    #                     AND table_name = 'departments'
    #                 )
    #             """)
    #         ).scalar()
            
    #         if not schema_check:
    #             raise HTTPException(
    #                 status_code=status.HTTP_404_NOT_FOUND,
    #                 detail=f"Tenant schema '{schema_name}' not found or departments table does not exist"
    #             )
            
    #         # Check if department exists but is not ACTIVE
    #         inactive_check = self.db.execute(
    #             text(f"""
    #                 SELECT EXISTS (
    #                     SELECT 1 
    #                     FROM {schema_name}.departments
    #                     WHERE id = :dept_id AND tenant_id = :tenant_id
    #                 )
    #             """),
    #             {"dept_id": department_id, "tenant_id": tenant_id}
    #         ).scalar()
            
    #         if inactive_check:
    #             raise HTTPException(
    #                 status_code=status.HTTP_404_NOT_FOUND,
    #                 detail=f"Department with ID {department_id} exists but is not ACTIVE"
    #             )
            
    #         raise HTTPException(
    #             status_code=status.HTTP_404_NOT_FOUND,
    #             detail=f"Department with ID {department_id} not found in tenant {tenant_id}. Please verify the department exists and is ACTIVE."
    #         )
        
    #     # Validate assigned dates
    #     if assigned_to and assigned_to < assigned_from:
    #         raise ValueError("assigned_to must be after or equal to assigned_from")
        
    #     # Check if there's already an active chief resident for this department
    #     # The unique constraint uq_active_chief_resident_per_dept ensures only one active chief resident per department
    #     existing_active = self.db.execute(
    #         text(f"""
    #             SELECT id, username, email, first_name, last_name
    #             FROM {schema_name}.mst_chief_resident
    #             WHERE dept_id = :dept_id 
    #               AND tenant_id = :tenant_id
    #               AND is_active = true
    #               AND (is_deleted IS NULL OR is_deleted = false)
    #         """),
    #         {"dept_id": department_id, "tenant_id": tenant_id}
    #     ).first()
        
    #     if existing_active:
    #         # Deactivate the existing chief resident before creating a new one
    #         self.db.execute(
    #             text(f"""
    #                 UPDATE {schema_name}.mst_chief_resident
    #                 SET is_active = false,
    #                     updated_at = CURRENT_TIMESTAMP
    #                 WHERE id = :id
    #             """),
    #             {"id": existing_active[0]}
    #         )
    #         # Also deactivate the auth_identity entry if it exists
    #         from models.auth_identity import AuthIdentity, LoginType
    #         existing_auth = self.db.query(AuthIdentity).filter(
    #             and_(
    #                 AuthIdentity.login_type == LoginType.CHIEF_RESIDENT,
    #                 AuthIdentity.reference_id == existing_active[0],
    #                 AuthIdentity.tenant_id == tenant_id
    #             )
    #         ).first()
    #         if existing_auth:
    #             existing_auth.is_active = False
    #         self.db.commit()
        
    #     # Decrypt RSA-encrypted password (if RSA is configured)
    #     # The frontend encrypts passwords using RSA public key (JSEncrypt, PKCS#1 v1.5)
    #     # We decrypt here before passing to bcrypt hashing
    #     # Follow the same logic as register_initial_admin
    #     plain_password = password  # Default to using password as-is
    #     import os
    #     import logging
    #     logger = logging.getLogger(__name__)
        
    #     # Check if RSA key is configured
    #     from config.settings import settings
    #     has_rsa_key = (
    #         (hasattr(settings, 'RSA_PRIVATE_KEY_PATH') and settings.RSA_PRIVATE_KEY_PATH) or
    #         (hasattr(settings, 'RSA_PRIVATE_KEY_PEM') and settings.RSA_PRIVATE_KEY_PEM) or
    #         os.getenv('RSA_PRIVATE_KEY_PATH') or
    #         os.getenv('RSA_PRIVATE_KEY_PEM')
    #     )
        
    #     # If password looks encrypted (long base64 string) but RSA is not configured, that's an error
    #     if len(password) > 200 and not has_rsa_key:
    #         logger.error(f"RSA-encrypted password received but RSA key not configured for chief resident registration: {email}")
    #         raise ValueError("RSA private key not configured. Cannot decrypt encrypted password.")
        
    #     if has_rsa_key:
    #         try:
    #             from utils.rsa_crypto import decrypt_password, RSACryptoError
    #             plain_password = decrypt_password(password)
    #         except RSACryptoError as e:
    #             # Generic error for security - don't expose crypto errors
    #             logger.error(f"RSA decryption failed for chief resident registration: {email}: {str(e)}")
    #             raise ValueError("Invalid password format")
    #         except Exception as e:
    #             # Catch any unexpected errors during decryption
    #             logger.error(f"Unexpected error during RSA decryption for chief resident registration: {email}: {str(e)}")
    #             raise ValueError("Invalid password format")
        
    #     # Validate password strength (on decrypted password)
    #     is_valid, error_msg = validate_password_strength(plain_password)
    #     if not is_valid:
    #         raise ValueError(f"Invalid password format: {error_msg}")
        
    #     # Hash password (use plain_password, not the original encrypted password)
    #     password_hash = hash_password(plain_password)
        
    #     # Get username for audit fields (assigned_by_username, created_by_username)
    #     # Chief residents are independent - we don't use user_id from mst_users
    #     # For public registration, use "SYSTEM" as the creator
    #     username_for_audit = "SYSTEM"  # Public registration - no user context needed
        
    #     # Check which columns exist in mst_chief_resident table
    #     column_check = self.db.execute(
    #         text(f"""
    #             SELECT column_name 
    #             FROM information_schema.columns 
    #             WHERE table_schema = :schema_name 
    #               AND table_name = 'mst_chief_resident'
    #             ORDER BY column_name
    #         """),
    #         {"schema_name": schema_name}
    #     )
    #     existing_columns = {row[0] for row in column_check.fetchall()}
        
    #     # Build dynamic INSERT statement based on existing columns
    #     # Exclude user_id, assigned_by, created_by (old columns that reference mst_users)
    #     # Exclude permissions (chief residents use independent RBAC system, not mst_roles)
    #     base_columns = [
    #         "tenant_id", "dept_id", "username", "email", "password_hash",
    #         "first_name", "last_name", "phone", "status", "is_active",
    #         "assigned_from", "assigned_to", "remarks", "email_verified",
    #         "two_factor_enabled", "failed_login_attempts", "is_deleted",
    #         "created_at", "updated_at"
    #     ]
        
    #     # Only include username-based audit columns if they exist
    #     if "assigned_by_username" in existing_columns:
    #         base_columns.insert(-3, "assigned_by_username")  # Insert before is_deleted
    #     if "created_by_username" in existing_columns:
    #         base_columns.insert(-3, "created_by_username")  # Insert before is_deleted
        
    #     # Filter to only include columns that actually exist
    #     # Explicitly exclude permissions column (chief residents use independent RBAC)
    #     insert_columns = [col for col in base_columns if col in existing_columns]
        
    #     # Explicitly remove permissions if it exists (chief residents don't use mst_roles permissions)
    #     if "permissions" in insert_columns:
    #         insert_columns.remove("permissions")
        
    #     # Build placeholders
    #     placeholders = []
    #     values_dict = {
    #         "tenant_id": tenant_id,
    #         "dept_id": department_id,
    #         "username": username,
    #         "email": email,
    #         "password_hash": password_hash,
    #         "first_name": first_name,
    #         "last_name": last_name,
    #         "phone": phone,
    #         "assigned_from": assigned_from,
    #         "assigned_to": assigned_to,
    #         "remarks": remarks
    #     }
        
    #     for col in insert_columns:
    #         if col == "status":
    #             placeholders.append("'ACTIVE'")
    #         elif col == "is_active":
    #             placeholders.append("true")
    #         elif col == "email_verified":
    #             placeholders.append("false")
    #         elif col == "two_factor_enabled":
    #             placeholders.append("false")
    #         elif col == "failed_login_attempts":
    #             placeholders.append("0")
    #         elif col == "is_deleted":
    #             placeholders.append("false")
    #         elif col == "assigned_by_username":
    #             placeholders.append(":assigned_by_username")
    #             values_dict["assigned_by_username"] = username_for_audit
    #         elif col == "created_by_username":
    #             placeholders.append(":created_by_username")
    #             values_dict["created_by_username"] = username_for_audit
    #         elif col == "created_at" or col == "updated_at":
    #             placeholders.append("CURRENT_TIMESTAMP")
    #         elif col in values_dict:
    #             placeholders.append(f":{col}")
    #         else:
    #             # Column exists but not handled - this should not happen, but skip it to prevent errors
    #             # Log a warning for debugging
    #             import logging
    #             logger = logging.getLogger(__name__)
    #             logger.warning(f"Unhandled column '{col}' in mst_chief_resident INSERT, skipping")
    #             continue
        
    #     # Use raw SQL INSERT to avoid FK validation issues with schema context
    #     # This ensures we can insert into tenant schema while FK references core schema
    #     result = self.db.execute(
    #         text(f"""
    #             INSERT INTO {schema_name}.mst_chief_resident 
    #             ({', '.join(insert_columns)})
    #             VALUES 
    #             ({', '.join(placeholders)})
    #             RETURNING id
    #         """),
    #         values_dict
    #     )

    #     chief_resident_id = result.scalar()
    #     self.db.commit()  # Commit chief resident first
        
    #     # Fetch the created chief resident using raw SQL to avoid FK issues
    #     chief_resident_row = self.db.execute(
    #         text(f"""
    #             SELECT id, tenant_id, dept_id, username, email, password_hash, first_name, last_name, phone,
    #                    status, is_active, assigned_from, assigned_to, remarks, email_verified,
    #                    two_factor_enabled, failed_login_attempts, assigned_by_username, created_by_username,
    #                    is_deleted, created_at, updated_at
    #             FROM {schema_name}.mst_chief_resident
    #             WHERE id = :id
    #         """),
    #         {"id": chief_resident_id}
    #     ).first()
        
    #     # Verify password hash was stored correctly
    #     if chief_resident_row:
    #         stored_hash = chief_resident_row[5]  # password_hash is 6th column (index 5)
    #         logger.info(f"Password hash stored in DB: length={len(stored_hash) if stored_hash else 0}, "
    #                    f"prefix={stored_hash[:20] if stored_hash else 'None'}, "
    #                    f"matches_original={stored_hash == password_hash if stored_hash else False}, "
    #                    f"full_stored_hash={stored_hash}")
            
    #         # Test verification immediately after storage with multiple methods
    #         from utils.security import verify_password
    #         import bcrypt
            
    #         # Test 1: Using verify_password function
    #         test_verify = verify_password(password, stored_hash)
    #         logger.info(f"Immediate password verification test (verify_password): {test_verify}")
            
    #         # Test 2: Direct bcrypt check
    #         try:
    #             password_bytes = password.encode('utf-8')[:72]
    #             hash_bytes = stored_hash.encode('utf-8')
    #             direct_bcrypt_result = bcrypt.checkpw(password_bytes, hash_bytes)
    #             logger.info(f"Immediate password verification test (direct bcrypt): {direct_bcrypt_result}")
    #         except Exception as e:
    #             logger.error(f"Direct bcrypt test failed: {str(e)}")
            
    #         # Test 3: Compare original hash with stored hash byte-by-byte
    #         if stored_hash != password_hash:
    #             logger.error(f"HASH MISMATCH: Original hash != Stored hash")
    #             logger.error(f"Original hash: {password_hash}")
    #             logger.error(f"Stored hash: {stored_hash}")
    #             logger.error(f"Original length: {len(password_hash)}, Stored length: {len(stored_hash)}")
    #             # Check if they differ at specific positions
    #             for i, (orig_char, stored_char) in enumerate(zip(password_hash, stored_hash)):
    #                 if orig_char != stored_char:
    #                     logger.error(f"Hash differs at position {i}: original='{orig_char}' (ord={ord(orig_char)}), stored='{stored_char}' (ord={ord(stored_char)})")
    #                     break
        
    #     # Create a simple object to return (we'll map the row data)
    #     from types import SimpleNamespace
    #     chief_resident = SimpleNamespace(
    #         id=chief_resident_row[0],
    #         tenant_id=chief_resident_row[1],
    #         dept_id=chief_resident_row[2],
    #         username=chief_resident_row[3],
    #         email=chief_resident_row[4],
    #         password_hash=chief_resident_row[5],
    #         first_name=chief_resident_row[6],
    #         last_name=chief_resident_row[7],
    #         phone=chief_resident_row[8],
    #         status=chief_resident_row[9],
    #         is_active=chief_resident_row[10],
    #         assigned_from=chief_resident_row[11],
    #         assigned_to=chief_resident_row[12],
    #         remarks=chief_resident_row[13],
    #         email_verified=chief_resident_row[14],
    #         two_factor_enabled=chief_resident_row[15],
    #         failed_login_attempts=chief_resident_row[16],
    #         assigned_by_username=chief_resident_row[17],
    #         created_by_username=chief_resident_row[18],
    #         is_deleted=chief_resident_row[19],
    #         created_at=chief_resident_row[20],
    #         updated_at=chief_resident_row[21]
    #     )
        
    #     # Create or update auth_identity entry for the new chief resident using UPSERT
    #     # Use raw SQL with ON CONFLICT to handle race conditions and existing entries
    #     from models.auth_identity import LoginType
        
    #     # Use PostgreSQL's ON CONFLICT DO UPDATE (UPSERT) to handle existing entries

    #     # Reference the constraint by name to ensure it works correctly
    #     try:
    #         self.db.execute(
    #             text("""
    #                 INSERT INTO core.auth_identity (
    #                     login_type, reference_id, username, password_hash, tenant_id,
    #                     is_active, last_login, failed_login_attempts, account_locked_until,
    #                     created_at, updated_at
    #                 )
    #                 VALUES (
    #                     CAST(:login_type AS core.login_type_enum), :reference_id, :username, :password_hash, :tenant_id,
    #                     :is_active, :last_login, :failed_login_attempts, :account_locked_until,
    #                     CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
    #                 )
    #                 ON CONFLICT ON CONSTRAINT uq_auth_identity_login_type_username_tenant
    #                 DO UPDATE SET
    #                     reference_id = EXCLUDED.reference_id,
    #                     password_hash = EXCLUDED.password_hash,
    #                     is_active = EXCLUDED.is_active,
    #                     failed_login_attempts = EXCLUDED.failed_login_attempts,
    #                     account_locked_until = EXCLUDED.account_locked_until,
    #                     last_login = EXCLUDED.last_login,
    #                     updated_at = CURRENT_TIMESTAMP
    #             """),
    #             {
    #                 "login_type": LoginType.CHIEF_RESIDENT.value,
    #                 "reference_id": chief_resident.id,
    #                 "username": username,
    #                 "password_hash": password_hash,
    #                 "tenant_id": tenant_id,
    #                 "is_active": True,
    #                 "last_login": None,
    #                 "failed_login_attempts": 0,
    #                 "account_locked_until": None
    #             }
    #         )
    #         self.db.commit()
    #     except Exception as e:
    #         # If UPSERT fails, try to update manually
    #         self.db.rollback()
    #         # Delete the existing entry first, then insert
    #         self.db.execute(
    #             text("""
    #                 DELETE FROM core.auth_identity
    #                 WHERE login_type = CAST(:login_type AS core.login_type_enum)
    #                   AND username = :username
    #                   AND tenant_id = :tenant_id
    #             """),
    #             {
    #                 "login_type": LoginType.CHIEF_RESIDENT.value,
    #                 "username": username,
    #                 "tenant_id": tenant_id
    #             }
    #         )
    #         # Now insert the new entry
    #         self.db.execute(
    #             text("""
    #                 INSERT INTO core.auth_identity (
    #                     login_type, reference_id, username, password_hash, tenant_id,
    #                     is_active, last_login, failed_login_attempts, account_locked_until,
    #                     created_at, updated_at
    #                 )
    #                 VALUES (
    #                     CAST(:login_type AS core.login_type_enum), :reference_id, :username, :password_hash, :tenant_id,
    #                     :is_active, :last_login, :failed_login_attempts, :account_locked_until,
    #                     CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
    #                 )
    #             """),
    #             {
    #                 "login_type": LoginType.CHIEF_RESIDENT.value,
    #                 "reference_id": chief_resident.id,
    #                 "username": username,
    #                 "password_hash": password_hash,
    #                 "tenant_id": tenant_id,
    #                 "is_active": True,
    #                 "last_login": None,
    #                 "failed_login_attempts": 0,
    #                 "account_locked_until": None
    #             }
    #         )
    #         self.db.commit()
        
    #     # Note: Chief residents are created independently in mst_chief_resident table
    #     # They are NOT linked to mst_users and have no user_id reference.
    #     # Audit logging is skipped for public registration (user_context is None).
    #     # If audit logging is needed in the future, use a separate resource type (CHIEF_RESIDENT).
        
    #     return chief_resident

    def register_public_user(
        self,
        tenant_id: int,
        username: str,
        email: str,
        password: str,
        first_name: str,
        last_name: str,
        role_code: str,
        phone: Optional[str] = None,
        avatar: Optional[str] = None,
        department_ids: Optional[List[int]] = None,
        pgy_level: Optional[int] = None,
        cohort: Optional[str] = None,
        track: Optional[str] = None,
    ) -> User:
        """
        Unified public registration flow for Tenant Admin, Chief Resident, and Resident.

        Creates a record in core.mst_users and a corresponding tenant_users entry.
        For RESIDENT role, also creates an entry in tenant-specific residents table.
        """
        from sqlalchemy import text

        # Validate tenant
        tenant = self.repository.get_tenant(tenant_id)
        if not tenant:
            raise UserNotFoundError(tenant_id)

        # Prevent creating PLATFORM_ADMIN via public API
        from rbac.constants.permissions import ROLE_PLATFORM_ADMIN, ROLE_RESIDENT
        if role_code == ROLE_PLATFORM_ADMIN:
            raise RoleHierarchyError(
                manager_role="PUBLIC",
                target_role=ROLE_PLATFORM_ADMIN,
                detail="Creating Platform Admin users is not allowed via public registration."
            )

        # Check username/email uniqueness (global in core.mst_users)
        if self.repository.get_by_username(username):
            raise UserAlreadyExistsError("username", username)
        if self.repository.get_by_email(email):
            raise UserAlreadyExistsError("email", email)

        # Get core role
        role = self.repository.get_role_by_code(role_code)
        if not role:
            raise InvalidRoleError(role_code, "Role not found in system")

        # Resident-specific validation
        if role_code == ROLE_RESIDENT:
            if not pgy_level:
                raise InvalidRoleError(role_code, "pgy_level is required for RESIDENT role")
            if pgy_level < 1 or pgy_level > 7:
                raise ValidationError("pgy_level must be between 1 and 7")
            if not department_ids or len(department_ids) == 0:
                raise InvalidRoleError(role_code, "department_ids is required for RESIDENT role (at least one department)")

        # Decrypt RSA-encrypted password if configured
        plain_password = password
        import os
        import logging
        logger = logging.getLogger(__name__)
        from config.settings import settings
        has_rsa_key = (
            (hasattr(settings, 'RSA_PRIVATE_KEY_PATH') and settings.RSA_PRIVATE_KEY_PATH) or
            (hasattr(settings, 'RSA_PRIVATE_KEY_PEM') and settings.RSA_PRIVATE_KEY_PEM) or
            os.getenv('RSA_PRIVATE_KEY_PATH') or
            os.getenv('RSA_PRIVATE_KEY_PEM')
        )

        if len(password) > 200 and not has_rsa_key:
            logger.error(f"RSA-encrypted password received but RSA key not configured for registration: {email}")
            raise ValueError("RSA private key not configured. Cannot decrypt encrypted password.")

        if has_rsa_key:
            try:
                from utils.rsa_crypto import decrypt_password, RSACryptoError
                plain_password = decrypt_password(password)
            except RSACryptoError:
                logger.error(f"RSA decryption failed for registration: {email}")
                raise ValueError("Invalid password format")
            except Exception:
                logger.error(f"Unexpected error during RSA decryption for registration: {email}")
                raise ValueError("Invalid password format")

        # Validate password strength
        is_valid, error_msg = validate_password_strength(plain_password)
        if not is_valid:
            raise ValueError(f"Invalid password format: {error_msg}")

        # Hash password
        password_hash = hash_password(plain_password)

        # Create core user
        user_data = {
            "tenant_id": tenant_id,
            "username": username,
            "email": email,
            "password_hash": password_hash,
            "first_name": first_name,
            "last_name": last_name,
            "phone": phone,
            "avatar": avatar,
            "role_id": role.id,
            "status": "ACTIVE",
            "auth_provider": "LOCAL",
            "email_verified": False,
            "two_factor_enabled": False,
        }

        user = self.repository.create(user_data)
        self.db.flush()

        # Tenant-specific role id lookup
        schema_name = get_tenant_schema_name(tenant_id)
        tenant_role_result = self.db.execute(
            text(f"""
                SELECT id FROM {schema_name}.roles
                WHERE tenant_id = :tenant_id
                  AND role_code = :role_code
                  AND is_active = true
                LIMIT 1
            """),
            {"tenant_id": tenant_id, "role_code": role_code}
        ).first()

        if not tenant_role_result:
            raise InvalidRoleError(
                role_code,
                f"Tenant-specific role not found in {schema_name}.roles table"
            )

        tenant_role_id = tenant_role_result[0]

        # Insert into tenant_users
        self.db.execute(
            text(f"""
                INSERT INTO {schema_name}.tenant_users
                (core_user_id, tenant_id, role_id, department_ids, pgy_level, cohort, track, status, created_by, created_at, updated_at)
                VALUES
                (:core_user_id, :tenant_id, :role_id, :department_ids, :pgy_level, :cohort, :track, :status, :created_by, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
            """),
            {
                "core_user_id": user.id,
                "tenant_id": tenant_id,
                "role_id": tenant_role_id,
                "department_ids": department_ids or [],
                "pgy_level": pgy_level,
                "cohort": cohort.upper() if cohort else None,
                "track": track,
                "status": "ACTIVE",
                "created_by": None
            }
        )

        # If resident, also create residents entry
        if role_code == ROLE_RESIDENT:
            primary_dept = department_ids[0] if department_ids else None
            self.db.execute(
                text(f"""
                    INSERT INTO {schema_name}.residents
                    (core_user_id, tenant_id, department_id, pgy_level, cohort, track, status, created_at, updated_at)
                    VALUES
                    (:core_user_id, :tenant_id, :department_id, :pgy_level, :cohort, :track, 'Active', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
                """),
                {
                    "core_user_id": user.id,
                    "tenant_id": tenant_id,
                    "department_id": primary_dept,
                    "pgy_level": pgy_level,
                    "cohort": cohort.upper() if cohort else None,
                    "track": track
                }
            )

        self.db.commit()
        self.db.refresh(user)

        return user

