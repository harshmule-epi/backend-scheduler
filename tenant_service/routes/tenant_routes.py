"""
FastAPI routes for tenant management
"""
from fastapi import APIRouter, Depends, Query, status, Path, Request
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Optional

from tenant_service.service.tenant_service import TenantService
from tenant_service.schema.tenant import (
    TenantCreate, TenantUpdate, TenantResponse, TenantConfigUpdate,
    TenantStatistics, TenantFilterParams, PaginationParams, PaginatedTenantResponse
)
from tenant_service.core.dependencies import get_async_db
from core.auth_async import (
    get_current_user_async,
    require_role_async,
    require_platform_admin_async,
    require_tenant_admin_async,
)
from core.auth import CurrentUser
from utils.response import SuccessResponse, success_response

router = APIRouter()


@router.get(
    "",
    response_model=SuccessResponse[PaginatedTenantResponse],
    status_code=status.HTTP_200_OK,
    summary="List tenants",
    description="Retrieve a paginated list of tenants (PLATFORM_ADMIN: all tenants, TENANT_ADMIN: own tenant only)"
)
async def list_tenants(
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(10, ge=1, le=100, description="Items per page"),
    status_filter: Optional[str] = Query(None, alias="status", description="Filter by status"),
    subscription_tier: Optional[str] = Query(None, description="Filter by subscription tier"),
    search: Optional[str] = Query(None, description="Search term"),
    db: AsyncSession = Depends(get_async_db),
    current_user: CurrentUser = Depends(
        require_role_async(
            ["PLATFORM_ADMIN", "TENANT_ADMIN"]
        )
    )
):
    """
    List tenants with pagination and filtering.
    
    - PLATFORM_ADMIN: Can view all tenants
    - TENANT_ADMIN: Can only view their own tenant
    """
    filters = TenantFilterParams(
        status=status_filter,
        subscription_tier=subscription_tier,
        search=search
    )
    
    pagination = PaginationParams(page=page, page_size=page_size)
    
    service = TenantService(db)
    
    # If TENANT_ADMIN, filter to only their own tenant
    if current_user.role_code == "TENANT_ADMIN" and current_user.tenant_id:
        # Get only their own tenant (already returns TenantResponse)
        try:
            tenant = await service.get_tenant_by_id(current_user.tenant_id)
            # Use the TenantResponse directly - it's already properly formatted
            result = PaginatedTenantResponse(
                total=1,
                page=1,
                page_size=1,
                total_pages=1,
                items=[tenant]
            )
        except Exception:
            # Tenant not found - return empty result
            result = PaginatedTenantResponse(
                total=0,
                page=1,
                page_size=page_size,
                total_pages=0,
                items=[]
            )
    else:
        # PLATFORM_ADMIN - get all tenants
        result = await service.list_tenants(filters, pagination)
    
    return success_response(
        message=f"Retrieved {len(result.items)} tenant(s)",
        data=result,
        tenant_id=current_user.tenant_id
    )


@router.get(
    "/{tenant_id}",
    response_model=SuccessResponse[TenantResponse],
    status_code=status.HTTP_200_OK,
    summary="Get tenant details",
    description="Retrieve tenant information by ID (PLATFORM_ADMIN, TENANT_ADMIN)"
)
async def get_tenant(
    tenant_id: int = Path(..., description="Tenant ID"),
    db: AsyncSession = Depends(get_async_db),
    current_user: CurrentUser = Depends(
        require_role_async(
            ["PLATFORM_ADMIN", "TENANT_ADMIN"],
            allow_own_tenant=True
        )
    )
):
    """
    Get tenant by ID.
    
    - PLATFORM_ADMIN: Can access any tenant
    - TENANT_ADMIN: Can only access own tenant
    """
    service = TenantService(db)
    tenant = await service.get_tenant_by_id(tenant_id)
    
    return success_response(
        message="Tenant retrieved successfully",
        data=tenant,
        tenant_id=tenant_id
    )


