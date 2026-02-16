"""
Service layer for tenant business logic
"""
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Optional, List, Tuple
from datetime import datetime

from tenant_service.repository.tenant_repository import TenantRepository
from tenant_service.schema.tenant import (
    TenantCreate, TenantUpdate, TenantResponse, TenantConfigUpdate,
    TenantStatistics, TenantFilterParams, PaginationParams, PaginatedTenantResponse
)
from tenant_service.core.exceptions import (
    TenantNotFoundError, TenantAlreadyExistsError, TenantValidationError
)
from models.tenant import Tenant
from utils.audit_logger_async import log_audit_event_async
from audit_service.schemas import ActionType, ActionCategory, ResourceType
from rbac.schema import UserContext
from fastapi import Request


class TenantService:
    """Service for tenant business logic"""
    
    def __init__(self, db: AsyncSession):
        self.repository = TenantRepository(db)
        self.db = db
    
    async def get_tenant_by_id(self, tenant_id: int, include_deleted: bool = False) -> TenantResponse:
        """
        Get tenant by ID.
        
        Args:
            tenant_id: Tenant ID
            include_deleted: Whether to include deleted tenants
            
        Returns:
            TenantResponse
            
        Raises:
            TenantNotFoundError: If tenant not found
        """
        tenant = await self.repository.get_by_id(tenant_id, include_deleted)
        if not tenant:
            raise TenantNotFoundError(tenant_id)
        
        # Convert to dict and map meta_data to metadata
        tenant_dict = {
            "id": tenant.id,
            "tenant_code": tenant.tenant_code,
            "tenant_name": tenant.tenant_name,
            "domain": tenant.domain,
            "logo_url": tenant.logo_url,
            "timezone": tenant.timezone,
            "status": tenant.status,
            "subscription_tier": tenant.subscription_tier,
            "max_hospitals": tenant.max_hospitals,
            "max_users": tenant.max_users,
            "features": tenant.features or {},
            "meta_data": tenant.meta_data or {},  # Use meta_data for alias mapping
            "created_at": tenant.created_at,
            "updated_at": tenant.updated_at
        }
        return TenantResponse.model_validate(tenant_dict)
    
    async def list_tenants(
        self,
        filters: Optional[TenantFilterParams] = None,
        pagination: Optional[PaginationParams] = None,
        include_deleted: bool = False
    ) -> PaginatedTenantResponse:
        """
        List all tenants with filtering and pagination.
        
        Args:
            filters: Filter parameters
            pagination: Pagination parameters
            include_deleted: Whether to include deleted tenants
            
        Returns:
            PaginatedTenantResponse
        """
        tenants, total = await self.repository.get_all(filters, pagination, include_deleted)
        
        # Convert tenants to response models with proper meta_data mapping
        items = []
        for tenant in tenants:
            tenant_dict = {
                "id": tenant.id,
                "tenant_code": tenant.tenant_code,
                "tenant_name": tenant.tenant_name,
                "domain": tenant.domain,
                "logo_url": tenant.logo_url,
                "timezone": tenant.timezone,
                "status": tenant.status,
                "subscription_tier": tenant.subscription_tier,
                "max_hospitals": tenant.max_hospitals,
                "max_users": tenant.max_users,
                "features": tenant.features or {},
                "meta_data": tenant.meta_data or {},
                "created_at": tenant.created_at,
                "updated_at": tenant.updated_at
            }
            items.append(TenantResponse.model_validate(tenant_dict))
        
        if pagination:
            total_pages = (total + pagination.page_size - 1) // pagination.page_size
            return PaginatedTenantResponse(
                total=total,
                page=pagination.page,
                page_size=pagination.page_size,
                total_pages=total_pages,
                items=items
            )
        else:
            return PaginatedTenantResponse(
                total=total,
                page=1,
                page_size=total,
                total_pages=1,
                items=items
            )
    
    async def create_tenant(
        self,
        tenant_data: TenantCreate,
        created_by: Optional[int] = None,
        user_context: Optional[UserContext] = None,
        request: Optional[Request] = None
    ) -> TenantResponse:
        """
        Create a new tenant.
        
        Args:
            tenant_data: Tenant creation data
            created_by: User ID who created the tenant
            user_context: User context from JWT (optional)
            request: FastAPI Request object (optional)
            
        Returns:
            TenantResponse with created tenant
            
        Raises:
            TenantAlreadyExistsError: If tenant code or domain already exists
            TenantValidationError: If validation fails
        """
        try:
            # Check if tenant code already exists
            existing_by_code = await self.repository.get_by_code(tenant_data.tenant_code)
            if existing_by_code:
                raise TenantAlreadyExistsError("tenant_code", tenant_data.tenant_code)
            
            # Check if domain already exists (if provided)
            if tenant_data.domain:
                existing_by_domain = await self.repository.get_by_domain(tenant_data.domain)
                if existing_by_domain:
                    raise TenantAlreadyExistsError("domain", tenant_data.domain)
            
            # Prepare tenant data
            tenant_dict = tenant_data.model_dump()
            # Map metadata to meta_data for model
            if "metadata" in tenant_dict:
                tenant_dict["meta_data"] = tenant_dict.pop("metadata")
            
            # Create tenant
            tenant = await self.repository.create(tenant_dict, created_by)
            await self.db.commit()
            
            # TODO: Trigger tenant schema creation
            # This should call the database function to create tenant schema
            
            # Log successful tenant creation
            await log_audit_event_async(
                async_db=self.db,
                user_context=user_context,
                resource_type=ResourceType.TENANT,
                resource_id=tenant.id,
                action_type=ActionType.CREATE,
                action_category=ActionCategory.TENANT_MANAGEMENT,
                new_value={
                    "tenant_code": tenant.tenant_code,
                    "tenant_name": tenant.tenant_name,
                    "domain": tenant.domain,
                    "status": tenant.status,
                    "subscription_tier": tenant.subscription_tier
                },
                description=f"Tenant created: {tenant.tenant_name} ({tenant.tenant_code})",
                request=request,
                success=True,
                metadata={"created_by": created_by}
            )
            
            # Convert to response with proper meta_data mapping
            tenant_dict = {
                "id": tenant.id,
                "tenant_code": tenant.tenant_code,
                "tenant_name": tenant.tenant_name,
                "domain": tenant.domain,
                "logo_url": tenant.logo_url,
                "timezone": tenant.timezone,
                "status": tenant.status,
                "subscription_tier": tenant.subscription_tier,
                "max_hospitals": tenant.max_hospitals,
                "max_users": tenant.max_users,
                "features": tenant.features or {},
                "meta_data": tenant.meta_data or {},
                "created_at": tenant.created_at,
                "updated_at": tenant.updated_at
            }
            return TenantResponse.model_validate(tenant_dict)
        except (TenantAlreadyExistsError, TenantValidationError) as e:
            # Log failed tenant creation
            await log_audit_event_async(
                async_db=self.db,
                user_context=user_context,
                resource_type=ResourceType.TENANT,
                resource_id=None,
                action_type=ActionType.CREATE,
                action_category=ActionCategory.TENANT_MANAGEMENT,
                description=f"Tenant creation failed: {tenant_data.tenant_name}",
                request=request,
                success=False,
                error_message=str(e),
                metadata={"tenant_code": tenant_data.tenant_code}
            )
            raise
    
    async def update_tenant(
        self,
        tenant_id: int,
        tenant_data: TenantUpdate,
        updated_by: Optional[int] = None,
        user_context: Optional[UserContext] = None,
        request: Optional[Request] = None
    ) -> TenantResponse:
        """
        Update tenant.
        
        Args:
            tenant_id: Tenant ID
            tenant_data: Update data
            updated_by: User ID who updated the tenant
            user_context: User context from JWT (optional)
            request: FastAPI Request object (optional)
            
        Returns:
            TenantResponse with updated tenant
            
        Raises:
            TenantNotFoundError: If tenant not found
            TenantValidationError: If validation fails
        """
        tenant = await self.repository.get_by_id(tenant_id)
        if not tenant:
            raise TenantNotFoundError(tenant_id)
        
        # Capture old value for audit log
        old_value = {
            "tenant_name": tenant.tenant_name,
            "domain": tenant.domain,
            "status": tenant.status,
            "subscription_tier": tenant.subscription_tier,
            "timezone": tenant.timezone
        }
        
        try:
            # Check domain uniqueness if domain is being updated
            if tenant_data.domain and tenant_data.domain != tenant.domain:
                existing_by_domain = await self.repository.get_by_domain(tenant_data.domain)
                if existing_by_domain:
                    raise TenantAlreadyExistsError("domain", tenant_data.domain)
            
            # Prepare update data
            update_dict = tenant_data.model_dump(exclude_unset=True)
            
            # Update tenant
            updated_tenant = await self.repository.update(tenant, update_dict, updated_by)
            await self.db.commit()
            
            # Capture new value for audit log
            new_value = {
                "tenant_name": updated_tenant.tenant_name,
                "domain": updated_tenant.domain,
                "status": updated_tenant.status,
                "subscription_tier": updated_tenant.subscription_tier,
                "timezone": updated_tenant.timezone
            }
            
            # Log successful tenant update
            await log_audit_event_async(
                async_db=self.db,
                user_context=user_context,
                resource_type=ResourceType.TENANT,
                resource_id=tenant_id,
                action_type=ActionType.UPDATE,
                action_category=ActionCategory.TENANT_MANAGEMENT,
                old_value=old_value,
                new_value=new_value,
                description=f"Tenant updated: {updated_tenant.tenant_name}",
                request=request,
                success=True,
                metadata={"updated_by": updated_by}
            )
            
            # Convert to response with proper meta_data mapping
            tenant_dict = {
                "id": updated_tenant.id,
                "tenant_code": updated_tenant.tenant_code,
                "tenant_name": updated_tenant.tenant_name,
                "domain": updated_tenant.domain,
                "logo_url": updated_tenant.logo_url,
                "timezone": updated_tenant.timezone,
                "status": updated_tenant.status,
                "subscription_tier": updated_tenant.subscription_tier,
                "max_hospitals": updated_tenant.max_hospitals,
                "max_users": updated_tenant.max_users,
                "features": updated_tenant.features or {},
                "meta_data": updated_tenant.meta_data or {},
                "created_at": updated_tenant.created_at,
                "updated_at": updated_tenant.updated_at
            }
            return TenantResponse.model_validate(tenant_dict)
        except (TenantAlreadyExistsError, TenantValidationError) as e:
            # Log failed tenant update
            await log_audit_event_async(
                async_db=self.db,
                user_context=user_context,
                resource_type=ResourceType.TENANT,
                resource_id=tenant_id,
                action_type=ActionType.UPDATE,
                action_category=ActionCategory.TENANT_MANAGEMENT,
                description=f"Tenant update failed: {tenant.tenant_name}",
                request=request,
                success=False,
                error_message=str(e)
            )
            raise
    
    async def delete_tenant(
        self,
        tenant_id: int,
        deleted_by: Optional[int] = None,
        user_context: Optional[UserContext] = None,
        request: Optional[Request] = None
    ) -> TenantResponse:
        """
        Soft delete tenant.
        
        Args:
            tenant_id: Tenant ID
            deleted_by: User ID who deleted the tenant
            user_context: User context from JWT (optional)
            request: FastAPI Request object (optional)
            
        Returns:
            TenantResponse with deleted tenant
            
        Raises:
            TenantNotFoundError: If tenant not found
        """
        tenant = await self.repository.get_by_id(tenant_id)
        if not tenant:
            raise TenantNotFoundError(tenant_id)
        
        if tenant.status == "DELETED":
            raise TenantValidationError("Tenant is already deleted")
        
        # Capture old value for audit log
        old_value = {
            "tenant_name": tenant.tenant_name,
            "status": tenant.status
        }
        
        try:
            deleted_tenant = await self.repository.soft_delete(tenant, deleted_by)
            await self.db.commit()
            
            # Capture new value for audit log
            new_value = {
                "tenant_name": deleted_tenant.tenant_name,
                "status": deleted_tenant.status
            }
            
            # Log successful tenant deletion
            await log_audit_event_async(
                async_db=self.db,
                user_context=user_context,
                resource_type=ResourceType.TENANT,
                resource_id=tenant_id,
                action_type=ActionType.DELETE,
                action_category=ActionCategory.TENANT_MANAGEMENT,
                old_value=old_value,
                new_value=new_value,
                description=f"Tenant deleted (soft): {deleted_tenant.tenant_name}",
                request=request,
                success=True,
                metadata={"deleted_by": deleted_by, "action": "soft_delete"}
            )
            
            # Convert to response with proper meta_data mapping
            tenant_dict = {
                "id": deleted_tenant.id,
                "tenant_code": deleted_tenant.tenant_code,
                "tenant_name": deleted_tenant.tenant_name,
                "domain": deleted_tenant.domain,
                "logo_url": deleted_tenant.logo_url,
                "timezone": deleted_tenant.timezone,
                "status": deleted_tenant.status,
                "subscription_tier": deleted_tenant.subscription_tier,
                "max_hospitals": deleted_tenant.max_hospitals,
                "max_users": deleted_tenant.max_users,
                "features": deleted_tenant.features or {},
                "meta_data": deleted_tenant.meta_data or {},
                "created_at": deleted_tenant.created_at,
                "updated_at": deleted_tenant.updated_at
            }
            return TenantResponse.model_validate(tenant_dict)
        except Exception as e:
            # Log failed tenant deletion
            await log_audit_event_async(
                async_db=self.db,
                user_context=user_context,
                resource_type=ResourceType.TENANT,
                resource_id=tenant_id,
                action_type=ActionType.DELETE,
                action_category=ActionCategory.TENANT_MANAGEMENT,
                description=f"Tenant deletion failed: {tenant.tenant_name}",
                request=request,
                success=False,
                error_message=str(e)
            )
            raise
    
    async def get_tenant_config(self, tenant_id: int) -> dict:
        """
        Get tenant configuration.
        
        Args:
            tenant_id: Tenant ID
            
        Returns:
            Dictionary with tenant configuration
            
        Raises:
            TenantNotFoundError: If tenant not found
        """
        tenant = await self.repository.get_by_id(tenant_id)
        if not tenant:
            raise TenantNotFoundError(tenant_id)
        
        return {
            "features": tenant.features or {},
            "metadata": tenant.meta_data or {}
        }
    
    async def update_tenant_config(
        self,
        tenant_id: int,
        config_data: TenantConfigUpdate,
        updated_by: Optional[int] = None,
        user_context: Optional[UserContext] = None,
        request: Optional[Request] = None
    ) -> dict:
        """
        Update tenant configuration.
        
        Args:
            tenant_id: Tenant ID
            config_data: Configuration update data
            updated_by: User ID who updated the configuration
            user_context: User context from JWT (optional)
            request: FastAPI Request object (optional)
            
        Returns:
            Dictionary with updated configuration
            
        Raises:
            TenantNotFoundError: If tenant not found
        """
        tenant = await self.repository.get_by_id(tenant_id)
        if not tenant:
            raise TenantNotFoundError(tenant_id)
        
        # Capture old configuration for audit log
        old_value = {
            "features": tenant.features or {},
            "metadata": tenant.meta_data or {}
        }
        
        try:
            update_dict = {}
            if config_data.features is not None:
                update_dict["features"] = config_data.features
            if config_data.metadata is not None:
                update_dict["meta_data"] = config_data.metadata
            
            if update_dict:
                await self.repository.update(tenant, update_dict, updated_by)
                await self.db.commit()
                await self.db.refresh(tenant)
            
            # Capture new configuration for audit log
            new_value = {
                "features": tenant.features or {},
                "metadata": tenant.meta_data or {}
            }
            
            # Log successful configuration update
            await log_audit_event_async(
                async_db=self.db,
                user_context=user_context,
                resource_type=ResourceType.TENANT,
                resource_id=tenant_id,
                action_type=ActionType.UPDATE,
                action_category=ActionCategory.TENANT_MANAGEMENT,
                old_value=old_value,
                new_value=new_value,
                description=f"Tenant configuration updated: {tenant.tenant_name}",
                request=request,
                success=True,
                metadata={"updated_by": updated_by, "config_keys": list(update_dict.keys())}
            )
            
            return {
                "features": tenant.features or {},
                "metadata": tenant.meta_data or {}
            }
        except Exception as e:
            # Log failed configuration update
            await log_audit_event_async(
                async_db=self.db,
                user_context=user_context,
                resource_type=ResourceType.TENANT,
                resource_id=tenant_id,
                action_type=ActionType.UPDATE,
                action_category=ActionCategory.TENANT_MANAGEMENT,
                description=f"Tenant configuration update failed: {tenant.tenant_name}",
                request=request,
                success=False,
                error_message=str(e)
            )
            raise
    
    async def get_tenant_statistics(self, tenant_id: int) -> TenantStatistics:
        """
        Get tenant statistics.
        
        Args:
            tenant_id: Tenant ID
            
        Returns:
            TenantStatistics
            
        Raises:
            TenantNotFoundError: If tenant not found
        """
        tenant = await self.repository.get_by_id(tenant_id)
        if not tenant:
            raise TenantNotFoundError(tenant_id)
        
        stats = await self.repository.get_statistics(tenant_id)
        return TenantStatistics(**stats)

