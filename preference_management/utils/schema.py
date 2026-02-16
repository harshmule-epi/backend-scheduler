"""
Schema utilities for preference management
"""

from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text


def get_tenant_schema_name(tenant_id: int) -> str:
    """
    Get tenant schema name from tenant ID.
    
    Args:
        tenant_id: Tenant ID (Integer)
        
    Returns:
        Schema name (e.g., "tenant_1")
    """
    return f"tenant_{tenant_id}"


async def set_tenant_schema_context(db: AsyncSession, tenant_id: int) -> None:
    """
    Set PostgreSQL search_path to tenant schema for the current session.
    This allows queries to access tenant-specific tables without schema qualification.
    
    Includes 'core' schema for FK references to core.mst_tenants, core.mst_users, etc.
    
    Note: This should be called before each query/operation to ensure schema context is set.
    The search_path persists for the session but should be set explicitly before operations.
    
    Args:
        db: Async database session
        tenant_id: Tenant ID (Integer)
    """
    schema_name = get_tenant_schema_name(tenant_id)
    await db.execute(text(f"SET search_path TO {schema_name}, core, public"))
    # Note: Do NOT commit here - search_path is a session setting, not a transaction


async def set_rls_context(
    db: AsyncSession,
    tenant_id: int,
    department_id: int,
    user_id: Optional[int] = None
) -> None:
    """
    Set Row Level Security (RLS) context variables for database operations.
    
    This sets app.current_tenant_id and app.current_department_id which are used
    by RLS policies to enforce tenant and department isolation.
    
    Note: Using string formatting for values since they're validated integers.
    For asyncpg compatibility, we use direct string interpolation.
    
    Args:
        db: Async database session
        tenant_id: Tenant ID
        department_id: Department ID
        user_id: Optional user ID
    """
    # Use string formatting for asyncpg compatibility (values are already validated)
    await db.execute(
        text(f"SELECT set_config('app.current_tenant_id', '{tenant_id}', true)")
    )
    await db.execute(
        text(f"SELECT set_config('app.current_department_id', '{department_id}', true)")
    )
    if user_id:
        await db.execute(
            text(f"SELECT set_config('app.current_user_id', '{user_id}', true)")
        )

