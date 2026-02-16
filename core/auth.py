"""
RBAC (Role-Based Access Control) Module
Production-ready authentication and authorization for FastAPI

DEPRECATED: X-User-Id header-based authentication is deprecated.
Use JWT authentication via core.auth_async for async routes or rbac.middleware.dependencies for sync routes.
"""
from fastapi import Depends, Header, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import Optional, List, Callable, Union
from functools import wraps

from core.exceptions import UnauthorizedError, ForbiddenError
from models.user import User
from models.role import Role
from config.database import get_db


class CurrentUser:
    """Current authenticated user data"""
    def __init__(
        self,
        id: int,
        username: str,
        email: str,
        role_code: str,
        tenant_id: Optional[int] = None,
        role_id: Optional[int] = None,
        status: str = "ACTIVE"
    ):
        self.id = id
        self.username = username
        self.email = email
        self.role_code = role_code
        self.tenant_id = tenant_id
        self.role_id = role_id
        self.status = status
    
    def to_dict(self) -> dict:
        """Convert to dictionary"""
        return {
            "id": self.id,
            "username": self.username,
            "email": self.email,
            "role_code": self.role_code,
            "tenant_id": self.tenant_id,
            "role_id": self.role_id,
            "status": self.status
        }
    
    @classmethod
    def from_user_model(cls, user: User) -> "CurrentUser":
        """Create CurrentUser from SQLAlchemy User model"""
        role_code = None
        if user.role:
            role_code = user.role.role_code
        elif user.role_id:
            # If role relationship not loaded, we'll need to query it
            # For now, assume it's loaded via relationship
            pass
        
        return cls(
            id=user.id,
            username=user.username,
            email=user.email,
            role_code=role_code or "VIEWER",  # Default role if none assigned
            tenant_id=user.tenant_id,
            role_id=user.role_id,
            status=user.status
        )


def extract_user_id_from_header(
    x_user_id: Optional[str] = Header(None, alias="X-User-Id")
) -> Optional[int]:
    """
    Extract user ID from X-User-Id header.
    
    DEPRECATED: This function is deprecated. Use JWT authentication instead.
    For async routes, use core.auth_async.get_current_user_async.
    For sync routes, use rbac.middleware.dependencies.extract_user_context_from_jwt.
    
    Args:
        x_user_id: X-User-Id header value
        
    Returns:
        User ID as integer, or None if not provided
        
    Raises:
        UnauthorizedError: If header is missing or invalid
    """
    import warnings
    warnings.warn(
        "X-User-Id header-based authentication is deprecated. Use JWT authentication instead.",
        DeprecationWarning,
        stacklevel=2
    )
    if not x_user_id:
        raise UnauthorizedError("X-User-Id header is required")
    
    try:
        user_id = int(x_user_id)
        if user_id <= 0:
            raise ValueError("User ID must be positive")
        return user_id
    except (ValueError, TypeError):
        raise UnauthorizedError("Invalid X-User-Id header: must be a positive integer")


# ============================================================================
# SYNC VERSION (for routes using sync database sessions)
# ============================================================================

def get_current_user_sync(
    user_id: int = Depends(extract_user_id_from_header),
    db: Session = Depends(get_db)
) -> CurrentUser:
    """
    Get current authenticated user from database (sync version).
    
    Extracts user_id from X-User-Id header and queries the database
    to get the full user record with role information.
    
    Args:
        user_id: User ID extracted from X-User-Id header
        db: Database session (sync)
        
    Returns:
        CurrentUser: Current authenticated user
        
    Raises:
        UnauthorizedError: If user not found or inactive
    """
    # Query user with role relationship eagerly loaded
    from sqlalchemy.orm import joinedload
    
    user = db.query(User).options(
        joinedload(User.role)
    ).filter(
        User.id == user_id,
        User.status != "DELETED"  # Exclude deleted users
    ).first()
    
    if not user:
        raise UnauthorizedError(f"User with ID {user_id} not found or has been deleted")
    
    # Check if user is active
    if user.status not in ["ACTIVE", "SUSPENDED"]:
        raise UnauthorizedError(f"User account is {user.status}. Access denied.")
    
    # Get role_code from loaded relationship
    role_code = None
    if user.role:
        role_code = user.role.role_code
    elif user.role_id:
        # If role relationship didn't load, query it separately
        role = db.query(Role).filter(Role.id == user.role_id).first()
        if role:
            role_code = role.role_code
    
    # Default to VIEWER if no role assigned
    if not role_code:
        role_code = "VIEWER"
    
    return CurrentUser(
        id=user.id,
        username=user.username,
        email=user.email,
        role_code=role_code,
        tenant_id=user.tenant_id,
        role_id=user.role_id,
        status=user.status
    )


