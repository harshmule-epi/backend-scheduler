"""
Utility functions for analytics service
"""

from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text


def get_tenant_schema_name(tenant_id: int) -> str:
    """Get tenant schema name from tenant ID."""
    return f"tenant_{tenant_id}"


async def set_tenant_schema_context(db: AsyncSession, tenant_id: int) -> None:
    """
    Set PostgreSQL search_path to tenant schema.
    
    This ensures all queries operate within the tenant's schema.
    """
    schema_name = get_tenant_schema_name(tenant_id)
    await db.execute(text(f"SET search_path TO {schema_name}, core, public"))

