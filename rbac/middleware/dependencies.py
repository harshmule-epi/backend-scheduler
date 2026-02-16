"""
RBAC Middleware and FastAPI Dependencies

This module provides FastAPI dependencies for RBAC authorization.
It integrates with JWT authentication to extract user context and perform authorization checks.
"""
from typing import Optional, List, Callable
from fastapi import Depends, HTTPException, status, Query, Path
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session

from config.database import get_db, Base
from config.settings import settings
from models.user import User
from models.token_blacklist import TokenBlacklist
from models.role import Role
from jose import jwt, JWTError

from rbac.schema import UserContext, RBACContext
from rbac.core.service import RBACService
from rbac.exceptions import (
    PermissionDeniedError,
    RoleNotAllowedError,
    TenantAccessDeniedError,
    DepartmentAccessDeniedError,
    OperationNotAllowedError,
)
from rbac.constants.permissions import (
    decompress_permissions,
    organize_permissions_by_action,
)


# HTTP Bearer token security scheme
security = HTTPBearer()


def extract_user_context_from_jwt(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
) -> UserContext:
    """
    Extract and validate JWT token, return UserContext.
            if not permissions:
                from rbac.core.tenant_rbac import TenantRBAC
                tenant_rbac = TenantRBAC(db)
                # TenantRBAC will return [] if nothing found
                permissions = tenant_rbac.get_permissions(role_code, tenant_id)
    Args:
        credentials: HTTP Bearer token credentials
        db: Database session
        
    Returns:
        UserContext with user information from JWT
        
    Raises:
        HTTPException: If token is invalid or expired
    """
    token = credentials.credentials
    
    try:
        # Decode and validate token
        payload = jwt.decode(
            token,
            settings.JWT_SECRET_KEY,
            algorithms=[settings.JWT_ALGORITHM],
            options={
                "verify_signature": True,
                "verify_exp": True,
                "verify_iat": True
            }
        )
        
        # Verify token type
        if payload.get("token_type") != "access":
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token type"
            )
        
        # Check blacklist
        token_id = payload.get("jti")
        if token_id:
            blacklisted = db.query(TokenBlacklist).filter(
                TokenBlacklist.token_id == token_id
            ).first()
            if blacklisted:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Token has been revoked"
                )
        
        # Get user type from token payload. Prefer `user_type`; keep `login_type`
        # as an alias for compatibility and allow it to be updated later.
        user_type = payload.get("user_type") or "USER"
        login_type = user_type
        user_id = int(payload.get("sub"))  # This is reference_id, not auth_identity.id
        tenant_id = payload.get("tenant_id")
        
        # Get role information from payload (source of truth)
        role_code = payload.get("role")
        role_level = None
        permissions = decompress_permissions(
            payload.get("permissions_compact") or payload.get("permissions")
        )
        
        # Handle RESIDENT login type (residents are in tenant schema, not core.mst_users)
        if login_type == "RESIDENT" or user_type == "RESIDENT":
            # Resident - verify in residents table in tenant schema
            from sqlalchemy import text
            
            schema_name = f"tenant_{tenant_id}"
            db.execute(text(f"SET search_path TO {schema_name}, core, public"))
            
            # Query resident using raw SQL with explicit schema qualification
            result = db.execute(
                text(f"SELECT id, status, tenant_id, department_id FROM {schema_name}.residents WHERE id = :resident_id"),
                {"resident_id": user_id}
            ).first()
            
            if not result:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail=f"Resident not found (resident_id: {user_id})"
                )
            
            if result.status != "Active":
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Account disabled"
                )
            
            # Resident role is typically RESIDENT, but check payload first
            if not role_code:
                role_code = "RESIDENT"
            login_type = "RESIDENT"
            department_id = result.department_id or payload.get("department_id")
            
        # CHIEF_RESIDENTs are tenant-scoped users stored in tenant schema tables.
        # Their permissions are loaded from tenant-scoped roles via TenantRBAC above.
            
        elif user_type == "RESIDENT":
            # Resident - verify in tenant-specific residents table
            from sqlalchemy import text
            
            schema_name = f"tenant_{tenant_id}"
            db.execute(text(f"SET search_path TO {schema_name}, core, public"))
            
            # Query residents table using raw SQL
            result = db.execute(
                text(f"""
                    SELECT id, tenant_id, department_id, status, email
                    FROM {schema_name}.residents
                    WHERE id = :user_id 
                      AND tenant_id = :tenant_id 
                      AND status = 'Active'
                    LIMIT 1
                """),
                {"user_id": user_id, "tenant_id": tenant_id}
            ).first()
            
            if not result:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="User not found"
                )
            
            # Extract values from result tuple (indexed by column order)
            resident_id = result[0]
            resident_tenant_id = result[1]
            resident_department_id = result[2]
            resident_status = result[3]
            resident_email = result[4]
            
            # Verify status (should already be filtered by query, but double-check)
            if resident_status and str(resident_status).lower() != "active":
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Account disabled"
                )
            
            role_code = "RESIDENT"
            login_type = "RESIDENT"
            
            # Load permissions from tenant-scoped roles if not in JWT
            if not permissions:
                from rbac.core.tenant_rbac import TenantRBAC
                tenant_rbac = TenantRBAC(db)
                permissions = tenant_rbac.get_permissions(role_code, tenant_id)

            if permissions:
                permissions = organize_permissions_by_action(permissions)
            
            department_id = resident_department_id
            
        else:
            # Regular user (ADMIN/USER) - verify in mst_users table
            # Use explicit schema qualification with raw SQL to ensure we query the correct table
            from sqlalchemy import text
            
            # Flag to track if we've handled the user as RESIDENT or CHIEF_RESIDENT
            handled_as_other_type = False
            
            # First, verify user exists using raw SQL with explicit schema
            result = db.execute(
                text("SELECT id, status, role_id FROM core.mst_users WHERE id = :user_id"),
                {"user_id": user_id}
            ).first()
            
            # Organize permissions by action type: read → write → create → delete (for regular users)
            if permissions:
                permissions = organize_permissions_by_action(permissions)
            
            # Determine login type based on role
            if role_code == "TENANT_ADMIN":
                login_type = "TENANT_ADMIN"
            else:
                login_type = None  # Regular resident/user
            if not result:
                # User not found in mst_users - check if it's in auth_identity with a different login_type
                # This handles cases where JWT was created with reference_id but user_type/login_type is wrong
                auth_check = db.execute(
                    text("SELECT login_type, reference_id, is_active FROM core.auth_identity WHERE reference_id = :ref_id AND tenant_id = :tenant_id"),
                    {"ref_id": user_id, "tenant_id": tenant_id}
                ).first()
                
                if auth_check:
                    # Found in auth_identity - user exists but with different login_type
                    actual_login_type = auth_check.login_type
                    if not auth_check.is_active:
                        raise HTTPException(
                            status_code=status.HTTP_401_UNAUTHORIZED,
                            detail="Account disabled"
                        )
                    
                    if actual_login_type == "RESIDENT":
                        # User is actually a RESIDENT, not a USER
                        schema_name = f"tenant_{tenant_id}"
                        resident_result = db.execute(
                            text(f"SELECT id, status, department_id FROM {schema_name}.residents WHERE id = :resident_id"),
                            {"resident_id": user_id}
                        ).first()
                        if resident_result and resident_result.status == "Active":
                            # Resident found and active - proceed with resident context
                            if not role_code:
                                role_code = "RESIDENT"
                            login_type = "RESIDENT"
                            department_id = resident_result.department_id or payload.get("department_id")
                            handled_as_other_type = True
                        else:
                            raise HTTPException(
                                status_code=status.HTTP_401_UNAUTHORIZED,
                                detail=f"Resident not found or inactive (resident_id: {user_id})"
                            )
                    elif actual_login_type == "CHIEF_RESIDENT":
                        # User is actually a CHIEF_RESIDENT
                        schema_name = f"tenant_{tenant_id}"
                        chief_result = db.execute(
                            text(f"SELECT id, status, is_active, dept_id FROM {schema_name}.mst_chief_resident WHERE id = :chief_id"),
                            {"chief_id": user_id}
                        ).first()
                        if chief_result and chief_result.status == "ACTIVE" and chief_result.is_active:
                            if not role_code:
                                role_code = "CHIEF_RESIDENT"
                            login_type = "CHIEF_RESIDENT"
                            department_id = chief_result.dept_id or payload.get("department_id")
                            handled_as_other_type = True
                        else:
                            raise HTTPException(
                                status_code=status.HTTP_401_UNAUTHORIZED,
                                detail=f"Chief Resident not found or inactive (chief_id: {user_id})"
                            )
                    else:
                        # Still ADMIN but not found in mst_users - might be deleted
                        raise HTTPException(
                            status_code=status.HTTP_401_UNAUTHORIZED,
                            detail=f"User not found in mst_users (user_id: {user_id}, login_type: {actual_login_type})"
                        )
                else:
                    # Not found in auth_identity either - user truly doesn't exist
                    raise HTTPException(
                        status_code=status.HTTP_401_UNAUTHORIZED,
                        detail=f"User not found (user_id: {user_id}, tenant_id: {tenant_id})"
                    )
            
            # If we handled as RESIDENT or CHIEF_RESIDENT, skip the regular user flow
            if not handled_as_other_type and result:
                # If we got here and result exists, user is in mst_users (ADMIN/USER)
                # Check status
                if result.status != "ACTIVE":
                    raise HTTPException(
                        status_code=status.HTTP_401_UNAUTHORIZED,
                        detail="Account disabled"
                    )
                
                # Now query with ORM to get full user object with relationships
                # Set search_path to ensure ORM can find the table
                db.execute(text("SET search_path TO core, public"))
                user = db.query(User).filter(User.id == user_id).first()
                
                # Get role information from user if not in payload
                role_id_from_db = result.role_id if result else None
                
                if user and not role_code and user.role:
                    role_code = user.role.role_code
                    role_level = user.role.role_level
                    # Load permissions from database if not in JWT or if JWT has empty permissions
                    if (not permissions or len(permissions) == 0) and user.role.permissions:
                        permissions = user.role.permissions if isinstance(user.role.permissions, list) else []
                elif not role_code and role_id_from_db:
                    # Query role directly using role_id from database
                    role = db.query(Role).filter(Role.id == role_id_from_db).first()
                    if role:
                        role_code = role.role_code
                        role_level = role.role_level
                        # Load permissions from database if not in JWT or if JWT has empty permissions
                        if (not permissions or len(permissions) == 0) and role.permissions:
                            permissions = role.permissions if isinstance(role.permissions, list) else []
                
                # Determine login type based on role
                if role_code == "TENANT_ADMIN":
                    login_type = "TENANT_ADMIN"
                else:
                    login_type = "ADMIN"  # Regular admin/user
                
                department_id = payload.get("department_id")
        
        # Build UserContext
        # Ensure role is present for authorization
        if not role_code:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Role not found for user"
            )

        return UserContext(
            user_id=user_id,
            email=payload.get("email"),
            username=payload.get("username"),
            tenant_id=payload.get("tenant_id") or tenant_id,
            tenant_name=payload.get("tenant_name"),
            department_id=payload.get("department_id") or department_id,
            department_name=payload.get("department_name"),
            role=role_code,
            role_level=role_level,
            permissions=permissions,
            auth_provider=payload.get("auth_provider", "LOCAL"),
            login_type=login_type
        )
        
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token has expired"
        )
    except JWTError as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Invalid token: {str(e)}"
        )


