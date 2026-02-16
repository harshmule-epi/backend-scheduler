"""
Scheduling Service Routes
API endpoints for schedule generation and management.
Only Chief Resident can perform scheduling operations.
"""

from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks, status, Header, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Session
from sqlalchemy import and_
from typing import Dict, Any, List, Optional
import asyncio
from concurrent.futures import ProcessPoolExecutor
import atexit

from config.database import get_async_db, get_db
from rbac.middleware.dependencies import require_role
from rbac.schema import RBACContext
from utils.response import success_response, error_response

from .schemas import (
    ScheduleGenerateRequest, ScheduleGenerateResponse, ScheduleRunStatus, ScheduleRunListResponse,
    ScheduleDetailResponse, ScheduleValidateRequest, ScheduleValidateResponse,
    SchedulePublishRequest, SchedulePublishResponse,
    ScheduleRollbackRequest, ScheduleRollbackResponse,
    ScheduleCloneRequest, ScheduleCloneResponse,
    ResidentScheduleResponse,
    RuleListResponse, RuleResponse, RuleCreateRequest, RuleUpdateRequest, RuleToggleRequest, RuleToggleResponse,
    RulesPresetSeedResponse, RuleParameterMetadataResponse,
    ViolationListResponse, ViolationDetailResponse, ViolationsByResidentResponse,
    ViolationsByBlockResponse, ViolationResolveRequest, ViolationResolveResponse,
    ConflictListResponse, AutoResolveConflictsRequest, AutoResolveConflictsResponse,
    PGYEligibilityResponse, ElectiveRulesSummaryResponse, ElectiveValidationRequest, ElectiveValidationResponse,
    AssignmentResponse, AssignmentListResponse, AssignmentCreateRequest, AssignmentUpdateRequest,
    BulkUpdateAssignmentsRequest, BulkUpdateAssignmentsResponse,
    SchedulerDocumentCreateRequest, SchedulerDocumentCreateResponse,
    SchedulerDocumentListResponse, SchedulerDocumentResponse, SchedulerDocumentItem
)
from .service import (
    generate_schedule, get_schedule_run_status, get_schedule_details, get_resident_schedule,
    validate_schedule, publish_schedule, rollback_schedule, clone_schedule,
    calculate_success_rate,
    list_rules, get_rule, create_rule, update_rule_parameters, toggle_rule,
    get_rule_parameter_metadata,
    list_violations, get_violation_details, get_violations_by_resident,
    get_violations_by_block, resolve_violation,
    fetch_conflicts, auto_resolve_conflicts,
    validate_pgy_eligibility, get_elective_rules_summary, validate_elective_assignment,
    list_assignments, get_assignment_details, create_assignment, update_assignment,
    delete_assignment, get_assignments_by_block, get_resident_block_assignment,
    bulk_update_assignments,
    seed_preset_rules,
    generate_scheduler_guide_pdf,
    list_scheduler_documents,
    get_scheduler_document
)
from .worker import run_schedule_process

router = APIRouter(prefix="/api/v1/schedules", tags=["Schedules"])

# Role requirement for scheduling operations - Only CHIEF_RESIDENT can perform scheduling
# Using new RBAC system from rbac.middleware.dependencies
require_scheduling_role = require_role(["CHIEF_RESIDENT", "PROGRAM_DIRECTOR", "PLATFORM_ADMIN"])

# Read-only operations can be accessed by more roles
require_schedule_view_role = require_role(["CHIEF_RESIDENT", "PROGRAM_DIRECTOR", "TENANT_ADMIN", "PLATFORM_ADMIN", "VIEWER"])

# Global ProcessPoolExecutor for scheduling worker processes
# Size 1 to prevent multiple concurrent CPU-intensive solver runs
# Can be increased if needed, but beware of CPU/memory constraints
_scheduler_executor: Optional[ProcessPoolExecutor] = None


def get_scheduler_executor() -> ProcessPoolExecutor:
    """Get or create global ProcessPoolExecutor for scheduling."""
    global _scheduler_executor
    if _scheduler_executor is None:
        _scheduler_executor = ProcessPoolExecutor(max_workers=1, mp_context=None)
        # Register cleanup on exit
        atexit.register(_shutdown_executor)
    return _scheduler_executor


def _shutdown_executor():
    """Shutdown ProcessPoolExecutor on application exit."""
    global _scheduler_executor
    if _scheduler_executor is not None:
        _scheduler_executor.shutdown(wait=True)
        _scheduler_executor = None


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


@router.post("/generate", response_model=ScheduleGenerateResponse, status_code=status.HTTP_202_ACCEPTED)
async def generate_schedule_endpoint(
    request: ScheduleGenerateRequest,
    db: AsyncSession = Depends(get_async_db),
    rbac_context: RBACContext = Depends(require_scheduling_role),
    sync_db: Session = Depends(get_db),  # Required for RBAC middleware (uses sync DB)
    department_id: int = Depends(get_department_id_from_header)  # Get from header
):
    """
    Generate a new schedule for the department.
    
    Permissions: CHIEF_RESIDENT, PROGRAM_DIRECTOR, PLATFORM_ADMIN
    
    Headers:
    - X-Department-Id: Department ID (required)
    
    Request body:
    - academic_year: str (e.g., "2025-2026")
    - start_block: int (1-26)
    - end_block: int (1-26)
    - preferences_weight: float (0.0-1.0, optional)
    - fairness_weight: float (0.0-1.0, optional)
    - configuration: dict (optional additional config)
    
    Returns:
    - run_id: str
    - status: str
    - message: str
    - fairness_score, total_assignments, total_violations, execution_time
    """
    # Get tenant_id and user_id from RBAC context (extracted from JWT)
    tenant_id = rbac_context.user.tenant_id
    user_id = rbac_context.user.user_id
    
    if not tenant_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Missing tenant_id in user context"
        )
    
    # Ensure integers
    tenant_id = int(tenant_id)
    
    # Validate weights sum
    total_weight = (request.preferences_weight or 0) + (request.fairness_weight or 0)
    if total_weight > 1.0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Total weight (preferences + fairness) cannot exceed 1.0. Current: {total_weight}"
        )
    
    try:
        # Create schedule run and return immediately
        result = await generate_schedule(db, tenant_id, department_id, request, user_id)
        run_id = int(result['run_id'])
        
        # Submit job to ProcessPoolExecutor (runs in separate process, truly non-blocking)
        executor = get_scheduler_executor()
        loop = asyncio.get_event_loop()
        
        # Submit to process pool - this returns immediately
        # The worker process will handle all scheduling execution
        future = executor.submit(run_schedule_process, run_id, tenant_id, department_id)
        
        # Optional: Log completion in background (non-blocking)
        def log_completion(fut):
            try:
                result = fut.result()
                # Log result if needed (already logged in worker process)
                pass
            except Exception as e:
                # Already handled in worker process
                pass
        
        # Attach callback to log completion (non-blocking)
        future.add_done_callback(log_completion)
        
        return ScheduleGenerateResponse(
            run_id=result['run_id'],
            status=result['status'],
            message=result.get('message', 'Schedule generation initiated. Check status endpoint for progress.'),
            fairness_score=None,  # Not available yet
            total_assignments=None,  # Not available yet
            total_violations=None,  # Not available yet
            success_rate=None,  # Not available yet
            execution_time=None  # Not available yet
        )
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to initiate schedule generation: {str(e)}"
        )


