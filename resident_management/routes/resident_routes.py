"""
FastAPI routes for Resident Management
"""
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query, Path, Request, UploadFile, File, Header
from fastapi.responses import StreamingResponse, Response
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Session
from openpyxl import load_workbook
from io import BytesIO
from datetime import datetime

from tenant_service.core.dependencies import get_async_db
from config.database import get_db
from rbac.middleware.dependencies import (
    require_permission,
    get_rbac_context,
)
from rbac.schema import RBACContext
from rbac.core.service import RBACService
from rbac.constants.permissions import ROLE_CHIEF_RESIDENT
from resident_management.services.resident_service import ResidentService
from resident_management.schemas.resident_schema import (
    ResidentCreate,
    ResidentUpdate,
    ResidentResponse,
    ResidentListResponse,
    ResidentFilterParams,
    BulkImportResponse,
    RolloverResponse,
)
from resident_management.services.rollover_service import rollover_resident_to_next_year
from resident_management.utils.audit import log_resident_audit
from utils.response import SuccessResponse, success_response
from core.exceptions import NotFoundError, ConflictError, ValidationError
from audit_service.schemas import ActionType


router = APIRouter(prefix="/api/v1/residents", tags=["Resident Management"])


def get_resident_service_factory(
    tenant_id: int,
    department_id: int,
    db: AsyncSession
) -> ResidentService:
    """
    Factory function to create resident service with tenant and department context.
    
    Args:
        tenant_id: Tenant ID from JWT
        department_id: Department ID from JWT
        db: Async database session
        
    Returns:
        ResidentService instance
    """
    return ResidentService(db, tenant_id, department_id)


def require_resident_permission(permission: str):
    """
    Custom dependency for resident routes that ensures department_id comes from JWT only.
    This prevents department access checks based on query parameters.
    
    Args:
        permission: Required permission (e.g., "resident:read")
        
    Returns:
        FastAPI dependency function
    """
    def _check_resident_permission(
        context: RBACContext = Depends(get_rbac_context),
        db: Session = Depends(get_db)
    ) -> RBACContext:
        """
        Check permission for resident routes.
        Allows department_id from query parameter but doesn't enforce department access check
        (that's handled in the route handler itself).
        
        IMPORTANT: Chief Residents use separate RBAC system (ChiefResidentRBAC)
        """
        import logging
        logger = logging.getLogger(__name__)
        logger.info(f"[REQUIRE_RESIDENT_PERMISSION] permission={permission}, user_id={context.user.user_id}")
        logger.info(f"[REQUIRE_RESIDENT_PERMISSION] requested_department_id={context.requested_department_id}")
        
        # Store the requested_department_id before clearing it for authorization
        # (we'll use it in the route handler if needed)
        # Clear it only for the authorization check to avoid RBAC department access validation
        requested_dept = context.requested_department_id
        context.requested_department_id = None
        
        # Unified RBAC: permissions (for residents and chief residents) are loaded from tenant-scoped roles
        rbac_service = RBACService(db)
        rbac_service.authorize(
            context=context,
            required_permission=permission,
            required_operation=context.operation
        )
        
        # Restore requested_department_id so route handler can use it
        context.requested_department_id = requested_dept
        logger.info(f"[REQUIRE_RESIDENT_PERMISSION] Restored requested_department_id={context.requested_department_id}")
        
        return context
    
    return _check_resident_permission


@router.get(
    "",
    response_model=SuccessResponse[ResidentListResponse],
    status_code=status.HTTP_200_OK,
    summary="List residents",
    description="Retrieve a paginated list of residents with filtering (filter by cohort/pgy)"
)
async def list_residents(
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(50, ge=1, le=100, description="Items per page"),
    cohort: Optional[str] = Query(None, description="Filter by cohort (A, B, C, D)"),
    pgy_level: Optional[int] = Query(None, ge=1, le=7, description="Filter by PGY level"),
    status_filter: Optional[str] = Query(None, alias="status", description="Filter by status (Active/Inactive)"),
    track: Optional[str] = Query(None, description="Filter by track"),
    academic_year: Optional[str] = Query(None, description="Filter by academic year (e.g., 2025-2026)"),
    search: Optional[str] = Query(None, description="Search in name or email"),
    department_id: Optional[int] = Query(None, description="Department ID (optional, defaults to user's department from JWT)"),
    db: AsyncSession = Depends(get_async_db),
    rbac_context: RBACContext = Depends(require_resident_permission("resident:read")),
    sync_db: Session = Depends(get_db)  # Required for RBAC middleware
):
    """
    List residents with pagination and filtering.
    Queries tenant-specific schema (tenant_X.residents).
    
    Requires resident:read permission.
    """
    # Get tenant_id from RBAC context (extracted from JWT)
    tenant_id = rbac_context.user.tenant_id
    
    # Use department_id from parameter if provided, otherwise from context.requested_department_id (from query param),
    # otherwise from JWT token
    # Priority: route parameter > context.requested_department_id (query param) > JWT token
    final_department_id = department_id or rbac_context.requested_department_id or rbac_context.user.department_ids
    
    if not final_department_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Department ID is required. Provide it as a query parameter (?department_id=1) or ensure your JWT token includes department_id."
        )
    
    # Use the final department_id
    department_ids = final_department_id
    
    # Validate department access if department_id was provided as parameter
    if department_ids != rbac_context.user.department_ids and rbac_context.user.department_ids:
        # User provided a different department_id than their JWT - check if they have access
        rbac_service = RBACService(sync_db)
        try:
            rbac_service.check_department_access(
                user_dept_id=rbac_context.user.department_id,
                requested_dept_id=department_id,
                user_role=rbac_context.user.role,
                context=rbac_context
            )
        except Exception as e:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Access denied: Cannot access department {department_id}"
            )
    
    # Create service with tenant and department context
    service = get_resident_service_factory(tenant_id, department_id, db)
    
    # Build filters
    filters = ResidentFilterParams(
        cohort=cohort,
        pgy_level=pgy_level,
        status=status_filter,
        track=track,
        academic_year=academic_year,
        search=search
    )
    
    # List residents from tenant schema
    result = await service.list_residents(
        filters=filters,
        page=page,
        page_size=page_size
    )
    
    return success_response(
        message=f"Retrieved {len(result.items)} resident(s)",
        data=result,
        tenant_id=tenant_id,
        # department_id=department_id
    )