def get_rbac_context(
    user_context: UserContext = Depends(extract_user_context_from_jwt),
    tenant_id: Optional[int] = Query(None, description="Target tenant ID"),
    department_id_query: Optional[int] = Query(None, alias="department_id", description="Target department ID (query param)"),
    user_id_query: Optional[int] = Query(None, alias="user_id", description="Target user ID (query param)"),
    operation: Optional[str] = Query(None, description="Operation being performed"),
    resource: Optional[str] = Query(None, description="Resource type"),
) -> RBACContext:
    """
    Build RBAC context from request parameters.
    
    This dependency extracts:
    - User context from JWT
    - Requested tenant/department/user IDs from query params
    - Operation and resource from query params
    
    Note: Uses `user_id_query` with alias "user_id" and `department_id_query` with alias "department_id"
    to avoid conflicts with path parameters. If you have path parameters named `user_id` or `department_id`,
    they will take precedence.
    
    Args:
        user_context: User context from JWT (injected)
        tenant_id: Optional tenant ID from query param
        department_id_query: Optional department ID from query param (aliased as "department_id")
        user_id_query: Optional user ID from query param (aliased as "user_id")
        operation: Optional operation from query param
        resource: Optional resource type from query param
        
    Returns:
        RBACContext with all authorization information
    """
    import logging
    logger = logging.getLogger(__name__)
    logger.info(f"[GET_RBAC_CONTEXT] tenant_id={tenant_id}, department_id_query={department_id_query}, user_id_query={user_id_query}")
    logger.info(f"[GET_RBAC_CONTEXT] operation={operation}, resource={resource}")
    
    return RBACContext(
        user=user_context,
        requested_tenant_id=tenant_id,
        requested_department_id=department_id_query,
        requested_user_id=user_id_query,
        operation=operation,
        resource=resource
    )