@router.get("/status/{run_id}", response_model=ScheduleRunStatus)
async def get_schedule_status(
    run_id: int,
    db: AsyncSession = Depends(get_async_db),
    rbac_context: RBACContext = Depends(require_schedule_view_role),
    sync_db: Session = Depends(get_db),  # Required for RBAC middleware (uses sync DB)
    department_id: int = Depends(get_department_id_from_header)  # Get from header
):
    """
    Get status of a schedule generation run.
    
    Permissions: CHIEF_RESIDENT, PROGRAM_DIRECTOR, TENANT_ADMIN, PLATFORM_ADMIN, VIEWER
    
    Headers:
    - X-Department-Id: Department ID (required)
    
    Returns:
    - run_id, status, academic_year, execution_time, fairness_score, etc.
    """
    # Get tenant_id from RBAC context
    tenant_id = rbac_context.user.tenant_id
    
    if not tenant_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Missing tenant_id in user context"
        )
    
    # Convert to integers
    tenant_id = int(tenant_id)
    run_id = int(run_id)
    
    status_data = await get_schedule_run_status(db, run_id, tenant_id, department_id)
    
    if not status_data:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Schedule run {run_id} not found"
        )
    
    return ScheduleRunStatus(**status_data)


@router.get("/runs", response_model=ScheduleRunListResponse)
async def list_schedule_runs(
    limit: int = 10,
    offset: int = 0,
    db: AsyncSession = Depends(get_async_db),
    rbac_context: RBACContext = Depends(require_schedule_view_role),
    sync_db: Session = Depends(get_db),  # Required for RBAC middleware (uses sync DB)
    department_id: int = Depends(get_department_id_from_header)  # Get from header
):
    """
    List schedule runs for the current department.
    
    Headers:
    - X-Department-Id: Department ID (required)
    
    Query parameters:
    - limit: Maximum number of runs to return (default: 10)
    - offset: Number of runs to skip (default: 0)
    
    Returns:
    - schedules: List of schedule runs
    - total: Total count of schedule runs
    - skip: Number of records skipped
    - limit: Maximum number of records returned
    """
    from sqlalchemy import select, func
    from models import ScheduleRun
    from .utils.schema import set_tenant_schema_context
    
    # Get tenant_id from RBAC context
    tenant_id = rbac_context.user.tenant_id
    
    if not tenant_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Missing tenant_id in user context"
        )
    
    # Convert to integers
    tenant_id = int(tenant_id)
    
    # Set tenant schema context before querying
    await set_tenant_schema_context(db, tenant_id)
    
    # Get total count
    count_stmt = select(func.count(ScheduleRun.id)).filter(
        ScheduleRun.tenant_id == tenant_id,
        ScheduleRun.department_id == department_id
    )
    count_result = await db.execute(count_stmt)
    total = count_result.scalar() or 0
    
    # Get paginated schedule runs
    stmt = select(ScheduleRun).filter(
        ScheduleRun.tenant_id == tenant_id,
        ScheduleRun.department_id == department_id
    ).order_by(ScheduleRun.created_at.desc()).limit(limit).offset(offset)
    
    result = await db.execute(stmt)
    schedule_runs = result.scalars().all()
    
    schedules = [
        ScheduleRunStatus(
            run_id=str(sr.id),
            status=sr.status,
            academic_year=sr.academic_year,
            start_block=sr.start_block,
            end_block=sr.end_block,
            execution_time_seconds=sr.execution_time_seconds,
            fairness_score=float(sr.fairness_score) if sr.fairness_score else None,
            total_assignments=sr.total_assignments,
            total_violations=sr.total_violations,
            critical_violations=sr.critical_violations,
            success_rate=calculate_success_rate(sr.total_assignments, sr.total_violations),
            created_at=sr.created_at.isoformat() if sr.created_at else None,
            completed_at=sr.completed_at.isoformat() if sr.completed_at else None,
            error_message=sr.error_message
        )
        for sr in schedule_runs
    ]
    
    return ScheduleRunListResponse(
        schedules=schedules,
        total=total,
        skip=offset,
        limit=limit
    )

@router.get("/rules", response_model=RuleListResponse)
async def list_rules_endpoint(
    active_only: bool = Query(False, description="Only return active rules"),
    limit: int = Query(100, ge=1, le=1000, description="Maximum results"),
    offset: int = Query(0, ge=0, description="Skip results"),
    db: AsyncSession = Depends(get_async_db),
    rbac_context: RBACContext = Depends(require_schedule_view_role),
    sync_db: Session = Depends(get_db),
    department_id: int = Depends(get_department_id_from_header)
):
    """
    List all rules for the department (paginated).

    Permissions: CHIEF_RESIDENT, PROGRAM_DIRECTOR, TENANT_ADMIN, PLATFORM_ADMIN, VIEWER

    Query parameters:
    - active_only: Only return active rules (default: false)
    - limit: Maximum results (default: 100)
    - offset: Skip results (default: 0)
    """
    tenant_id = rbac_context.user.tenant_id
    if not tenant_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Missing tenant_id")

    tenant_id = int(tenant_id)

    try:
        result = await list_rules(db, tenant_id, department_id, active_only, limit=limit, offset=offset)
        return RuleListResponse(**result)
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))


@router.post("/rules/preset/seed", response_model=RulesPresetSeedResponse, status_code=status.HTTP_200_OK)
async def seed_preset_rules_endpoint(
    db: AsyncSession = Depends(get_async_db),
    rbac_context: RBACContext = Depends(require_scheduling_role),
    sync_db: Session = Depends(get_db),
    department_id: int = Depends(get_department_id_from_header)
):
    """
    Seed preset/default rules if they don't exist.
    This is useful for first-time setup when there are 0 rules.
    
    Permissions: CHIEF_RESIDENT, PROGRAM_DIRECTOR, PLATFORM_ADMIN
    """
    tenant_id = rbac_context.user.tenant_id
    if not tenant_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Missing tenant_id")
    
    tenant_id = int(tenant_id)
    
    try:
        result = await seed_preset_rules(db, tenant_id, department_id)
        return RulesPresetSeedResponse(**result)
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))