# ============================================================================
# ASYNC VERSION (for routes using async database sessions)
# ============================================================================

def get_current_user_async_factory(get_db_dependency: Callable):
    """
    Factory function to create get_current_user_async with a specific db dependency.
    
    Args:
        get_db_dependency: FastAPI dependency function that provides AsyncSession
        
    Returns:
        Function that can be used as a FastAPI dependency
    """
    async def get_current_user_async(
        user_id: int = Depends(extract_user_id_from_header),
        db: AsyncSession = Depends(get_db_dependency)
    ) -> CurrentUser:
        """
        Get current authenticated user from database (async version).
        
        Extracts user_id from X-User-Id header and queries the database
        to get the full user record with role information.
        
        Args:
            user_id: User ID extracted from X-User-Id header
            db: Database session (async)
            
        Returns:
            CurrentUser: Current authenticated user
            
        Raises:
            UnauthorizedError: If user not found or inactive
        """
        # Query user with role relationship eagerly loaded
        from sqlalchemy.orm import selectinload
        
        stmt = select(User).options(
            selectinload(User.role)
        ).filter(
            User.id == user_id,
            User.status != "DELETED"
        )
        result = await db.execute(stmt)
        user = result.scalar_one_or_none()
        
        if not user:
            raise UnauthorizedError(f"User with ID {user_id} not found or has been deleted")
        
        # Check if user is active
        if user.status not in ["ACTIVE", "SUSPENDED"]:
            raise UnauthorizedError(f"User account is {user.status}. Access denied.")
        
        # Get role_code from loaded relationship
        role_code = None
        if user.role:
            role_code = user.role.role_code
        elif user.role_id:
            # If role relationship didn't load, query it separately
            role_stmt = select(Role).filter(Role.id == user.role_id)
            role_result = await db.execute(role_stmt)
            role = role_result.scalar_one_or_none()
            if role:
                role_code = role.role_code
        
        # Default to VIEWER if no role assigned
        if not role_code:
            role_code = "VIEWER"
        
        return CurrentUser(
            id=user.id,
            username=user.username,
            email=user.email,
            role_code=role_code,
            tenant_id=user.tenant_id,
            role_id=user.role_id,
            status=user.status
        )
    
    return get_current_user_async


# ============================================================================
# UNIFIED GET_CURRENT_USER (auto-detects sync/async)
# ============================================================================

# Note: get_current_user is not provided as a unified function
# Use get_current_user_sync for sync routes or get_current_user_async from core.auth_async for async routes


# ============================================================================
# ROLE-BASED ACCESS CONTROL
# ============================================================================

def require_role(
    allowed_roles: List[str],
    allow_own_tenant: bool = False
) -> Callable:
    """
    Dependency factory for role-based access control (sync version).
    
    Creates a FastAPI dependency that checks if the current user has
    one of the required roles. Can optionally allow access to own tenant
    for tenant-specific operations.
    
    Args:
        allowed_roles: List of role codes that are allowed
        allow_own_tenant: If True, allows users to access their own tenant
                         even if they don't have platform-level role
        
    Returns:
        Callable: FastAPI dependency function
        
    Example:
        @router.get("/tenants/{tenant_id}")
        async def get_tenant(
            tenant_id: int,
            current_user: CurrentUser = Depends(require_role(["PLATFORM_ADMIN", "TENANT_ADMIN"], allow_own_tenant=True))
        ):
            ...
    """
    def role_checker(
        current_user: CurrentUser = Depends(get_current_user_sync),
        tenant_id: Optional[int] = None
    ) -> CurrentUser:
        """
        Check if user has required role and tenant access.
        
        Args:
            current_user: Current authenticated user
            tenant_id: Optional tenant ID for tenant-specific operations (from path/query)
            
        Returns:
            CurrentUser: User if authorized
            
        Raises:
            ForbiddenError: If user doesn't have required role
        """
        if not current_user:
            raise UnauthorizedError("Authentication required")
        
        user_role = current_user.role_code
        
        # PLATFORM_ADMIN has access to everything
        if "PLATFORM_ADMIN" in allowed_roles and user_role == "PLATFORM_ADMIN":
            return current_user
        
        # Check if user has one of the allowed roles
        if user_role in allowed_roles:
            # If tenant_id is provided, check if user can access that tenant
            if tenant_id is not None:
                # If allow_own_tenant is True, allow access to own tenant
                if allow_own_tenant and current_user.tenant_id == tenant_id:
                    return current_user
                # PLATFORM_ADMIN can access any tenant
                elif user_role == "PLATFORM_ADMIN":
                    return current_user
                # Otherwise, user must belong to the tenant
                elif current_user.tenant_id != tenant_id:
                    raise ForbiddenError(
                        f"Access denied: You don't have permission to access tenant {tenant_id}"
                    )
            
            return current_user
        
        # User doesn't have required role
        role_list = ", ".join(allowed_roles)
        raise ForbiddenError(
            f"Access denied: Required role(s): {role_list}. Your role: {user_role}"
        )
    
    return role_checker


