"""
Rotation Management APIs
All endpoints automatically filtered by tenant_id and department_id via schema-per-tenant.
"""

from fastapi import APIRouter, Depends, HTTPException, status, Header, UploadFile, File, Query, Response
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Session
from typing import List, Optional
import io

from config.database import get_async_db, get_db
from rbac.middleware.dependencies import require_role
from rbac.schema import RBACContext
from utils.response import success_response, error_response

from .schemas import (
    RotationCreate, RotationUpdate, RotationResponse,
    RotationListResponse, RotationCapacityResponse,
    RotationCoverageResponse, BulkImportResult, RotationDeleteResponse,
    RotationsPresetSeedResponse
)
from .service import (
    list_rotations, get_rotation, create_rotation,
    update_rotation, delete_rotation, get_rotation_capacity,
    get_rotation_coverage, bulk_import_rotations, export_rotations_to_excel,
    seed_preset_rotations
)
from .utils import set_tenant_schema_context

router = APIRouter(prefix="/api/v1/rotations", tags=["Rotations"])

# Role requirements
require_rotation_manage_role = require_role(["CHIEF_RESIDENT", "PROGRAM_DIRECTOR", "PLATFORM_ADMIN"])
require_rotation_view_role = require_role(["CHIEF_RESIDENT", "PROGRAM_DIRECTOR", "TENANT_ADMIN", "PLATFORM_ADMIN", "VIEWER"])


def get_department_id_from_header(
    x_department_id: Optional[str] = Header(None, alias="X-Department-Id", description="Department ID")
) -> int:
    """
    Extract department_id from X-Department-Id header.
    
    Args:
        x_department_id: Department ID from header
        
    Returns:
        Department ID as integer
        
    Raises:
        HTTPException: If department_id header is missing or invalid
    """
    if x_department_id is None or (isinstance(x_department_id, str) and x_department_id.strip() == ""):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Missing X-Department-Id header"
        )
    
    try:
        # Strip whitespace and convert to int
        department_id = int(str(x_department_id).strip())
        if department_id <= 0:
            raise ValueError("Department ID must be positive")
        return department_id
    except (ValueError, TypeError):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid department_id in header: '{x_department_id}'. Must be a positive integer."
        )


@router.get("/", response_model=RotationListResponse)
async def list_rotations_endpoint(
    skip: int = Query(0, ge=0, description="Number of records to skip"),
    limit: int = Query(100, ge=1, le=1000, description="Maximum number of records to return"),
    is_elective: Optional[bool] = Query(None, description="Filter by elective status"),
    status_filter: str = Query("Active", description="Filter by status (Active/Inactive)"),
    db: AsyncSession = Depends(get_async_db),
    rbac_context: RBACContext = Depends(require_rotation_view_role),
    sync_db: Session = Depends(get_db),  # Required for RBAC middleware
    department_id: int = Depends(get_department_id_from_header)
):
    """
    List all rotations for current department.
    
    Headers:
    - X-Department-Id: Department ID (required)
    
    Query parameters:
    - skip: Number of records to skip (default: 0)
    - limit: Maximum number of records (default: 100, max: 1000)
    - is_elective: Filter by elective status (optional)
    - status: Filter by status (default: Active)
    
    Returns:
    - List of rotations with pagination info
    """
    # Get tenant_id from RBAC context
    tenant_id = rbac_context.user.tenant_id
    
    if not tenant_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Missing tenant_id in user context"
        )
    
    tenant_id = int(tenant_id)
    
    try:
        result = await list_rotations(
            db, tenant_id, department_id,
            skip=skip, limit=limit,
            is_elective=is_elective, status=status_filter
        )
        
        return RotationListResponse(
            rotations=[RotationResponse.model_validate(r) for r in result['rotations']],
            total=result['total'],
            skip=result['skip'],
            limit=result['limit']
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to list rotations: {str(e)}"
        )