@router.get("/rules/parameters/metadata", response_model=RuleParameterMetadataResponse)
async def get_rule_parameter_metadata_endpoint(
    db: AsyncSession = Depends(get_async_db),
    rbac_context: RBACContext = Depends(require_schedule_view_role),
    sync_db: Session = Depends(get_db),
    department_id: int = Depends(get_department_id_from_header)
):
    """
    Get metadata for all rule parameters including data types and possible values.
    This API is used to dynamically generate forms for creating/updating rules.
    
    Returns:
    - List of all available parameters with their metadata (name, data_type, description, possible_values, etc.)
    - Reference lists (categories, rotation_codes, rotation_types, pgy_levels, tracks, roles)
    
    Permissions: CHIEF_RESIDENT, PROGRAM_DIRECTOR, TENANT_ADMIN, PLATFORM_ADMIN, VIEWER
    
    Example usage:
    - Frontend can use this to generate dropdowns for parameter selection
    - Based on data_type, frontend can render appropriate input fields (text, number, checkbox, multi-select, etc.)
    - possible_values can be used to populate dropdown options
    """
    tenant_id = rbac_context.user.tenant_id
    if not tenant_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Missing tenant_id")
    
    tenant_id = int(tenant_id)
    
    try:
        result = await get_rule_parameter_metadata(db, tenant_id, department_id)
        return RuleParameterMetadataResponse(**result)
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))


@router.get("/rules/{rule_id}", response_model=RuleResponse)
async def get_rule_endpoint(
    rule_id: int,
    db: AsyncSession = Depends(get_async_db),
    rbac_context: RBACContext = Depends(require_schedule_view_role),
    sync_db: Session = Depends(get_db),
    department_id: int = Depends(get_department_id_from_header)
):
    """
    Get a single rule by ID.
    
    Permissions: CHIEF_RESIDENT, PROGRAM_DIRECTOR, TENANT_ADMIN, PLATFORM_ADMIN, VIEWER
    """
    tenant_id = rbac_context.user.tenant_id
    if not tenant_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Missing tenant_id")
    
    tenant_id = int(tenant_id)
    
    try:
        result = await get_rule(db, tenant_id, department_id, rule_id)
        return RuleResponse(**result)
    except Exception as e:
        if "not found" in str(e).lower():
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))


@router.post("/rules", response_model=RuleResponse, status_code=status.HTTP_201_CREATED)
async def create_rule_endpoint(
    request: RuleCreateRequest,
    db: AsyncSession = Depends(get_async_db),
    rbac_context: RBACContext = Depends(require_scheduling_role),
    sync_db: Session = Depends(get_db),
    department_id: int = Depends(get_department_id_from_header)
):
    """
    Create a new rule.
    
    Permissions: CHIEF_RESIDENT, PROGRAM_DIRECTOR, PLATFORM_ADMIN
    
    Request body:
    - rule_code: Unique rule code (e.g., 'R001', 'R002') - required
    - rule_type: 'Hard' or 'Soft' - required
    - description: Rule description - required
    - severity: 'Critical', 'Major', or 'Minor' - optional
    - parameters: JSON object with rule parameters - optional
    - active: Whether the rule is active (default: true) - optional
    """
    tenant_id = rbac_context.user.tenant_id
    if not tenant_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Missing tenant_id")
    
    tenant_id = int(tenant_id)
    
    try:
        result = await create_rule(
            db, tenant_id, department_id,
            rule_code=request.rule_code,
            rule_type=request.rule_type,
            description=request.description,
            severity=request.severity,
            parameters=request.parameters,
            active=request.active
        )
        return RuleResponse(**result)
    except Exception as e:
        if "already exists" in str(e).lower():
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))
        if "invalid" in str(e).lower():
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))


@router.get("/{schedule_id}", response_model=ScheduleDetailResponse)
async def get_schedule_details_endpoint(
    schedule_id: int,
    include_assignments: bool = True,
    rotation_code: Optional[str] = Query(
        None,
        description="Optional rotation code filter. "
        "If provided, only assignments for this rotation_code are returned; "
        "all other blocks will have null assignments."
    ),
    db: AsyncSession = Depends(get_async_db),
    rbac_context: RBACContext = Depends(require_schedule_view_role),
    sync_db: Session = Depends(get_db),  # Required for RBAC middleware (uses sync DB)
    department_id: int = Depends(get_department_id_from_header)  # Get from header
):
    """
    Get detailed information about a specific schedule.
    
    Permissions: CHIEF_RESIDENT, PROGRAM_DIRECTOR, TENANT_ADMIN, PLATFORM_ADMIN, VIEWER
    
    Headers:
    - X-Department-Id: Department ID (required)
    
    Query parameters:
    - include_assignments: Include assignment details (default: true)
    
    Returns:
    - Schedule details with assignments
    """
    # Get tenant_id from RBAC context
    tenant_id = rbac_context.user.tenant_id

    print(f"tenant_id: {tenant_id}")
    
    if not tenant_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Missing tenant_id in user context"
        )
    
    # Convert to integers
    tenant_id = int(tenant_id)
    schedule_id = int(schedule_id)
    
    schedule_data = await get_schedule_details(
        db,
        schedule_id,
        tenant_id,
        department_id,
        include_assignments,
        rotation_code=rotation_code,
    )
    
    if not schedule_data:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Schedule {schedule_id} not found"
        )
    
    return ScheduleDetailResponse(**schedule_data)


