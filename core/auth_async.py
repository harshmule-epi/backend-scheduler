"""
Async RBAC helpers for tenant service
Creates async-compatible RBAC dependencies using JWT authentication
"""
from typing import List, Optional, Callable
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text, select
from sqlalchemy.orm import selectinload
from jose import jwt, JWTError

from core.auth import CurrentUser
from core.exceptions import UnauthorizedError, ForbiddenError
from config.settings import settings
from models.user import User
from models.role import Role
from tenant_service.core.dependencies import get_async_db


# HTTP Bearer token security scheme
security = HTTPBearer()


async def extract_user_context_from_jwt_async(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: AsyncSession = Depends(get_async_db)
) -> CurrentUser:
    """
    Extract and validate JWT token, return CurrentUser (async version).
    
    This extracts user context from JWT token and converts it to CurrentUser
    for compatibility with existing code.
    
    Args:
        credentials: HTTP Bearer token credentials
        db: Async database session
        
    Returns:
        CurrentUser: Current authenticated user
        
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
            # Query blacklist using raw SQL (TokenBlacklist might not be async-compatible)
            blacklist_result = await db.execute(
                text("SELECT token_id FROM core.token_blacklist WHERE token_id = :token_id"),
                {"token_id": token_id}
            )
            blacklisted = blacklist_result.first()
            if blacklisted:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Token has been revoked"
                )
        
        # Get user information from payload
        login_type = payload.get("login_type") or payload.get("user_type", "USER")
        user_type = payload.get("user_type") or login_type or "USER"
        user_id = int(payload.get("sub"))  # This is reference_id
        tenant_id = payload.get("tenant_id")
        role_code = payload.get("role")
        email = payload.get("email", "")
        username = payload.get("username", "")
        
        # Handle different user types
        if login_type == "RESIDENT" or user_type == "RESIDENT":
            # Resident - verify in tenant schema
            schema_name = f"tenant_{tenant_id}"
            await db.execute(text(f"SET search_path TO {schema_name}, core, public"))
            
            result = await db.execute(
                text(f"SELECT id, status, tenant_id, department_id FROM {schema_name}.residents WHERE id = :resident_id"),
                {"resident_id": user_id}
            )
            resident = result.first()
            
            if not resident:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail=f"Resident not found (resident_id: {user_id})"
                )
            
            if resident.status != "Active":
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Account disabled"
                )
            
            if not role_code:
                role_code = "RESIDENT"
            
            return CurrentUser(
                id=user_id,
                username=username or email or f"resident_{user_id}",
                email=email or "",
                role_code=role_code,
                tenant_id=tenant_id,
                role_id=None,
                status="ACTIVE"
            )
            
        elif user_type == "CHIEF_RESIDENT" or login_type == "CHIEF_RESIDENT":
            # Chief Resident - verify in mst_chief_resident table
            schema_name = f"tenant_{tenant_id}"
            await db.execute(text(f"SET search_path TO {schema_name}, core, public"))
            
            result = await db.execute(
                text(f"""
                    SELECT id, status, is_active, dept_id 
                    FROM {schema_name}.mst_chief_resident 
                    WHERE id = :chief_id
                """),
                {"chief_id": user_id}
            )
            chief = result.first()
            
            if not chief:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Chief Resident not found"
                )
            
            if chief.status != "ACTIVE" or not chief.is_active:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Account disabled"
                )
            
            role_code = "CHIEF_RESIDENT"
            
            return CurrentUser(
                id=user_id,
                username=username or email or f"chief_{user_id}",
                email=email or "",
                role_code=role_code,
                tenant_id=tenant_id,
                role_id=None,
                status="ACTIVE"
            )
        else:
            # Regular user (ADMIN/USER) - verify in mst_users table
            await db.execute(text("SET search_path TO core, public"))
            
            # Query user with role
            stmt = select(User).options(
                selectinload(User.role)
            ).filter(
                User.id == user_id,
                User.status != "DELETED"
            )
            result = await db.execute(stmt)
            user = result.scalar_one_or_none()
            
            if not user:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail=f"User not found (user_id: {user_id})"
                )
            
            if user.status not in ["ACTIVE", "SUSPENDED"]:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Account disabled"
                )
            
            # Get role_code from user or payload
            if not role_code and user.role:
                role_code = user.role.role_code
            elif not role_code and user.role_id:
                role_stmt = select(Role).filter(Role.id == user.role_id)
                role_result = await db.execute(role_stmt)
                role = role_result.scalar_one_or_none()
                if role:
                    role_code = role.role_code
            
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


# Create async get_current_user using JWT authentication
get_current_user_async = extract_user_context_from_jwt_async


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
        The returned dependency can extract tenant_id from path parameters automatically.
        """
        async def role_checker(
            current_user: CurrentUser = Depends(get_current_user_dependency),
            tenant_id: Optional[int] = None
        ) -> CurrentUser:
            """
            Check if user has required role and tenant access (async).
            
            Args:
                current_user: Current authenticated user from JWT
                tenant_id: Optional tenant ID from path/query parameter (FastAPI will inject this)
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
    
    return require_role_async


# Create async require_role using the async get_current_user
require_role_async = require_role_async_factory(get_current_user_async)


# Convenience shortcuts for async routes
def require_platform_admin_async() -> Callable:
    """Shortcut dependency for PLATFORM_ADMIN only (async)"""
    return require_role_async(["PLATFORM_ADMIN"])


def require_tenant_admin_async(allow_own_tenant: bool = True) -> Callable:
    """Shortcut dependency for TENANT_ADMIN with optional own tenant access (async)"""
    return require_role_async(["TENANT_ADMIN", "PLATFORM_ADMIN"], allow_own_tenant=allow_own_tenant)


def require_hospital_admin_async(allow_own_tenant: bool = True) -> Callable:
    """DEPRECATED: Use require_tenant_admin_async instead. Shortcut dependency for TENANT_ADMIN with optional own tenant access (async)"""
    return require_role_async(["TENANT_ADMIN", "PLATFORM_ADMIN"], allow_own_tenant=allow_own_tenant)