@router.get(
    "/export",
    response_model=None,
    status_code=status.HTTP_200_OK,
    summary="Export residents",
    description="Export residents to CSV or Excel format with filtering options. Requires resident:read permission."
)
async def export_residents(
    format: str = Query("excel", description="Export format: csv or excel"),
    cohort: Optional[str] = Query(None, description="Filter by cohort (A, B, C, D)"),
    pgy_level: Optional[int] = Query(None, ge=1, le=7, description="Filter by PGY level"),
    status_filter: Optional[str] = Query(None, alias="status", description="Filter by status (Active/Inactive)"),
    track: Optional[str] = Query(None, description="Filter by track"),
    search: Optional[str] = Query(None, description="Search in name or email"),
    db: AsyncSession = Depends(get_async_db),
    rbac_context: RBACContext = Depends(require_resident_permission("resident:read")),
    sync_db: Session = Depends(get_db),  # Required for RBAC middleware
    request: Request = None,
):
    """
    Export residents to CSV or Excel format.
    Supports all the same filtering options as list residents.
    """
    import logging
    logger = logging.getLogger(__name__)
    
    logger.info(f"[EXPORT_RESIDENTS] Request received")
    logger.info(f"[EXPORT_RESIDENTS] format={format}, pgy_level={pgy_level}, status={status_filter}")
    logger.info(f"[EXPORT_RESIDENTS] RBAC Context: user_id={rbac_context.user.user_id}, tenant_id={rbac_context.user.tenant_id}, user_dept={rbac_context.user.department_ids}")
    logger.info(f"[EXPORT_RESIDENTS] requested_department_id={rbac_context.requested_department_id}")
    
    # Ensure pgy_level is None or valid integer
    if pgy_level is not None and (not isinstance(pgy_level, int) or pgy_level < 1 or pgy_level > 7):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="PGY level must be an integer between 1 and 7"
        )
    
    # Get tenant_id from RBAC context (extracted from JWT)
    tenant_id = rbac_context.user.tenant_id
    
    # Use department_id from context.requested_department_id (from query param),
    # otherwise from JWT token
    final_department_id = rbac_context.requested_department_id or rbac_context.user.department_ids
    
    if not final_department_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Department ID is required. Provide it as a query parameter (?department_id=1) or ensure your JWT token includes department_id."
        )
    
    # Use the final department_id
    department_id = final_department_id
    
    # Validate department access if department_id was provided as parameter
    if department_id != rbac_context.user.department_ids and rbac_context.user.department_ids:
        # User provided a different department_id than their JWT - check if they have access
        rbac_service = RBACService(sync_db)
        try:
            rbac_service.check_department_access(
                user_dept_id=rbac_context.user.department_id,
                requested_dept_id=department_id,
                user_role=rbac_context.user.role,
                context=rbac_context
            )
        except Exception as e:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Access denied: Cannot access department {department_id}"
            )
    
    # Create service with tenant and department context
    service = get_resident_service_factory(tenant_id, department_id, db)
    
    # Build filters
    filters = ResidentFilterParams(
        cohort=cohort,
        pgy_level=pgy_level,
        status=status_filter,
        track=track,
        search=search
    )
    
    try:
        # Validate format
        format_lower = format.lower()
        if format_lower not in ["csv", "excel", "xlsx"]:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Format must be 'csv' or 'excel'"
            )
        
        # Generate filename with timestamp
        timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
        
        if format_lower == "csv":
            # Export to CSV
            csv_content = await service.export_residents_to_csv(filters=filters)
            filename = f"residents_export_{timestamp}.csv"
            
            # Log audit event
            await log_resident_audit(
                db=db,
                action_type=ActionType.VIEW,
                user_id=rbac_context.user.user_id,
                tenant_id=tenant_id,
                department_id=department_id,
                description=f"Exported residents to CSV (filters: {filters.model_dump(exclude_unset=True)})",
                metadata={
                    "format": "csv",
                    "filename": filename,
                    "filters": filters.model_dump(exclude_unset=True)
                },
                user_context=rbac_context.user,
                request=request
            )
            
            return Response(
                content=csv_content,
                media_type="text/csv",
                headers={
                    "Content-Disposition": f"attachment; filename={filename}",
                    "Content-Type": "text/csv; charset=utf-8"
                }
            )
        else:
            # Export to Excel
            excel_bytes = await service.export_residents_to_excel(filters=filters)
            filename = f"residents_export_{timestamp}.xlsx"
            
            # Log audit event
            await log_resident_audit(
                db=db,
                action_type=ActionType.VIEW,
                user_id=rbac_context.user.user_id,
                tenant_id=tenant_id,
                department_id=department_id,
                description=f"Exported residents to Excel (filters: {filters.model_dump(exclude_unset=True)})",
                metadata={
                    "format": "excel",
                    "filename": filename,
                    "filters": filters.model_dump(exclude_unset=True)
                },
                user_context=rbac_context.user,
                request=request
            )
            
            return StreamingResponse(
                BytesIO(excel_bytes),
                media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                headers={
                    "Content-Disposition": f"attachment; filename={filename}"
                }
            )
            
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to export residents: {str(e)}"
        )


@router.get(
    "/{id}",
    response_model=SuccessResponse[ResidentResponse],
    status_code=status.HTTP_200_OK,
    summary="Get resident by ID",
    description="Retrieve resident details by ID"
)
async def get_resident(
    request: Request,
    id: int = Path(..., description="Resident ID"),
    department_id: Optional[int] = Query(None, description="Department ID (optional, defaults to user's department from JWT)"),
    db: AsyncSession = Depends(get_async_db),
    rbac_context: RBACContext = Depends(require_resident_permission("resident:read")),
    sync_db: Session = Depends(get_db)  # Required for RBAC middleware
):
    """
    Get resident by ID from tenant schema.
    Schema isolation ensures only this tenant's residents are accessible.
    
    Requires resident:read permission.
    """
    tenant_id = rbac_context.user.tenant_id
    
    # Use department_id from parameter if provided, otherwise from context.requested_department_id (from query param),
    # otherwise from JWT token
    final_department_id = department_id or rbac_context.requested_department_id or rbac_context.user.department_id
    
    if not final_department_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Department ID is required. Provide it as a query parameter (?department_id=1) or ensure your JWT token includes department_id."
        )
    
    # Use the final department_id
    department_id = final_department_id
    
    # First, try to find the resident without department filter to get their actual department
    temp_service = get_resident_service_factory(tenant_id, department_id, db)
    
    try:
        # Get resident info without department filter first
        resident = await temp_service.get_resident(resident_id=id, require_department_match=False)
        
        # Check if resident's department matches the requested department
        resident_department_id = resident.department_id
        
        # If resident has a department_id and it's different from requested, validate cross-department access
        if resident_department_id and resident_department_id != department_id:
            rbac_service = RBACService(sync_db)
            try:
                rbac_service.check_department_access(
                    user_dept_id=rbac_context.user.department_id or department_id,
                    requested_dept_id=resident_department_id,
                    user_role=rbac_context.user.role,
                    context=rbac_context
                )
                # User has access to resident's department, use that department_id
                department_id = resident_department_id
            except Exception as e:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail=f"Access denied: Cannot access resident in department {resident_department_id}"
                )
        elif resident_department_id:
            # Resident is in the requested department, use it
            department_id = resident_department_id
        # If resident_department_id is None, use the requested department_id (resident not assigned to a department yet)
        
        # Create service with the correct department context (for consistency, though we already have the resident)
        service = get_resident_service_factory(tenant_id, department_id, db)
        
        # Log audit event
        await log_resident_audit(
            db=db,
            action_type=ActionType.VIEW,
            user_id=rbac_context.user.user_id,
            tenant_id=tenant_id,
            department_id=department_id,
            resident_id=id,
            description=f"Viewed resident {resident.first_name} {resident.last_name}",
            user_context=rbac_context.user,
            request=request
        )
        
        return success_response(
            message="Resident retrieved successfully",
            data=resident,
            tenant_id=tenant_id,
            department_id=department_id
        )
    except NotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e)
        )


@router.post(
    "/{id}/rollover",
    response_model=SuccessResponse[RolloverResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Move resident to next academic year",
    description="Create a new resident record for the next academic year. The current record is left unchanged. Both are linked by resident_master_id. Pass department via X-Department-Id header (or query param)."
)
async def rollover_resident(
    request: Request,
    id: int = Path(..., description="Current resident ID (year-specific row)"),
    x_department_id: Optional[str] = Header(None, alias="X-Department-Id", description="Department ID (header)"),
    department_id: Optional[int] = Query(None, description="Department ID (optional if header or JWT provided)"),
    allow_inactive: bool = Query(False, description="Allow rollover of inactive residents"),
    copy_base_preferences: bool = Query(False, description="Copy preferences to new record"),
    db: AsyncSession = Depends(get_async_db),
    rbac_context: RBACContext = Depends(require_resident_permission("resident:create")),
    sync_db: Session = Depends(get_db),
):
    """
    Move resident to next academic year (rollover).

    - Creates a **new** resident row for the next academic year (duplication is intentional).
    - Previous year's row is **never** updated; history is preserved.
    - New row is linked via same resident_master_id (same person, different year instance).
    - PGY1 PRELIM becomes PGY2 CATEGORICAL automatically.
    - Assignments, preferences, violations remain tied to the year-specific resident row.
    - Department: X-Department-Id header (preferred) or department_id query param or JWT.
    """
    tenant_id = rbac_context.user.tenant_id
    user_id = rbac_context.user.user_id
    # Resolve department: header > query > requested_department_id > JWT (same as other APIs)
    dept_from_header = int(x_department_id) if x_department_id and str(x_department_id).strip().isdigit() else None
    final_department_id = dept_from_header or department_id or rbac_context.requested_department_id or rbac_context.user.department_id
    if not final_department_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Department ID is required. Provide X-Department-Id header or department_id query parameter, or ensure JWT includes department_id."
        )
    if final_department_id != rbac_context.user.department_ids and rbac_context.user.department_ids:
        rbac_service = RBACService(sync_db)
        try:
            rbac_service.check_department_access(
                user_dept_id=rbac_context.user.department_id,
                requested_dept_id=final_department_id,
                user_role=rbac_context.user.role,
                context=rbac_context,
            )
        except Exception:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied for this department.")
    department_id = final_department_id

    try:
        new_resident_id, next_academic_year = await rollover_resident_to_next_year(
            db,
            tenant_id,
            department_id,
            id,
            allow_inactive=allow_inactive,
            copy_base_preferences=copy_base_preferences,
        )
    except NotFoundError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except ConflictError as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))
    except ValidationError as e:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(e))

    await log_resident_audit(
        db=db,
        action_type=ActionType.CREATE,
        user_id=user_id,
        tenant_id=tenant_id,
        department_id=department_id,
        resident_id=new_resident_id,
        description=f"Rollover: created resident {new_resident_id} for next year {next_academic_year} (from resident_id={id})",
        metadata={"previous_resident_id": id, "next_academic_year": next_academic_year},
        user_context=rbac_context.user,
        request=request,
    )

    return success_response(
        message="Resident rolled over to next academic year.",
        data=RolloverResponse(
            previous_resident_id=id,
            new_resident_id=new_resident_id,
            next_academic_year=next_academic_year,
        ),
        tenant_id=tenant_id,
        department_ids=department_id,
    )


