"""
FastAPI routes for Department Management
"""
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query, Path, Request
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Session

from tenant_service.core.dependencies import get_async_db
from config.database import get_db
from rbac.middleware.dependencies import (
    require_role,
)
from rbac.schema import RBACContext
from department_management.services.department_service import DepartmentService
from department_management.schemas.department import (
    DepartmentCreate,
    DepartmentUpdate,
    DepartmentResponse,
    DepartmentConfigUpdate,
    DepartmentConfigResponse,
    DepartmentStatistics,
    DepartmentListResponse,
    DepartmentFilterParams,
    PaginationParams,
    UserDepartmentsResponse,
    UserDepartmentItem,
)
from department_management.utils.response import create_department_response, create_department_error_response
from core.exceptions import NotFoundError, ConflictError, ValidationError
from utils.response import SuccessResponse


router = APIRouter(prefix="/api/v1/departments", tags=["Department Management"])


def get_department_service_factory(
    tenant_id: int,
    db: AsyncSession
) -> DepartmentService:
    """
    Factory function to create department service with tenant context.
    
    Args:
        tenant_id: Tenant ID from JWT
        db: Async database session
        
    Returns:
        DepartmentService instance
    """
    return DepartmentService(db, tenant_id)


@router.get(
    "",
    response_model=SuccessResponse[DepartmentListResponse],
    status_code=status.HTTP_200_OK,
    summary="List departments",
    description="Retrieve a paginated list of departments (TENANT_ADMIN, PROGRAM_DIRECTOR)"
)
async def list_departments(
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(10, ge=1, le=100, description="Items per page"),
    status_filter: Optional[str] = Query(None, alias="status", description="Filter by status (ACTIVE/INACTIVE)"),
    specialty: Optional[str] = Query(None, description="Filter by specialty"),
    search: Optional[str] = Query(None, description="Search term (name or code)"),
    db: AsyncSession = Depends(get_async_db),
    rbac_context: RBACContext = Depends(require_role(["TENANT_ADMIN", "PROGRAM_DIRECTOR"])),
    sync_db: Session = Depends(get_db)  # Required for RBAC middleware (uses sync DB)
):
    """
    List departments with pagination and filtering.
    Queries tenant-specific schema (tenant_X.departments).
    
    Requires TENANT_ADMIN or PROGRAM_DIRECTOR role.
    """
    # Get tenant_id from RBAC context (extracted from JWT)
    tenant_id = rbac_context.user.tenant_id
    
    # Create service with tenant context
    service = get_department_service_factory(tenant_id, db)
    
    # Build filters
    filters = DepartmentFilterParams(
        status=status_filter,
        specialty=specialty,
        search=search
    )
    
    # Build pagination
    pagination = PaginationParams(page=page, page_size=page_size)
    
    # List departments from tenant schema
    result = await service.list_departments(
        filters=filters,
        pagination=pagination
    )
    
    return create_department_response(
        message=f"Retrieved {len(result.items)} department(s)",
        data=result,
        tenant_id=tenant_id
    )


@router.get(
    "/{department_id}",
    response_model=SuccessResponse[DepartmentResponse],
    status_code=status.HTTP_200_OK,
    summary="Get department",
    description="Retrieve department details by ID (TENANT_ADMIN, PROGRAM_DIRECTOR)"
)
async def get_department(
    department_id: int = Path(..., description="Department ID"),
    db: AsyncSession = Depends(get_async_db),
    rbac_context: RBACContext = Depends(require_role(["TENANT_ADMIN", "PROGRAM_DIRECTOR"])),
    sync_db: Session = Depends(get_db)  # Required for RBAC middleware
):
    """
    Get department by ID from tenant schema.
    Schema isolation ensures only this tenant's departments are accessible.
    
    Requires TENANT_ADMIN or PROGRAM_DIRECTOR role.
    """
    tenant_id = rbac_context.user.tenant_id
    
    # Create service with tenant context
    service = get_department_service_factory(tenant_id, db)
    
    try:
        department = await service.get_department(department_id=department_id)
        return create_department_response(
            message="Department retrieved successfully",
            data=department,
            tenant_id=tenant_id,
            department_id=department_id
        )
    except NotFoundError as e:
        raise