@router.get("/export")
async def export_rotations_endpoint(
    status_filter: str = Query("Active", description="Filter by status (Active/Inactive)"),
    db: AsyncSession = Depends(get_async_db),
    rbac_context: RBACContext = Depends(require_rotation_view_role),
    sync_db: Session = Depends(get_db),
    department_id: int = Depends(get_department_id_from_header)
):
    """
    Export rotations to Excel file.
    
    Headers:
    - X-Department-Id: Department ID (required)
    
    Query parameters:
    - status: Filter by status (default: Active)
    
    Returns:
    - Excel file download with all rotations matching the filter
    
    **Excel Columns:**
    - Code, Name, Min Capacity, Max Capacity, Duration Weeks,
      Is Elective, Eligible PGY, Weekend Coverage, Status,
      Duty Hours/Week, Min Required, Max Allowed
    """
    # Get tenant_id from RBAC context
    tenant_id = rbac_context.user.tenant_id
    
    if tenant_id is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Missing tenant_id in user context"
        )
    
    # Ensure tenant_id is an integer
    try:
        tenant_id = int(tenant_id) if not isinstance(tenant_id, int) else tenant_id
    except (ValueError, TypeError):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid tenant_id in user context: {tenant_id}"
        )
    
    try:
        # Export to Excel
        excel_bytes = await export_rotations_to_excel(
            db, tenant_id, department_id, status_filter=status_filter
        )
        
        # Create filename with timestamp
        from datetime import datetime
        timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
        filename = f"rotations_export_{timestamp}.xlsx"
        
        # Return as file download
        return StreamingResponse(
            io.BytesIO(excel_bytes),
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={
                "Content-Disposition": f"attachment; filename={filename}"
            }
        )
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to export rotations: {str(e)}"
        )


@router.get("/{rotation_id}", response_model=RotationResponse)
async def get_rotation_endpoint(
    rotation_id: int,
    db: AsyncSession = Depends(get_async_db),
    rbac_context: RBACContext = Depends(require_rotation_view_role),
    sync_db: Session = Depends(get_db),
    department_id: int = Depends(get_department_id_from_header)
):
    """
    Get single rotation details.
    
    Headers:
    - X-Department-Id: Department ID (required)
    
    Returns:
    - Rotation details including code, name, capacity, eligibility, etc.
    """
    # Get tenant_id from RBAC context
    tenant_id = rbac_context.user.tenant_id
    
    if not tenant_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Missing tenant_id in user context"
        )
    
    tenant_id = int(tenant_id)
    
    rotation = await get_rotation(db, rotation_id, tenant_id, department_id)
    
    if not rotation:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Rotation {rotation_id} not found"
        )
    
    return RotationResponse.model_validate(rotation)


@router.post("/", response_model=RotationResponse, status_code=status.HTTP_201_CREATED)
async def create_rotation_endpoint(
    rotation_data: RotationCreate,
    db: AsyncSession = Depends(get_async_db),
    rbac_context: RBACContext = Depends(require_rotation_manage_role),
    sync_db: Session = Depends(get_db),
    department_id: int = Depends(get_department_id_from_header)
):
    """
    Create new rotation.
    
    Headers:
    - X-Department-Id: Department ID (required)
    
    Permissions: CHIEF_RESIDENT, PROGRAM_DIRECTOR, PLATFORM_ADMIN
    
    Request body:
    - code: Rotation code (e.g., "ICU", "CLINIC")
    - name: Rotation name
    - min_capacity, max_capacity: Capacity limits
    - duration_weeks: Duration in weeks
    - is_elective: Whether elective rotation
    - eligible_pgy: List of eligible PGY levels
    - Other rotation fields
    
    Returns:
    - Created rotation details
    """
    # Get tenant_id and user_id from RBAC context
    tenant_id = rbac_context.user.tenant_id
    user_id = rbac_context.user.user_id
    
    if not tenant_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Missing tenant_id in user context"
        )
    
    tenant_id = int(tenant_id)
    user_id = int(user_id) if user_id else None
    
    try:
        rotation = await create_rotation(db, rotation_data, tenant_id, department_id, user_id)
        return RotationResponse.model_validate(rotation)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to create rotation: {str(e)}"
        )


@router.post("/preset/seed", response_model=RotationsPresetSeedResponse, status_code=status.HTTP_200_OK)
async def seed_preset_rotations_endpoint(
    db: AsyncSession = Depends(get_async_db),
    rbac_context: RBACContext = Depends(require_rotation_manage_role),
    sync_db: Session = Depends(get_db),
    department_id: int = Depends(get_department_id_from_header)
):
    """
    Seed preset/default rotations if they don't exist.
    This is useful for first-time setup when there are 0 rotations.
    
    Permissions: CHIEF_RESIDENT, PROGRAM_DIRECTOR, PLATFORM_ADMIN
    """
    tenant_id = rbac_context.user.tenant_id
    if not tenant_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Missing tenant_id")
    
    tenant_id = int(tenant_id)
    
    try:
        result = await seed_preset_rotations(db, tenant_id, department_id)
        return RotationsPresetSeedResponse(**result)
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))


