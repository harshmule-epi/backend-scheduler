"""
Local JWT Authentication Provider
Phase 1: Local authentication with JWT tokens stored in database
"""
import uuid
import logging
import hashlib
import time
from datetime import datetime, timedelta
from typing import Dict, Any, Optional, List
from jose import jwt, JWTError
from sqlalchemy.orm import Session
from sqlalchemy import and_, text, Table, Column, Integer, String, Boolean, DateTime

from config.settings import settings
from config.database import Base
from models.user import User
from models.role import Role
from models.tenant import Tenant
from models.department import Department
from models.token_blacklist import TokenBlacklist
from models.refresh_token import RefreshToken
from models.password_reset_token import PasswordResetToken
from utils.security import verify_password, hash_password, validate_password_strength
from rbac.core.tenant_rbac import TenantRBAC
from rbac.constants.permissions import organize_permissions_by_action, compress_permissions
from authentication_service.exceptions import (
    AuthenticationError,
    InvalidTokenError,
    ValidationError,
    DuplicateUserError,
    AccountLockedError,
    AccountDisabledError
)


class LocalJWTProvider:
    """
    Local JWT authentication provider.
    Handles authentication using passwords stored in database and JWT tokens.
    """
    
    def __init__(self, db: Session):
        self.db = db
        self.secret_key = settings.JWT_SECRET_KEY
        self.algorithm = settings.JWT_ALGORITHM
        self.access_token_expire_minutes = settings.ACCESS_TOKEN_EXPIRE_MINUTES
        self.refresh_token_expire_days = settings.REFRESH_TOKEN_EXPIRE_DAYS
    
    def _generate_token_id(self) -> str:
        """Generate unique token ID (jti claim)"""
        return str(uuid.uuid4())
    
    def _get_tenant_schema_name(self, tenant_id: int) -> str:
        """Get tenant schema name from tenant ID"""
        return f"tenant_{tenant_id}"
    
    def _create_access_token(
        self, 
        user_id: int,
        email: str,
        username: str,
        role_code: str,
        role_id: Optional[int],
        permissions: list,
        tenant: Tenant, 
        department_id: Optional[int] = None,
        department_name: Optional[str] = None,
        department_ids: Optional[List[int]] = None,
        user_type: str = "USER"
    ) -> str:
        """
        Create JWT access token with user context.
        
        Args:
            user_id: User ID (from mst_users or mst_chief_resident)
            email: User email
            username: Username
            role_code: Role code (e.g., "TENANT_ADMIN", "CHIEF_RESIDENT", "PROGRAM_DIRECTOR")
            role_id: Role ID (None for Chief Residents)
            permissions: List of permission strings
            tenant: Tenant object
            department_id: Optional department ID
            department_name: Optional department name
            user_type: User type ("USER" for mst_users, "CHIEF_RESIDENT" for mst_chief_resident)
            
        Returns:
            JWT token string
        """
        # Always sort permissions by action: read -> write -> create -> delete
        permissions = organize_permissions_by_action(permissions or [])
        compressed_permissions = compress_permissions(permissions)
        token_id = self._generate_token_id()
        now = datetime.utcnow()
        expire = now + timedelta(minutes=self.access_token_expire_minutes)
        
        payload = {
            "sub": str(user_id),  # Subject (user ID)
            "jti": token_id,  # JWT ID
            "email": email,
            "username": username,
            "tenant_id": tenant.id,
            "tenant_name": tenant.tenant_name,
            "department_ids": department_ids,
            "department_name": department_name,
            "role_id": role_id,
            "role": role_code,
            "permissions_compact": compressed_permissions,
            "user_type": user_type,  # "USER" or "CHIEF_RESIDENT"
            "auth_provider": "LOCAL",
            "token_type": "access",
            "iat": int(now.timestamp()),
            "exp": int(expire.timestamp())
        }
        
        return jwt.encode(payload, self.secret_key, algorithm=self.algorithm)
    
    def _create_refresh_token(
        self, 
        user_id: int, 
        tenant: Tenant, 
        role_id: Optional[int],
        user_type: str = "USER"
    ) -> tuple[str, str]:
        """
        Create JWT refresh token and store in database.
        
        Args:
            user_id: User ID (from mst_users or mst_chief_resident)
            tenant: Tenant object
            role_id: Role ID (None for Chief Residents)
            user_type: User type ("USER" or "CHIEF_RESIDENT")
            
        Returns:
            Tuple of (refresh_token_string, token_id)
        """
        token_id = self._generate_token_id()
        now = datetime.utcnow()
        expire = now + timedelta(days=self.refresh_token_expire_days)
        
        payload = {
            "sub": str(user_id),
            "jti": token_id,
            "tenant_id": tenant.id,
            "role_id": role_id,
            "user_type": user_type,
            "token_type": "refresh",
            "auth_provider": "LOCAL",
            "iat": int(now.timestamp()),
            "exp": int(expire.timestamp())
        }
        
        refresh_token = jwt.encode(payload, self.secret_key, algorithm=self.algorithm)
        
        # Store refresh token in database
        try:
            # Clear any previous aborted transaction to ensure session is usable
            try:
                self.db.rollback()
            except Exception:
                pass

            db_refresh_token = RefreshToken(
                token_id=token_id,
                user_id=user_id,
                tenant_id=tenant.id,
                user_type=user_type,  # Set user_type to avoid NOT NULL constraint violation
                issued_at=now,
                expires_at=expire,
                is_active=True
            )
            self.db.add(db_refresh_token)
            self.db.commit()
        except Exception as e:
            try:
                self.db.rollback()
            except Exception:
                pass
            logger = logging.getLogger(__name__)
            logger.error(f"Failed to create refresh token: {str(e)}")
            raise
        
        return refresh_token, token_id
    def login(self, username: str, password: str, tenant_id: int) -> Dict[str, Any]:
        """
        Simplified authentication flow.
        
        Args:
            username: User email address
            password: User password
            tenant_id: Tenant ID
            
        Returns:
            Dict containing access_token, refresh_token, and user info
        """
        import time
        logger = logging.getLogger(__name__)
        
        # Step 1: Input Validation
        if not username or not password:
            raise ValidationError("Email and password are required")
        
        if not tenant_id:
            raise ValidationError("Tenant ID is required")
        
        # Step 2: Check user in mst_users table
        user = self.db.query(User).filter(
            and_(User.email == username, User.tenant_id == tenant_id)
        ).first()
        
        if not user:
            # Generic error for security
            time.sleep(0.2)
            raise AuthenticationError("Invalid credentials")
        
        logger.info(f"User found in mst_users: id={user.id}, email={user.email}, status={user.status}")
        
        # Step 3: Validate user - Password Authentication, Status, and RBAC
        
        # 3.1: Check user status
        if user.status != "ACTIVE":
            raise AccountDisabledError("Account disabled")
        
        # 3.2: Check account lockout
        if hasattr(user, 'account_locked_until') and user.account_locked_until:
            if user.account_locked_until > datetime.utcnow():
                raise AccountLockedError("Account temporarily locked")
        
        # 3.3: Verify password exists
        if not user.password_hash:
            logger.error(f"User has no password_hash: id={user.id}, email={user.email}")
            raise AuthenticationError("Invalid credentials")
        
        # 3.4: Verify password
        logger.info(f"Verifying password for user: id={user.id}, email={user.email}")
        
        if not verify_password(password, user.password_hash):
            logger.warning(f"Password verification failed for user: id={user.id}, email={user.email}")
            
            # Increment failed attempts
            user.failed_login_attempts = (user.failed_login_attempts or 0) + 1
            
            # Lock account after max attempts
            if user.failed_login_attempts >= settings.MAX_FAILED_LOGIN_ATTEMPTS:
                user.account_locked_until = datetime.utcnow() + timedelta(
                    minutes=settings.ACCOUNT_LOCKOUT_DURATION_MINUTES
                )
            
            self.db.commit()
            
            # Timing attack prevention
            time.sleep(0.2)
            raise AuthenticationError("Invalid credentials")
        
        # 3.5: Load and verify role (RBAC)
        if not user.role_id:
            raise AuthenticationError("User has no assigned role")
        
        role = self.db.query(Role).filter(Role.id == user.role_id).first()
        if not role:
            raise AuthenticationError("Invalid role assignment")
        
        if not role.is_active:
            raise AuthenticationError("Role has been deactivated")
        
        # Get role details
        role_code = role.role_code
        role_id = role.id
        
        # Get permissions from role
        permissions = role.permissions if isinstance(role.permissions, list) else []
        
        # Organize permissions by action type
        from rbac.constants.permissions import organize_permissions_by_action
        permissions = organize_permissions_by_action(permissions)
        
        logger.info(f"User authenticated successfully: id={user.id}, role={role_code}")
        
        # Step 4: Query Tenant table by tenant_id
        tenant = self.db.query(Tenant).filter(Tenant.id == tenant_id).first()
        if not tenant:
            raise AuthenticationError("Invalid credentials")
        
        if tenant.status != "ACTIVE":
            raise AuthenticationError("Account suspended")
        
        logger.info(f"Tenant validated: id={tenant.id}, name={tenant.tenant_name}, status={tenant.status}")
        
        # Step 5 & 6: Check user existence in tenant_users and get departments
        department_ids = None
        departments = None
        
        try:
            # Get tenant schema name
            tenant_schema = self._get_tenant_schema_name(tenant.id)
            logger.info(f"Using tenant schema: {tenant_schema}")
            
            # Rollback any pending transaction before starting fresh queries
            try:
                self.db.rollback()
            except Exception:
                pass
            
            # Set search_path to tenant schema
            try:
                self.db.execute(text(f"SET search_path TO {tenant_schema}, core, public"))
                logger.info(f"Set search_path to {tenant_schema}")
            except Exception as e:
                logger.warning(f"Failed to set search_path: {str(e)}")
            
            # Step 5: Query tenant_users table directly to get tenant_user_id
            tenant_user_id = None
            try:
                result = self.db.execute(
                    text(f"""
                        SELECT id 
                        FROM {tenant_schema}.tenant_users 
                        WHERE core_user_id = :core_user_id 
                        AND tenant_id = :tenant_id
                        AND (is_deleted IS NULL OR is_deleted = false)
                        LIMIT 1
                    """),
                    {"core_user_id": user.id, "tenant_id": tenant.id}
                ).first()
                
                if result:
                    tenant_user_id = result[0]
                    logger.info(f"Found tenant_user: core_user_id={user.id}, tenant_user_id={tenant_user_id}")
                else:
                    logger.warning(f"No tenant_user found for core_user_id={user.id} in tenant_{tenant.id}")
            except Exception as e:
                logger.error(f"Error querying tenant_users for core_user_id={user.id}: {str(e)}")
                try:
                    self.db.rollback()
                except Exception:
                    pass
                tenant_user_id = None
            
            # Step 6: If tenant_user exists, get department_ids and resolve names
            if tenant_user_id:
                try:
                    logger.info(f"Querying department_ids for tenant_user_id={tenant_user_id}")
                    
                    # Get department_ids column (JSON array) from tenant_users
                    dept_result = self.db.execute(
                        text(f"""
                            SELECT department_ids 
                            FROM {tenant_schema}.tenant_users 
                            WHERE id = :tenant_user_id
                        """),
                        {"tenant_user_id": tenant_user_id}
                    ).first()
                    
                    if dept_result and dept_result[0]:
                        # department_ids is JSON array, convert to Python list
                        department_ids = dept_result[0] if isinstance(dept_result[0], list) else []
                        logger.info(f"Department IDs from {tenant_schema}.tenant_users: {department_ids}")
                        
                        # Resolve department names if we have IDs
                        if department_ids and len(department_ids) > 0:
                            try:
                                # Query departments table to get names
                                dept_rows = self.db.execute(
                                    text(f"""
                                        SELECT id, name 
                                        FROM {tenant_schema}.departments 
                                        WHERE id = ANY(:ids)
                                    """),
                                    {"ids": department_ids}
                                ).fetchall()
                                
                                logger.info(f"Found {len(dept_rows)} departments in {tenant_schema}.departments")
                                
                                # Build structured departments list
                                departments = []
                                for row in dept_rows:
                                    dept_id = row[0]
                                    dept_name = row[1]
                                    departments.append({
                                        "department_id": dept_id,
                                        "department_name": dept_name
                                    })
                                    logger.info(f"Mapped department: id={dept_id}, name={dept_name}")
                                
                                # Check for missing departments
                                found_ids = [r[0] for r in dept_rows]
                                missing_ids = [did for did in department_ids if did not in found_ids]
                                if missing_ids:
                                    logger.warning(f"Department IDs not found in departments table: {missing_ids}")
                                    
                            except Exception as e:
                                logger.error(f"Error resolving department names: {str(e)}")
                                try:
                                    self.db.rollback()
                                except Exception:
                                    pass
                                departments = None
                        else:
                            logger.warning(f"department_ids is empty for tenant_user_id={tenant_user_id}")
                    else:
                        logger.warning(f"No department_ids found for tenant_user_id={tenant_user_id}")
                        department_ids = None
                        
                except Exception as e:
                    logger.error(f"Error getting department_ids: {str(e)}")
                    try:
                        self.db.rollback()
                    except Exception:
                        pass
                    department_ids = None
                    
        except Exception as e:
            logger.error(f"Error in tenant_users/departments resolution: {str(e)}")
            try:
                self.db.rollback()
            except Exception:
                pass
            department_ids = None
            departments = None
        
        # Generate JWT Tokens
        access_token = self._create_access_token(
            user_id=user.id,
            email=user.email,
            username=user.username,
            role_code=role_code,
            role_id=role_id,
            permissions=permissions,
            tenant=tenant,
            department_id=department_ids[0] if department_ids and len(department_ids) > 0 else None,
            department_name=departments[0]["department_name"] if departments and len(departments) > 0 else None,
            department_ids=department_ids,
            user_type="USER"
        )
        
        refresh_token, refresh_token_id = self._create_refresh_token(
            user_id=user.id,
            tenant=tenant,
            role_id=role_id,
            user_type="USER"
        )
        
        # Update user record
        user.last_login = datetime.utcnow()
        user.failed_login_attempts = 0
        if hasattr(user, 'account_locked_until'):
            user.account_locked_until = None
        self.db.commit()
        
        logger.info(f"Login successful: user_id={user.id}, role={role_code}, departments={department_ids}")
        
        # Step 7: Build Response
        return {
            "access_token": access_token,
            "refresh_token": refresh_token,
            "expires_in": self.access_token_expire_minutes * 60,
            "token_type": "Bearer",
            "user": {
                "id": user.id,
                "email": user.email,
                "username": user.username,
                "first_name": user.first_name,
                "last_name": user.last_name,
                "role": role_code,
                "permissions": permissions,
                "department_ids": department_ids,
                "departments": departments,
                "tenant_id": tenant.id,
                "tenant_name": tenant.tenant_name,
                "user_type": role_code
            },
            "meta": {
                "tenant_id": str(tenant.id) if tenant else None,
                "departments": departments
            }
        }

    def register(self, user_data: Dict[str, Any]) -> Dict[str, Any]:
        """Register a new user"""
        # Validate required fields
        required_fields = ["email", "password", "tenant_id", "first_name", "last_name", "role_id"]
        for field in required_fields:
            if field not in user_data:
                raise ValidationError(f"{field} is required")
        
        # Validate password strength
        is_valid, error_msg = validate_password_strength(user_data["password"])
        if not is_valid:
            raise ValidationError(error_msg)
        
        # Check for duplicate user
        existing_user = self.db.query(User).filter(
            and_(User.email == user_data["email"], User.tenant_id == user_data["tenant_id"])
        ).first()
        if existing_user:
            raise DuplicateUserError("User already exists")
        
        # Verify tenant exists
        tenant = self.db.query(Tenant).filter(Tenant.id == user_data["tenant_id"]).first()
        if not tenant or tenant.status != "ACTIVE":
            raise ValidationError("Invalid tenant")
        
        # Verify role exists
        role = self.db.query(Role).filter(Role.id == user_data["role_id"]).first()
        if not role:
            raise ValidationError(f"Invalid role_id: {user_data['role_id']}")
        if not role.is_active:
            raise ValidationError(f"Role {role.role_code} is not active")
        
        # Hash password
        password_hash = hash_password(user_data["password"])
        
        # Create user
        new_user = User(
            email=user_data["email"],
            username=user_data.get("username", user_data["email"]),
            password_hash=password_hash,
            tenant_id=user_data["tenant_id"],
            role_id=user_data["role_id"],
            first_name=user_data["first_name"],
            last_name=user_data["last_name"],
            phone=user_data.get("phone"),
            auth_provider="LOCAL",
            status="ACTIVE",
            email_verified=False,
            created_by=user_data.get("created_by")
        )
        
        self.db.add(new_user)
        self.db.commit()
        self.db.refresh(new_user)

        # If department_ids provided, create UserAccessControl rows
        try:
            dept_ids = user_data.get("department_ids")
            if dept_ids:
                from models.user_access_control import UserAccessControl
                first = True
                for dept in dept_ids:
                    uac = UserAccessControl(
                        user_id=new_user.id,
                        tenant_id=new_user.tenant_id,
                        hospital_id=None,
                        department_id=dept,
                        program_id=None,
                        granted_by=user_data.get("created_by"),
                        access_level="DEPARTMENT",
                        permissions=[],
                        is_primary=first,
                        status="ACTIVE"
                    )
                    self.db.add(uac)
                    first = False
                self.db.commit()
        except Exception:
            self.db.rollback()

        return {
            "user_id": new_user.id,
            "email": new_user.email,
            "message": "User registered successfully"
        }
    
    def validate_token(self, token: str) -> Dict[str, Any]:
        """Validate and decode JWT token"""
        try:
            payload = jwt.decode(
                token,
                self.secret_key,
                algorithms=[self.algorithm],
                options={
                    "verify_signature": True,
                    "verify_exp": True,
                    "verify_iat": True
                }
            )
            
            # Verify token type
            if payload.get("token_type") != "access":
                raise InvalidTokenError("Invalid token type")
            
            # Check blacklist
            token_id = payload.get("jti")
            if token_id:
                blacklisted = self.db.query(TokenBlacklist).filter(
                    TokenBlacklist.token_id == token_id
                ).first()
                if blacklisted:
                    raise InvalidTokenError("Token has been revoked")
            
            return payload
            
        except jwt.ExpiredSignatureError:
            raise InvalidTokenError("Token has expired")
        except JWTError as e:
            raise InvalidTokenError(f"Invalid token: {str(e)}")
    
    def refresh_token(self, refresh_token: str, user_id: int, tenant_id: int) -> Dict[str, Any]:
        """Generate new access token from refresh token"""
        try:
            # Decode refresh token
            payload = jwt.decode(
                refresh_token,
                self.secret_key,
                algorithms=[self.algorithm]
            )
            
            # Verify token type
            if payload.get("token_type") != "refresh":
                raise InvalidTokenError("Invalid token type")
            
            # Verify user and tenant match
            if int(payload.get("sub")) != user_id:
                raise InvalidTokenError("Token user mismatch")
            
            if payload.get("tenant_id") != tenant_id:
                raise InvalidTokenError("Token tenant mismatch")
            
            # Check blacklist
            token_id = payload.get("jti")
            if token_id:
                blacklisted = self.db.query(TokenBlacklist).filter(
                    TokenBlacklist.token_id == token_id
                ).first()
                if blacklisted:
                    raise InvalidTokenError("Token has been revoked")
            
            # Verify refresh token in database
            db_refresh_token = self.db.query(RefreshToken).filter(
                RefreshToken.token_id == token_id
            ).first()
            
            if not db_refresh_token or not db_refresh_token.is_active:
                raise InvalidTokenError("Invalid refresh token")
            
            if db_refresh_token.expires_at < datetime.utcnow():
                raise InvalidTokenError("Refresh token expired")
            
            # Update refresh token usage
            db_refresh_token.last_used_at = datetime.utcnow()
            db_refresh_token.use_count += 1
            self.db.commit()
            
            # Get user type from token payload
            user_type = payload.get("user_type", "USER")
            
            tenant = self.db.query(Tenant).filter(Tenant.id == tenant_id).first()
            if not tenant:
                raise InvalidTokenError("Invalid tenant")
            
            if user_type == "CHIEF_RESIDENT":
                # Reload Chief Resident context
                schema_name = self._get_tenant_schema_name(tenant_id)
                self.db.execute(text(f"SET search_path TO {schema_name}, core, public"))
                
                chief_resident_table = Table(
                    'mst_chief_resident',
                    Base.metadata,
                    Column('id', Integer),
                    Column('tenant_id', Integer),
                    Column('dept_id', Integer),
                    Column('username', String),
                    Column('email', String),
                    Column('first_name', String),
                    Column('last_name', String),
                    Column('status', String),
                    Column('is_active', Boolean),
                    schema=schema_name,
                    extend_existing=True
                )
                
                result = self.db.execute(
                    chief_resident_table.select().where(
                        and_(
                            chief_resident_table.c.id == user_id,
                            chief_resident_table.c.tenant_id == tenant_id,
                            chief_resident_table.c.is_active == True
                        )
                    )
                ).first()
                
                if not result or result.status != "ACTIVE":
                    raise InvalidTokenError("Chief Resident not found or inactive")
                
                # Get Chief Resident permissions from tenant-scoped roles table
                tenant_rbac = TenantRBAC(self.db)
                permissions = tenant_rbac.get_permissions("CHIEF_RESIDENT", tenant_id)
                role_code = "CHIEF_RESIDENT"
                
                # Generate new access token
                access_token = self._create_access_token(
                    user_id=user_id,
                    email=result.email,
                    username=result.username,
                    role_code=role_code,
                    role_id=None,
                    permissions=permissions,
                    tenant=tenant,
                    department_id=result.dept_id,
                    department_name=None,
                    department_ids=[result.dept_id] if result.dept_id else None,
                    user_type=user_type
                )
            else:
                # Reload regular user context
                user = self.db.query(User).filter(
                    and_(User.id == user_id, User.tenant_id == tenant_id)
                ).first()
                
                if not user or user.status != "ACTIVE":
                    raise InvalidTokenError("User not found or inactive")
                
                role = self.db.query(Role).filter(Role.id == user.role_id).first()
                if not role:
                    raise InvalidTokenError("Invalid role")
                role_id = role.id
                # Get permissions from role
                permissions = role.permissions if isinstance(role.permissions, list) else []
                
                # Generate new access token
                # Try to include all department IDs associated with the user
                department_ids = None
                try:
                    from user_management.repository.user_repository import UserRepository
                    repo = UserRepository(self.db)
                    # First try to get from tenant_users table (tenant-specific department mapping)
                    department_ids = repo.get_user_departments(user.id, tenant_id)
                    # Fallback to primary department if list is empty
                    if department_ids is not None and len(department_ids) == 0:
                        primary_dept = repo.get_user_department(user.id)
                        department_ids = [primary_dept] if primary_dept else None
                    
                    # Try to also fetch from tenant_users table if it exists (optional enhancement)
                    try:
                        from tenant_management.repository.tenant_user_repository import TenantUserRepository
                        tenant_repo = TenantUserRepository(self.db, tenant_id)
                        tenant_departments = tenant_repo.get_departments(user.id)
                        if tenant_departments:
                            if department_ids:
                                department_ids = list(set(department_ids + tenant_departments))
                            else:
                                department_ids = tenant_departments
                    except Exception as e:
                        # tenant_users table might not exist - rollback to clear aborted transaction and continue
                        try:
                            self.db.rollback()
                        except Exception:
                            pass
                        logger.debug(f"Could not fetch from tenant_users during refresh: {str(e)}")
                        pass
                except Exception as e:
                    logger.error(f"Error fetching departments during refresh: {str(e)}")
                    try:
                        self.db.rollback()
                    except Exception:
                        pass
                    department_ids = None
                

                access_token = self._create_access_token(
                    user_id=user.id,
                    email=user.email,
                    username=user.username,
                    role_code=role.role_code,
                    role_id=role_id,
                    permissions=permissions,
                    tenant=tenant,
                    department_id=None,
                    department_name=None,
                    department_ids=department_ids,
                    user_type=user_type
                )
            
            return {
                "access_token": access_token,
                "expires_in": self.access_token_expire_minutes * 60,
                "token_type": "Bearer"
            }
            
        except jwt.ExpiredSignatureError:
            raise InvalidTokenError("Refresh token expired")
        except JWTError as e:
            raise InvalidTokenError(f"Invalid refresh token: {str(e)}")
    
    def reset_password(
        self, 
        email: str, 
        tenant_id: int, 
        user_id: Optional[int] = None,
        user_type: Optional[str] = None,
        username: Optional[str] = None,
        user: Optional[User] = None
    ) -> Dict[str, Any]:
        """
        Initiate password reset process.
        
        Args:
            email: User email address (used for sending email)
            tenant_id: Tenant ID
            user_id: Optional user ID (for non-USER types like CHIEF_RESIDENT, RESIDENT)
            user_type: Optional user type (USER, CHIEF_RESIDENT, RESIDENT)
            username: Optional username for email personalization
            user: Optional User object (if provided, used for email personalization - for backward compatibility)
        """
        from sqlalchemy import text, Table, Column, Integer, String, Boolean, DateTime
        from sqlalchemy.orm import declarative_base
        Base = declarative_base()
        
        logger = logging.getLogger(__name__)
        
        # Determine user_type and get user information
        user_name = None
        user_email = email
        actual_user_id = user_id
        actual_user_type = user_type or "USER"
        
        # If user object provided (backward compatibility), use it
        if user:
            actual_user_id = user.id
            actual_user_type = "USER"
            user_email = user.email
            user_name = f"{user.first_name} {user.last_name}".strip() if user.first_name or user.last_name else None
            username = username or user.username
        elif user_type == "CHIEF_RESIDENT" and user_id:
            # Fetch chief resident information
            try:
                schema_name = self._get_tenant_schema_name(tenant_id)
                self.db.execute(text(f"SET search_path TO {schema_name}, core, public"))
                
                result = self.db.execute(
                    text(f"""
                        SELECT id, email, username, first_name, last_name, status 
                        FROM {schema_name}.mst_chief_resident 
                        WHERE id = :user_id 
                          AND tenant_id = :tenant_id
                          AND (is_deleted IS NULL OR is_deleted = false)
                    """),
                    {"user_id": user_id, "tenant_id": tenant_id}
                ).first()
                
                if result:
                    user_email = result.email or email
                    username = username or result.username
                    user_name = f"{result.first_name or ''} {result.last_name or ''}".strip() or None
                    actual_user_id = result.id
            except Exception as e:
                logger.error(f"Error fetching chief resident for password reset: {str(e)}")
                # Continue with provided email
        elif user_type == "RESIDENT" and user_id:
            # Fetch resident information
            try:
                schema_name = self._get_tenant_schema_name(tenant_id)
                self.db.execute(text(f"SET search_path TO {schema_name}, core, public"))
                
                result = self.db.execute(
                    text(f"""
                        SELECT id, email, username, first_name, last_name, status 
                        FROM {schema_name}.residents 
                        WHERE id = :user_id 
                          AND tenant_id = :tenant_id
                          AND (is_deleted IS NULL OR is_deleted = false)
                    """),
                    {"user_id": user_id, "tenant_id": tenant_id}
                ).first()
                
                if result:
                    user_email = result.email or email
                    username = username or result.username
                    user_name = f"{result.first_name or ''} {result.last_name or ''}".strip() or None
                    actual_user_id = result.id
            except Exception as e:
                logger.error(f"Error fetching resident for password reset: {str(e)}")
                # Continue with provided email
        elif not user_id:
            # Try to find user in mst_users by email (backward compatibility)
            user = self.db.query(User).filter(
                and_(User.email == email, User.tenant_id == tenant_id)
            ).first()
            
            if user:
                actual_user_id = user.id
                actual_user_type = "USER"
                user_email = user.email
                user_name = f"{user.first_name} {user.last_name}".strip() if user.first_name or user.last_name else None
                username = username or user.username
        
        # Always return success to prevent enumeration
        if actual_user_id:
            # Generate reset token
            reset_token = str(uuid.uuid4())
            token_hash = hashlib.sha256(reset_token.encode()).hexdigest()
            
            # Store reset token
            expires_at = datetime.utcnow() + timedelta(
                minutes=settings.PASSWORD_RESET_TOKEN_EXPIRE_MINUTES
            )
            
            try:
                reset_token_record = PasswordResetToken(
                    token_hash=token_hash,
                    user_id=actual_user_id,
                    tenant_id=tenant_id,
                    user_type=actual_user_type,
                    expires_at=expires_at,
                    is_used=False
                )
                self.db.add(reset_token_record)
                self.db.commit()
                
                # Send password reset email
                try:
                    from utils.email_service import email_service
                    
                    # Get tenant name for email personalization
                    tenant = self.db.query(Tenant).filter(Tenant.id == tenant_id).first()
                    tenant_name = tenant.tenant_name if tenant else None
                    
                    # Send email with reset token
                    email_sent = email_service.send_password_reset_email(
                        to_email=user_email,
                        reset_token=reset_token,
                        user_name=user_name,
                        username=username,
                        tenant_name=tenant_name
                    )
                    
                    if not email_sent:
                        # Log warning but don't fail the request (security: always return success)
                        logger.warning(f"Failed to send password reset email to {user_email}, but token was generated")
                except Exception as e:
                    # Log error but don't fail the request (security: always return success)
                    logger.error(f"Error sending password reset email to {user_email}: {str(e)}")
            except Exception as e:
                self.db.rollback()
                logger.error(f"Error creating password reset token: {str(e)}")
        
        return {
            "success": True,
            "message": "If username exists, reset instructions sent"
        }
    
    def verify_reset_token(self, token: str) -> Dict[str, Any]:
        """
        Verify password reset token validity.
        
        Checks:
            - Token hash matches
            - Token not expired
            - Token not used
        """
        from datetime import datetime
        
        # Hash the provided token
        token_hash = hashlib.sha256(token.encode()).hexdigest()
        
        # Find token in database
        reset_token_record = self.db.query(PasswordResetToken).filter(
            PasswordResetToken.token_hash == token_hash
        ).first()
        
        if not reset_token_record:
            return {
                "success": True,
                "valid": False,
                "message": "Invalid or expired reset token"
            }
        
        # Check if token is already used
        if reset_token_record.is_used:
            return {
                "success": True,
                "valid": False,
                "message": "Reset token has already been used"
            }
        
        # Check if token is expired
        if datetime.utcnow() > reset_token_record.expires_at:
            return {
                "success": True,
                "valid": False,
                "message": "Reset token has expired"
            }
        
        # Token is valid
        return {
            "success": True,
            "valid": True,
            "message": "Reset token is valid"
        }
    
    def change_password(
        self, 
        user_id: int, 
        old_password: Optional[str], 
        new_password: str, 
        tenant_id: int, 
        password_change_type: str = "change",
        user_type: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Change user password with comprehensive validations.
        
        Validations:
        1. Validates new password strength (min 8 chars, uppercase, lowercase, digit, special char)
        2. Verifies old password is correct (only for 'change' type)
        3. Ensures new password is different from old password
        
        Args:
            user_id: User ID
            old_password: Current password (required for 'change' type, None for 'reset' type)
            new_password: New password
            tenant_id: Tenant ID
            password_change_type: Type of password change - 'change' for logged-in user, 'reset' for forgot password flow
            user_type: Optional user type (USER, CHIEF_RESIDENT, RESIDENT)
        """
        from sqlalchemy import text
        
        # Validate password_change_type
        if password_change_type not in ['change', 'reset']:
            raise ValidationError("password_change_type must be either 'change' or 'reset'")
        
        # 1. Validate new password strength (min 8 chars, uppercase, lowercase, digit, special char)
        is_valid, error_msg = validate_password_strength(new_password)
        if not is_valid:
            raise ValidationError(error_msg)
        
        # Determine user_type if not provided
        actual_user_type = user_type or "USER"
        schema_name = self._get_tenant_schema_name(tenant_id)
        
        # Handle different user types
        if actual_user_type == "USER":
            # Get user from mst_users
            user = self.db.query(User).filter(
                and_(User.id == user_id, User.tenant_id == tenant_id)
            ).first()
            
            if not user:
                raise AuthenticationError("User not found")
            
            if user.status != "ACTIVE":
                raise AccountDisabledError("Account disabled")
            
            # 2. Verify old password is correct (only for 'change' type)
            if password_change_type == "change":
                if not old_password:
                    raise ValidationError("old_password is required when password_change_type is 'change'")
                if not verify_password(old_password, user.password_hash):
                    raise AuthenticationError("Current password incorrect")
            
            # 3. Ensure new password is different from old password
            if verify_password(new_password, user.password_hash):
                raise ValidationError("New password must be different from the current password")
            
            # Hash new password
            user.password_hash = hash_password(new_password)
            if hasattr(user, 'last_password_change'):
                user.last_password_change = datetime.utcnow()
            
            self.db.commit()
            
        elif actual_user_type == "CHIEF_RESIDENT":
            # Handle chief resident password change
            self.db.execute(text(f"SET search_path TO {schema_name}, core, public"))
            
            # Get current password hash
            result = self.db.execute(
                text(f"""
                    SELECT password_hash, status, is_active 
                    FROM {schema_name}.mst_chief_resident 
                    WHERE id = :user_id AND tenant_id = :tenant_id
                """),
                {"user_id": user_id, "tenant_id": tenant_id}
            ).first()
            
            if not result:
                raise AuthenticationError("Chief Resident not found")
            
            if result.status != "ACTIVE" or not result.is_active:
                raise AccountDisabledError("Account disabled")
            
            current_password_hash = result.password_hash
            
            # 2. Verify old password is correct (only for 'change' type)
            if password_change_type == "change":
                if not old_password:
                    raise ValidationError("old_password is required when password_change_type is 'change'")
                if not verify_password(old_password, current_password_hash):
                    raise AuthenticationError("Current password incorrect")
            
            # 3. Ensure new password is different from old password
            if verify_password(new_password, current_password_hash):
                raise ValidationError("New password must be different from the current password")
            
            # Hash new password
            new_password_hash = hash_password(new_password)
            
            # Update password in mst_chief_resident
            self.db.execute(
                text(f"""
                    UPDATE {schema_name}.mst_chief_resident 
                    SET password_hash = :password_hash,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE id = :user_id AND tenant_id = :tenant_id
                """),
                {"password_hash": new_password_hash, "user_id": user_id, "tenant_id": tenant_id}
            )
            
            # Also update auth_identity password if it exists
            from models.auth_identity import LoginType
            self.db.execute(
                text("""
                    UPDATE core.auth_identity
                    SET password_hash = :password_hash,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE login_type = CAST(:login_type AS core.login_type_enum)
                      AND reference_id = :reference_id
                      AND tenant_id = :tenant_id
                """),
                {
                    "password_hash": new_password_hash,
                    "login_type": LoginType.CHIEF_RESIDENT.value,
                    "reference_id": user_id,
                    "tenant_id": tenant_id
                }
            )
            
            self.db.commit()
            
        elif actual_user_type == "RESIDENT":
            # Handle resident password change
            self.db.execute(text(f"SET search_path TO {schema_name}, core, public"))
            
            # Get current password hash
            result = self.db.execute(
                text(f"""
                    SELECT password_hash, status, is_active 
                    FROM {schema_name}.residents 
                    WHERE id = :user_id AND tenant_id = :tenant_id
                """),
                {"user_id": user_id, "tenant_id": tenant_id}
            ).first()
            
            if not result:
                raise AuthenticationError("Resident not found")
            
            if result.status != "ACTIVE" or not result.is_active:
                raise AccountDisabledError("Account disabled")
            
            current_password_hash = result.password_hash
            
            # 2. Verify old password is correct (only for 'change' type)
            if password_change_type == "change":
                if not old_password:
                    raise ValidationError("old_password is required when password_change_type is 'change'")
                if not verify_password(old_password, current_password_hash):
                    raise AuthenticationError("Current password incorrect")
            
            # 3. Ensure new password is different from old password
            if verify_password(new_password, current_password_hash):
                raise ValidationError("New password must be different from the current password")
            
            # Hash new password
            new_password_hash = hash_password(new_password)
            
            # Update password in residents table
            self.db.execute(
                text(f"""
                    UPDATE {schema_name}.residents 
                    SET password_hash = :password_hash,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE id = :user_id AND tenant_id = :tenant_id
                """),
                {"password_hash": new_password_hash, "user_id": user_id, "tenant_id": tenant_id}
            )
            
            # Also update auth_identity password if it exists
            from models.auth_identity import LoginType
            self.db.execute(
                text("""
                    UPDATE core.auth_identity
                    SET password_hash = :password_hash,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE login_type = CAST(:login_type AS core.login_type_enum)
                      AND reference_id = :reference_id
                      AND tenant_id = :tenant_id
                """),
                {
                    "password_hash": new_password_hash,
                    "login_type": LoginType.RESIDENT.value,
                    "reference_id": user_id,
                    "tenant_id": tenant_id
                }
            )
            
            self.db.commit()
        
        else:
            raise ValidationError(f"Unsupported user_type: {actual_user_type}")
        
        return {
            "success": True,
            "message": "Password changed successfully"
        }
    
    def revoke_token(self, token_id: str, user_id: int, tenant_id: int, reason: str = "LOGOUT") -> bool:
        """Revoke/blacklist a token"""
        # Check if already blacklisted
        existing = self.db.query(TokenBlacklist).filter(
            TokenBlacklist.token_id == token_id
        ).first()
        
        if existing:
            return True
        
        # Get token expiration from JWT if possible, or use default
        expires_at = datetime.utcnow() + timedelta(minutes=self.access_token_expire_minutes)
        
        blacklist_entry = TokenBlacklist(
            token_id=token_id,
            user_id=user_id,
            tenant_id=tenant_id,
            token_type="ACCESS",
            issued_at=datetime.utcnow(),
            expires_at=expires_at,
            revoked_at=datetime.utcnow(),
            revocation_reason=reason
        )
        
        self.db.add(blacklist_entry)
        self.db.commit()
        
        return True