def require_any_role(*role_lists: List[str]) -> Callable:
    """
    Dependency factory that allows access if user has any role from any of the provided lists.
    
    Useful for endpoints that can be accessed by multiple role groups.
    
    Args:
        *role_lists: Variable number of role lists (any of which grants access)
        
    Returns:
        Callable: FastAPI dependency function
        
    Example:
        @router.get("/resource")
        async def get_resource(
            current_user: CurrentUser = Depends(
                require_any_role(
                    ["PLATFORM_ADMIN"],
                    ["TENANT_ADMIN"]
                )
            )
        ):
            ...
    """
    def role_checker(
        current_user: CurrentUser = Depends(get_current_user_sync),
        tenant_id: Optional[int] = None
    ) -> CurrentUser:
        """Check if user has any of the required roles"""
        if not current_user:
            raise UnauthorizedError("Authentication required")
        
        user_role = current_user.role_code
        
        # Check each role list
        for allowed_roles in role_lists:
            # PLATFORM_ADMIN check
            if "PLATFORM_ADMIN" in allowed_roles and user_role == "PLATFORM_ADMIN":
                return current_user
            
            # Role match check
            if user_role in allowed_roles:
                # Tenant access check if tenant_id provided
                if tenant_id is not None and current_user.tenant_id != tenant_id:
                    if user_role != "PLATFORM_ADMIN":
                        continue  # Try next role list
                return current_user
        
        # No matching role found
        raise ForbiddenError(
            f"Access denied: Required one of the following role groups. Your role: {user_role}"
        )
    
    return role_checker