# Note: get_rbac_context_from_path removed because FastAPI doesn't allow optional Path parameters.
# Path parameters must always be required. If you need to extract IDs from path parameters,
# extract them directly in your route handler and set them on the RBAC context.
# 
# Example:
# @router.get("/users/{user_id}")
# async def get_user(
#     user_id: int,  # Path parameter (required)
#     rbac_context: RBACContext = Depends(get_rbac_context),
# ):
#     rbac_context.requested_user_id = user_id
#     # ... rest of handler


def require_permission(
    permission: str,
    resource: Optional[str] = None
) -> Callable:
    """
    Dependency factory that requires a specific permission.
    
    Usage:
        @router.post("/users")
        async def create_user(
            rbac_context: RBACContext = Depends(require_permission("user:create")),
            db: Session = Depends(get_db)
        ):
            ...
    
    Args:
        permission: Required permission (e.g., "user:create")
        resource: Optional resource type (e.g., "user")
        
    Returns:
        FastAPI dependency function
    """
    def _check_permission(
        context: RBACContext = Depends(get_rbac_context),
        db: Session = Depends(get_db)
    ) -> RBACContext:
        """
        RBAC: Check role is allowed for this API
        RBAC: Check department access rules
        RBAC: Check tenant_id matches
        RBAC: Check operation permission
        
        IMPORTANT: Chief Residents use separate RBAC system (ChiefResidentRBAC)
        """
        # # Chief Residents use separate RBAC system
        # if context.user.role == ROLE_CHIEF_RESIDENT:
        #     chief_rbac = ChiefResidentRBAC(db)
        #     chief_rbac.check_permission(
        #         role_code=ROLE_CHIEF_RESIDENT,
        #         permission=permission,
        #         custom_permissions=context.user.permissions
        #     )
        #     # Still check tenant/department access
        #     rbac_service = RBACService(db)
        #     rbac_service.check_tenant_access(
        #         user_tenant_id=context.user.tenant_id,
        #         requested_tenant_id=context.requested_tenant_id,
        #         user_role=context.user.role,
        #         context=context
        #     )
        #     if context.requested_department_id is not None:
        #         rbac_service.check_department_access(
        #             user_dept_id=context.user.department_id,
        #             requested_dept_id=context.requested_department_id,
        #             user_role=context.user.role,
        #             context=context
        #         )
        #     return context
        
        # Regular RBAC for non-Chief Residents
        rbac_service = RBACService(db)
        
        # Set resource if provided
        if resource:
            context.resource = resource
        
        # Perform authorization
        rbac_service.authorize(
            context=context,
            required_permission=permission,
            required_operation=context.operation
        )
        
        return context
    
    return _check_permission