@router.post(
    "",
    response_model=SuccessResponse[ResidentResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Create resident",
    description="Create a new resident with proper user hierarchy"
)
async def create_resident(
    resident_data: ResidentCreate,
    request: Request,
    department_id: Optional[int] = Query(None, description="Department ID (optional, defaults to user's department from JWT)"),
    db: AsyncSession = Depends(get_async_db),
    rbac_context: RBACContext = Depends(require_resident_permission("resident:create")),
    sync_db: Session = Depends(get_db)
):
    """
    Create a new resident with proper user hierarchy:
    1. Create entry in core.mst_users (global user record)
    2. Create entry in tenant_users (tenant-specific user mapping)
    3. Create entry in residents table (resident-specific details)
    
    This ensures proper linkage between global user management and tenant-specific resident data.
    Schema isolation ensures resident is created in correct tenant schema.
    Requires resident:create permission.
    Email must be unique across the system.
    """
    # Import necessary modules
    import os
    import logging
    from models.user import User
    from models.role import Role
    from models.resident import Resident
    from sqlalchemy.exc import IntegrityError
    from sqlalchemy import select, text
    from config.settings import settings
    from user_management.utils.security import hash_password, validate_password_strength
    from datetime import datetime
    
    logger = logging.getLogger(__name__)
    
    tenant_id = rbac_context.user.tenant_id
    user_id = rbac_context.user.user_id
    
    # Determine final department_id
    final_department_id = department_id or rbac_context.requested_department_id or rbac_context.user.department_id
    
    if not final_department_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Department ID is required. Provide it as a query parameter (?department_id=1) or ensure your JWT token includes department_id."
        )
    
    # Validate department access if different from JWT
    if (department_id or rbac_context.requested_department_id) and rbac_context.user.department_ids and (department_id or rbac_context.requested_department_id) != rbac_context.user.department_ids:
        rbac_service = RBACService(sync_db)
        dept_to_check = department_id or rbac_context.requested_department_id
        try:
            rbac_service.check_department_access(
                user_dept_id=rbac_context.user.department_id,
                requested_dept_id=dept_to_check,
                user_role=rbac_context.user.role,
                context=rbac_context
            )
        except Exception as e:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Access denied: Cannot access department {dept_to_check}"
            )
    
    department_id = final_department_id
    
    try:
        # Check if email already exists in mst_users
        existing_user_result = await db.execute(
            select(User).where(User.email == resident_data.email)
        )
        existing_user = existing_user_result.scalar_one_or_none()
        
        if existing_user:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Email {resident_data.email} is already registered"
            )
        
        # ========== FETCH RESIDENT ROLE ID FROM mst_role TABLE ==========
        resident_role_result = await db.execute(
            select(Role).where(
                Role.role_code == "RESIDENT"
            )
        )
        resident_role = resident_role_result.scalar_one_or_none()
        
        if not resident_role:
            # Fallback: try to find by role_name if role_code doesn't exist
            resident_role_result = await db.execute(
                select(Role).where(
                    Role.role_name.ilike("%resident%")
                )
            )
            resident_role = resident_role_result.scalar_one_or_none()
        
        if not resident_role:
            logger.error(f"RESIDENT role not found for tenant {tenant_id}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="RESIDENT role not configured for this tenant"
            )
        
        resident_role_id = resident_role.id
        # Resolve tenant-specific role id from tenant schema (tenant_{tenant_id}.roles)
        tenant_role_id = None
        try:
            tenant_role_result = await db.execute(
                text(f"SELECT id FROM tenant_{tenant_id}.roles WHERE core_role_id = :core_role_id AND is_active = true LIMIT 1"),
                {"core_role_id": resident_role_id}
            )
            row = tenant_role_result.first()
            if row:
                tenant_role_id = row[0]
        except Exception:
            tenant_role_id = None

        # Fallback: try by role_code in tenant roles table
        if not tenant_role_id:
            try:
                tenant_role_result = await db.execute(
                    text(f"SELECT id FROM tenant_{tenant_id}.roles WHERE role_code = :role_code AND is_active = true LIMIT 1"),
                    {"role_code": "RESIDENT"}
                )
                row = tenant_role_result.first()
                if row:
                    tenant_role_id = row[0]
            except Exception:
                tenant_role_id = None

        if not tenant_role_id:
            logger.error(f"Tenant-specific RESIDENT role not found for tenant {tenant_id}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Tenant-specific RESIDENT role not configured. Run tenant role seed/setup for this tenant."
            )

        logger.info(f"Found RESIDENT core role ID {resident_role_id} and tenant role ID {tenant_role_id} for tenant {tenant_id}")
        # ================================================================
        
        # Generate username from email (handle duplicates)
        base_username = resident_data.email.split('@')[0]
        username = base_username
        counter = 1
        
        while True:
            existing_username_result = await db.execute(
                select(User).where(User.username == username)
            )
            if not existing_username_result.scalar_one_or_none():
                break
            username = f"{base_username}{counter}"
            counter += 1
        
        # Process password using the exact flow specified
        password = getattr(resident_data, 'password', None)
        password_hash = None
        
        if password:
            email = resident_data.email
            
            # Decrypt RSA-encrypted password if configured
            plain_password = password
            has_rsa_key = (
                (hasattr(settings, 'RSA_PRIVATE_KEY_PATH') and settings.RSA_PRIVATE_KEY_PATH) or
                (hasattr(settings, 'RSA_PRIVATE_KEY_PEM') and settings.RSA_PRIVATE_KEY_PEM) or
                os.getenv('RSA_PRIVATE_KEY_PATH') or
                os.getenv('RSA_PRIVATE_KEY_PEM')
            )

            if len(password) > 200 and not has_rsa_key:
                logger.error(f"RSA-encrypted password received but RSA key not configured for registration: {email}")
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="RSA private key not configured. Cannot decrypt encrypted password."
                )

            if has_rsa_key:
                try:
                    from utils.rsa_crypto import decrypt_password, RSACryptoError
                    plain_password = decrypt_password(password)
                except RSACryptoError:
                    logger.error(f"RSA decryption failed for registration: {email}")
                    raise HTTPException(
                        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                        detail="Invalid password format"
                    )
                except Exception:
                    logger.error(f"Unexpected error during RSA decryption for registration: {email}")
                    raise HTTPException(
                        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                        detail="Invalid password format"
                    )

            # Validate password strength
            is_valid, error_msg = validate_password_strength(plain_password)
            if not is_valid:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail=f"Invalid password format: {error_msg}"
                )

            # Hash password
            password_hash = hash_password(plain_password)
        
        # STEP 1: Create entry in core.mst_users with RESIDENT role_id
        mst_user = User(
            tenant_id=tenant_id,
            role_id=resident_role_id,  # core role id assigned to mst_users
            username=username,
            email=resident_data.email,
            password_hash=password_hash,
            first_name=resident_data.first_name,
            last_name=resident_data.last_name,
            phone=getattr(resident_data, 'phone', None),
            avatar=getattr(resident_data, 'avatar', None),
            auth_provider=getattr(resident_data, 'auth_provider', "LOCAL"),
            cognito_user_id=getattr(resident_data, 'cognito_user_id', None),
            status="ACTIVE",
            email_verified=False,
            two_factor_enabled=False,
            preferences={},
            meta_data={"user_type": "resident"},
            created_by=user_id
        )
        
        db.add(mst_user)
        await db.flush()
        
        core_user_id = mst_user.id
        logger.info(f"Created mst_user with ID {core_user_id} for resident {resident_data.email} with role_id {resident_role_id}")
        
        # STEP 2: Create entry in tenant-specific tenant_users table using RAW SQL
        pgy_level = getattr(resident_data, 'pgy_level', None)
        cohort = getattr(resident_data, 'cohort', None)
        track = getattr(resident_data, 'track', None)
        
        # Use ARRAY[] syntax for PostgreSQL integer array
        tenant_user_insert_sql = text(f"""
            INSERT INTO tenant_{tenant_id}.tenant_users (
                tenant_id, core_user_id, user_id, role_id, 
                department_ids, primary_department_id, 
                pgy_level, cohort, track, 
                status, is_active, is_deleted, 
                created_by, updated_by, created_at, updated_at
            ) VALUES (
                :tenant_id, :core_user_id, :user_id, :role_id,
                ARRAY[:department_id]::integer[], :primary_department_id,
                :pgy_level, :cohort, :track,
                :status, :is_active, :is_deleted,
                :created_by, :updated_by, :created_at, :updated_at
            )
            RETURNING id
        """)
        
        result = await db.execute(
            tenant_user_insert_sql,
            {
                "tenant_id": tenant_id,
                "core_user_id": core_user_id,
                "user_id": None,
                "role_id": tenant_role_id,  # tenant-specific role id for tenant_users
                "department_id": department_id,  # Single integer value
                "primary_department_id": department_id,
                "pgy_level": pgy_level,
                "cohort": cohort,
                "track": track,
                "status": "ACTIVE",
                "is_active": True,
                "is_deleted": False,
                "created_by": user_id,
                "updated_by": None,
                "created_at": datetime.utcnow(),
                "updated_at": datetime.utcnow()
            }
        )
        
        tenant_user_id = result.scalar_one()
        logger.info(f"Created tenant_user with ID {tenant_user_id} for core_user_id {core_user_id} with tenant_role_id {tenant_role_id}")
        
        # STEP 3: Create entry in tenant-specific residents table
        # Ensure core schema is in the search_path so FK to core.mst_users resolves
        await db.execute(text(f"SET search_path TO tenant_{tenant_id}, core, public"))
        
        # Create resident record via raw SQL (avoid ORM FK mapping issues to core.mst_users)
        # resident_master_id: stable identity across years (same person); set once at creation.
        from sqlalchemy import bindparam
        from sqlalchemy.dialects.postgresql import JSONB
        import uuid as uuid_module
        new_master_id = uuid_module.uuid4()

        resident_insert_sql = text(f"""
            INSERT INTO tenant_{tenant_id}.residents (
                resident_master_id, core_user_id, tenant_id, department_id, first_name, last_name, email,
                pgy_level, cohort, track, academic_year, status, preferences, created_at, updated_at
            ) VALUES (
                :resident_master_id, :core_user_id, :tenant_id, :department_id, :first_name, :last_name, :email,
                :pgy_level, :cohort, :track, :academic_year, :status, :preferences, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
            ) RETURNING id, created_at, updated_at
        """).bindparams(bindparam("preferences", type_=JSONB))

        preferences_val = getattr(resident_data, 'preferences', {}) or {}
        academic_year = getattr(resident_data, 'academic_year', None)

        result = await db.execute(
            resident_insert_sql,
            {
                "resident_master_id": new_master_id,
                "core_user_id": core_user_id,
                "tenant_id": tenant_id,
                "department_id": department_id,
                "first_name": resident_data.first_name,
                "last_name": resident_data.last_name,
                "email": resident_data.email,
                "pgy_level": getattr(resident_data, 'pgy_level', 1),
                "cohort": getattr(resident_data, 'cohort', None),
                "track": getattr(resident_data, 'track', None),
                "academic_year": academic_year,
                "status": "Active",
                "preferences": preferences_val
            }
        )

        row = result.first()
        if row:
            resident_id = row[0]
            resident_created_at = row[1]
            resident_updated_at = row[2]
        else:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to create resident record"
            )

        logger.info(f"Created resident with ID {resident_id} for tenant_user_id {tenant_user_id}")

        # Commit all changes together
        await db.commit()
        
        logger.info(f"Successfully committed all records for resident {resident_data.email}")
        
        # Log audit event
        audit_data = resident_data.model_dump()
        audit_data.pop('password', None)
        
        await log_resident_audit(
            db=db,
            action_type=ActionType.CREATE,
            user_id=user_id,
            tenant_id=tenant_id,
            department_id=department_id,
            resident_id=resident_id,
            description=f"Created resident {resident_data.first_name} {resident_data.last_name} ({resident_data.email}) with core_user_id={core_user_id}, role_id={resident_role_id}",
            new_values={
                **audit_data,
                "core_user_id": core_user_id,
                "tenant_user_id": tenant_user_id,
                "resident_id": resident_id,
                "role_id": resident_role_id
            },
            user_context=rbac_context.user,
            request=request
        )
        
        # Prepare response
        resident_dict = {
            "id": resident_id,
            "tenant_id": tenant_id,
            "department_id": department_id,
            "first_name": resident_data.first_name,
            "last_name": resident_data.last_name,
            "email": resident_data.email,
            "phone": getattr(resident_data, 'phone', None),
            "avatar": getattr(resident_data, 'avatar', None),
            "pgy_level": getattr(resident_data, 'pgy_level', 1),
            "cohort": getattr(resident_data, 'cohort', None),
            "track": getattr(resident_data, 'track', None),
            "academic_year": academic_year,
            "status": "Active",
            "core_user_id": core_user_id,
            "tenant_user_id": tenant_user_id,
            "role_id": resident_role_id,
            "created_at": resident_created_at,
            "updated_at": resident_updated_at
        }
        
        return success_response(
            message="Resident created successfully with user hierarchy",
            data=resident_dict,
            tenant_id=tenant_id,
        )
        
    except IntegrityError as e:
        await db.rollback()
        error_msg = str(e.orig) if hasattr(e, 'orig') else str(e)
        logger.error(f"IntegrityError during resident creation: {error_msg}")
        
        if "email" in error_msg.lower():
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Email {resident_data.email} is already registered"
            )
        elif "username" in error_msg.lower():
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Username already exists"
            )
        else:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Conflict error: {error_msg}"
            )
    except ConflictError as e:
        await db.rollback()
        logger.error(f"ConflictError during resident creation: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(e)
        )
    except ValidationError as e:
        await db.rollback()
        logger.error(f"ValidationError during resident creation: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(e)
        )
    except HTTPException:
        await db.rollback()
        raise
    except Exception as e:
        await db.rollback()
        logger.error(f"Unexpected error during resident creation: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to create resident: {str(e)}"
        )

        
