"""
Preference Management APIs
All endpoints automatically filtered by tenant_id and department_id via schema-per-tenant and RLS.
"""

from fastapi import APIRouter, Depends, HTTPException, status, Query, Path, Request, Header
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Session
from typing import Optional

from tenant_service.core.dependencies import get_async_db
from config.database import get_db
from rbac.middleware.dependencies import (
    require_permission,
    get_rbac_context,
)
from rbac.schema import RBACContext
from rbac.core.service import RBACService
from rbac.constants.permissions import (
    PERMISSION_PREFERENCE_CREATE,
    PERMISSION_PREFERENCE_READ,
    PERMISSION_PREFERENCE_UPDATE,
    PERMISSION_PREFERENCE_DELETE,
    ROLE_CHIEF_RESIDENT,
)
from preference_management.services.preference_service import PreferenceService
from preference_management.schemas.preference_schema import (
    PreferenceCreate,
    PreferenceUpdate,
    PreferenceRead,
    PreferenceListResponse,
    PreferenceSummaryResponse,
)
from preference_management.utils.audit import log_preference_audit
from utils.response import SuccessResponse, success_response
from core.exceptions import NotFoundError, ConflictError, ValidationError
from audit_service.schemas import ActionType


router = APIRouter(prefix="/api/v1/preferences", tags=["Preference Management"])


def get_department_id_from_header_or_query(
    x_department_id: Optional[str] = Header(None, alias="X-Department-Id", description="Department ID (header)"),
    department_id_query: Optional[int] = Query(None, alias="department_id", description="Department ID (query parameter)")
) -> int:
    """
    Extract department_id from X-Department-Id header or query parameter.
    Priority: Header > Query Parameter > JWT token department_id
    
    Args:
        x_department_id: Department ID from header
        department_id_query: Department ID from query parameter
        
    Returns:
        Department ID as integer
        
    Raises:
        HTTPException: If department_id is missing or invalid
    """
    # Try header first
    if x_department_id is not None and isinstance(x_department_id, str) and x_department_id.strip() != "":
        try:
            department_id = int(str(x_department_id).strip())
            if department_id <= 0:
                raise ValueError("Department ID must be positive")
            return department_id
        except (ValueError, TypeError):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid department_id in header: '{x_department_id}'. Must be a positive integer."
            )
    
    # Try query parameter
    if department_id_query is not None:
        if department_id_query <= 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Department ID must be a positive integer"
            )
        return department_id_query
    
    # If neither header nor query param provided, raise error
    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail="Department ID is required. Provide it as X-Department-Id header or as department_id query parameter."
    )


def get_preference_service_factory(
    tenant_id: int,
    department_id: int,
    db: AsyncSession
) -> PreferenceService:
    """
    Factory function to create preference service with tenant and department context.
    
    Args:
        tenant_id: Tenant ID from JWT
        department_id: Department ID from JWT
        db: Async database session
        
    Returns:
        PreferenceService instance
    """
    return PreferenceService(db, tenant_id, department_id)


def require_preference_permission(permission: str):
    """
    Custom dependency for preference routes that ensures department_id comes from headers.
    This prevents department access checks based on query parameters.
    
    Args:
        permission: Required permission constant (e.g., PERMISSION_PREFERENCE_READ)
        
    Returns:
        FastAPI dependency function
    """
    def _check_preference_permission(
        context: RBACContext = Depends(get_rbac_context),
        db: Session = Depends(get_db)
    ) -> RBACContext:
        """
        Check permission for preference routes.
        Department ID should come from headers, not query parameters.
        
        Unified RBAC: permissions for residents and chief residents are loaded from tenant-scoped roles
        """
        # Clear requested_department_id from query params to prevent using it
        context.requested_department_id = None
        
        # Use unified RBAC for all users
        rbac_service = RBACService(db)
        rbac_service.authorize(
            context=context,
            required_permission=permission,
            required_operation=context.operation
        )

        return context
    
    return _check_preference_permission