@router.get("/resident/my-schedule", response_model=ResidentScheduleResponse)
async def get_my_schedule(
    db: AsyncSession = Depends(get_async_db),
    rbac_context: RBACContext = Depends(require_role("RESIDENT")),
    sync_db: Session = Depends(get_db),  # Required for RBAC middleware (uses sync DB)
    department_id: int = Depends(get_department_id_from_header)  # Get from header
):
    """
    Get schedule details for the currently logged-in resident.
    
    This endpoint is specifically for RESIDENT role users to view their own schedule.
    The user_id from JWT (which is core_user_id) is used to look up the resident_id
    in the residents table, then the schedule is fetched using that resident_id.
    
    Headers:
    - X-Department-Id: Department ID (required)
    
    Returns:
    - Published schedule details with the resident's assignments across all blocks
    - Returns 404 if no published schedule exists for the resident's department
    - Returns 404 if the resident is not found or inactive
    """
    # Get tenant_id and user_id from RBAC context
    tenant_id = rbac_context.user.tenant_id
    user_id = rbac_context.user.user_id  # This is core_user_id, not resident_id
    
    if not tenant_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Missing tenant_id in user context"
        )
    
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Missing user_id in user context"
        )
    
    # Verify user is actually a RESIDENT
    if rbac_context.user.role != "RESIDENT":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This endpoint is only accessible to RESIDENT role users"
        )
    
    # Convert to integers
    tenant_id = int(tenant_id)
    user_id = int(user_id)
    department_id = int(department_id)
    
    from scheduling_service.utils.schema import set_tenant_schema_context
    await set_tenant_schema_context(db, tenant_id)
    
    from models import Resident
    from models.schedule_run import ScheduleRun
    from sqlalchemy import select
    
    # Get the published schedule run first so we know which academic_year to use.
    # After "move to next year", the same person has multiple resident rows (one per year);
    # we must resolve resident by the published schedule's academic_year.
    schedule_run_stmt = select(ScheduleRun).filter(
        ScheduleRun.tenant_id == tenant_id,
        ScheduleRun.department_id == department_id,
        ScheduleRun.status == 'PUBLISHED',
        ScheduleRun.published == True
    ).order_by(ScheduleRun.published_at.desc()).limit(1)
    schedule_run_result = await db.execute(schedule_run_stmt)
    schedule_run = schedule_run_result.scalar_one_or_none()
    if not schedule_run:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No published schedule found for your department"
        )
    academic_year = schedule_run.academic_year

    # Resolve resident_id by core_user_id + academic_year (same person can have multiple resident rows after rollover)
    resident_stmt = select(Resident.id).filter(
        Resident.core_user_id == user_id,
        Resident.tenant_id == tenant_id,
        Resident.department_id == department_id,
        Resident.academic_year == academic_year,
        Resident.status == 'Active'
    )
    resident_result = await db.execute(resident_stmt)
    resident_row = resident_result.scalar_one_or_none()
    if not resident_row:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Resident not found or inactive for this academic year"
        )
    resident_id = int(resident_row)

    schedule_data = await get_resident_schedule(db, resident_id, tenant_id, department_id)
    
    if not schedule_data:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No published schedule found for your department, or you are not an active resident"
        )
    
    return ResidentScheduleResponse(**schedule_data)


@router.post("/validate", response_model=ScheduleValidateResponse)
async def validate_schedule_endpoint(
    request: ScheduleValidateRequest,
    db: AsyncSession = Depends(get_async_db),
    rbac_context: RBACContext = Depends(require_scheduling_role),
    sync_db: Session = Depends(get_db),  # Required for RBAC middleware (uses sync DB)
    department_id: int = Depends(get_department_id_from_header)  # Get from header
):
    """
    Validate a schedule against all active department rules.
    
    Permissions: CHIEF_RESIDENT, PROGRAM_DIRECTOR, PLATFORM_ADMIN
    
    Headers:
    - X-Department-Id: Department ID (required)
    
    Request body:
    - schedule_id: str
    
    Returns:
    - Validation results with violations
    """
    # Get tenant_id from RBAC context
    tenant_id = rbac_context.user.tenant_id
    
    if not tenant_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Missing tenant_id in user context"
        )
    
    # Convert to integers
    tenant_id = int(tenant_id)
    schedule_id = int(request.schedule_id)
    
    try:
        result = await validate_schedule(db, schedule_id, tenant_id, department_id)
        return ScheduleValidateResponse(**result)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Validation failed: {str(e)}"
        )


@router.post("/publish", response_model=SchedulePublishResponse)
async def publish_schedule_endpoint(
    request: SchedulePublishRequest,
    db: AsyncSession = Depends(get_async_db),
    rbac_context: RBACContext = Depends(require_scheduling_role),
    sync_db: Session = Depends(get_db),  # Required for RBAC middleware (uses sync DB)
    department_id: int = Depends(get_department_id_from_header)  # Get from header
):
    """
    Publish a schedule (mark as active/published).
    
    Permissions: CHIEF_RESIDENT, PROGRAM_DIRECTOR, PLATFORM_ADMIN
    
    Headers:
    - X-Department-Id: Department ID (required)
    
    Request body:
    - schedule_id: str
    
    Returns:
    - Published schedule information
    """
    # Get tenant_id and user_id from RBAC context
    tenant_id = rbac_context.user.tenant_id
    user_id = rbac_context.user.user_id
    
    if not tenant_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Missing tenant_id in user context"
        )
    
    # Convert to integers
    tenant_id = int(tenant_id)
    user_id = int(user_id) if user_id else None
    schedule_id = int(request.schedule_id)
    
    try:
        result = await publish_schedule(db, schedule_id, tenant_id, department_id, user_id)
        return SchedulePublishResponse(**result)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Publish failed: {str(e)}"
        )


@router.post("/rollback/{schedule_id}", response_model=ScheduleRollbackResponse)
async def rollback_schedule_endpoint(
    schedule_id: int,
    db: AsyncSession = Depends(get_async_db),
    rbac_context: RBACContext = Depends(require_scheduling_role),
    sync_db: Session = Depends(get_db),  # Required for RBAC middleware (uses sync DB)
    department_id: int = Depends(get_department_id_from_header)  # Get from header
):
    """
    Rollback to a previous schedule version.
    
    Permissions: CHIEF_RESIDENT, PROGRAM_DIRECTOR, PLATFORM_ADMIN
    
    Headers:
    - X-Department-Id: Department ID (required)
    
    This will unpublish the current schedule and restore the specified schedule.
    """
    # Get tenant_id and user_id from RBAC context
    tenant_id = rbac_context.user.tenant_id
    user_id = rbac_context.user.user_id
    
    if not tenant_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Missing tenant_id in user context"
        )
    
    # Convert to integers
    tenant_id = int(tenant_id)
    user_id = int(user_id) if user_id else None
    schedule_id = int(schedule_id)
    
    try:
        result = await rollback_schedule(db, schedule_id, tenant_id, department_id, user_id)
        return ScheduleRollbackResponse(**result)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Rollback failed: {str(e)}"
        )


@router.post("/clone", response_model=ScheduleCloneResponse)
async def clone_schedule_endpoint(
    request: ScheduleCloneRequest,
    db: AsyncSession = Depends(get_async_db),
    rbac_context: RBACContext = Depends(require_scheduling_role),
    sync_db: Session = Depends(get_db),  # Required for RBAC middleware (uses sync DB)
    department_id: int = Depends(get_department_id_from_header)  # Get from header
):
    """
    Clone a schedule from source to target department or academic year.
    
    Permissions: CHIEF_RESIDENT, PROGRAM_DIRECTOR, PLATFORM_ADMIN
    
    Headers:
    - X-Department-Id: Department ID (required)
    
    Request body:
    - source_schedule_id: str (required)
    - target_department_id: str (optional, if cloning to different dept)
    - academic_year: str (optional, if cloning to different year)
    - start_block: int (optional)
    - end_block: int (optional)
    
    Returns:
    - New schedule ID and clone information
    """
    # Get tenant_id and user_id from RBAC context
    tenant_id = rbac_context.user.tenant_id
    user_id = rbac_context.user.user_id
    
    if not tenant_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Missing tenant_id in user context"
        )
    
    # Convert to integers
    tenant_id = int(tenant_id)
    user_id = int(user_id) if user_id else None
    source_schedule_id = int(request.source_schedule_id)
    target_department_id = int(request.target_department_id) if request.target_department_id else None
    
    try:
        result = await clone_schedule(
            db,
            source_schedule_id,
            tenant_id,
            department_id,  # Source department
            target_department_id,  # Target department (optional)
            request.academic_year,
            request.start_block,
            request.end_block,
            user_id
        )
        return ScheduleCloneResponse(**result)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Clone failed: {str(e)}"
        )