@router.put(
    "/{id}",
    response_model=SuccessResponse[ResidentResponse],
    status_code=status.HTTP_200_OK,
    summary="Update resident",
    description="Update resident details"
)

async def update_resident(
    request: Request,
    id: int = Path(..., description="Resident ID"),
    update_data: ResidentUpdate = ...,
    department_id: Optional[int] = Query(None, description="Department ID (optional, defaults to user's department from JWT)"),
    db: AsyncSession = Depends(get_async_db),
    rbac_context: RBACContext = Depends(require_resident_permission("resident:update")),
    sync_db: Session = Depends(get_db)  # Required for RBAC middleware
):
    """
    Update resident in tenant schema.
    Schema isolation ensures only this tenant's residents are accessible.
    
    Requires resident:update permission.
    """
    tenant_id = rbac_context.user.tenant_id
    user_id = rbac_context.user.user_id
    
    # Use department_id from parameter if provided, otherwise from context.requested_department_id (from query param),
    # otherwise from JWT token
    final_department_id = department_id or rbac_context.requested_department_id or rbac_context.user.department_ids
    
    if not final_department_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Department ID is required. Provide it as a query parameter (?department_id=1) or ensure your JWT token includes department_id."
        )
    
    # Use the final department_id
    department_id = final_department_id
    
    # First, try to find the resident without department filter to get their actual department
    temp_service = get_resident_service_factory(tenant_id, department_id, db)
    
    try:
        # Get resident info without department filter first
        old_resident = await temp_service.get_resident(resident_id=id, require_department_match=False)
        
        # Check if resident's department matches the requested department
        resident_department_id = old_resident.department_id
        
        # If resident has a department_id and it's different from requested, validate cross-department access
        if resident_department_id and resident_department_id != department_id:
            rbac_service = RBACService(sync_db)
            try:
                rbac_service.check_department_access(
                    user_dept_id=rbac_context.user.department_id or department_id,
                    requested_dept_id=resident_department_id,
                    user_role=rbac_context.user.role,
                    context=rbac_context
                )
                # User has access to resident's department, use that department_id
                department_id = resident_department_id
            except Exception as e:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail=f"Access denied: Cannot access resident in department {resident_department_id}"
                )
        elif resident_department_id:
            # Resident is in the requested department, use it
            department_id = resident_department_id
        # If resident_department_id is None, use the requested department_id (resident not assigned to a department yet)
        
        # Create service with the correct department context
        service = get_resident_service_factory(tenant_id, department_id, db)
        old_values = {
            "first_name": old_resident.first_name,
            "last_name": old_resident.last_name,
            "email": old_resident.email,
            "pgy_level": old_resident.pgy_level,
            "cohort": old_resident.cohort,
            "track": old_resident.track,
            "status": old_resident.status
        }
        
        # Prevent updates to PGY level or cohort
        update_payload = update_data.model_dump(exclude_unset=True)
        if 'pgy_level' in update_payload or 'cohort' in update_payload:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="PGY level and cohort cannot be modified for residents."
            )

        # Update resident
        resident = await service.update_resident(
            resident_id=id,
            update_data=update_data,
            user_id=user_id
        )
        
        # Log audit event
        await log_resident_audit(
            db=db,
            action_type=ActionType.UPDATE,
            user_id=user_id,
            tenant_id=tenant_id,
            department_id=department_id,
            resident_id=id,
            description=f"Updated resident {resident.first_name} {resident.last_name}",
            old_values=old_values,
            new_values=update_data.model_dump(exclude_unset=True),
            user_context=rbac_context.user,
            request=request
        )
        
        return success_response(
            message="Resident updated successfully",
            data=resident,
            tenant_id=tenant_id,
            department_ids=department_id
        )
    except NotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e)
        )
    except ConflictError as e:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(e)
        )
    except ValidationError as e:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(e)
        )