def require_role(
    allowed_roles: List[str],
    allow_own_tenant: bool = True
) -> Callable:
    """
    Dependency factory that requires specific roles.
    
    Usage:
        @router.get("/admin")
        async def admin_endpoint(
            rbac_context: RBACContext = Depends(require_role(["TENANT_ADMIN", "PLATFORM_ADMIN"])),
            db: Session = Depends(get_db)
        ):
            ...
    
    Args:
        allowed_roles: List of allowed role codes
        allow_own_tenant: If True, allows access to own tenant even if not in allowed_roles
        
    Returns:
        FastAPI dependency function
    """
    def _check_role(
        context: RBACContext = Depends(get_rbac_context),
        db: Session = Depends(get_db)
    ) -> RBACContext:
        """
        RBAC: Check role is allowed for this API
        RBAC: Check tenant_id matches
        """
        rbac_service = RBACService(db)
        
        # Check role
        try:
            rbac_service.check_role_allowed(
                user_role=context.user.role,
                allowed_roles=allowed_roles,
                context=context
            )
        except RoleNotAllowedError:
            # If allow_own_tenant is True, check if user is accessing their own tenant
            if allow_own_tenant and context.requested_tenant_id:
                if context.user.tenant_id == context.requested_tenant_id:
                    # Allow access to own tenant
                    pass
                else:
                    raise
            else:
                raise
        
        # Check tenant access
        rbac_service.check_tenant_access(
            user_tenant_id=context.user.tenant_id,
            requested_tenant_id=context.requested_tenant_id,
            user_role=context.user.role,
            context=context
        )
        
        return context
    
    return _check_role