@router.put("/{rotation_id}", response_model=RotationResponse)
async def update_rotation_endpoint(
    rotation_id: int,
    rotation_data: RotationUpdate,
    db: AsyncSession = Depends(get_async_db),
    rbac_context: RBACContext = Depends(require_rotation_manage_role),
    sync_db: Session = Depends(get_db),
    department_id: int = Depends(get_department_id_from_header)
):
    """
    Update rotation details.
    
    Headers:
    - X-Department-Id: Department ID (required)
    
    Permissions: CHIEF_RESIDENT, PROGRAM_DIRECTOR, PLATFORM_ADMIN
    
    Request body:
    - Any rotation fields to update (all optional)
    
    Returns:
    - Updated rotation details
    """
    # Get tenant_id from RBAC context
    tenant_id = rbac_context.user.tenant_id
    
    if not tenant_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Missing tenant_id in user context"
        )
    
    tenant_id = int(tenant_id)
    
    try:
        rotation = await update_rotation(db, rotation_id, rotation_data, tenant_id, department_id)
        
        if not rotation:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Rotation {rotation_id} not found"
            )
        
        return RotationResponse.model_validate(rotation)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to update rotation: {str(e)}"
        )


@router.delete("/{rotation_id}", response_model=RotationDeleteResponse, status_code=status.HTTP_200_OK)
async def delete_rotation_endpoint(
    rotation_id: int,
    db: AsyncSession = Depends(get_async_db),
    rbac_context: RBACContext = Depends(require_rotation_manage_role),
    sync_db: Session = Depends(get_db),
    department_id: int = Depends(get_department_id_from_header)
):
    """
    Soft delete rotation (set status to Inactive).
    
    Headers:
    - X-Department-Id: Department ID (required)
    
    Permissions: CHIEF_RESIDENT, PROGRAM_DIRECTOR, PLATFORM_ADMIN
    
    Returns:
    - Success message with rotation ID
    """
    # Get tenant_id from RBAC context
    tenant_id = rbac_context.user.tenant_id
    
    if not tenant_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Missing tenant_id in user context"
        )
    
    tenant_id = int(tenant_id)
    
    try:
        deleted = await delete_rotation(db, rotation_id, tenant_id, department_id)
        
        if not deleted:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Rotation {rotation_id} not found"
            )
        
        return RotationDeleteResponse(
            success=True,
            message=f"Rotation {rotation_id} has been successfully deleted",
            rotation_id=rotation_id
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to delete rotation: {str(e)}"
        )


@router.get("/elective/list", response_model=RotationListResponse)
async def list_elective_rotations_endpoint(
    db: AsyncSession = Depends(get_async_db),
    rbac_context: RBACContext = Depends(require_rotation_view_role),
    sync_db: Session = Depends(get_db),
    department_id: int = Depends(get_department_id_from_header)
):
    """
    List all elective rotations.
    
    Headers:
    - X-Department-Id: Department ID (required)
    
    Returns:
    - List of elective rotations with status='Active'
    """
    # Get tenant_id from RBAC context
    tenant_id = rbac_context.user.tenant_id
    
    if not tenant_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Missing tenant_id in user context"
        )
    
    tenant_id = int(tenant_id)
    
    try:
        result = await list_rotations(
            db, tenant_id, department_id,
            skip=0, limit=1000,
            is_elective=True, status="Active"
        )
        
        return RotationListResponse(
            rotations=[RotationResponse.model_validate(r) for r in result['rotations']],
            total=result['total'],
            skip=result['skip'],
            limit=result['limit']
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to list elective rotations: {str(e)}"
        )


@router.get("/{rotation_id}/capacity", response_model=RotationCapacityResponse)
async def get_rotation_capacity_endpoint(
    rotation_id: int,
    academic_year: Optional[str] = Query(None, description="Filter by academic year"),
    block_id: Optional[int] = Query(None, description="Filter by specific block ID"),
    db: AsyncSession = Depends(get_async_db),
    rbac_context: RBACContext = Depends(require_rotation_view_role),
    sync_db: Session = Depends(get_db),
    department_id: int = Depends(get_department_id_from_header)
):
    """
    Get current capacity and available slots per block.
    
    Headers:
    - X-Department-Id: Department ID (required)
    
    Query parameters:
    - academic_year: Filter by academic year (optional)
    - block_id: Filter by specific block (optional)
    
    Returns:
    - Capacity information per block including assigned count, available slots, etc.
    """
    # Get tenant_id from RBAC context
    tenant_id = rbac_context.user.tenant_id
    
    if not tenant_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Missing tenant_id in user context"
        )
    
    tenant_id = int(tenant_id)
    
    capacity = await get_rotation_capacity(
        db, rotation_id, tenant_id, department_id,
        academic_year=academic_year, block_id=block_id
    )
    
    if not capacity:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Rotation {rotation_id} not found"
        )
    
    return capacity