@router.delete(
    "/{id}",
    response_model=SuccessResponse[None],
    status_code=status.HTTP_200_OK,
    summary="Delete resident",
    description="Soft delete a resident (set status to Inactive)"
)
async def delete_resident(
    request: Request,
    id: int = Path(..., description="Resident ID"),
    department_id: Optional[int] = Query(None, description="Department ID (optional, defaults to user's department from JWT)"),
    db: AsyncSession = Depends(get_async_db),
    rbac_context: RBACContext = Depends(require_resident_permission("resident:delete")),
    sync_db: Session = Depends(get_db)  # Required for RBAC middleware
):
    """
    Soft delete resident (set status to Inactive) in tenant schema.
    Schema isolation ensures only this tenant's residents are accessible.
    
    Requires resident:delete permission.
    """
    tenant_id = rbac_context.user.tenant_id
    user_id = rbac_context.user.user_id
    
    # Use department_id from parameter if provided, otherwise from context.requested_department_id (from query param),
    # otherwise from JWT token
    final_department_id = department_id or rbac_context.requested_department_id or rbac_context.user.department_id
    
    if not final_department_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Department ID is required. Provide it as a query parameter (?department_id=1) or ensure your JWT token includes department_id."
        )
    
    # Use the final department_id
    department_id = final_department_id
    
    # Create service with tenant and department context
    service = get_resident_service_factory(tenant_id, department_id, db)
    
    try:
        # Get resident info for audit before deletion
        resident = await service.get_resident(resident_id=id)
        old_values = {
            "status": resident.status
        }
        
        # Soft delete
        await service.soft_delete_resident(
            resident_id=id,
            user_id=user_id
        )
        
        # Log audit event
        await log_resident_audit(
            db=db,
            action_type=ActionType.DELETE,
            user_id=user_id,
            tenant_id=tenant_id,
            department_id=department_id,
            resident_id=id,
            description=f"Soft deleted resident {resident.first_name} {resident.last_name}",
            old_values=old_values,
            new_values={"status": "Inactive"},
            user_context=rbac_context.user,
            request=request
        )
        
        return success_response(
            message="Resident deleted successfully",
            data=None,
            tenant_id=tenant_id,
            department_id=department_id
        )
    except NotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e)
        )


@router.post(
    "/bulk-import",
    response_model=SuccessResponse[BulkImportResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Bulk import residents",
    description="Upload Excel file to bulk import residents"
)
async def bulk_import_residents(
    request: Request,
    file: UploadFile = File(..., description="Excel file (.xlsx) with resident data"),
    db: AsyncSession = Depends(get_async_db),
    rbac_context: RBACContext = Depends(require_resident_permission("resident:create")),
    sync_db: Session = Depends(get_db)  # Required for RBAC middleware
):
    """
    Bulk import residents from Excel file.
    
    Excel file should have columns: first_name, last_name, email, pgy_level, cohort (optional), track (optional)
    
    Requires resident:create permission.
    """
    tenant_id = rbac_context.user.tenant_id
    user_id = rbac_context.user.user_id
    
    # Use department_id from context.requested_department_id (from query param),
    # otherwise from JWT token
    final_department_id = rbac_context.requested_department_id or rbac_context.user.department_ids
    
    if not final_department_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Department ID is required. Provide it as a query parameter (?department_id=1) or ensure your JWT token includes department_id."
        )
    
    # Validate file type
    if not file.filename.endswith(('.xlsx', '.xls')):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File must be an Excel file (.xlsx or .xls)"
        )
    
    try:
        # Read file content
        contents = await file.read()
        workbook = load_workbook(filename=BytesIO(contents), data_only=True)
        sheet = workbook.active
        
        # Get headers (first row)
        headers = [cell.value for cell in sheet[1]]
        
        if not headers or all(h is None for h in headers):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Excel file has no headers in the first row. Required columns: first_name, last_name, email, pgy_level"
            )
        
        # Expected columns
        required_columns = ["first_name", "last_name", "email", "pgy_level"]
        optional_columns = ["cohort", "track", "status", "created_at", "updated_at", "id"]
        
        # Validate headers - normalize to lowercase and replace spaces with underscores
        header_lower = [str(h).lower().strip().replace(" ", "_").replace("-", "_") if h else "" for h in headers]
        missing_columns = [col for col in required_columns if col not in header_lower]
        if missing_columns:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Missing required columns: {', '.join(missing_columns)}"
            )
        
        # Parse rows
        residents_data = []
        for row in sheet.iter_rows(min_row=2, values_only=False):
            if not any(cell.value for cell in row):  # Skip empty rows
                continue
            
            row_data = {}
            for idx, header in enumerate(headers):
                if header:
                    header_key = str(header).lower().strip().replace(" ", "_").replace("-", "_")
                    cell_value = row[idx].value if idx < len(row) else None
                    if header_key in required_columns + optional_columns:
                        row_data[header_key] = cell_value
            
            if row_data:  # Only add if row has data
                residents_data.append(row_data)
        
        if not residents_data:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="No resident data found in Excel file"
            )
        
        # Create service with tenant and department context
        service = get_resident_service_factory(tenant_id, final_department_id, db)
        
        # Bulk import
        result = await service.bulk_import_residents(
            residents_data=residents_data,
            user_id=user_id
        )
        
        # Log audit event
        await log_resident_audit(
            db=db,
            action_type="BULK_IMPORT",
            user_id=user_id,
            tenant_id=tenant_id,
            department_id=final_department_id,
            description=f"Bulk imported {result.successful} residents from Excel file",
            metadata={
                "total_rows": result.total_rows,
                "successful": result.successful,
                "failed": result.failed,
                "filename": file.filename
            },
            user_context=rbac_context.user,
            request=request
        )
        
        return success_response(
            message=f"Bulk import completed: {result.successful} successful, {result.failed} failed",
            data=result,
            tenant_id=tenant_id,
            department_ids=final_department_id
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Error processing Excel file: {str(e)}"
        )


