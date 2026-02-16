"""
Utility functions for tenant schema management
"""
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text


def get_tenant_schema_name(tenant_id: int) -> str:
    """
    Get tenant schema name from tenant_id.
    
    Schema naming convention: tenant_1, tenant_2, tenant_3, etc.
    
    Args:
        tenant_id: Tenant ID (Integer)
        
    Returns:
        Schema name string (e.g., "tenant_1")
    """
    return f"tenant_{tenant_id}"


async def set_tenant_schema_context(db: AsyncSession, tenant_id: int) -> None:
    """
    Set PostgreSQL search_path to tenant schema for the current session.
    This allows queries to access tenant-specific tables without schema qualification.
    
    Args:
        db: Async database session
        tenant_id: Tenant ID (Integer)
    """
    schema_name = get_tenant_schema_name(tenant_id)
    await db.execute(text(f"SET search_path TO {schema_name}, public"))
    await db.commit()


async def verify_tenant_schema_exists(db: AsyncSession, tenant_id: int) -> bool:
    """
    Verify that tenant schema exists in the database.
    
    Args:
        db: Async database session
        tenant_id: Tenant ID (Integer)
        
    Returns:
        True if schema exists, False otherwise
    """
    schema_name = get_tenant_schema_name(tenant_id)
    result = await db.execute(
        text("""
            SELECT EXISTS (
                SELECT FROM information_schema.schemata 
                WHERE schema_name = :schema_name
            )
        """),
        {"schema_name": schema_name}
    )
    return result.scalar() or False