@router.post(
    "",
    response_model=SuccessResponse[TenantResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Create new tenant",
    description="Create a new tenant (PLATFORM_ADMIN only)"
)
async def create_tenant(
    tenant_data: TenantCreate,
    request: Request,
    db: AsyncSession = Depends(get_async_db),
    current_user: CurrentUser = Depends(require_platform_admin_async())
):
    """
    Create a new tenant.
    
    Requires PLATFORM_ADMIN role.
    Automatically creates tenant schema upon creation.
    """
    from rbac.schema import UserContext
    user_context = UserContext(
        user_id=current_user.id,
        email=current_user.email,
        username=current_user.username,
        tenant_id=current_user.tenant_id,
        department_id=None,
        role=current_user.role_code,
        permissions=[],
        auth_provider="LOCAL"
    )
    
    service = TenantService(db)
    tenant = await service.create_tenant(tenant_data, current_user.id, user_context, request)
    
    return success_response(
        message="Tenant created successfully",
        data=tenant,
        tenant_id=tenant.id
    )


@router.put(
    "/{tenant_id}",
    response_model=SuccessResponse[TenantResponse],
    status_code=status.HTTP_200_OK,
    summary="Update tenant",
    description="Update tenant information (PLATFORM_ADMIN, TENANT_ADMIN)"
)
async def update_tenant(
    tenant_id: int = Path(..., description="Tenant ID"),
    tenant_data: TenantUpdate = ...,
    request: Request = ...,
    db: AsyncSession = Depends(get_async_db),
    current_user: CurrentUser = Depends(
        require_role_async(
            ["PLATFORM_ADMIN", "TENANT_ADMIN"],
            allow_own_tenant=True
        )
    )
):
    """
    Update tenant information.
    
    - PLATFORM_ADMIN: Can update any tenant
    - TENANT_ADMIN: Can only update own tenant
    """
    from rbac.schema import UserContext
    user_context = UserContext(
        user_id=current_user.id,
        email=current_user.email,
        username=current_user.username,
        tenant_id=current_user.tenant_id,
        department_id=None,
        role=current_user.role_code,
        permissions=[],
        auth_provider="LOCAL"
    )
    
    service = TenantService(db)
    tenant = await service.update_tenant(tenant_id, tenant_data, current_user.id, user_context, request)
    
    return success_response(
        message="Tenant updated successfully",
        data=tenant,
        tenant_id=tenant_id
    )


@router.delete(
    "/{tenant_id}",
    response_model=SuccessResponse[TenantResponse],
    status_code=status.HTTP_200_OK,
    summary="Delete tenant",
    description="Soft delete a tenant (PLATFORM_ADMIN only)"
)
async def delete_tenant(
    tenant_id: int = Path(..., description="Tenant ID"),
    request: Request = ...,
    db: AsyncSession = Depends(get_async_db),
    current_user: CurrentUser = Depends(require_platform_admin_async())
):
    """
    Soft delete a tenant.
    
    Requires PLATFORM_ADMIN role.
    Sets tenant status to DELETED.
    """
    from rbac.schema import UserContext
    user_context = UserContext(
        user_id=current_user.id,
        email=current_user.email,
        username=current_user.username,
        tenant_id=current_user.tenant_id,
        department_id=None,
        role=current_user.role_code,
        permissions=[],
        auth_provider="LOCAL"
    )
    
    service = TenantService(db)
    tenant = await service.delete_tenant(tenant_id, current_user.id, user_context, request)
    
    return success_response(
        message="Tenant deleted successfully",
        data=tenant,
        tenant_id=tenant_id
    )


@router.get(
    "/{tenant_id}/config",
    response_model=SuccessResponse[dict],
    status_code=status.HTTP_200_OK,
    summary="Get tenant configuration",
    description="Get tenant configuration (TENANT_ADMIN)"
)
async def get_tenant_config(
    tenant_id: int = Path(..., description="Tenant ID"),
    db: AsyncSession = Depends(get_async_db),
    current_user: CurrentUser = Depends(
        require_role_async(
            ["PLATFORM_ADMIN", "TENANT_ADMIN"],
            allow_own_tenant=True
        )
    )
):
    """
    Get tenant configuration.
    
    - TENANT_ADMIN: Can access own tenant config
    - PLATFORM_ADMIN: Can access any tenant config
    """
    # Additional tenant ownership check for TENANT_ADMIN
    if current_user.role_code == "TENANT_ADMIN" and current_user.tenant_id != tenant_id:
        from core.exceptions import ForbiddenError
        raise ForbiddenError("You can only access your own tenant's configuration")
    
    service = TenantService(db)
    config = await service.get_tenant_config(tenant_id)
    
    return success_response(
        message="Tenant configuration retrieved successfully",
        data=config,
        tenant_id=tenant_id
    )


@router.put(
    "/{tenant_id}/config",
    response_model=SuccessResponse[dict],
    status_code=status.HTTP_200_OK,
    summary="Update tenant configuration",
    description="Update tenant configuration (TENANT_ADMIN)"
)
async def update_tenant_config(
    tenant_id: int = Path(..., description="Tenant ID"),
    config_data: TenantConfigUpdate = ...,
    request: Request = ...,
    db: AsyncSession = Depends(get_async_db),
    current_user: CurrentUser = Depends(
        require_role_async(
            ["PLATFORM_ADMIN", "TENANT_ADMIN"],
            allow_own_tenant=True
        )
    )
):
    """
    Update tenant configuration.
    
    - TENANT_ADMIN: Can update own tenant config
    - PLATFORM_ADMIN: Can update any tenant config
    """
    # Additional tenant ownership check for TENANT_ADMIN
    if current_user.role_code == "TENANT_ADMIN" and current_user.tenant_id != tenant_id:
        from core.exceptions import ForbiddenError
        raise ForbiddenError("You can only update your own tenant's configuration")
    
    from rbac.schema import UserContext
    user_context = UserContext(
        user_id=current_user.id,
        email=current_user.email,
        username=current_user.username,
        tenant_id=current_user.tenant_id,
        department_id=None,
        role=current_user.role_code,
        permissions=[],
        auth_provider="LOCAL"
    )
    
    service = TenantService(db)
    config = await service.update_tenant_config(tenant_id, config_data, current_user.id, user_context, request)
    
    return success_response(
        message="Tenant configuration updated successfully",
        data=config,
        tenant_id=tenant_id
    )


@router.get(
    "/{tenant_id}/statistics",
    response_model=SuccessResponse[TenantStatistics],
    status_code=status.HTTP_200_OK,
    summary="Get tenant statistics",
    description="Get tenant statistics (PLATFORM_ADMIN, TENANT_ADMIN)"
)
async def get_tenant_statistics(
    tenant_id: int = Path(..., description="Tenant ID"),
    db: AsyncSession = Depends(get_async_db),
    current_user: CurrentUser = Depends(
        require_role_async(
            ["PLATFORM_ADMIN", "TENANT_ADMIN"],
            allow_own_tenant=True
        )
    )
):
    """
    Get tenant statistics.
    
    - PLATFORM_ADMIN: Can access any tenant statistics
    - TENANT_ADMIN: Can only access own tenant statistics
    """
    service = TenantService(db)
    statistics = await service.get_tenant_statistics(tenant_id)
    
    return success_response(
        message="Tenant statistics retrieved successfully",
        data=statistics,
        tenant_id=tenant_id
    )