@router.post(
    "",
    response_model=SuccessResponse[PreferenceRead],
    status_code=status.HTTP_201_CREATED,
    summary="Create preference",
    description="Create a new preference record"
)
async def create_preference(
    request: Request,
    preference_data: PreferenceCreate,
    db: AsyncSession = Depends(get_async_db),
    rbac_context: RBACContext = Depends(require_preference_permission(PERMISSION_PREFERENCE_CREATE)),
    sync_db: Session = Depends(get_db),
    department_id: int = Depends(get_department_id_from_header_or_query)
):
    """
    Create a new preference record.
    
    Validates all fields, enforces tenant/department isolation,
    and raises 409 if record already exists.
    """
    tenant_id = rbac_context.user.tenant_id
    user_id = rbac_context.user.user_id
    
    service = get_preference_service_factory(tenant_id, department_id, db)
    
    try:
        preference, is_update = await service.create_preference(preference_data, user_id, upsert=True)
        
        # Audit log - use appropriate action type based on whether it was created or updated
        action_type = "PREFERENCE_UPDATED" if is_update else "PREFERENCE_CREATED"
        message = "Preference updated successfully" if is_update else "Preference created successfully"
        description = (
            f"Updated preference for resident {preference_data.resident_id}, rotation {preference_data.rotation_id}"
            if is_update
            else f"Created preference for resident {preference_data.resident_id}, rotation {preference_data.rotation_id}"
        )
        
        await log_preference_audit(
            db=db,
            action_type=action_type,
            user_id=user_id,
            tenant_id=tenant_id,
            department_id=department_id,
            preference_id=str(preference.id),
            description=description,
            new_values=preference_data.model_dump(),
            user_context=rbac_context.user,
            request=request,
            success=True
        )
        
        return success_response(
            message=message,
            data=preference,
            tenant_id=tenant_id,
            department_ids=department_id
        )
        
    except ConflictError as e:
        await log_preference_audit(
            db=db,
            action_type="PREFERENCE_CREATED",
            user_id=user_id,
            tenant_id=tenant_id,
            department_id=department_id,
            description=f"Failed to create preference: duplicate - {str(e)}",
            new_values=preference_data.model_dump(),
            user_context=rbac_context.user,
            request=request,
            success=False,
            metadata={"error": str(e)}
        )
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))
    except (NotFoundError, ValidationError) as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))


@router.get(
    "/resident/{resident_id}",
    response_model=SuccessResponse[list[PreferenceRead]],
    status_code=status.HTTP_200_OK,
    summary="List preferences by resident",
    description="List all preferences for a given resident, optionally filtered by academic year"
)
async def list_preferences_by_resident(
    resident_id: int = Path(..., description="Resident ID"),
    academic_year: Optional[str] = Query(None, description="Filter by academic year"),
    db: AsyncSession = Depends(get_async_db),
    rbac_context: RBACContext = Depends(require_preference_permission(PERMISSION_PREFERENCE_READ)),
    sync_db: Session = Depends(get_db),
    department_ids: int = Depends(get_department_id_from_header_or_query)
):
    """
    List all preferences for a given resident.
    Must only return current tenant's data, ordered by rank.
    """
    tenant_id = rbac_context.user.tenant_id
    
    service = get_preference_service_factory(tenant_id, department_ids, db)
    
    try:
        preferences = await service.list_preferences_by_resident(resident_id, academic_year)
        return success_response(
            message="Preferences retrieved successfully",
            data=preferences,
            tenant_id=tenant_id,
            department_ids=department_ids
        )
    except NotFoundError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))


@router.get(
    "",
    response_model=SuccessResponse[PreferenceListResponse],
    status_code=status.HTTP_200_OK,
    summary="List preferences",
    description="List preferences with filters (resident_id, rotation_id, academic_year, pagination)"
)
async def list_preferences(
    resident_id: Optional[int] = Query(None, description="Filter by resident ID"),
    rotation_id: Optional[int] = Query(None, description="Filter by rotation ID"),
    academic_year: Optional[str] = Query(None, description="Filter by academic year"),
    tenant_id_filter: Optional[int] = Query(None, alias="tenant_id", description="Filter by tenant ID (platform_admin only)"),
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(50, ge=1, le=100, description="Items per page"),
    db: AsyncSession = Depends(get_async_db),
    rbac_context: RBACContext = Depends(require_preference_permission(PERMISSION_PREFERENCE_READ)),
    sync_db: Session = Depends(get_db),
    department_ids: int = Depends(get_department_id_from_header_or_query)
):
    """
    List preferences with filters and pagination.
    
    If role = platform_admin, allow tenant_id filter.
    Else restrict to current tenant.
    """
    tenant_id = rbac_context.user.tenant_id
    
    # Check if user is platform_admin and can filter by tenant_id
    if tenant_id_filter:
        # Allow platform admins to filter any tenant, or allow users to explicitly
        # pass their own tenant_id (no need to be platform_admin for that).
        if rbac_context.user.role == "PLATFORM_ADMIN" or tenant_id_filter == rbac_context.user.tenant_id:
            tenant_id = tenant_id_filter
        else:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only platform_admin can filter by tenant_id"
            )
    
    service = get_preference_service_factory(tenant_id, department_ids, db)
    
    try:
        result = await service.list_preferences(
            resident_id=resident_id,
            rotation_id=rotation_id,
            academic_year=academic_year,
            page=page,
            page_size=page_size
        )
        return success_response(
            message="Preferences retrieved successfully",
            data=result,
            tenant_id=tenant_id,
            department_ids=department_ids
        )
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))


