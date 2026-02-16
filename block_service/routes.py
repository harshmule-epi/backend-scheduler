"""
Block Service Routes
API endpoints for block management.
"""

from fastapi import APIRouter, Depends, HTTPException, status, Header, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Session
from typing import Optional, List

from config.database import get_async_db, get_db
from rbac.middleware.dependencies import require_role
from rbac.schema import RBACContext
from utils.response import success_response, error_response

from .schemas import (
    BlockResponse, BlockListResponse, BlockCreateRequest, BlockCreateResponse,
    BlockUpdateRequest, BlockUpdateResponse, CurrentBlockResponse,
    GenerateBlocksRequest, GenerateBlocksResponse
)
from .service import (
    get_current_block, list_blocks, get_block_details,
    create_blocks_for_academic_year, update_block,
    get_blocks_by_academic_year, generate_academic_year_blocks
)

router = APIRouter(prefix="/api/v1/blocks", tags=["Blocks"])

# Role requirements
require_block_manage_role = require_role(["CHIEF_RESIDENT", "PROGRAM_DIRECTOR", "PLATFORM_ADMIN"])
require_block_view_role = require_role(["CHIEF_RESIDENT", "PROGRAM_DIRECTOR", "TENANT_ADMIN", "PLATFORM_ADMIN", "VIEWER"])


def get_department_id_from_header(
    x_department_id: Optional[str] = Header(None, alias="X-Department-Id", description="Department ID")
) -> int:
    """Extract department_id from X-Department-Id header."""
    if not x_department_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Missing X-Department-Id header"
        )
    
    try:
        department_id = int(x_department_id)
        if department_id <= 0:
            raise ValueError("Department ID must be positive")
        return department_id
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid department_id in header: {x_department_id}. Must be a positive integer."
        )


@router.get("/current", response_model=CurrentBlockResponse)
async def get_current_block_endpoint(
    db: AsyncSession = Depends(get_async_db),
    rbac_context: RBACContext = Depends(require_block_view_role),
    sync_db: Session = Depends(get_db),
    department_id: int = Depends(get_department_id_from_header)
):
    """
    Get the current active block (block that contains today's date).
    
    Permissions: CHIEF_RESIDENT, PROGRAM_DIRECTOR, TENANT_ADMIN, PLATFORM_ADMIN, VIEWER
    """
    tenant_id = rbac_context.user.tenant_id
    if not tenant_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Missing tenant_id")
    
    tenant_id = int(tenant_id)
    
    try:
        result = await get_current_block(db, tenant_id, department_id)
        return CurrentBlockResponse(**result)
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))


@router.get("/", response_model=BlockListResponse)
async def list_blocks_endpoint(
    academic_year: Optional[str] = Query(None, description="Filter by academic year"),
    is_active: Optional[bool] = Query(None, description="Filter by active status"),
    limit: int = Query(100, ge=1, le=1000, description="Maximum results"),
    offset: int = Query(0, ge=0, description="Skip results"),
    db: AsyncSession = Depends(get_async_db),
    rbac_context: RBACContext = Depends(require_block_view_role),
    sync_db: Session = Depends(get_db),
    department_id: int = Depends(get_department_id_from_header)
):
    """
    List all blocks with optional filters.
    
    Permissions: CHIEF_RESIDENT, PROGRAM_DIRECTOR, TENANT_ADMIN, PLATFORM_ADMIN, VIEWER
    
    Query parameters:
    - academic_year: Filter by academic year (optional)
    - is_active: Filter by active status (optional)
    - limit: Maximum results (default: 100)
    - offset: Skip results (default: 0)
    """
    tenant_id = rbac_context.user.tenant_id
    if not tenant_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Missing tenant_id")
    
    tenant_id = int(tenant_id)
    
    try:
        result = await list_blocks(db, tenant_id, department_id, academic_year, is_active, limit, offset)
        return BlockListResponse(**result)
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))


@router.get("/{block_id}", response_model=BlockResponse)
async def get_block_details_endpoint(
    block_id: int,
    db: AsyncSession = Depends(get_async_db),
    rbac_context: RBACContext = Depends(require_block_view_role),
    sync_db: Session = Depends(get_db),
    department_id: int = Depends(get_department_id_from_header)
):
    """
    Get details of a specific block.
    
    Permissions: CHIEF_RESIDENT, PROGRAM_DIRECTOR, TENANT_ADMIN, PLATFORM_ADMIN, VIEWER
    """
    tenant_id = rbac_context.user.tenant_id
    if not tenant_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Missing tenant_id")
    
    tenant_id = int(tenant_id)
    
    try:
        result = await get_block_details(db, tenant_id, department_id, block_id)
        return BlockResponse(**result)
    except Exception as e:
        if "not found" in str(e).lower():
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))