@router.put(
    "/{id}/deactivate",
    response_model=SuccessResponse[ResidentResponse],
    status_code=status.HTTP_200_OK,
    summary="Deactivate resident",
    description="Deactivate a resident (set status to Inactive)"
)
async def deactivate_resident(
    request: Request,
    id: int = Path(..., description="Resident ID"),
    department_id: Optional[int] = Query(None, description="Department ID (optional, defaults to user's department from JWT)"),
    db: AsyncSession = Depends(get_async_db),
    rbac_context: RBACContext = Depends(require_resident_permission("resident:update")),
    sync_db: Session = Depends(get_db)  # Required for RBAC middleware
):
    """
    Deactivate resident (set status to Inactive) in tenant schema.
    Schema isolation ensures only this tenant's residents are accessible.
    
    Requires resident:update permission.
    """
    tenant_id = rbac_context.user.tenant_id
    user_id = rbac_context.user.user_id
    
    # Use department_id from parameter if provided, otherwise from context.requested_department_id (from query param),
    # otherwise from JWT token
    final_department_id = department_id or rbac_context.requested_department_id or rbac_context.user.department_id
    
    if not final_department_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Department ID is required. Provide it as a query parameter (?department_id=1) or ensure your JWT token includes department_id."
        )
    
    # Use the final department_id
    department_id = final_department_id
    
    # First, try to find the resident without department filter to get their actual department
    temp_service = get_resident_service_factory(tenant_id, department_id, db)
    
    try:
        # Get resident info without department filter first
        resident = await temp_service.get_resident(resident_id=id, require_department_match=False)
        
        # Check if resident's department matches the requested department
        resident_department_id = resident.department_id
        
        # If resident has a department_id and it's different from requested, validate cross-department access
        if resident_department_id and resident_department_id != department_id:
            rbac_service = RBACService(sync_db)
            try:
                rbac_service.check_department_access(
                    user_dept_id=rbac_context.user.department_id or department_id,
                    requested_dept_id=resident_department_id,
                    user_role=rbac_context.user.role,
                    context=rbac_context
                )
                # User has access to resident's department, use that department_id
                department_id = resident_department_id
            except Exception as e:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail=f"Access denied: Cannot access resident in department {resident_department_id}"
                )
        elif resident_department_id:
            # Resident is in the requested department, use it
            department_id = resident_department_id
        # If resident_department_id is None, use the requested department_id (resident not assigned to a department yet)
        
        # Create service with the correct department context
        service = get_resident_service_factory(tenant_id, department_id, db)
        
        old_values = {
            "status": resident.status
        }
        
        # Deactivate resident
        deactivated_resident = await service.deactivate_resident(
            resident_id=id,
            user_id=user_id
        )
        
        # Log audit event
        await log_resident_audit(
            db=db,
            action_type=ActionType.UPDATE,
            user_id=user_id,
            tenant_id=tenant_id,
            department_id=department_id,
            resident_id=id,
            description=f"Deactivated resident {deactivated_resident.first_name} {deactivated_resident.last_name}",
            old_values=old_values,
            new_values={"status": "Inactive"},
            user_context=rbac_context.user,
            request=request
        )
        
        return success_response(
            message="Resident deactivated successfully",
            data=deactivated_resident,
            tenant_id=tenant_id,
            department_id=department_id
        )
    except NotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e)
        )


@router.patch(
    "/{id}/activate",
    response_model=SuccessResponse[ResidentResponse],
    status_code=status.HTTP_200_OK,
    summary="Activate resident",
    description="Activate a resident (set status to Active)"
)
async def activate_resident(
    request: Request,
    id: int = Path(..., description="Resident ID"),
    department_id: Optional[int] = Query(None, description="Department ID (optional, defaults to user's department from JWT)"),
    db: AsyncSession = Depends(get_async_db),
    rbac_context: RBACContext = Depends(require_resident_permission("resident:update")),
    sync_db: Session = Depends(get_db)  # Required for RBAC middleware
):
    """
    Activate resident (set status to Active) in tenant schema.
    Schema isolation ensures only this tenant's residents are accessible.
    
    Requires resident:update permission.
    """
    tenant_id = rbac_context.user.tenant_id
    user_id = rbac_context.user.user_id
    
    # Use department_id from parameter if provided, otherwise from context.requested_department_id (from query param),
    # otherwise from JWT token
    final_department_id = department_id or rbac_context.requested_department_id or rbac_context.user.department_id
    
    if not final_department_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Department ID is required. Provide it as a query parameter (?department_id=1) or ensure your JWT token includes department_id."
        )
    
    # Use the final department_id
    department_id = final_department_id
    
    # First, try to find the resident without department filter to get their actual department
    # Create a temporary service with the tenant_id but we'll search without department filter
    temp_service = get_resident_service_factory(tenant_id, department_id, db)
    
    try:
        # Get resident info without department filter first
        resident = await temp_service.get_resident(resident_id=id, require_department_match=False)
        
        # Check if resident's department matches the requested department
        resident_department_id = resident.department_id
        
        # If resident has a department_id and it's different from requested, validate cross-department access
        if resident_department_id and resident_department_id != department_id:
            rbac_service = RBACService(sync_db)
            try:
                rbac_service.check_department_access(
                    user_dept_id=rbac_context.user.department_id or department_id,
                    requested_dept_id=resident_department_id,
                    user_role=rbac_context.user.role,
                    context=rbac_context
                )
                # User has access to resident's department, use that department_id
                department_id = resident_department_id
            except Exception as e:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail=f"Access denied: Cannot access resident in department {resident_department_id}"
                )
        elif resident_department_id:
            # Resident is in the requested department, use it
            department_id = resident_department_id
        # If resident_department_id is None, use the requested department_id (resident not assigned to a department yet)
        
        # Create service with the correct department context
        service = get_resident_service_factory(tenant_id, department_id, db)
        
        old_values = {
            "status": resident.status
        }
        
        # Activate resident (assuming service has activate_resident method, otherwise use update)
        from resident_management.schemas.resident_schema import ResidentUpdate
        update_data = ResidentUpdate(status="Active")
        activated_resident = await service.update_resident(
            resident_id=id,
            update_data=update_data,
            user_id=user_id
        )
        
        # Log audit event
        await log_resident_audit(
            db=db,
            action_type=ActionType.UPDATE,
            user_id=user_id,
            tenant_id=tenant_id,
            department_id=department_id,
            resident_id=id,
            description=f"Activated resident {activated_resident.first_name} {activated_resident.last_name}",
            old_values=old_values,
            new_values={"status": "Active"},
            user_context=rbac_context.user,
            request=request
        )
        
        return success_response(
            message="Resident activated successfully",
            data=activated_resident,
            tenant_id=tenant_id,
            department_id=department_id
        )
    except NotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e)
        )


@router.get(
    "/pgy/{pgy_level}",
    response_model=SuccessResponse[ResidentListResponse],
    status_code=status.HTTP_200_OK,
    summary="List residents by PGY level",
    description="Retrieve a paginated list of residents filtered by PGY level"
)
async def list_residents_by_pgy(
    pgy_level: int = Path(..., ge=1, le=7, description="PGY level (1-7)"),
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(50, ge=1, le=100, description="Items per page"),
    department_id: Optional[int] = Query(None, description="Department ID (optional, defaults to user's department from JWT)"),
    db: AsyncSession = Depends(get_async_db),
    rbac_context: RBACContext = Depends(require_resident_permission("resident:read")),
    sync_db: Session = Depends(get_db)  # Required for RBAC middleware
):
    """
    List residents filtered by PGY level.
    Queries tenant-specific schema (tenant_X.residents).
    
    Requires resident:read permission.
    """
    tenant_id = rbac_context.user.tenant_id
    
    # Use department_id from parameter if provided, otherwise from context.requested_department_id (from query param),
    # otherwise from JWT token
    final_department_id = department_id or rbac_context.requested_department_id or rbac_context.user.department_id
    
    if not final_department_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Department ID is required. Provide it as a query parameter (?department_id=1) or ensure your JWT token includes department_id."
        )
    
    # Use the final department_id
    department_id = final_department_id
    
    # Create service with tenant and department context
    service = get_resident_service_factory(tenant_id, department_id, db)
    
    # Build filters with PGY level
    filters = ResidentFilterParams(
        pgy_level=pgy_level
    )
    
    # List residents from tenant schema
    result = await service.list_residents(
        filters=filters,
        page=page,
        page_size=page_size
    )
    
    return success_response(
        message=f"Retrieved {len(result.items)} resident(s) with PGY level {pgy_level}",
        data=result,
        tenant_id=tenant_id,
        department_id=department_id
    )


