"""
Utility functions for tenant schema management in scheduling service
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
    
    Includes 'core' schema for FK references to core.mst_tenants, core.mst_users, etc.
    
    Note: This should be called before each query/operation to ensure schema context is set.
    The search_path persists for the session/connection but should be set explicitly before operations.
    
    With connection pooling, connections may retain search_path from previous tenants,
    so we always set it fresh and ensure it's executed before subsequent queries.
    
    Args:
        db: Async database session
        tenant_id: Tenant ID (Integer)
    """
    schema_name = get_tenant_schema_name(tenant_id)
    # Always set search_path fresh (important with connection pooling)
    # Using await ensures the statement completes before subsequent queries
    await db.execute(text(f"SET search_path TO {schema_name}, core, public"))
    # Flush to ensure the statement is executed on the connection before any subsequent queries
    # This helps avoid race conditions with connection pooling
    await db.flush()
    # Note: Do NOT commit here - search_path is a session/connection setting, not a transaction