@router.get("/{rotation_id}/coverage", response_model=RotationCoverageResponse)
async def get_rotation_coverage_endpoint(
    rotation_id: int,
    academic_year: Optional[str] = Query(None, description="Filter by academic year"),
    db: AsyncSession = Depends(get_async_db),
    rbac_context: RBACContext = Depends(require_rotation_view_role),
    sync_db: Session = Depends(get_db),
    department_id: int = Depends(get_department_id_from_header)
):
    """
    Get rotation coverage per block with resident details.
    
    Headers:
    - X-Department-Id: Department ID (required)
    
    Query parameters:
    - academic_year: Filter by academic year (optional)
    
    Returns:
    - Coverage information per block including assigned residents, coverage status, etc.
    """
    # Get tenant_id from RBAC context
    tenant_id = rbac_context.user.tenant_id
    
    if not tenant_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Missing tenant_id in user context"
        )
    
    tenant_id = int(tenant_id)
    
    coverage = await get_rotation_coverage(
        db, rotation_id, tenant_id, department_id,
        academic_year=academic_year
    )
    
    if not coverage:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Rotation {rotation_id} not found"
        )
    
    return coverage


@router.post("/import", response_model=BulkImportResult)
async def bulk_import_rotations_endpoint(
    file: UploadFile = File(..., description="Excel file with rotation data"),
    db: AsyncSession = Depends(get_async_db),
    rbac_context: RBACContext = Depends(require_rotation_manage_role),
    sync_db: Session = Depends(get_db),
    department_id: int = Depends(get_department_id_from_header)
):
    """
    Import rotations from Excel file.
    
    Headers:
    - X-Department-Id: Department ID (required)
    
    Permissions: CHIEF_RESIDENT, PROGRAM_DIRECTOR, PLATFORM_ADMIN
    
    Excel format:
    - Row 1: Headers (Code, Name, Min Capacity, Max Capacity, Duration Weeks,
             Is Elective, Eligible PGY, Weekend Coverage, Status, Duty Hours, Min Required, Max Allowed)
    - Row 2+: Data rows
    
    **Column Details:**
    - Code: Rotation code (required, e.g., "ICU", "CLINIC")
    - Name: Rotation name (required)
    - Min Capacity: Minimum residents per block (optional, integer)
    - Max Capacity: Maximum residents per block (optional, integer, must be >= min_capacity)
    - Duration Weeks: Duration in weeks (optional, integer)
    - Is Elective: true/false, yes/no, 1/0 (optional, default: false)
    - Eligible PGY: Comma-separated list (e.g., "1,2,3") or JSON array (optional)
    - Weekend Coverage: true/false, yes/no, 1/0 (optional, default: false)
    - Status: Active/Inactive (optional, default: Active)
    - Duty Hours: Duty hours per week (optional, integer, 0-168)
    - Min Required: Minimum required assignments (optional, integer)
    - Max Allowed: Maximum allowed assignments (optional, integer)
    
    Returns:
    - Import result with success/failure counts and errors
    """
    # Get tenant_id and user_id from RBAC context
    tenant_id = rbac_context.user.tenant_id
    user_id = rbac_context.user.user_id
    
    if not tenant_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Missing tenant_id in user context"
        )
    
    tenant_id = int(tenant_id)
    user_id = int(user_id) if user_id else None
    
    # Validate file type
    if not file.filename.endswith(('.xlsx', '.xls')):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File must be an Excel file (.xlsx or .xls)"
        )
    
    try:
        # Read file content
        file_content = await file.read()
        
        # Import rotations
        result = await bulk_import_rotations(
            db, file_content, tenant_id, department_id, user_id
        )
        
        return BulkImportResult(**result)
        
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid Excel file format: {str(e)}"
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to import rotations: {str(e)}"
        )