@router.post("/", response_model=BlockCreateResponse, status_code=status.HTTP_201_CREATED)
async def create_blocks_endpoint(
    request: BlockCreateRequest,
    db: AsyncSession = Depends(get_async_db),
    rbac_context: RBACContext = Depends(require_block_manage_role),
    sync_db: Session = Depends(get_db),
    department_id: int = Depends(get_department_id_from_header)
):
    """
    Create all blocks for an academic year.
    
    This endpoint creates multiple blocks (typically 26) for the given academic year.
    Each block is 2 weeks (14 days) by default.
    
    Permissions: CHIEF_RESIDENT, PROGRAM_DIRECTOR, PLATFORM_ADMIN
    
    Request body:
    - academic_year: Academic year (format: YYYY-YYYY, e.g., "2025-2026")
    - start_date: Start date of the academic year (format: YYYY-MM-DD, e.g., "2025-07-01")
    - block_duration_days: Duration of each block in days (default: 14)
    - total_blocks: Total number of blocks to generate (default: 26)
    - is_active: Set all blocks as active (default: true)
    """
    tenant_id = rbac_context.user.tenant_id
    if not tenant_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Missing tenant_id")
    
    tenant_id = int(tenant_id)
    
    try:
        result = await create_blocks_for_academic_year(
            db, tenant_id, department_id,
            request.academic_year, request.start_date,
            request.block_duration_days, request.total_blocks, request.is_active
        )
        return BlockCreateResponse(**result)
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))


@router.put("/{block_id}", response_model=BlockUpdateResponse)
async def update_block_endpoint(
    block_id: int,
    request: BlockUpdateRequest,
    db: AsyncSession = Depends(get_async_db),
    rbac_context: RBACContext = Depends(require_block_manage_role),
    sync_db: Session = Depends(get_db),
    department_id: int = Depends(get_department_id_from_header)
):
    """
    Update a specific block.
    
    Permissions: CHIEF_RESIDENT, PROGRAM_DIRECTOR, PLATFORM_ADMIN
    """
    tenant_id = rbac_context.user.tenant_id
    if not tenant_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Missing tenant_id")
    
    tenant_id = int(tenant_id)
    
    try:
        result = await update_block(
            db, tenant_id, department_id, block_id,
            request.start_date, request.end_date, request.is_active
        )
        return BlockUpdateResponse(**result)
    except Exception as e:
        if "not found" in str(e).lower():
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))


@router.get("/academic-year/{academic_year}", response_model=BlockListResponse)
async def get_blocks_by_academic_year_endpoint(
    academic_year: str,
    db: AsyncSession = Depends(get_async_db),
    rbac_context: RBACContext = Depends(require_block_view_role),
    sync_db: Session = Depends(get_db),
    department_id: int = Depends(get_department_id_from_header)
):
    """
    Get all blocks for a specific academic year.
    
    Permissions: CHIEF_RESIDENT, PROGRAM_DIRECTOR, TENANT_ADMIN, PLATFORM_ADMIN, VIEWER
    """
    tenant_id = rbac_context.user.tenant_id
    if not tenant_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Missing tenant_id")
    
    tenant_id = int(tenant_id)
    
    try:
        result = await get_blocks_by_academic_year(db, tenant_id, department_id, academic_year)
        return BlockListResponse(**result)
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))


@router.post("/generate", response_model=GenerateBlocksResponse, status_code=status.HTTP_201_CREATED)
async def generate_blocks_endpoint(
    request: GenerateBlocksRequest,
    db: AsyncSession = Depends(get_async_db),
    rbac_context: RBACContext = Depends(require_block_manage_role),
    sync_db: Session = Depends(get_db),
    department_id: int = Depends(get_department_id_from_header)
):
    """
    Generate all blocks for an academic year.
    
    This endpoint generates multiple blocks (typically 26) for the given academic year.
    Similar to create, but with option to overwrite existing blocks.
    
    Permissions: CHIEF_RESIDENT, PROGRAM_DIRECTOR, PLATFORM_ADMIN
    
    Request body:
    - academic_year: Academic year (format: YYYY-YYYY)
    - start_date: Start date of the academic year (format: YYYY-MM-DD)
    - block_duration_days: Duration of each block in days (default: 14)
    - total_blocks: Total number of blocks (default: 26)
    - overwrite_existing: Overwrite existing blocks (default: false)
    """
    tenant_id = rbac_context.user.tenant_id
    if not tenant_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Missing tenant_id")
    
    tenant_id = int(tenant_id)
    
    try:
        result = await generate_academic_year_blocks(
            db, tenant_id, department_id,
            request.academic_year, request.start_date,
            request.block_duration_days, request.total_blocks, request.overwrite_existing
        )
        return GenerateBlocksResponse(**result)
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))