@router.put(
    "/{preference_id}",
    response_model=SuccessResponse[PreferenceRead],
    status_code=status.HTTP_200_OK,
    summary="Update preference",
    description="Update rank, weight, and notes of a preference"
)
async def update_preference(
    request: Request,
    preference_id: int = Path(..., ge=1, description="Preference ID (integer)"),
    preference_data: PreferenceUpdate = ...,
    db: AsyncSession = Depends(get_async_db),
    rbac_context: RBACContext = Depends(require_preference_permission(PERMISSION_PREFERENCE_UPDATE)),
    sync_db: Session = Depends(get_db),
    department_id: int = Depends(get_department_id_from_header_or_query)
):
    """
    Update a preference (rank, weight, notes).
    Validates ownership (tenant/department).
    """
    tenant_id = rbac_context.user.tenant_id
    user_id = rbac_context.user.user_id
    
    service = get_preference_service_factory(tenant_id, department_id, db)
    
    try:
        # Get old values for audit log
        old_preference = await service.get_preference(preference_id)
        old_values = old_preference.model_dump()
        
        # Update preference
        updated_preference = await service.update_preference(preference_id, preference_data, user_id)
        
        # Audit log
        await log_preference_audit(
            db=db,
            action_type="PREFERENCE_UPDATED",
            user_id=user_id,
            tenant_id=tenant_id,
            department_id=department_id,
            preference_id=str(preference_id),
            description=f"Updated preference {preference_id}",
            old_values=old_values,
            new_values=updated_preference.model_dump(),
            user_context=rbac_context.user,
            request=request,
            success=True
        )
        
        return success_response(
            message="Preference updated successfully",
            data=updated_preference,
            tenant_id=tenant_id,
            department_ids=department_id
        )
        
    except NotFoundError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except ValidationError as e:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))


@router.delete(
    "/{preference_id}",
    response_model=SuccessResponse[None],
    status_code=status.HTTP_200_OK,
    summary="Delete preference",
    description="Delete a preference (soft delete if supported)"
)
async def delete_preference(
    request: Request,
    preference_id: int = Path(..., ge=1, description="Preference ID (integer)"),
    soft_delete: bool = Query(True, description="Use soft delete if available"),
    db: AsyncSession = Depends(get_async_db),
    rbac_context: RBACContext = Depends(require_preference_permission(PERMISSION_PREFERENCE_DELETE)),
    sync_db: Session = Depends(get_db),
    department_id: int = Depends(get_department_id_from_header_or_query)
):
    """
    Delete a preference.
    Enforces tenant/department ownership.
    """
    tenant_id = rbac_context.user.tenant_id
    user_id = rbac_context.user.user_id
    
    service = get_preference_service_factory(tenant_id, department_id, db)
    
    try:
        # Get old values for audit log
        old_preference = await service.get_preference(preference_id)
        old_values = old_preference.model_dump()
        
        # Delete preference
        await service.delete_preference(preference_id, user_id, soft_delete=soft_delete)
        
        # Audit log
        await log_preference_audit(
            db=db,
            action_type="PREFERENCE_DELETED",
            user_id=user_id,
            tenant_id=tenant_id,
            department_id=department_id,
            preference_id=str(preference_id),
            description=f"Deleted preference {preference_id}",
            old_values=old_values,
            user_context=rbac_context.user,
            request=request,
            success=True
        )
        
        return success_response(
            message="Preference deleted successfully",
            data=None,
            tenant_id=tenant_id,
            department_ids=department_id
        )
        
    except NotFoundError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))


@router.get(
    "/summary",
    response_model=SuccessResponse[PreferenceSummaryResponse],
    status_code=status.HTTP_200_OK,
    summary="Get department preferences summary",
    description="Get aggregated summary of preferences for the department"
)
async def get_preferences_summary(
    request: Request,
    academic_year: Optional[str] = Query(None, description="Filter by academic year"),
    db: AsyncSession = Depends(get_async_db),
    rbac_context: RBACContext = Depends(require_preference_permission(PERMISSION_PREFERENCE_READ)),
    sync_db: Session = Depends(get_db),
    department_id: int = Depends(get_department_id_from_header_or_query)
):
    """
    Get department preferences summary with aggregated statistics.
    
    Returns:
    - Total preferences count
    - Preferences by resident
    - Preferences by rotation
    - Preferences by academic year
    - Average rank and weight
    - Top preferred rotations
    """
    tenant_id = rbac_context.user.tenant_id
    
    service = get_preference_service_factory(tenant_id, department_id, db)
    
    try:
        summary = await service.get_preferences_summary(academic_year=academic_year)
        
        return success_response(
            message="Preferences summary retrieved successfully",
            data=summary,
            tenant_id=tenant_id,
            department_id=department_id
        )
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve preferences summary: {str(e)}"
        )