# ================================================================
# Rules Management APIs
# ================================================================

# @router.get("/rules", response_model=RuleListResponse)
# async def list_rules_endpoint(
#     active_only: bool = Query(False, description="Only return active rules"),
#     db: AsyncSession = Depends(get_async_db),
#     rbac_context: RBACContext = Depends(require_schedule_view_role),
#     sync_db: Session = Depends(get_db),
#     department_id: int = Depends(get_department_id_from_header)
# ):
#     """
#     List all rules for the department.
    
#     Permissions: CHIEF_RESIDENT, PROGRAM_DIRECTOR, TENANT_ADMIN, PLATFORM_ADMIN, VIEWER
    
#     Query parameters:
#     - active_only: Only return active rules (default: false)
#     """
#     tenant_id = rbac_context.user.tenant_id
#     if not tenant_id:
#         raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Missing tenant_id")
    
#     tenant_id = int(tenant_id)
    
#     try:
#         result = await list_rules(db, tenant_id, department_id, active_only)
#         return RuleListResponse(**result)
#     except Exception as e:
#         raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))


@router.put("/rules/{rule_id}", response_model=RuleResponse)
async def update_rule_endpoint(
    rule_id: int,
    request: RuleUpdateRequest,
    db: AsyncSession = Depends(get_async_db),
    rbac_context: RBACContext = Depends(require_scheduling_role),
    sync_db: Session = Depends(get_db),
    department_id: int = Depends(get_department_id_from_header)
):
    """
    Update rule parameters, description, or severity.
    
    Permissions: CHIEF_RESIDENT, PROGRAM_DIRECTOR, PLATFORM_ADMIN
    """
    tenant_id = rbac_context.user.tenant_id
    if not tenant_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Missing tenant_id")
    
    tenant_id = int(tenant_id)
    
    try:
        result = await update_rule_parameters(
            db, tenant_id, department_id, rule_id,
            request.parameters, request.description, request.severity
        )
        return RuleResponse(**result)
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))


@router.patch("/rules/{rule_id}/toggle", response_model=RuleToggleResponse)
async def toggle_rule_endpoint(
    rule_id: int,
    request: RuleToggleRequest,
    db: AsyncSession = Depends(get_async_db),
    rbac_context: RBACContext = Depends(require_scheduling_role),
    sync_db: Session = Depends(get_db),
    department_id: int = Depends(get_department_id_from_header)
):
    """
    Enable or disable a rule.
    
    Permissions: CHIEF_RESIDENT, PROGRAM_DIRECTOR, PLATFORM_ADMIN
    """
    tenant_id = rbac_context.user.tenant_id
    if not tenant_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Missing tenant_id")
    
    tenant_id = int(tenant_id)
    
    try:
        result = await toggle_rule(db, tenant_id, department_id, rule_id, request.active)
        return RuleToggleResponse(**result)
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))


# ================================================================
# Violations Management APIs
# ================================================================

@router.get("/violations/all", response_model=ViolationListResponse)
async def list_violations_endpoint(
    schedule_run_id: Optional[int] = None,
    resolved: Optional[bool] = None,
    severity: Optional[str] = None,
    limit: int = 100,
    offset: int = 0,
    db: AsyncSession = Depends(get_async_db),
    rbac_context: RBACContext = Depends(require_schedule_view_role),
    sync_db: Session = Depends(get_db),
    department_id: int = Depends(get_department_id_from_header)
):
    """
    List violations with optional filters.
    
    Permissions: CHIEF_RESIDENT, PROGRAM_DIRECTOR, TENANT_ADMIN, PLATFORM_ADMIN, VIEWER
    
    Query parameters:
    - schedule_run_id: Filter by schedule run (optional)
    - resolved: Filter by resolved status (optional)
    - severity: Filter by severity (Critical, Major, Minor) (optional)
    - limit: Maximum results (default: 100)
    - offset: Skip results (default: 0)
    """
    tenant_id = rbac_context.user.tenant_id
    if not tenant_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Missing tenant_id")
    
    tenant_id = int(tenant_id)
    
    try:
        result = await list_violations(
            db, tenant_id, department_id, schedule_run_id, resolved, severity, limit, offset
        )
        return ViolationListResponse(**result)
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))


@router.get("/violations/resident/{resident_id}", response_model=ViolationsByResidentResponse)
async def get_violations_by_resident_endpoint(
    resident_id: int,
    resolved: Optional[bool] = None,
    severity: Optional[str] = None,
    limit: int = 100,
    offset: int = 0,
    db: AsyncSession = Depends(get_async_db),
    rbac_context: RBACContext = Depends(require_schedule_view_role),
    sync_db: Session = Depends(get_db),
    department_id: int = Depends(get_department_id_from_header)
):
    """
    Get violations for a specific resident.
    
    Permissions: CHIEF_RESIDENT, PROGRAM_DIRECTOR, TENANT_ADMIN, PLATFORM_ADMIN, VIEWER
    
    Query parameters:
    - resolved: Filter by resolved status (optional)
    - severity: Filter by severity (Critical, Major, Minor) (optional)
    - limit: Maximum results (default: 100)
    - offset: Skip results (default: 0)
    """
    tenant_id = rbac_context.user.tenant_id
    if not tenant_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Missing tenant_id")
    
    tenant_id = int(tenant_id)
    
    try:
        result = await get_violations_by_resident(
            db, tenant_id, department_id, resident_id, resolved, severity, limit, offset
        )
        return ViolationsByResidentResponse(**result)
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))


@router.get("/violations/block/{block_id}", response_model=ViolationsByBlockResponse)
async def get_violations_by_block_endpoint(
    block_id: int,
    resolved: Optional[bool] = None,
    severity: Optional[str] = None,
    limit: int = 100,
    offset: int = 0,
    db: AsyncSession = Depends(get_async_db),
    rbac_context: RBACContext = Depends(require_schedule_view_role),
    sync_db: Session = Depends(get_db),
    department_id: int = Depends(get_department_id_from_header)
):
    """
    Get violations for a specific block.
    
    Permissions: CHIEF_RESIDENT, PROGRAM_DIRECTOR, TENANT_ADMIN, PLATFORM_ADMIN, VIEWER
    
    Query parameters:
    - resolved: Filter by resolved status (optional)
    - severity: Filter by severity (Critical, Major, Minor) (optional)
    - limit: Maximum results (default: 100)
    - offset: Skip results (default: 0)
    """
    tenant_id = rbac_context.user.tenant_id
    if not tenant_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Missing tenant_id")
    
    tenant_id = int(tenant_id)
    
    try:
        result = await get_violations_by_block(
            db, tenant_id, department_id, block_id, resolved, severity, limit, offset
        )
        return ViolationsByBlockResponse(**result)
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))