def require_operation(
    operation: str,
    resource: Optional[str] = None
) -> Callable:
    """
    Dependency factory that requires a specific operation permission.
    
    Usage:
        @router.patch("/users/{user_id}/activate")
        async def activate_user(
            user_id: int,
            rbac_context: RBACContext = Depends(require_operation("activate", "user")),
            db: Session = Depends(get_db)
        ):
            ...
    
    Args:
        operation: Required operation (e.g., "create", "activate", "delete")
        resource: Optional resource type (e.g., "user")
        
    Returns:
        FastAPI dependency function
    """
    def _check_operation(
        context: RBACContext = Depends(get_rbac_context),
        db: Session = Depends(get_db)
    ) -> RBACContext:
        """
        RBAC: Check operation permission (activate, delete, etc.)
        """
        rbac_service = RBACService(db)
        
        # Set operation and resource
        context.operation = operation
        if resource:
            context.resource = resource
        
        # Get target user if user_id is in context
        target_user = None
        if context.requested_user_id:
            target_user = db.query(User).filter(User.id == context.requested_user_id).first()
        
        # Check operation permission
        rbac_service.check_operation_permission(
            user_role=context.user.role,
            operation=operation,
            target_user=target_user,
            context=context
        )
        
        # Also check tenant and department access
        if target_user:
            rbac_service.check_tenant_access(
                user_tenant_id=context.user.tenant_id,
                requested_tenant_id=target_user.tenant_id,
                user_role=context.user.role,
                context=context
            )
            
            # Check department access if both have departments
            # EXCEPTION: Skip department check if user is updating themselves (self-update)
            if context.user.department_id and context.user.user_id != target_user.id:
                from models.user_access_control import UserAccessControl
                target_access = db.query(UserAccessControl).filter(
                    UserAccessControl.user_id == target_user.id,
                    UserAccessControl.status == "ACTIVE",
                    UserAccessControl.is_primary == True
                ).first()
                
                target_dept_id = target_access.department_id if target_access else None
                if target_dept_id:
                    rbac_service.check_department_access(
                        user_dept_id=context.user.department_id,
                        requested_dept_id=target_dept_id,
                        user_role=context.user.role,
                        context=context
                    )
        
        return context
    
    return _check_operation


def require_tenant_access(
    tenant_id_param: str = "tenant_id"
) -> Callable:
    """
    Dependency factory that requires tenant access.
    
    Usage:
        @router.get("/tenants/{tenant_id}/users")
        async def get_tenant_users(
            tenant_id: int,
            rbac_context: RBACContext = Depends(require_tenant_access()),
            db: Session = Depends(get_db)
        ):
            ...
    
    Args:
        tenant_id_param: Name of the path/query parameter containing tenant_id
        
    Returns:
        FastAPI dependency function
    """
    def _check_tenant_access(
        context: RBACContext = Depends(get_rbac_context),
        db: Session = Depends(get_db)
    ) -> RBACContext:
        """
        RBAC: Check tenant_id matches
        """
        rbac_service = RBACService(db)
        
        rbac_service.check_tenant_access(
            user_tenant_id=context.user.tenant_id,
            requested_tenant_id=context.requested_tenant_id,
            user_role=context.user.role,
            context=context
        )
        
        return context
    
    return _check_tenant_access


def require_department_access(
    department_id_param: str = "department_id"
) -> Callable:
    """
    Dependency factory that requires department access.
    
    Usage:
        @router.get("/departments/{department_id}/users")
        async def get_department_users(
            department_id: int,
            rbac_context: RBACContext = Depends(require_department_access()),
            db: Session = Depends(get_db)
        ):
            ...
    
    Args:
        department_id_param: Name of the path/query parameter containing department_id
        
    Returns:
        FastAPI dependency function
    """
    def _check_department_access(
        context: RBACContext = Depends(get_rbac_context),
        db: Session = Depends(get_db)
    ) -> RBACContext:
        """
        RBAC: Check department access rules
        """
        rbac_service = RBACService(db)
        
        rbac_service.check_department_access(
            user_dept_id=context.user.department_id,
            requested_dept_id=context.requested_department_id,
            user_role=context.user.role,
            context=context
        )
        
        return context
    
    return _check_department_access


