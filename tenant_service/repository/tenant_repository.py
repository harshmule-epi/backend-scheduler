"""
Repository for Tenant entity - Data access layer
"""
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, or_, and_
from typing import Optional, List, Tuple
from datetime import datetime

from models.tenant import Tenant
from models.user import User
from tenant_service.schema.tenant import TenantFilterParams, PaginationParams


class TenantRepository:
    """Repository for tenant data access operations"""
    
    def __init__(self, db: AsyncSession):
        self.db = db
    
    async def get_by_id(self, tenant_id: int, include_deleted: bool = False) -> Optional[Tenant]:
        """
        Get tenant by ID.
        
        Args:
            tenant_id: Tenant ID
            include_deleted: Whether to include deleted tenants
            
        Returns:
            Tenant or None if not found
        """
        query = select(Tenant).where(Tenant.id == tenant_id)
        
        if not include_deleted:
            query = query.where(Tenant.status != "DELETED")
        
        result = await self.db.execute(query)
        return result.scalar_one_or_none()
    
    async def get_by_code(self, tenant_code: str) -> Optional[Tenant]:
        """
        Get tenant by code.
        
        Args:
            tenant_code: Tenant code
            
        Returns:
            Tenant or None if not found
        """
        query = select(Tenant).where(
            Tenant.tenant_code == tenant_code.upper(),
            Tenant.status != "DELETED"
        )
        result = await self.db.execute(query)
        return result.scalar_one_or_none()
    
    async def get_by_domain(self, domain: str) -> Optional[Tenant]:
        """
        Get tenant by domain.
        
        Args:
            domain: Tenant domain
            
        Returns:
            Tenant or None if not found
        """
        query = select(Tenant).where(
            Tenant.domain == domain,
            Tenant.status != "DELETED"
        )
        result = await self.db.execute(query)
        return result.scalar_one_or_none()
    
    async def get_all(
        self,
        filters: Optional[TenantFilterParams] = None,
        pagination: Optional[PaginationParams] = None,
        include_deleted: bool = False
    ) -> Tuple[List[Tenant], int]:
        """
        Get all tenants with filtering and pagination.
        
        Args:
            filters: Filter parameters
            pagination: Pagination parameters
            include_deleted: Whether to include deleted tenants
            
        Returns:
            Tuple of (list of tenants, total count)
        """
        query = select(Tenant)
        
        # Apply filters
        conditions = []
        
        if not include_deleted:
            conditions.append(Tenant.status != "DELETED")
        
        if filters:
            if filters.status:
                conditions.append(Tenant.status == filters.status)
            
            if filters.subscription_tier:
                conditions.append(Tenant.subscription_tier == filters.subscription_tier)
            
            if filters.search:
                search_term = f"%{filters.search}%"
                conditions.append(
                    or_(
                        Tenant.tenant_code.ilike(search_term),
                        Tenant.tenant_name.ilike(search_term),
                        Tenant.domain.ilike(search_term)
                    )
                )
        
        if conditions:
            query = query.where(and_(*conditions))
        
        # Get total count
        count_query = select(func.count()).select_from(query.subquery())
        total_result = await self.db.execute(count_query)
        total = total_result.scalar() or 0
        
        # Apply pagination
        if pagination:
            offset = (pagination.page - 1) * pagination.page_size
            query = query.order_by(Tenant.created_at.desc()).offset(offset).limit(pagination.page_size)
        else:
            query = query.order_by(Tenant.created_at.desc())
        
        result = await self.db.execute(query)
        tenants = result.scalars().all()
        
        return list(tenants), total
    
    async def create(self, tenant_data: dict, created_by: Optional[int] = None) -> Tenant:
        """
        Create a new tenant.
        
        Args:
            tenant_data: Tenant data dictionary
            created_by: User ID who created the tenant
            
        Returns:
            Created tenant
        """
        tenant = Tenant(**tenant_data)
        if created_by:
            tenant.created_by = created_by
        
        self.db.add(tenant)
        await self.db.flush()
        await self.db.refresh(tenant)
        return tenant
    
    async def update(self, tenant: Tenant, update_data: dict, updated_by: Optional[int] = None) -> Tenant:
        """
        Update tenant.
        
        Args:
            tenant: Tenant instance
            update_data: Update data dictionary
            updated_by: User ID who updated the tenant
            
        Returns:
            Updated tenant
        """
        # Map metadata to meta_data for SQLAlchemy model
        if "metadata" in update_data:
            update_data["meta_data"] = update_data.pop("metadata")
        
        for key, value in update_data.items():
            if hasattr(tenant, key):
                setattr(tenant, key, value)
        
        if updated_by:
            tenant.updated_by = updated_by
        
        tenant.updated_at = datetime.utcnow()
        await self.db.flush()
        await self.db.refresh(tenant)
        return tenant
    
    async def soft_delete(self, tenant: Tenant, deleted_by: Optional[int] = None) -> Tenant:
        """
        Soft delete tenant (set status to DELETED).
        
        Args:
            tenant: Tenant instance
            deleted_by: User ID who deleted the tenant
            
        Returns:
            Deleted tenant
        """
        tenant.status = "DELETED"
        if deleted_by:
            tenant.updated_by = deleted_by
        tenant.updated_at = datetime.utcnow()
        
        await self.db.flush()
        await self.db.refresh(tenant)
        return tenant
    
    async def get_statistics(self, tenant_id: int) -> dict:
        """
        Get tenant statistics.
        
        Args:
            tenant_id: Tenant ID
            
        Returns:
            Dictionary with tenant statistics
        """
        # Get tenant
        tenant = await self.get_by_id(tenant_id)
        if not tenant:
            return {}
        
        # Get user statistics from core schema
        users_query = select(func.count(User.id)).where(
            User.tenant_id == tenant_id,
            User.status != "DELETED"
        )
        total_users_result = await self.db.execute(users_query)
        total_users = total_users_result.scalar() or 0
        
        active_users_query = select(func.count(User.id)).where(
            User.tenant_id == tenant_id,
            User.status == "ACTIVE"
        )
        active_users_result = await self.db.execute(active_users_query)
        active_users = active_users_result.scalar() or 0
        
        # TODO: Add department, resident, and schedule_run statistics
        # These would require accessing tenant schema tables
        # For now, return placeholder values
        
        return {
            "tenant_id": tenant_id,
            "total_users": total_users,
            "active_users": active_users,
            "total_departments": 0,  # TODO: Query from tenant schema
            "active_departments": 0,  # TODO: Query from tenant schema
            "total_residents": 0,  # TODO: Query from tenant schema
            "active_residents": 0,  # TODO: Query from tenant schema
            "total_schedule_runs": 0,  # TODO: Query from tenant schema
            "last_schedule_run": None,  # TODO: Query from tenant schema
            "subscription_tier": tenant.subscription_tier,
            "status": tenant.status
        }

