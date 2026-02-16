"""
Dependencies for tenant service
"""
from fastapi import Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Optional
from utils.response import error_response
from typing import AsyncGenerator


# Global async engine and session factory
_async_engine = None
_async_session_factory = None


def get_async_engine():
    """Get or create async database engine"""
    global _async_engine
    if _async_engine is None:
        from sqlalchemy.ext.asyncio import create_async_engine
        from config.settings import settings
        
        # Convert sync URL to async URL
        async_database_url = settings.DATABASE_URL.replace('postgresql://', 'postgresql+asyncpg://')
        if async_database_url == settings.DATABASE_URL:
            # If already async URL, use as-is
            async_database_url = settings.DATABASE_URL
        
        _async_engine = create_async_engine(
            async_database_url,
            pool_pre_ping=True,
            pool_size=10,
            max_overflow=20,
            echo=False
        )
    return _async_engine


def get_async_session_factory():
    """Get or create async session factory"""
    global _async_session_factory
    if _async_session_factory is None:
        from sqlalchemy.ext.asyncio import async_sessionmaker
        
        engine = get_async_engine()
        _async_session_factory = async_sessionmaker(
            engine,
            class_=AsyncSession,
            expire_on_commit=False
        )
    return _async_session_factory


async def get_async_db() -> AsyncGenerator[AsyncSession, None]:
    """
    Get async database session.
    
    Yields:
        AsyncSession: Database session
    """
    session_factory = get_async_session_factory()
    async with session_factory() as session:
        try:
            yield session
        finally:
            await session.close()


def check_rbac_permission(
    user_role: Optional[str],
    allowed_roles: list[str],
    tenant_id: Optional[int] = None,
    user_tenant_id: Optional[int] = None
) -> bool:
    """
    Check if user has required RBAC permission.
    
    Args:
        user_role: User's role code
        allowed_roles: List of allowed role codes
        tenant_id: Target tenant ID (for tenant-specific operations)
        user_tenant_id: User's tenant ID
        
    Returns:
        True if user has permission, False otherwise
    """
    if not user_role:
        return False
    
    # PLATFORM_ADMIN has access to all tenants
    if "PLATFORM_ADMIN" in allowed_roles and user_role == "PLATFORM_ADMIN":
        return True
    
    # For tenant-specific operations, check if user belongs to that tenant
    if tenant_id and user_tenant_id:
        if tenant_id == user_tenant_id and user_role in allowed_roles:
            return True
    
    return user_role in allowed_roles


async def verify_rbac(
    user_role: Optional[str],
    allowed_roles: list[str],
    tenant_id: Optional[int] = None,
    user_tenant_id: Optional[int] = None
):
    """
    Verify RBAC permission and raise HTTPException if not authorized.
    
    Args:
        user_role: User's role code
        allowed_roles: List of allowed role codes
        tenant_id: Target tenant ID
        user_tenant_id: User's tenant ID
        
    Raises:
        HTTPException: If user doesn't have required permission
    """
    if not check_rbac_permission(user_role, allowed_roles, tenant_id, user_tenant_id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=error_response(
                message="Insufficient permissions to perform this action",
                error_code="FORBIDDEN",
                tenant_id=tenant_id or user_tenant_id
            ).model_dump()
        )


# Note: User authentication is now handled via JWT in core.auth_async
# Use get_current_user_async from core.auth_async for authenticated routes