@router.get(
    "/cohort/{cohort}",
    response_model=SuccessResponse[ResidentListResponse],
    status_code=status.HTTP_200_OK,
    summary="List residents by cohort",
    description="Retrieve a paginated list of residents filtered by cohort"
)
async def list_residents_by_cohort(
    cohort: str = Path(..., description="Cohort (A, B, C, or D)"),
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(50, ge=1, le=100, description="Items per page"),
    department_id: Optional[int] = Query(None, description="Department ID (optional, defaults to user's department from JWT)"),
    db: AsyncSession = Depends(get_async_db),
    rbac_context: RBACContext = Depends(require_resident_permission("resident:read")),
    sync_db: Session = Depends(get_db)  # Required for RBAC middleware
):
    """
    List residents filtered by cohort.
    Queries tenant-specific schema (tenant_X.residents).
    
    Requires resident:read permission.
    """
    tenant_id = rbac_context.user.tenant_id
    
    # Validate cohort
    if cohort.upper() not in ['A', 'B', 'C', 'D']:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cohort must be one of: A, B, C, or D"
        )
    
    # Use department_id from parameter if provided, otherwise from context.requested_department_id (from query param),
    # otherwise from JWT token
    final_department_id = department_id or rbac_context.requested_department_id or rbac_context.user.department_id
    
    if not final_department_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Department ID is required. Provide it as a query parameter (?department_id=1) or ensure your JWT token includes department_id."
        )
    
    # Use the final department_id
    department_id = final_department_id
    
    # Create service with tenant and department context
    service = get_resident_service_factory(tenant_id, department_id, db)
    
    # Build filters with cohort
    filters = ResidentFilterParams(
        cohort=cohort.upper()
    )
    
    # List residents from tenant schema
    result = await service.list_residents(
        filters=filters,
        page=page,
        page_size=page_size
    )
    
    return success_response(
        message=f"Retrieved {len(result.items)} resident(s) in cohort {cohort.upper()}",
        data=result,
        tenant_id=tenant_id,
        department_id=department_id
    )


@router.get(
    "/{id}/assignments",
    response_model=SuccessResponse[list],
    status_code=status.HTTP_200_OK,
    summary="Get resident assignments",
    description="Retrieve all assignments for a specific resident"
)
async def get_resident_assignments(
    id: int = Path(..., description="Resident ID"),
    schedule_run_id: Optional[int] = Query(None, description="Filter by schedule run ID"),
    department_id: Optional[int] = Query(None, description="Department ID (optional, defaults to user's department from JWT)"),
    db: AsyncSession = Depends(get_async_db),
    rbac_context: RBACContext = Depends(require_resident_permission("resident:read")),
    sync_db: Session = Depends(get_db)  # Required for RBAC middleware
):
    """
    Get all assignments for a specific resident.
    
    Requires resident:read permission.
    """
    tenant_id = rbac_context.user.tenant_id
    
    # Use department_id from parameter if provided, otherwise from context.requested_department_id (from query param),
    # otherwise from JWT token
    final_department_id = department_id or rbac_context.requested_department_id or rbac_context.user.department_id
    
    if not final_department_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Department ID is required. Provide it as a query parameter (?department_id=1) or ensure your JWT token includes department_id."
        )
    
    # Use the final department_id
    department_id = final_department_id
    
    # Import assignment service function
    from scheduling_service.service import list_assignments
    
    try:
        result = await list_assignments(
            db, tenant_id, department_id,
            schedule_run_id=schedule_run_id,
            resident_id=id,
            limit=1000,
            offset=0
        )
        
        return success_response(
            message="Resident assignments retrieved successfully",
            data=result.get("assignments", []),
            tenant_id=tenant_id,
            department_id=department_id
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve assignments: {str(e)}"
        )


@router.get(
    "/{id}/assignments/{block_id}",
    response_model=SuccessResponse[dict],
    status_code=status.HTTP_200_OK,
    summary="Get resident assignment for block",
    description="Retrieve assignment for a specific resident in a specific block"
)
async def get_resident_block_assignment(
    id: int = Path(..., description="Resident ID"),
    block_id: int = Path(..., description="Block ID"),
    schedule_run_id: Optional[int] = Query(None, description="Filter by schedule run ID"),
    department_id: Optional[int] = Query(None, description="Department ID (optional, defaults to user's department from JWT)"),
    db: AsyncSession = Depends(get_async_db),
    rbac_context: RBACContext = Depends(require_resident_permission("resident:read")),
    sync_db: Session = Depends(get_db)  # Required for RBAC middleware
):
    """
    Get assignment for a specific resident in a specific block.
    
    Requires resident:read permission.
    """
    tenant_id = rbac_context.user.tenant_id
    
    # Use department_id from parameter if provided, otherwise from context.requested_department_id (from query param),
    # otherwise from JWT token
    final_department_id = department_id or rbac_context.requested_department_id or rbac_context.user.department_id
    
    if not final_department_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Department ID is required. Provide it as a query parameter (?department_id=1) or ensure your JWT token includes department_id."
        )
    
    # Use the final department_id
    department_id = final_department_id
    
    # Import assignment service function
    from scheduling_service.service import get_resident_block_assignment
    
    try:
        result = await get_resident_block_assignment(
            db, tenant_id, department_id, id, block_id,
            schedule_run_id=schedule_run_id
        )
        
        if not result:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Assignment not found for resident {id} in block {block_id}"
            )
        
        return success_response(
            message="Resident block assignment retrieved successfully",
            data=result,
            tenant_id=tenant_id,
            department_id=department_id
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve assignment: {str(e)}"
        )


@router.post(
    "/bulk-pgy-update",
    response_model=SuccessResponse[dict],
    status_code=status.HTTP_200_OK,
    summary="Bulk update PGY levels",
    description="Update PGY levels for multiple residents"
)
async def bulk_update_pgy(
    request: Request,
    resident_ids: list[int] = Query(..., description="List of resident IDs"),
    new_pgy_level: int = Query(..., ge=1, le=7, description="New PGY level (1-7)"),
    department_id: Optional[int] = Query(None, description="Department ID (optional, defaults to user's department from JWT)"),
    db: AsyncSession = Depends(get_async_db),
    rbac_context: RBACContext = Depends(require_resident_permission("resident:update")),
    sync_db: Session = Depends(get_db)  # Required for RBAC middleware
):
    """
    Bulk update PGY levels for multiple residents.
    
    Requires resident:update permission.
    """
    tenant_id = rbac_context.user.tenant_id
    user_id = rbac_context.user.user_id
    
    # Use department_id from parameter if provided, otherwise from context.requested_department_id (from query param),
    # otherwise from JWT token
    final_department_id = department_id or rbac_context.requested_department_id or rbac_context.user.department_id
    
    if not final_department_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Department ID is required. Provide it as a query parameter (?department_id=1) or ensure your JWT token includes department_id."
        )
    
    # Use the final department_id
    department_id = final_department_id
    
    # Create service with tenant and department context
    service = get_resident_service_factory(tenant_id, department_id, db)
    
    try:
        updated_count = 0
        failed_count = 0
        errors = []
        
        for resident_id in resident_ids:
            try:
                # Get resident to check if exists
                resident = await service.get_resident(resident_id=resident_id)
                
                # Update PGY level
                from resident_management.schemas.resident_schema import ResidentUpdate
                update_data = ResidentUpdate(pgy_level=new_pgy_level)
                await service.update_resident(
                    resident_id=resident_id,
                    update_data=update_data,
                    user_id=user_id
                )
                updated_count += 1
            except NotFoundError:
                failed_count += 1
                errors.append(f"Resident {resident_id} not found")
            except Exception as e:
                failed_count += 1
                errors.append(f"Failed to update resident {resident_id}: {str(e)}")
        
        # Log audit event
        await log_resident_audit(
            db=db,
            action_type=ActionType.UPDATE,
            user_id=user_id,
            tenant_id=tenant_id,
            department_id=department_id,
            description=f"Bulk updated PGY level to {new_pgy_level} for {updated_count} residents",
            metadata={
                "total_residents": len(resident_ids),
                "updated": updated_count,
                "failed": failed_count,
                "new_pgy_level": new_pgy_level,
                "errors": errors
            },
            user_context=rbac_context.user,
            request=request
        )
        
        return success_response(
            message=f"Bulk PGY update completed: {updated_count} successful, {failed_count} failed",
            data={
                "total_residents": len(resident_ids),
                "updated": updated_count,
                "failed": failed_count,
                "new_pgy_level": new_pgy_level,
                "errors": errors if errors else None
            },
            tenant_id=tenant_id,
            department_id=department_id
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to bulk update PGY levels: {str(e)}"
        )