@router.post(
    "",
    response_model=SuccessResponse[DepartmentResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Create department",
    description="Create a new department (TENANT_ADMIN only)"
)
async def create_department(
    request: Request,
    department_data: DepartmentCreate,
    db: AsyncSession = Depends(get_async_db),
    rbac_context: RBACContext = Depends(require_role(["TENANT_ADMIN"])),
    sync_db: Session = Depends(get_db)  # Required for RBAC middleware
):
    """
    Create a new department in tenant schema.
    Schema isolation ensures department is created in correct tenant schema.
    
    Requires TENANT_ADMIN role.
    """
    tenant_id = rbac_context.user.tenant_id
    user_id = rbac_context.user.user_id
    
    # Create service with tenant context
    service = get_department_service_factory(tenant_id, db)
    
    try:
        department = await service.create_department(
            department_data=department_data,
            user_id=user_id,
            request=request
        )
        return create_department_response(
            message="Department created successfully",
            data=department,
            tenant_id=tenant_id,
            department_id=department.department_id
        )
    except (ConflictError, ValidationError) as e:
        raise


@router.put(
    "/{department_id}",
    response_model=SuccessResponse[DepartmentResponse],
    status_code=status.HTTP_200_OK,
    summary="Update department",
    description="Update department details (TENANT_ADMIN, PROGRAM_DIRECTOR)"
)
async def update_department(
    request: Request,
    department_id: int = Path(..., description="Department ID"),
    update_data: DepartmentUpdate = ...,
    db: AsyncSession = Depends(get_async_db),
    rbac_context: RBACContext = Depends(require_role(["TENANT_ADMIN", "PROGRAM_DIRECTOR"])),
    sync_db: Session = Depends(get_db)  # Required for RBAC middleware
):
    """
    Update department in tenant schema.
    Schema isolation ensures only this tenant's departments are accessible.
    
    Requires TENANT_ADMIN or PROGRAM_DIRECTOR role.
    PROGRAM_DIRECTOR can only update their own department.
    """
    tenant_id = rbac_context.user.tenant_id
    user_id = rbac_context.user.user_id
    
    # Create service with tenant context
    service = get_department_service_factory(tenant_id, db)
    
    try:
        department = await service.update_department(
            department_id=department_id,
            update_data=update_data,
            user_id=user_id,
            request=request
        )
        return create_department_response(
            message="Department updated successfully",
            data=department,
            tenant_id=tenant_id,
            department_id=department_id
        )
    except (NotFoundError, ConflictError, ValidationError) as e:
        raise


@router.delete(
    "/{department_id}",
    response_model=SuccessResponse[None],
    status_code=status.HTTP_200_OK,
    summary="Delete department",
    description="Soft delete a department (set status to INACTIVE) (TENANT_ADMIN only)"
)
async def delete_department(
    request: Request,
    department_id: int = Path(..., description="Department ID"),
    db: AsyncSession = Depends(get_async_db),
    rbac_context: RBACContext = Depends(require_role(["TENANT_ADMIN"])),
    sync_db: Session = Depends(get_db)  # Required for RBAC middleware
):
    """
    Soft delete department (set status to INACTIVE) in tenant schema.
    Schema isolation ensures only this tenant's departments are accessible.
    
    Requires TENANT_ADMIN role.
    Cannot delete if residents or rotations exist.
    """
    tenant_id = rbac_context.user.tenant_id
    user_id = rbac_context.user.user_id
    
    # Create service with tenant context
    service = get_department_service_factory(tenant_id, db)
    
    try:
        await service.soft_delete_department(
            department_id=department_id,
            user_id=user_id,
            request=request
        )
        return create_department_response(
            message="Department deleted successfully",
            data=None,
            tenant_id=tenant_id,
            department_id=department_id
        )
    except (NotFoundError, ConflictError) as e:
        raise


@router.get(
    "/{department_id}/config",
    response_model=SuccessResponse[DepartmentConfigResponse],
    status_code=status.HTTP_200_OK,
    summary="Get department configuration",
    description="Retrieve department configuration (PROGRAM_DIRECTOR only)"
)
async def get_department_config(
    department_id: int = Path(..., description="Department ID"),
    db: AsyncSession = Depends(get_async_db),
    rbac_context: RBACContext = Depends(require_role(["PROGRAM_DIRECTOR"])),
    sync_db: Session = Depends(get_db)  # Required for RBAC middleware
):
    """
    Get department configuration from tenant schema.
    Schema isolation ensures only this tenant's departments are accessible.
    
    Requires PROGRAM_DIRECTOR role.
    """
    tenant_id = rbac_context.user.tenant_id
    
    # Create service with tenant context
    service = get_department_service_factory(tenant_id, db)
    
    try:
        config = await service.get_config(department_id=department_id)
        return create_department_response(
            message="Department configuration retrieved successfully",
            data=config,
            tenant_id=tenant_id,
            department_id=department_id
        )
    except NotFoundError as e:
        raise


@router.put(
    "/{department_id}/config",
    response_model=SuccessResponse[DepartmentConfigResponse],
    status_code=status.HTTP_200_OK,
    summary="Update department configuration",
    description="Update department configuration (PROGRAM_DIRECTOR only)"
)
async def update_department_config(
    request: Request,
    department_id: int = Path(..., description="Department ID"),
    config_data: DepartmentConfigUpdate = ...,
    db: AsyncSession = Depends(get_async_db),
    rbac_context: RBACContext = Depends(require_role(["PROGRAM_DIRECTOR"])),
    sync_db: Session = Depends(get_db)  # Required for RBAC middleware
):
    """
    Update department configuration in tenant schema.
    Schema isolation ensures only this tenant's departments are accessible.
    
    Requires PROGRAM_DIRECTOR role.
    """
    tenant_id = rbac_context.user.tenant_id
    user_id = rbac_context.user.user_id
    
    # Create service with tenant context
    service = get_department_service_factory(tenant_id, db)
    
    try:
        config = await service.update_config(
            department_id=department_id,
            config_data=config_data,
            user_id=user_id,
            request=request
        )
        return create_department_response(
            message="Department configuration updated successfully",
            data=config,
            tenant_id=tenant_id,
            department_id=department_id
        )
    except NotFoundError as e:
        raise


@router.get(
    "/user/my-departments",
    response_model=SuccessResponse[UserDepartmentsResponse],
    status_code=status.HTTP_200_OK,
    summary="Fetch logged-in user's departments",
    description="Retrieve all departments assigned to the authenticated user based on JWT token"
)
async def get_user_departments(
    db: AsyncSession = Depends(get_async_db),
    rbac_context: RBACContext = Depends(require_role(["TENANT_ADMIN", "PROGRAM_DIRECTOR", "RESIDENT", "CHIEF_RESIDENT", "USER"])),
    sync_db: Session = Depends(get_db)  # Required for RBAC middleware
):
    """
    Fetch departments for the logged-in user based on JWT token.
    
    Algorithm:
    1. Extract user identifier (user_id / username / email) from JWT token
    2. Validate and locate user in core_mst_users table
    3. Query tenant-specific tenant_users table using core user ID and tenant ID
    4. Retrieve department ID(s) assigned to user
    5. Fetch department names from tenant-specific departments table
    6. Return department ID(s) and name(s) in API response
    
    Returns:
        - user_id: Core user ID
        - username: Username
        - email: User email
        - tenant_id: Tenant ID
        - departments: List of assigned departments with details
        - total_departments: Total count of assigned departments
    
    Raises:
        HTTPException 401: If user not found in JWT
        HTTPException 404: If user has no departments assigned
    """
    try:
        # Extract user info from RBAC context (comes from JWT)
        user_id = rbac_context.user.user_id
        tenant_id = rbac_context.user.tenant_id
        
        # Create service with tenant context
        service = get_department_service_factory(tenant_id, db)
        
        # Fetch user's departments
        user_departments = await service.get_user_departments(
            core_user_id=user_id,
            tenant_id=tenant_id
        )
        
        return create_department_response(
            message=f"Retrieved {user_departments.total_departments} department(s) for user",
            data=user_departments,
            tenant_id=tenant_id
        )
        
    except NotFoundError as e:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"An error occurred while fetching user departments: {str(e)}"
        )


@router.get(
    "/{department_id}/statistics",
    response_model=SuccessResponse[DepartmentStatistics],
    status_code=status.HTTP_200_OK,
    summary="Get department statistics",
    description="Retrieve department statistics (TENANT_ADMIN, PROGRAM_DIRECTOR)"
)
async def get_department_statistics(
    department_id: int = Path(..., description="Department ID"),
    db: AsyncSession = Depends(get_async_db),
    rbac_context: RBACContext = Depends(require_role(["TENANT_ADMIN", "PROGRAM_DIRECTOR"])),
    sync_db: Session = Depends(get_db)  # Required for RBAC middleware
):
    """
    Get department statistics from tenant schema.
    Schema isolation ensures only this tenant's departments are accessible.
    
    Requires TENANT_ADMIN or PROGRAM_DIRECTOR role.
    """
    tenant_id = rbac_context.user.tenant_id
    
    # Create service with tenant context
    service = get_department_service_factory(tenant_id, db)
    
    try:
        statistics = await service.get_statistics(department_id=department_id)
        return create_department_response(
            message="Department statistics retrieved successfully",
            data=statistics,
            tenant_id=tenant_id,
            department_id=department_id
        )
    except NotFoundError as e:
        raise