def require_role_async_factory(get_current_user_dependency: Callable):
    """
    Factory function to create require_role_async with a specific get_current_user dependency.
    
    Args:
        get_current_user_dependency: FastAPI dependency function that provides CurrentUser
        
    Returns:
        Function that creates role checkers
    """
    def require_role_async(
        allowed_roles: List[str],
        allow_own_tenant: bool = False
    ) -> Callable:
        """
        Dependency factory for role-based access control (async version).
        
        Same as require_role but for async routes.
        """
        async def role_checker(
            current_user: CurrentUser = Depends(get_current_user_dependency)
        ) -> Callable:
            """
            Inner function that will be called with tenant_id from route context.
            """
            def check_with_tenant_id(tenant_id: Optional[int] = None) -> CurrentUser:
                """Check if user has required role and tenant access (async)"""
                if not current_user:
                    raise UnauthorizedError("Authentication required")
                
                user_role = current_user.role_code
                
                # PLATFORM_ADMIN has access to everything
                if "PLATFORM_ADMIN" in allowed_roles and user_role == "PLATFORM_ADMIN":
                    return current_user
                
                # Check if user has one of the allowed roles
                if user_role in allowed_roles:
                    # If tenant_id is provided, check if user can access that tenant
                    if tenant_id is not None:
                        # If allow_own_tenant is True, allow access to own tenant
                        if allow_own_tenant and current_user.tenant_id == tenant_id:
                            return current_user
                        # PLATFORM_ADMIN can access any tenant
                        elif user_role == "PLATFORM_ADMIN":
                            return current_user
                        # Otherwise, user must belong to the tenant
                        elif current_user.tenant_id != tenant_id:
                            raise ForbiddenError(
                                f"Access denied: You don't have permission to access tenant {tenant_id}"
                            )
                    
                    return current_user
                
                # User doesn't have required role
                role_list = ", ".join(allowed_roles)
                raise ForbiddenError(
                    f"Access denied: Required role(s): {role_list}. Your role: {user_role}"
                )
            
            return check_with_tenant_id
        
        # Return a dependency that extracts tenant_id from path if available
        async def role_checker_with_path(
            current_user: CurrentUser = Depends(get_current_user_dependency),
            tenant_id: Optional[int] = None
        ) -> CurrentUser:
            """Check if user has required role and tenant access (async)"""
            if not current_user:
                raise UnauthorizedError("Authentication required")
            
            user_role = current_user.role_code
            
            # PLATFORM_ADMIN has access to everything
            if "PLATFORM_ADMIN" in allowed_roles and user_role == "PLATFORM_ADMIN":
                return current_user
            
            # Check if user has one of the allowed roles
            if user_role in allowed_roles:
                # If tenant_id is provided, check if user can access that tenant
                if tenant_id is not None:
                    # If allow_own_tenant is True, allow access to own tenant
                    if allow_own_tenant and current_user.tenant_id == tenant_id:
                        return current_user
                    # PLATFORM_ADMIN can access any tenant
                    elif user_role == "PLATFORM_ADMIN":
                        return current_user
                    # Otherwise, user must belong to the tenant
                    elif current_user.tenant_id != tenant_id:
                        raise ForbiddenError(
                            f"Access denied: You don't have permission to access tenant {tenant_id}"
                        )
                
                return current_user
            
            # User doesn't have required role
            role_list = ", ".join(allowed_roles)
            raise ForbiddenError(
                f"Access denied: Required role(s): {role_list}. Your role: {user_role}"
            )
        
        return role_checker_with_path
    
    return require_role_async


# ============================================================================
# CONVENIENCE SHORTCUTS
# ============================================================================

def require_platform_admin() -> Callable:
    """Shortcut dependency for PLATFORM_ADMIN only (sync)"""
    return require_role(["PLATFORM_ADMIN"])


# Note: Async shortcuts are provided in core.auth_async module
# Use require_platform_admin_async, require_tenant_admin_async, require_hospital_admin_async from core.auth_async


def require_tenant_admin(allow_own_tenant: bool = True) -> Callable:
    """Shortcut dependency for TENANT_ADMIN with optional own tenant access (sync)"""
    return require_role(["TENANT_ADMIN", "PLATFORM_ADMIN"], allow_own_tenant=allow_own_tenant)


def require_hospital_admin(allow_own_tenant: bool = True) -> Callable:
    """DEPRECATED: Use require_tenant_admin instead. Shortcut dependency for TENANT_ADMIN with optional own tenant access (sync)"""
    return require_role(["TENANT_ADMIN", "PLATFORM_ADMIN"], allow_own_tenant=allow_own_tenant)


# ============================================================================
# FUTURE: JWT TOKEN SUPPORT (Easy Migration Path)
# ============================================================================

# TODO: When migrating to JWT, replace extract_user_id_from_header with:
#
# def extract_user_id_from_jwt(
#     authorization: Optional[str] = Header(None, alias="Authorization")
# ) -> Optional[int]:
#     """
#     Extract user ID from JWT token in Authorization header.
#     
#     Format: Authorization: Bearer <token>
#     """
#     if not authorization or not authorization.startswith("Bearer "):
#         raise UnauthorizedError("Authorization header with Bearer token is required")
#     
#     token = authorization.replace("Bearer ", "")
#     
#     try:
#         # Decode JWT token
#         payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
#         user_id = payload.get("sub")  # or payload.get("user_id")
#         
#         if not user_id:
#             raise UnauthorizedError("Invalid token: user ID not found")
#         
#         return int(user_id)
#     except jwt.ExpiredSignatureError:
#         raise UnauthorizedError("Token has expired")
#     except jwt.InvalidTokenError as e:
#         raise UnauthorizedError(f"Invalid token: {str(e)}")
#
# Then update get_current_user_sync/get_current_user_async to use extract_user_id_from_jwt