@router.patch(
    "/bulk-status",
    response_model=SuccessResponse[dict],
    status_code=status.HTTP_200_OK,
    summary="Bulk update resident status",
    description="Update status for multiple residents"
)
async def bulk_update_status(
    request: Request,
    resident_ids: list[int] = Query(..., description="List of resident IDs"),
    new_status: str = Query(..., description="New status (Active or Inactive)"),
    department_id: Optional[int] = Query(None, description="Department ID (optional, defaults to user's department from JWT)"),
    db: AsyncSession = Depends(get_async_db),
    rbac_context: RBACContext = Depends(require_resident_permission("resident:update")),
    sync_db: Session = Depends(get_db)  # Required for RBAC middleware
):
    """
    Bulk update status for multiple residents.
    
    Requires resident:update permission.
    """
    tenant_id = rbac_context.user.tenant_id
    user_id = rbac_context.user.user_id
    
    # Validate status
    if new_status not in ['Active', 'Inactive']:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Status must be either 'Active' or 'Inactive'"
        )
    
    # Use department_id from parameter if provided, otherwise from context.requested_department_id (from query param),
    # otherwise from JWT token
    final_department_id = department_id or rbac_context.requested_department_id or rbac_context.user.department_id
    
    if not final_department_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Department ID is required. Provide it as a query parameter (?department_id=1) or ensure your JWT token includes department_id."
        )
    
    # Use the final department_id
    department_id = final_department_id
    
    # Create service with tenant and department context
    service = get_resident_service_factory(tenant_id, department_id, db)
    
    try:
        updated_count = 0
        failed_count = 0
        errors = []
        
        for resident_id in resident_ids:
            try:
                # Get resident to check if exists
                resident = await service.get_resident(resident_id=resident_id)
                
                # Update status
                from resident_management.schemas.resident_schema import ResidentUpdate
                update_data = ResidentUpdate(status=new_status)
                await service.update_resident(
                    resident_id=resident_id,
                    update_data=update_data,
                    user_id=user_id
                )
                updated_count += 1
            except NotFoundError:
                failed_count += 1
                errors.append(f"Resident {resident_id} not found")
            except Exception as e:
                failed_count += 1
                errors.append(f"Failed to update resident {resident_id}: {str(e)}")
        
        # Log audit event
        await log_resident_audit(
            db=db,
            action_type=ActionType.UPDATE,
            user_id=user_id,
            tenant_id=tenant_id,
            department_id=department_id,
            description=f"Bulk updated status to {new_status} for {updated_count} residents",
            metadata={
                "total_residents": len(resident_ids),
                "updated": updated_count,
                "failed": failed_count,
                "new_status": new_status,
                "errors": errors
            },
            user_context=rbac_context.user,
            request=request
        )
        
        return success_response(
            message=f"Bulk status update completed: {updated_count} successful, {failed_count} failed",
            data={
                "total_residents": len(resident_ids),
                "updated": updated_count,
                "failed": failed_count,
                "new_status": new_status,
                "errors": errors if errors else None
            },
            tenant_id=tenant_id,
            department_id=department_id
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to bulk update status: {str(e)}"
        )


@router.get(
    "/{id}/duty-hours",
    response_model=SuccessResponse[dict],
    status_code=status.HTTP_200_OK,
    summary="Get resident duty hours",
    description="Retrieve duty hours information for a specific resident"
)
async def get_resident_duty_hours(
    id: int = Path(..., description="Resident ID"),
    schedule_run_id: Optional[int] = Query(None, description="Filter by schedule run ID"),
    block_id: Optional[int] = Query(None, description="Filter by block ID"),
    department_id: Optional[int] = Query(None, description="Department ID (optional, defaults to user's department from JWT)"),
    db: AsyncSession = Depends(get_async_db),
    rbac_context: RBACContext = Depends(require_resident_permission("resident:read")),
    sync_db: Session = Depends(get_db)  # Required for RBAC middleware
):
    """
    Get duty hours information for a specific resident.
    Calculates total duty hours based on assignments and rotation duty hours.
    
    Requires resident:read permission.
    """
    tenant_id = rbac_context.user.tenant_id
    
    # Use department_id from parameter if provided, otherwise from context.requested_department_id (from query param),
    # otherwise from JWT token
    final_department_id = department_id or rbac_context.requested_department_id or rbac_context.user.department_id
    
    if not final_department_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Department ID is required. Provide it as a query parameter (?department_id=1) or ensure your JWT token includes department_id."
        )
    
    # Use the final department_id
    department_id = final_department_id
    
    # Import assignment service function
    from scheduling_service.service import list_assignments
    from sqlalchemy import select, text
    from models.rotation import Rotation
    
    try:
        # Get assignments for the resident
        assignments_result = await list_assignments(
            db, tenant_id, department_id,
            schedule_run_id=schedule_run_id,
            resident_id=id,
            block_id=block_id,
            limit=1000,
            offset=0
        )
        
        assignments = assignments_result.get("assignments", [])
        
        # Calculate duty hours
        total_hours_per_week = 0
        total_hours_per_block = 0
        duty_hours_by_block = {}
        
        # Get rotation duty hours from database
        rotation_ids = [a.get("rotation_id") for a in assignments if a.get("rotation_id")]
        if rotation_ids:
            # Query rotations to get duty hours
            schema_name = f"tenant_{tenant_id}"
            stmt = text(f"""
                SELECT id, duty_hours_per_week 
                FROM {schema_name}.rotations 
                WHERE id = ANY(:rotation_ids)
            """)
            result = await db.execute(stmt, {"rotation_ids": rotation_ids})
            rotations = {row[0]: row[1] for row in result.fetchall()}
        else:
            rotations = {}
        
        # Calculate hours
        for assignment in assignments:
            rotation_id = assignment.get("rotation_id")
            block_id = assignment.get("block_id")
            duty_hours = rotations.get(rotation_id, 60)  # Default 60 hours if not specified
            
            total_hours_per_week += duty_hours
            total_hours_per_block += duty_hours
            
            if block_id not in duty_hours_by_block:
                duty_hours_by_block[block_id] = 0
            duty_hours_by_block[block_id] += duty_hours
        
        # ACGME limit is 80 hours per week
        acgme_limit = 80
        is_compliant = total_hours_per_week <= acgme_limit
        
        return success_response(
            message="Resident duty hours retrieved successfully",
            data={
                "resident_id": id,
                "total_hours_per_week": total_hours_per_week,
                "total_hours_per_block": total_hours_per_block,
                "duty_hours_by_block": duty_hours_by_block,
                "acgme_limit": acgme_limit,
                "is_compliant": is_compliant,
                "assignments_count": len(assignments)
            },
            tenant_id=tenant_id,
            department_id=department_id
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve duty hours: {str(e)}"
        )


@router.get(
    "/me/resident",
    response_model=SuccessResponse[ResidentResponse],
    status_code=status.HTTP_200_OK,
    summary="Get current user's resident profile",
    description="Retrieve the resident profile for the currently authenticated user (if they are a resident)"
)
async def get_me_resident(
    request: Request,
    department_id: Optional[int] = Query(None, description="Department ID (optional, defaults to user's department from JWT)"),
    db: AsyncSession = Depends(get_async_db),
    rbac_context: RBACContext = Depends(require_resident_permission("resident:read")),
    sync_db: Session = Depends(get_db)  # Required for RBAC middleware
):
    """
    Get the resident profile for the currently authenticated user.
    This endpoint allows residents to view their own profile.
    
    Requires resident:read permission.
    """
    tenant_id = rbac_context.user.tenant_id
    user_id = rbac_context.user.user_id
    
    # Use department_id from parameter if provided, otherwise from context.requested_department_id (from query param),
    # otherwise from JWT token
    final_department_id = department_id or rbac_context.requested_department_id or rbac_context.user.department_id
    
    if not final_department_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Department ID is required. Provide it as a query parameter (?department_id=1) or ensure your JWT token includes department_id."
        )
    
    # Use the final department_id
    department_id = final_department_id
    
    # Create service with tenant and department context
    service = get_resident_service_factory(tenant_id, department_id, db)
    
    try:
        # Try to find resident by email (assuming resident email matches user email)
        # Or you might need to link users to residents via a user_id field
        # For now, we'll search by email
        user_email = rbac_context.user.email
        
        # List residents and filter by email
        filters = ResidentFilterParams(search=user_email)
        result = await service.list_residents(filters=filters, page=1, page_size=1)
        
        if not result.items:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Resident profile not found for current user"
            )
        
        resident = result.items[0]
        
        # Verify the resident email matches the user email
        if resident.email != user_email:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Resident profile not found for current user"
            )
        
        return success_response(
            message="Resident profile retrieved successfully",
            data=resident,
            tenant_id=tenant_id,
            department_id=department_id
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve resident profile: {str(e)}"

        )