@router.get("/violations/{violation_id}", response_model=ViolationDetailResponse)
async def get_violation_details_endpoint(
    violation_id: int,
    db: AsyncSession = Depends(get_async_db),
    rbac_context: RBACContext = Depends(require_schedule_view_role),
    sync_db: Session = Depends(get_db),
    department_id: int = Depends(get_department_id_from_header)
):
    """
    Get violation details by ID.
    
    Permissions: CHIEF_RESIDENT, PROGRAM_DIRECTOR, TENANT_ADMIN, PLATFORM_ADMIN, VIEWER
    """
    tenant_id = rbac_context.user.tenant_id
    if not tenant_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Missing tenant_id")
    
    tenant_id = int(tenant_id)
    
    try:
        result = await get_violation_details(db, tenant_id, department_id, violation_id)
        if not result:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Violation {violation_id} not found")
        return ViolationDetailResponse(**result)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))


@router.patch("/violations/{violation_id}/resolve", response_model=ViolationResolveResponse)
async def resolve_violation_endpoint(
    violation_id: int,
    request: ViolationResolveRequest,
    db: AsyncSession = Depends(get_async_db),
    rbac_context: RBACContext = Depends(require_scheduling_role),
    sync_db: Session = Depends(get_db),
    department_id: int = Depends(get_department_id_from_header)
):
    """
    Mark a violation as resolved or unresolved.
    
    Permissions: CHIEF_RESIDENT, PROGRAM_DIRECTOR, PLATFORM_ADMIN
    """
    tenant_id = rbac_context.user.tenant_id
    if not tenant_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Missing tenant_id")
    
    tenant_id = int(tenant_id)
    
    try:
        result = await resolve_violation(db, tenant_id, department_id, violation_id, request.resolved)
        return ViolationResolveResponse(**result)
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))


# ================================================================
# Conflicts Management APIs
# ================================================================

@router.get("/conflicts", response_model=ConflictListResponse)
async def fetch_conflicts_endpoint(
    schedule_run_id: Optional[int] = None,
    db: AsyncSession = Depends(get_async_db),
    rbac_context: RBACContext = Depends(require_schedule_view_role),
    sync_db: Session = Depends(get_db),
    department_id: int = Depends(get_department_id_from_header)
):
    """
    Fetch all conflicts in assignments.
    
    Permissions: CHIEF_RESIDENT, PROGRAM_DIRECTOR, TENANT_ADMIN, PLATFORM_ADMIN, VIEWER
    
    Query parameters:
    - schedule_run_id: Filter by schedule run (optional)
    """
    tenant_id = rbac_context.user.tenant_id
    if not tenant_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Missing tenant_id")
    
    tenant_id = int(tenant_id)
    
    try:
        result = await fetch_conflicts(db, tenant_id, department_id, schedule_run_id)
        return ConflictListResponse(**result)
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))


@router.post("/conflicts/auto-resolve", response_model=AutoResolveConflictsResponse)
async def auto_resolve_conflicts_endpoint(
    request: AutoResolveConflictsRequest,
    db: AsyncSession = Depends(get_async_db),
    rbac_context: RBACContext = Depends(require_scheduling_role),
    sync_db: Session = Depends(get_db),
    department_id: int = Depends(get_department_id_from_header)
):
    """
    Auto-resolve conflicts by removing elective assignments when conflicts exist.
    
    Permissions: CHIEF_RESIDENT, PROGRAM_DIRECTOR, PLATFORM_ADMIN
    """
    tenant_id = rbac_context.user.tenant_id
    if not tenant_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Missing tenant_id")
    
    tenant_id = int(tenant_id)
    
    try:
        result = await auto_resolve_conflicts(
            db, tenant_id, department_id, request.schedule_run_id, request.conflict_types
        )
        return AutoResolveConflictsResponse(**result)
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))


# ================================================================
# Elective/Rotation APIs
# ================================================================

@router.get("/rotations/{rotation_id}/eligibility", response_model=PGYEligibilityResponse)
async def validate_pgy_eligibility_endpoint(
    rotation_id: int,
    pgy_level: int,
    db: AsyncSession = Depends(get_async_db),
    rbac_context: RBACContext = Depends(require_schedule_view_role),
    sync_db: Session = Depends(get_db),
    department_id: int = Depends(get_department_id_from_header)
):
    """
    Validate if a PGY level is eligible for a rotation.
    
    Permissions: CHIEF_RESIDENT, PROGRAM_DIRECTOR, TENANT_ADMIN, PLATFORM_ADMIN, VIEWER
    
    Query parameters:
    - pgy_level: PGY level to check (1-7)
    """
    tenant_id = rbac_context.user.tenant_id
    if not tenant_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Missing tenant_id")
    
    tenant_id = int(tenant_id)
    
    try:
        result = await validate_pgy_eligibility(db, tenant_id, department_id, rotation_id, pgy_level)
        return PGYEligibilityResponse(**result)
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))


@router.get("/electives/rules", response_model=ElectiveRulesSummaryResponse)
async def get_elective_rules_summary_endpoint(
    db: AsyncSession = Depends(get_async_db),
    rbac_context: RBACContext = Depends(require_schedule_view_role),
    sync_db: Session = Depends(get_db),
    department_id: int = Depends(get_department_id_from_header)
):
    """
    Get summary of elective-related rules.
    
    Permissions: CHIEF_RESIDENT, PROGRAM_DIRECTOR, TENANT_ADMIN, PLATFORM_ADMIN, VIEWER
    """
    tenant_id = rbac_context.user.tenant_id
    if not tenant_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Missing tenant_id")
    
    tenant_id = int(tenant_id)
    
    try:
        result = await get_elective_rules_summary(db, tenant_id, department_id)
        return ElectiveRulesSummaryResponse(**result)
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))


@router.post("/electives/validate", response_model=ElectiveValidationResponse)
async def validate_elective_assignment_endpoint(
    request: ElectiveValidationRequest,
    db: AsyncSession = Depends(get_async_db),
    rbac_context: RBACContext = Depends(require_scheduling_role),
    sync_db: Session = Depends(get_db),
    department_id: int = Depends(get_department_id_from_header)
):
    """
    Validate if an elective assignment is valid.
    
    Permissions: CHIEF_RESIDENT, PROGRAM_DIRECTOR, PLATFORM_ADMIN
    """
    tenant_id = rbac_context.user.tenant_id
    if not tenant_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Missing tenant_id")
    
    tenant_id = int(tenant_id)
    
    try:
        result = await validate_elective_assignment(
            db, tenant_id, department_id,
            request.resident_id, request.rotation_id, request.block_id, request.pgy_level
        )
        return ElectiveValidationResponse(**result)
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))


# ================================================================
# Assignment Management APIs
# ================================================================

@router.get("/assignments", response_model=AssignmentListResponse)
async def list_assignments_endpoint(
    schedule_run_id: Optional[int] = None,
    resident_id: Optional[int] = None,
    block_id: Optional[int] = None,
    rotation_id: Optional[int] = None,
    status: Optional[str] = None,
    skip: int = 0,
    limit: int = 100,
    db: AsyncSession = Depends(get_async_db),
    rbac_context: RBACContext = Depends(require_schedule_view_role),
    sync_db: Session = Depends(get_db),
    department_id: int = Depends(get_department_id_from_header)
):
    """
    List assignments with optional filters.
    
    Permissions: CHIEF_RESIDENT, PROGRAM_DIRECTOR, TENANT_ADMIN, PLATFORM_ADMIN, VIEWER
    
    Query parameters:
    - schedule_run_id: Filter by schedule run (optional)
    - resident_id: Filter by resident (optional)
    - block_id: Filter by block (optional)
    - rotation_id: Filter by rotation (optional)
    - status: Filter by status (optional)
    - skip: Skip results (default: 0)
    - limit: Maximum results (default: 100)
    """
    tenant_id = rbac_context.user.tenant_id
    if not tenant_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Missing tenant_id")
    
    tenant_id = int(tenant_id)
    
    try:
        result = await list_assignments(
            db, tenant_id, department_id,
            schedule_run_id=schedule_run_id,
            resident_id=resident_id,
            block_id=block_id,
            rotation_id=rotation_id,
            status=status,
            limit=limit,
            offset=skip
        )
        return AssignmentListResponse(**result)
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))


@router.post("/assignments", response_model=AssignmentResponse, status_code=status.HTTP_201_CREATED)
async def create_assignment_endpoint(
    request: AssignmentCreateRequest,
    db: AsyncSession = Depends(get_async_db),
    rbac_context: RBACContext = Depends(require_scheduling_role),
    sync_db: Session = Depends(get_db),
    department_id: int = Depends(get_department_id_from_header)
):
    """
    Create a manual assignment (override/adjustment).
    
    This API is used for:
    - Manual overrides to auto-generated schedules
    - Adding assignments not in the original schedule
    - Manual adjustments
    
    Permissions: CHIEF_RESIDENT, PROGRAM_DIRECTOR, PLATFORM_ADMIN
    """
    tenant_id = rbac_context.user.tenant_id
    if not tenant_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Missing tenant_id")
    
    tenant_id = int(tenant_id)
    user_id = rbac_context.user.user_id if hasattr(rbac_context.user, 'user_id') else None
    
    try:
        result = await create_assignment(
            db, tenant_id, department_id,
            request.model_dump(), user_id
        )
        return AssignmentResponse(**result)
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.put("/assignments/{assignment_id}", response_model=AssignmentResponse)
async def update_assignment_endpoint(
    assignment_id: int,
    request: AssignmentUpdateRequest,
    db: AsyncSession = Depends(get_async_db),
    rbac_context: RBACContext = Depends(require_scheduling_role),
    sync_db: Session = Depends(get_db),
    department_id: int = Depends(get_department_id_from_header)
):
    """
    Update an assignment.
    
    Permissions: CHIEF_RESIDENT, PROGRAM_DIRECTOR, PLATFORM_ADMIN
    """
    tenant_id = rbac_context.user.tenant_id
    if not tenant_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Missing tenant_id")
    
    tenant_id = int(tenant_id)
    
    try:
        result = await update_assignment(
            db, tenant_id, department_id, assignment_id,
            request.model_dump(exclude_unset=True)
        )
        if not result:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Assignment {assignment_id} not found")
        return AssignmentResponse(**result)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.delete("/assignments/{assignment_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_assignment_endpoint(
    assignment_id: int,
    db: AsyncSession = Depends(get_async_db),
    rbac_context: RBACContext = Depends(require_scheduling_role),
    sync_db: Session = Depends(get_db),
    department_id: int = Depends(get_department_id_from_header)
):
    """
    Delete an assignment.
    
    Permissions: CHIEF_RESIDENT, PROGRAM_DIRECTOR, PLATFORM_ADMIN
    """
    tenant_id = rbac_context.user.tenant_id
    if not tenant_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Missing tenant_id")
    
    tenant_id = int(tenant_id)
    
    try:
        deleted = await delete_assignment(db, tenant_id, department_id, assignment_id)
        if not deleted:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Assignment {assignment_id} not found")
        return None
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))


@router.get("/assignments/block/{block_id}", response_model=AssignmentListResponse)
async def get_assignments_by_block_endpoint(
    block_id: int,
    schedule_run_id: Optional[int] = None,
    skip: int = 0,
    limit: int = 100,
    db: AsyncSession = Depends(get_async_db),
    rbac_context: RBACContext = Depends(require_schedule_view_role),
    sync_db: Session = Depends(get_db),
    department_id: int = Depends(get_department_id_from_header)
):
    """
    Get assignments for a specific block.
    
    Permissions: CHIEF_RESIDENT, PROGRAM_DIRECTOR, TENANT_ADMIN, PLATFORM_ADMIN, VIEWER
    
    Query parameters:
    - schedule_run_id: Filter by schedule run (optional)
    - skip: Skip results (default: 0)
    - limit: Maximum results (default: 100)
    """
    tenant_id = rbac_context.user.tenant_id
    if not tenant_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Missing tenant_id")
    
    tenant_id = int(tenant_id)
    
    try:
        result = await get_assignments_by_block(
            db, tenant_id, department_id, block_id,
            schedule_run_id=schedule_run_id,
            limit=limit,
            offset=skip
        )
        return AssignmentListResponse(**result)
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))


@router.get("/assignments/resident/{resident_id}/block/{block_id}", response_model=AssignmentResponse)
async def get_resident_block_assignment_endpoint(
    resident_id: int,
    block_id: int,
    schedule_run_id: Optional[int] = None,
    db: AsyncSession = Depends(get_async_db),
    rbac_context: RBACContext = Depends(require_schedule_view_role),
    sync_db: Session = Depends(get_db),
    department_id: int = Depends(get_department_id_from_header)
):
    """
    Get assignment for a specific resident in a specific block.
    
    Permissions: CHIEF_RESIDENT, PROGRAM_DIRECTOR, TENANT_ADMIN, PLATFORM_ADMIN, VIEWER
    
    Query parameters:
    - schedule_run_id: Filter by schedule run (optional)
    """
    tenant_id = rbac_context.user.tenant_id
    if not tenant_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Missing tenant_id")
    
    tenant_id = int(tenant_id)
    
    try:
        result = await get_resident_block_assignment(
            db, tenant_id, department_id, resident_id, block_id,
            schedule_run_id=schedule_run_id
        )
        if not result:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Assignment not found for resident {resident_id} in block {block_id}"
            )
        return AssignmentResponse(**result)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))


@router.post("/assignments/bulk-update", response_model=BulkUpdateAssignmentsResponse)
async def bulk_update_assignments_endpoint(
    request: BulkUpdateAssignmentsRequest,
    db: AsyncSession = Depends(get_async_db),
    rbac_context: RBACContext = Depends(require_scheduling_role),
    sync_db: Session = Depends(get_db),
    department_id: int = Depends(get_department_id_from_header)
):
    """
    Bulk update multiple assignments.
    
    Permissions: CHIEF_RESIDENT, PROGRAM_DIRECTOR, PLATFORM_ADMIN
    """
    tenant_id = rbac_context.user.tenant_id
    if not tenant_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Missing tenant_id")
    
    tenant_id = int(tenant_id)
    
    try:
        assignments_list = [item.model_dump() for item in request.assignments]
        result = await bulk_update_assignments(
            db, tenant_id, department_id, assignments_list
        )
        return BulkUpdateAssignmentsResponse(**result)
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.get("/assignments/{assignment_id}", response_model=AssignmentResponse)
async def get_assignment_details_endpoint(
    assignment_id: int,
    db: AsyncSession = Depends(get_async_db),
    rbac_context: RBACContext = Depends(require_schedule_view_role),
    sync_db: Session = Depends(get_db),
    department_id: int = Depends(get_department_id_from_header)
):
    """
    Get assignment details by ID.
    
    Permissions: CHIEF_RESIDENT, PROGRAM_DIRECTOR, TENANT_ADMIN, PLATFORM_ADMIN, VIEWER
    """
    tenant_id = rbac_context.user.tenant_id
    if not tenant_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Missing tenant_id")
    
    tenant_id = int(tenant_id)
    
    try:
        result = await get_assignment_details(db, tenant_id, department_id, assignment_id)
        if not result:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Assignment {assignment_id} not found")
        return AssignmentResponse(**result)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))


@router.post("/documents/create", response_model=SchedulerDocumentCreateResponse, status_code=status.HTTP_201_CREATED)
async def create_scheduler_document_endpoint(
    request: SchedulerDocumentCreateRequest,
    db: AsyncSession = Depends(get_async_db),
    rbac_context: RBACContext = Depends(require_scheduling_role),
    sync_db: Session = Depends(get_db),
    department_id: int = Depends(get_department_id_from_header)
):
    """
    Create and store a new scheduler guide document.
    
    This endpoint generates a comprehensive PDF guide and stores it in the database with versioning.
    The document covers:
    - Overview of the cohort-based scheduler
    - The 6+2 scheduling model
    - Cohort system and block types
    - Rotation management
    - Rules and constraints
    - Schedule generation process
    - API usage
    - Best practices
    - Troubleshooting
    
    Permissions: CHIEF_RESIDENT, PROGRAM_DIRECTOR, PLATFORM_ADMIN
    
    Returns:
        Document ID and version information
    """
    tenant_id = rbac_context.user.tenant_id
    if not tenant_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Missing tenant_id")
    
    tenant_id = int(tenant_id)
    
    # Get user name from context
    user_name = rbac_context.user.username or rbac_context.user.email or "System"
    
    try:
        result = await generate_scheduler_guide_pdf(
            db=db,
            tenant_id=tenant_id,
            department_id=department_id,
            user_id=rbac_context.user.user_id,
            generated_by_name=user_name,
            version=request.version,
            description=request.description,
            store_in_db=True
        )
        
        if not result.get("success") or not result.get("document_id"):
            raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to create document")
        
        return SchedulerDocumentCreateResponse(
            success=True,
            document_id=result["document_id"],
            message=f"Scheduler guide document version {result['version']} created successfully",
            version=result["version"]
        )
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"Failed to create scheduler document: {str(e)}")


@router.get("/documents/list", response_model=SchedulerDocumentListResponse)
async def list_scheduler_documents_endpoint(
    db: AsyncSession = Depends(get_async_db),
    rbac_context: RBACContext = Depends(require_schedule_view_role),
    sync_db: Session = Depends(get_db),
    department_id: int = Depends(get_department_id_from_header),
    document_type: Optional[str] = Query(None, description="Filter by document type (e.g., 'SCHEDULER_GUIDE')")
):
    """
    List all scheduler documents for the department.
    
    Permissions: CHIEF_RESIDENT, PROGRAM_DIRECTOR, TENANT_ADMIN, PLATFORM_ADMIN, VIEWER
    
    Returns:
        List of documents (without base64 content for performance)
    """
    tenant_id = rbac_context.user.tenant_id
    if not tenant_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Missing tenant_id")
    
    tenant_id = int(tenant_id)
    
    try:
        documents = await list_scheduler_documents(
            db=db,
            tenant_id=tenant_id,
            department_id=department_id,
            document_type=document_type
        )
        
        return SchedulerDocumentListResponse(
            success=True,
            documents=[SchedulerDocumentItem(**doc) for doc in documents],
            total=len(documents)
        )
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"Failed to list documents: {str(e)}")


@router.get("/documents/get/{document_id}", response_model=SchedulerDocumentResponse)
async def get_scheduler_document_endpoint(
    document_id: int,
    db: AsyncSession = Depends(get_async_db),
    rbac_context: RBACContext = Depends(require_schedule_view_role),
    sync_db: Session = Depends(get_db),
    department_id: int = Depends(get_department_id_from_header)
):
    """
    Get a single scheduler document with PDF content.
    
    Permissions: CHIEF_RESIDENT, PROGRAM_DIRECTOR, TENANT_ADMIN, PLATFORM_ADMIN, VIEWER
    
    Returns:
        Document details with base64 encoded PDF content
    """
    tenant_id = rbac_context.user.tenant_id
    if not tenant_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Missing tenant_id")
    
    tenant_id = int(tenant_id)
    
    try:
        document = await get_scheduler_document(
            db=db,
            tenant_id=tenant_id,
            department_id=department_id,
            document_id=document_id
        )
        
        if not document:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Document {document_id} not found")
        
        return SchedulerDocumentResponse(
            success=True,
            **document
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"Failed to get document: {str(e)}")

