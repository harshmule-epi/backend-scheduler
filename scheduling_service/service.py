"""
Scheduling Service
Business logic for schedule generation and management.
Uses SQLAlchemy ORM for all database operations.
Uses tenant-specific schemas (tenant_1, tenant_2, etc.) for data isolation.
"""

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update, delete, and_, or_, text, insert
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import selectinload
from typing import Dict, Any, List, Optional
from datetime import datetime, timezone
import json

# Timezone helper for EST/EDT (America/New_York)
try:
    from zoneinfo import ZoneInfo
    EST_TIMEZONE = ZoneInfo("America/New_York")
except ImportError:
    # Fallback for Python < 3.9
    try:
        import pytz
        EST_TIMEZONE = pytz.timezone("America/New_York")
    except ImportError:
        # If neither is available, use UTC offset (EST is UTC-5, EDT is UTC-4)
        # This is a fallback and won't handle DST automatically
        from datetime import timedelta
        EST_TIMEZONE = timezone(timedelta(hours=-5))  # EST offset (doesn't handle DST)


def get_est_time() -> datetime:
    """
    Get current time in EST/EDT (America/New_York timezone).
    Automatically handles daylight saving time (EST/EDT).
    Returns naive datetime (without timezone info) for database storage.
    """
    utc_now = datetime.utcnow()
    
    # Convert UTC to EST/EDT
    if hasattr(EST_TIMEZONE, 'localize'):
        # pytz timezone
        est_time = EST_TIMEZONE.fromutc(utc_now.replace(tzinfo=None))
        # Return naive datetime (remove timezone info for database storage)
        return est_time.replace(tzinfo=None)
    else:
        # zoneinfo or timezone offset
        utc_time = utc_now.replace(tzinfo=timezone.utc)
        est_time = utc_time.astimezone(EST_TIMEZONE)
        # Return naive datetime (remove timezone info for database storage)
        return est_time.replace(tzinfo=None)

from models import (
    ScheduleRun, Assignment, Resident, Rotation, Block, Rule, Violation,
    Tenant, Department, SchedulerDocument
)
from sqlalchemy import func
from .engine.main_engine import MultiTenantSchedulerEngine
from .schemas import (
    ScheduleGenerateRequest, ScheduleGenerateResponse, ScheduleRunStatus,
    ScheduleValidateRequest, ScheduleValidateResponse,
    SchedulePublishRequest, SchedulePublishResponse,
    ScheduleRollbackRequest, ScheduleRollbackResponse,
    ScheduleCloneRequest, ScheduleCloneResponse
)
from .rules.rule_engine import TenantRuleEngine
from .engine.context_manager import TenantSchedulingContext
from .utils.schema import get_tenant_schema_name, set_tenant_schema_context


def calculate_success_rate(total_assignments: Optional[int], total_violations: Optional[int]) -> Optional[float]:
    """
    Calculate success/accuracy rate percentage.
    
    Formula: ((total_assignments - total_violations) / total_assignments) * 100
    
    Args:
        total_assignments: Total number of assignments
        total_violations: Total number of violations
        
    Returns:
        Success rate as percentage (0-100), or None if total_assignments is 0 or None
    """
    if total_assignments is None or total_violations is None:
        return None
    
    if total_assignments == 0:
        return None
    
    # Calculate success rate: (valid assignments / total assignments) * 100
    valid_assignments = total_assignments - total_violations
    success_rate = (valid_assignments / total_assignments) * 100
    
    # Round to 2 decimal places
    return round(success_rate, 2)


async def create_schedule_run(
    db: AsyncSession,
    tenant_id: int,
    department_id: int,
    request: ScheduleGenerateRequest,
    user_id: int
) -> int:
    """
    Create a new schedule run record using ORM in tenant schema.
    
    Returns: run_id (Integer)
    """
    # Set tenant schema context
    await set_tenant_schema_context(db, tenant_id)
    
    # Merge request configuration with weights
    config = request.configuration or {}
    if request.preferences_weight is not None:
        config['preferences_weight'] = request.preferences_weight
    if request.fairness_weight is not None:
        config['fairness_weight'] = request.fairness_weight
    
    schedule_run = ScheduleRun(
        tenant_id=int(tenant_id),
        department_id=int(department_id),
        academic_year=request.academic_year,
        start_block=request.start_block,
        end_block=request.end_block,
        status='INITIATED',
        algorithm_version='v2.1.0',
        configuration=config,
        created_by=int(user_id) if user_id else None,
        created_at=get_est_time()
    )
    
    try:
        db.add(schedule_run)
        # Flush to get the ID (populates the id attribute)
        await db.flush()
        # After flush, the ID is populated - no need for refresh
        run_id = schedule_run.id
        
        # Ensure schema context is still set before commit
        await set_tenant_schema_context(db, tenant_id)
        await db.commit()
        
        return run_id
    except Exception as e:
        await db.rollback()
        raise Exception(f"Failed to create schedule run: {str(e)}")


async def generate_schedule(
    db: AsyncSession,
    tenant_id: int,
    department_id: int,
    request: ScheduleGenerateRequest,
    user_id: int
) -> Dict[str, Any]:
    """
    Create a schedule run and return immediately.
    Actual scheduling execution happens in background.
    
    Process:
    1. Create schedule_run record with status='INITIATED'
    2. Return run_id immediately (scheduling runs in background)
    
    Returns:
        Dict with run_id and status='INITIATED'
    """
    
    # Step 1: Create run record
    run_id = await create_schedule_run(db, tenant_id, department_id, request, user_id)
    
    # Return immediately - actual execution happens in background
    return {
        'run_id': str(run_id),
        'status': 'INITIATED',
        'message': 'Schedule generation initiated. Check status endpoint for progress.'
    }


# NOTE: Background scheduling execution has been moved to worker.py
# This uses ProcessPoolExecutor to run scheduling in a separate process,
# preventing CPU-bound solver operations from blocking the FastAPI event loop.
# See backend/scheduling_service/worker.py for the implementation.


async def get_schedule_run_status(
    db: AsyncSession,
    run_id: int,
    tenant_id: int,
    department_id: int
) -> Optional[Dict[str, Any]]:
    """
    Get status of a schedule generation run using ORM from tenant schema.
    """
    # Set tenant schema context
    await set_tenant_schema_context(db, tenant_id)
    
    stmt = select(ScheduleRun).filter(
        ScheduleRun.id == int(run_id),
        ScheduleRun.tenant_id == int(tenant_id),
        ScheduleRun.department_id == int(department_id)
    )
    
    result = await db.execute(stmt)
    schedule_run = result.scalar_one_or_none()
    
    if not schedule_run:
        return None
    
    return {
        'run_id': str(schedule_run.id),
        'status': schedule_run.status,
        'academic_year': schedule_run.academic_year,
        'start_block': schedule_run.start_block,
        'end_block': schedule_run.end_block,
        'execution_time_seconds': schedule_run.execution_time_seconds,
        'fairness_score': float(schedule_run.fairness_score) if schedule_run.fairness_score else None,
        'total_assignments': schedule_run.total_assignments,
        'total_violations': schedule_run.total_violations,
        'critical_violations': schedule_run.critical_violations,
        'success_rate': calculate_success_rate(schedule_run.total_assignments, schedule_run.total_violations),
        'created_at': schedule_run.created_at.isoformat() if schedule_run.created_at else None,
        'completed_at': schedule_run.completed_at.isoformat() if schedule_run.completed_at else None,
        'error_message': schedule_run.error_message
    }


async def get_schedule_details(
    db: AsyncSession,
    schedule_id: int,
    tenant_id: int,
    department_id: int,
    include_assignments: bool = True,
    rotation_code: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    """
    Get detailed information about a specific schedule using ORM from tenant schema.
    Returns data in cohort-wise, block-aligned format for UI display.
    """
    # Set tenant schema context
    await set_tenant_schema_context(db, tenant_id)
    
    stmt = select(ScheduleRun).filter(
        ScheduleRun.id == int(schedule_id),
        ScheduleRun.tenant_id == int(tenant_id),
        ScheduleRun.department_id == int(department_id)
    )
    
    result = await db.execute(stmt)
    schedule_run = result.scalar_one_or_none()
    
    if not schedule_run:
        return None
    
    # Get blocks for the schedule range (start_block to end_block), ordered by block_number
    blocks_stmt = select(Block).filter(
        Block.academic_year == schedule_run.academic_year,
        Block.tenant_id == int(tenant_id),
        Block.department_id == int(department_id)
    )
    
    # Filter by start_block and end_block from schedule_run
    if schedule_run.start_block is not None:
        blocks_stmt = blocks_stmt.filter(Block.block_number >= schedule_run.start_block)
    if schedule_run.end_block is not None:
        blocks_stmt = blocks_stmt.filter(Block.block_number <= schedule_run.end_block)
    
    blocks_stmt = blocks_stmt.order_by(Block.block_number)
    
    blocks_result = await db.execute(blocks_stmt)
    blocks = blocks_result.scalars().all()
    
    # Get all residents for the department, ordered by cohort and name
    # Filter by academic_year from schedule
    residents_stmt = select(Resident).filter(
        Resident.tenant_id == int(tenant_id),
        Resident.department_id == int(department_id),
        Resident.status == 'Active'
    )
    # Filter by academic_year from schedule if available
    if schedule_run and schedule_run.academic_year:
        residents_stmt = residents_stmt.filter(Resident.academic_year == schedule_run.academic_year)
    residents_stmt = residents_stmt.order_by(Resident.cohort, Resident.pgy_level, Resident.last_name, Resident.first_name)
    
    residents_result = await db.execute(residents_stmt)
    residents = residents_result.scalars().all()
    
    # Get all assignments for this schedule
    assignments_dict = {}
    if include_assignments:
        assignments_stmt = select(Assignment, Rotation).join(
            Rotation, Assignment.rotation_id == Rotation.id
        ).filter(
            Assignment.schedule_run_id == int(schedule_id),
            Assignment.tenant_id == int(tenant_id),
            Assignment.department_id == int(department_id)
        )
        
        # Optional rotation filter (rotation-wise view)
        if rotation_code:
            assignments_stmt = assignments_stmt.filter(
                Rotation.code == rotation_code.upper()
            )
        
        assignments_result = await db.execute(assignments_stmt)
        assignments_rows = assignments_result.all()
        
        # Create a dictionary: (resident_id, block_id) -> assignment
        for assignment, rotation in assignments_rows:
            key = (assignment.resident_id, assignment.block_id)
            assignments_dict[key] = {
                'assignment_id': assignment.id,
                'rotation_id': rotation.id,
                'rotation_code': rotation.code,
                'rotation_name': rotation.name,
                'status': assignment.status,
                'source': assignment.source
            }
    
    # Create block info list
    blocks_list = [
        {
            'block_id': block.id,
            'block_number': block.block_number,
            'start_date': block.start_date.isoformat() if block.start_date else None,
            'end_date': block.end_date.isoformat() if block.end_date else None,
            'academic_year': block.academic_year,
            'is_active': block.is_active
        }
        for block in blocks
    ]
    
    # Group residents by cohort
    cohorts_dict = {}
    for resident in residents:
        cohort = resident.cohort or 'U'  # 'U' for unassigned cohort
        if cohort not in cohorts_dict:
            cohorts_dict[cohort] = []
        
        # Create assignments dictionary for this resident (block_number -> assignment)
        resident_assignments = {}
        for block in blocks:
            key = (resident.id, block.id)
            assignment = assignments_dict.get(key)
            if assignment:
                resident_assignments[str(block.block_number)] = {
                    'assignment_id': assignment['assignment_id'],
                    'rotation_id': assignment['rotation_id'],
                    'rotation_code': assignment['rotation_code'],
                    'rotation_name': assignment['rotation_name'],
                    'status': assignment['status'],
                    'source': assignment['source']
                }
            else:
                resident_assignments[str(block.block_number)] = None
        
        cohorts_dict[cohort].append({
            'resident_id': resident.id,
            'first_name': resident.first_name,
            'last_name': resident.last_name,
            'email': resident.email,
            'pgy_level': resident.pgy_level,
            'cohort': resident.cohort,
            'track': resident.track,
            'assignments': resident_assignments
        })
    
    # Convert cohorts_dict to list, sorted by cohort
    cohorts_list = [
        {
            'cohort': cohort,
            'residents': sorted(residents_list, key=lambda r: (r['pgy_level'], r['last_name'], r['first_name']))
        }
        for cohort, residents_list in sorted(cohorts_dict.items())
    ]
    
    schedule_data = {
        'schedule_id': str(schedule_run.id),
        'run_id': str(schedule_run.id),
        'academic_year': schedule_run.academic_year,
        'start_block': schedule_run.start_block,
        'end_block': schedule_run.end_block,
        'status': schedule_run.status,
        'total_assignments': schedule_run.total_assignments,
        'total_violations': schedule_run.total_violations,
        'critical_violations': schedule_run.critical_violations,
        'success_rate': calculate_success_rate(schedule_run.total_assignments, schedule_run.total_violations),
        'fairness_score': float(schedule_run.fairness_score) if schedule_run.fairness_score else None,
        'published': schedule_run.published,
        'published_at': schedule_run.published_at.isoformat() if schedule_run.published_at else None,
        'created_at': schedule_run.created_at.isoformat() if schedule_run.created_at else None,
        'blocks': blocks_list,
        'cohorts': cohorts_list
    }
    
    return schedule_data


async def get_resident_schedule(
    db: AsyncSession,
    resident_id: int,
    tenant_id: int,
    department_id: int
) -> Optional[Dict[str, Any]]:
    """
    Get schedule details for a specific resident.
    Returns the published schedule with only that resident's assignments across all blocks.
    
    Args:
        db: Database session
        resident_id: ID of the resident (from logged-in user)
        tenant_id: Tenant ID
        department_id: Department ID
        
    Returns:
        Dictionary containing schedule details with resident's assignments, or None if no published schedule found
    """
    # Set tenant schema context
    await set_tenant_schema_context(db, tenant_id)
    
    # Get the published schedule for this department
    stmt = select(ScheduleRun).filter(
        ScheduleRun.tenant_id == int(tenant_id),
        ScheduleRun.department_id == int(department_id),
        ScheduleRun.status == 'PUBLISHED',
        ScheduleRun.published == True
    ).order_by(ScheduleRun.published_at.desc())
    
    result = await db.execute(stmt)
    schedule_run = result.scalar_one_or_none()
    
    if not schedule_run:
        return None
    
    # Get the resident to verify they exist and get their info
    resident_stmt = select(Resident).filter(
        Resident.id == int(resident_id),
        Resident.tenant_id == int(tenant_id),
        Resident.department_id == int(department_id),
        Resident.status == 'Active'
    )
    
    resident_result = await db.execute(resident_stmt)
    resident = resident_result.scalar_one_or_none()
    
    if not resident:
        return None
    
    # Get blocks for the schedule range (start_block to end_block), ordered by block_number
    blocks_stmt = select(Block).filter(
        Block.academic_year == schedule_run.academic_year,
        Block.tenant_id == int(tenant_id),
        Block.department_id == int(department_id)
    )
    
    # Filter by start_block and end_block from schedule_run
    if schedule_run.start_block is not None:
        blocks_stmt = blocks_stmt.filter(Block.block_number >= schedule_run.start_block)
    if schedule_run.end_block is not None:
        blocks_stmt = blocks_stmt.filter(Block.block_number <= schedule_run.end_block)
    
    blocks_stmt = blocks_stmt.order_by(Block.block_number)
    
    blocks_result = await db.execute(blocks_stmt)
    blocks = blocks_result.scalars().all()
    
    # Get all assignments for this resident in this schedule
    assignments_stmt = select(Assignment, Rotation).join(
        Rotation, Assignment.rotation_id == Rotation.id
    ).filter(
        Assignment.schedule_run_id == int(schedule_run.id),
        Assignment.tenant_id == int(tenant_id),
        Assignment.department_id == int(department_id),
        Assignment.resident_id == int(resident_id)
    )
    
    assignments_result = await db.execute(assignments_stmt)
    assignments_rows = assignments_result.all()
    
    # Create a dictionary: block_id -> assignment
    assignments_dict = {}
    for assignment, rotation in assignments_rows:
        assignments_dict[assignment.block_id] = {
            'assignment_id': assignment.id,
            'rotation_id': rotation.id,
            'rotation_code': rotation.code,
            'rotation_name': rotation.name,
            'status': assignment.status,
            'source': assignment.source
        }
    
    # Create block info list
    blocks_list = [
        {
            'block_id': block.id,
            'block_number': block.block_number,
            'start_date': block.start_date.isoformat() if block.start_date else None,
            'end_date': block.end_date.isoformat() if block.end_date else None,
            'academic_year': block.academic_year,
            'is_active': block.is_active
        }
        for block in blocks
    ]
    
    # Create assignments dictionary for this resident (block_number -> assignment)
    resident_assignments = {}
    for block in blocks:
        assignment = assignments_dict.get(block.id)
        if assignment:
            resident_assignments[str(block.block_number)] = {
                'assignment_id': assignment['assignment_id'],
                'rotation_id': assignment['rotation_id'],
                'rotation_code': assignment['rotation_code'],
                'rotation_name': assignment['rotation_name'],
                'status': assignment['status'],
                'source': assignment['source']
            }
        else:
            resident_assignments[str(block.block_number)] = None
    
    # Build resident schedule data
    schedule_data = {
        'schedule_id': str(schedule_run.id),
        'run_id': str(schedule_run.id),
        'academic_year': schedule_run.academic_year,
        'start_block': schedule_run.start_block,
        'end_block': schedule_run.end_block,
        'status': schedule_run.status,
        'published': schedule_run.published,
        'published_at': schedule_run.published_at.isoformat() if schedule_run.published_at else None,
        'created_at': schedule_run.created_at.isoformat() if schedule_run.created_at else None,
        'resident': {
            'resident_id': resident.id,
            'first_name': resident.first_name,
            'last_name': resident.last_name,
            'email': resident.email,
            'pgy_level': resident.pgy_level,
            'cohort': resident.cohort,
            'track': resident.track
        },
        'blocks': blocks_list,
        'assignments': resident_assignments
    }
    
    return schedule_data


async def validate_schedule(
    db: AsyncSession,
    schedule_id: int,
    tenant_id: int,
    department_id: int
) -> Dict[str, Any]:
    """
    Validate a schedule against all active rules using ORM from tenant schema.
    """
    # Set tenant schema context
    await set_tenant_schema_context(db, tenant_id)
    
    # Get schedule run info - using filter pattern
    stmt = select(ScheduleRun).filter(
        ScheduleRun.id == int(schedule_id),
        ScheduleRun.tenant_id == int(tenant_id),
        ScheduleRun.department_id == int(department_id)
    )
    
    result = await db.execute(stmt)
    schedule_run = result.scalar_one_or_none()
    
    if not schedule_run:
        raise Exception(f"Schedule {schedule_id} not found")
    
    # Get assignments - using filter pattern similar to examples
    assignments_stmt = select(Assignment).filter(
        Assignment.schedule_run_id == int(schedule_id),
        Assignment.tenant_id == int(tenant_id),
        Assignment.department_id == int(department_id)
    )
    
    result = await db.execute(assignments_stmt)
    assignments = result.scalars().all()
    
    assignments_list = [
        {
            'assignment_id': int(a.id),
            'resident_id': int(a.resident_id),
            'rotation_id': int(a.rotation_id),
            'block_id': int(a.block_id)
        }
        for a in assignments
    ]
    
    # Load residents, rotations, blocks for validation - using filter pattern
    residents_stmt = select(Resident).filter(
        Resident.tenant_id == int(tenant_id),
        Resident.department_id == int(department_id),
        Resident.status == 'Active'
    ).order_by(Resident.last_name, Resident.first_name)
    
    rotations_stmt = select(Rotation).filter(
        Rotation.tenant_id == int(tenant_id),
        Rotation.department_id == int(department_id),
        Rotation.status == 'Active'
    ).order_by(Rotation.code)
    
    blocks_stmt = select(Block).filter(
        Block.academic_year == schedule_run.academic_year,
        Block.tenant_id == int(tenant_id),
        Block.department_id == int(department_id)
    ).order_by(Block.block_number)
    
    residents_result = await db.execute(residents_stmt)
    rotations_result = await db.execute(rotations_stmt)
    blocks_result = await db.execute(blocks_stmt)
    
    residents = residents_result.scalars().all()
    rotations = rotations_result.scalars().all()
    blocks = blocks_result.scalars().all()
    
    # Convert to dicts for rule engine - keep keys as resident_id, rotation_id, etc. for compatibility
    residents_list = [
        {
            'resident_id': int(r.id),
            'first_name': r.first_name,
            'last_name': r.last_name,
            'email': r.email,
            'pgy_level': r.pgy_level,
            'cohort': r.cohort,
            'track': r.track,
            'status': r.status
        }
        for r in residents
    ]
    
    rotations_list = [
        {
            'rotation_id': int(rot.id),
            'code': rot.code,
            'name': rot.name,
            'min_capacity': rot.min_capacity,
            'max_capacity': rot.max_capacity,
            'duration_weeks': rot.duration_weeks,
            'is_elective': rot.is_elective,
            'eligible_pgy': rot.eligible_pgy,
            'requires_weekend_coverage': rot.requires_weekend_coverage,
            'exclusive_rule': rot.exclusive_rule,
            'rules': rot.rules,
            'status': rot.status,
            'duty_hours_per_week': rot.duty_hours_per_week
        }
        for rot in rotations
    ]
    
    blocks_list = [
        {
            'block_id': int(b.id),
            'academic_year': b.academic_year,
            'block_number': b.block_number,
            'start_date': b.start_date.isoformat() if b.start_date else None,
            'end_date': b.end_date.isoformat() if b.end_date else None
        }
        for b in blocks
    ]
    
    # Initialize context and rule engine
    # Convert to strings for RLS compatibility (context expects strings)
    context = TenantSchedulingContext(str(schedule_id), str(tenant_id), str(department_id), db)
    await context.initialize()
    
    rule_engine = TenantRuleEngine(context, residents_list, rotations_list, blocks_list)
    validation_result = await rule_engine.validate_schedule(assignments_list)
    
    return {
        'schedule_id': str(schedule_id),  # Convert to string for response schema
        'valid': validation_result['summary']['total_violations'] == 0,
        'total_violations': validation_result['summary']['total_violations'],
        'critical_violations': validation_result['summary']['critical_violations'],
        'major_violations': validation_result['summary']['major_violations'],
        'minor_violations': validation_result['summary']['minor_violations'],
        'violations': validation_result['violations'],
        'message': f"Validation complete: {validation_result['summary']['total_violations']} violations found"
    }


async def publish_schedule(
    db: AsyncSession,
    schedule_id: int,
    tenant_id: int,
    department_id: int,
    user_id: int
) -> Dict[str, Any]:
    """
    Publish a schedule (mark as active/published) using ORM from tenant schema.
    """
    # Set tenant schema context
    await set_tenant_schema_context(db, tenant_id)
    
    # First, unpublish any existing published schedules for this department - using filter pattern
    unpublish_stmt = update(ScheduleRun).filter(
        ScheduleRun.tenant_id == int(tenant_id),
        ScheduleRun.department_id == int(department_id),
        ScheduleRun.status == 'PUBLISHED'
    ).values(
        status='ARCHIVED',
        published=False
    )
    
    await db.execute(unpublish_stmt)
    
    # Publish the new schedule - using filter pattern
    publish_stmt = update(ScheduleRun).filter(
        ScheduleRun.id == int(schedule_id),
        ScheduleRun.tenant_id == int(tenant_id),
        ScheduleRun.department_id == int(department_id),
        ScheduleRun.status == 'COMPLETED'
    ).values(
        status='PUBLISHED',
        published=True,
        published_at=datetime.utcnow(),
        published_by=int(user_id) if user_id else None
    )
    
    result = await db.execute(publish_stmt)
    await db.commit()
    
    if result.rowcount == 0:
        raise Exception(f"Schedule {schedule_id} not found or not in COMPLETED status")
    
    return {
        'schedule_id': str(schedule_id),
        'published': True,
        'published_at': datetime.utcnow().isoformat(),
        'message': f"Schedule {schedule_id} published successfully"
    }


async def rollback_schedule(
    db: AsyncSession,
    schedule_id: int,
    tenant_id: int,
    department_id: int,
    user_id: int
) -> Dict[str, Any]:
    """
    Rollback to a previous schedule version using ORM from tenant schema.
    This will unpublish current schedule and restore the specified schedule.
    """
    # Set tenant schema context
    await set_tenant_schema_context(db, tenant_id)
    
    # Get the schedule to rollback to - using filter pattern
    stmt = select(ScheduleRun).filter(
        ScheduleRun.id == int(schedule_id),
        ScheduleRun.tenant_id == int(tenant_id),
        ScheduleRun.department_id == int(department_id)
    )
    
    result = await db.execute(stmt)
    schedule_run = result.scalar_one_or_none()
    
    if not schedule_run:
        raise Exception(f"Schedule {schedule_id} not found")
    
    if schedule_run.status != 'COMPLETED':
        raise Exception(f"Can only rollback to COMPLETED schedules. Current status: {schedule_run.status}")
    
    # Unpublish current published schedule - using filter pattern
    unpublish_stmt = update(ScheduleRun).filter(
        ScheduleRun.tenant_id == int(tenant_id),
        ScheduleRun.department_id == int(department_id),
        ScheduleRun.status == 'PUBLISHED'
    ).values(
        status='COMPLETED',
        published=False
    )
    
    await db.execute(unpublish_stmt)
    
    # Publish the rollback schedule - using filter pattern
    publish_stmt = update(ScheduleRun).filter(
        ScheduleRun.id == int(schedule_id),
        ScheduleRun.tenant_id == int(tenant_id),
        ScheduleRun.department_id == int(department_id)
    ).values(
        status='PUBLISHED',
        published=True,
        published_at=datetime.utcnow(),
        published_by=int(user_id) if user_id else None
    )
    
    await db.execute(publish_stmt)
    await db.commit()
    
    return {
        'schedule_id': str(schedule_id),
        'rolled_back': True,
        'message': f"Rolled back to schedule {schedule_id}",
        'previous_schedule_id': None  # Could track this if needed
    }


async def clone_schedule(
    db: AsyncSession,
    source_schedule_id: int,
    tenant_id: int,
    source_department_id: int,
    target_department_id: Optional[int],
    academic_year: Optional[str],
    start_block: Optional[int],
    end_block: Optional[int],
    user_id: int
) -> Dict[str, Any]:
    """
    Clone a schedule from source to target department or academic year using ORM from tenant schema.
    """
    # Set tenant schema context
    await set_tenant_schema_context(db, tenant_id)
    
    # Get source schedule - using filter pattern
    stmt = select(ScheduleRun).filter(
        ScheduleRun.id == int(source_schedule_id),
        ScheduleRun.tenant_id == int(tenant_id)
    )
    
    result = await db.execute(stmt)
    source_schedule = result.scalar_one_or_none()
    
    if not source_schedule:
        raise Exception(f"Source schedule {source_schedule_id} not found")
    
    # Use target values or source values
    target_dept = int(target_department_id) if target_department_id else int(source_department_id)
    target_academic_year = academic_year or source_schedule.academic_year
    target_start_block = start_block or source_schedule.start_block
    target_end_block = end_block or source_schedule.end_block
    
    # Get source assignments - using filter pattern
    assignments_stmt = select(Assignment).filter(
        Assignment.schedule_run_id == int(source_schedule_id),
        Assignment.tenant_id == int(tenant_id),
        Assignment.department_id == int(source_department_id)
    )
    
    result = await db.execute(assignments_stmt)
    source_assignments = result.scalars().all()
    
    if not source_assignments:
        raise Exception(f"No assignments found in source schedule {source_schedule_id}")
    
    # Create new schedule run
    new_schedule_run = ScheduleRun(
        tenant_id=int(tenant_id),
        department_id=target_dept,
        academic_year=target_academic_year,
        start_block=target_start_block,
        end_block=target_end_block,
        status='COMPLETED',
        algorithm_version='v2.1.0',
        configuration=source_schedule.configuration or {},
        created_by=int(user_id) if user_id else None,
        created_at=datetime.utcnow()
    )
    
    db.add(new_schedule_run)
    await db.flush()  # Get the new ID
    
    # Clone assignments
    new_assignments = []
    for assignment in source_assignments:
        new_assignment = Assignment(
            tenant_id=int(tenant_id),
            department_id=target_dept,
            resident_id=assignment.resident_id,
            rotation_id=assignment.rotation_id,
            block_id=assignment.block_id,  # Would need mapping if different academic year
            schedule_run_id=new_schedule_run.id,
            status='Assigned',
            source='Cloned',
            fairness_score=0,
            validation_status=None,  # Will be updated after validation (NULL initially, then 'Pass', 'Warning', or 'Failed')
            created_at=datetime.utcnow()
        )
        new_assignments.append(new_assignment)
    
    db.add_all(new_assignments)
    await db.commit()
    
    return {
        'new_schedule_id': str(new_schedule_run.id),
        'source_schedule_id': str(source_schedule_id),
        'message': f"Schedule cloned successfully from {source_schedule_id} to {new_schedule_run.id}"
    }


# ================================================================
# Assignment Management APIs
# ================================================================

async def list_assignments(
    db: AsyncSession,
    tenant_id: int,
    department_id: int,
    schedule_run_id: Optional[int] = None,
    resident_id: Optional[int] = None,
    block_id: Optional[int] = None,
    rotation_id: Optional[int] = None,
    status: Optional[str] = None,
    limit: int = 100,
    offset: int = 0
) -> Dict[str, Any]:
    """List assignments with optional filters."""
    await set_tenant_schema_context(db, tenant_id)
    
    from models import Resident, Block, Rotation
    
    stmt = select(Assignment, Resident, Block, Rotation).join(
        Resident, Assignment.resident_id == Resident.id
    ).join(
        Block, Assignment.block_id == Block.id
    ).join(
        Rotation, Assignment.rotation_id == Rotation.id
    ).filter(
        Assignment.tenant_id == tenant_id,
        Assignment.department_id == department_id
    )
    
    if schedule_run_id is not None:
        stmt = stmt.filter(Assignment.schedule_run_id == schedule_run_id)
    if resident_id is not None:
        stmt = stmt.filter(Assignment.resident_id == resident_id)
    if block_id is not None:
        stmt = stmt.filter(Assignment.block_id == block_id)
    if rotation_id is not None:
        stmt = stmt.filter(Assignment.rotation_id == rotation_id)
    if status is not None:
        stmt = stmt.filter(Assignment.status == status)
    
    # Get total count
    count_stmt = select(func.count(Assignment.id)).filter(
        Assignment.tenant_id == tenant_id,
        Assignment.department_id == department_id
    )
    
    if schedule_run_id is not None:
        count_stmt = count_stmt.filter(Assignment.schedule_run_id == schedule_run_id)
    if resident_id is not None:
        count_stmt = count_stmt.filter(Assignment.resident_id == resident_id)
    if block_id is not None:
        count_stmt = count_stmt.filter(Assignment.block_id == block_id)
    if rotation_id is not None:
        count_stmt = count_stmt.filter(Assignment.rotation_id == rotation_id)
    if status is not None:
        count_stmt = count_stmt.filter(Assignment.status == status)
    
    total_result = await db.execute(count_stmt)
    total = total_result.scalar() or 0
    
    # Get paginated results
    stmt = stmt.order_by(Assignment.block_id, Assignment.resident_id).limit(limit).offset(offset)
    result = await db.execute(stmt)
    rows = result.all()
    
    assignments_list = []
    for assignment, resident, block, rotation in rows:
        assignments_list.append({
            'assignment_id': assignment.id,
            'schedule_run_id': assignment.schedule_run_id,
            'resident_id': resident.id,
            'resident_name': f"{resident.first_name} {resident.last_name}",
            'rotation_id': rotation.id,
            'rotation_code': rotation.code,
            'rotation_name': rotation.name,
            'block_id': block.id,
            'block_number': block.block_number,
            'academic_year': block.academic_year,
            'status': assignment.status,
            'source': assignment.source,
            'validation_status': assignment.validation_status,
            'created_at': assignment.created_at.isoformat() if assignment.created_at else None
        })
    
    return {
        'assignments': assignments_list,
        'total': total,
        'skip': offset,
        'limit': limit
    }


async def get_assignment_details(
    db: AsyncSession,
    tenant_id: int,
    department_id: int,
    assignment_id: int
) -> Optional[Dict[str, Any]]:
    """Get assignment details by ID."""
    await set_tenant_schema_context(db, tenant_id)
    
    from models import Resident, Block, Rotation
    
    stmt = select(Assignment, Resident, Block, Rotation).join(
        Resident, Assignment.resident_id == Resident.id
    ).join(
        Block, Assignment.block_id == Block.id
    ).join(
        Rotation, Assignment.rotation_id == Rotation.id
    ).filter(
        Assignment.id == assignment_id,
        Assignment.tenant_id == tenant_id,
        Assignment.department_id == department_id
    )
    
    result = await db.execute(stmt)
    row = result.first()
    
    if not row:
        return None
    
    assignment, resident, block, rotation = row
    
    return {
        'assignment_id': assignment.id,
        'schedule_run_id': assignment.schedule_run_id,
        'resident_id': resident.id,
        'resident_name': f"{resident.first_name} {resident.last_name}",
        'rotation_id': rotation.id,
        'rotation_code': rotation.code,
        'rotation_name': rotation.name,
        'block_id': block.id,
        'block_number': block.block_number,
        'academic_year': block.academic_year,
        'status': assignment.status,
        'source': assignment.source,
        'validation_status': assignment.validation_status,
        'created_at': assignment.created_at.isoformat() if assignment.created_at else None
    }


async def create_assignment(
    db: AsyncSession,
    tenant_id: int,
    department_id: int,
    request: Dict[str, Any],
    user_id: Optional[int] = None
) -> Dict[str, Any]:
    """
    Create a manual assignment (override/adjustment).
    
    This is used for:
    - Manual overrides to auto-generated schedules
    - Adding assignments not in the original schedule
    - Manual adjustments
    
    Validates:
    - Resident, rotation, and block exist and are active
    - No duplicate assignment for same resident+block in same schedule_run
    - Rotation is eligible for resident's PGY level
    """
    await set_tenant_schema_context(db, tenant_id)
    
    from models import Resident, Block, Rotation
    
    # Validate resident exists and is active
    resident_stmt = select(Resident).filter(
        Resident.id == request['resident_id'],
        Resident.tenant_id == tenant_id,
        Resident.department_id == department_id,
        Resident.status == 'Active'
    )
    resident_result = await db.execute(resident_stmt)
    resident = resident_result.scalar_one_or_none()
    
    if not resident:
        raise Exception(f"Resident {request['resident_id']} not found or not active")
    
    # Validate block exists
    block_stmt = select(Block).filter(
        Block.id == request['block_id'],
        Block.tenant_id == tenant_id,
        Block.department_id == department_id
    )
    block_result = await db.execute(block_stmt)
    block = block_result.scalar_one_or_none()
    
    if not block:
        raise Exception(f"Block {request['block_id']} not found")
    
    # Validate rotation exists and is active
    rotation_stmt = select(Rotation).filter(
        Rotation.id == request['rotation_id'],
        Rotation.tenant_id == tenant_id,
        Rotation.department_id == department_id,
        Rotation.status == 'Active'
    )
    rotation_result = await db.execute(rotation_stmt)
    rotation = rotation_result.scalar_one_or_none()
    
    if not rotation:
        raise Exception(f"Rotation {request['rotation_id']} not found or not active")
    
    # Check PGY eligibility if rotation has eligible_pgy
    if rotation.eligible_pgy and resident.pgy_level not in rotation.eligible_pgy:
        raise Exception(f"Rotation {rotation.code} is not eligible for PGY {resident.pgy_level}")
    
    # Check for duplicate assignment (same resident+block in same schedule_run)
    schedule_run_id = request.get('schedule_run_id')
    duplicate_stmt = select(Assignment).filter(
        Assignment.tenant_id == tenant_id,
        Assignment.department_id == department_id,
        Assignment.resident_id == request['resident_id'],
        Assignment.block_id == request['block_id']
    )
    
    if schedule_run_id:
        duplicate_stmt = duplicate_stmt.filter(Assignment.schedule_run_id == schedule_run_id)
    
    duplicate_result = await db.execute(duplicate_stmt)
    existing = duplicate_result.scalar_one_or_none()
    
    if existing:
        raise Exception(f"Assignment already exists for resident {request['resident_id']} in block {request['block_id']} for schedule run {schedule_run_id}")
    
    # Create assignment
    assignment = Assignment(
        tenant_id=tenant_id,
        department_id=department_id,
        schedule_run_id=schedule_run_id,
        resident_id=request['resident_id'],
        rotation_id=request['rotation_id'],
        block_id=request['block_id'],
        status=request.get('status', 'Assigned'),
        source=request.get('source', 'Manual'),
        fairness_score=None,
        validation_status=None,
        created_at=datetime.utcnow()
    )
    
    try:
        db.add(assignment)
        await db.commit()
        await db.refresh(assignment)
        
        return {
            'assignment_id': assignment.id,
            'schedule_run_id': assignment.schedule_run_id,
            'resident_id': resident.id,
            'resident_name': f"{resident.first_name} {resident.last_name}",
            'rotation_id': rotation.id,
            'rotation_code': rotation.code,
            'rotation_name': rotation.name,
            'block_id': block.id,
            'block_number': block.block_number,
            'academic_year': block.academic_year,
            'status': assignment.status,
            'source': assignment.source,
            'validation_status': assignment.validation_status,
            'created_at': assignment.created_at.isoformat() if assignment.created_at else None
        }
    except Exception as e:
        await db.rollback()
        raise Exception(f"Failed to create assignment: {str(e)}")


async def update_assignment(
    db: AsyncSession,
    tenant_id: int,
    department_id: int,
    assignment_id: int,
    request: Dict[str, Any]
) -> Optional[Dict[str, Any]]:
    """Update an assignment."""
    await set_tenant_schema_context(db, tenant_id)
    
    from models import Resident, Block, Rotation
    
    stmt = select(Assignment).filter(
        Assignment.id == assignment_id,
        Assignment.tenant_id == tenant_id,
        Assignment.department_id == department_id
    )
    
    result = await db.execute(stmt)
    assignment = result.scalar_one_or_none()
    
    if not assignment:
        return None
    
    # If rotation_id is being updated, validate the new rotation
    if 'rotation_id' in request and request['rotation_id'] is not None:
        rotation_stmt = select(Rotation).filter(
            Rotation.id == request['rotation_id'],
            Rotation.tenant_id == tenant_id,
            Rotation.department_id == department_id,
            Rotation.status == 'Active'
        )
        rotation_result = await db.execute(rotation_stmt)
        rotation = rotation_result.scalar_one_or_none()
        
        if not rotation:
            raise Exception(f"Rotation {request['rotation_id']} not found or not active")
        
        # Get resident to check PGY eligibility
        resident_stmt = select(Resident).filter(Resident.id == assignment.resident_id)
        resident_result = await db.execute(resident_stmt)
        resident = resident_result.scalar_one_or_none()
        
        if resident and rotation.eligible_pgy and resident.pgy_level not in rotation.eligible_pgy:
            raise Exception(f"Rotation {rotation.code} is not eligible for PGY {resident.pgy_level}")
        
        assignment.rotation_id = request['rotation_id']
    
    if 'status' in request and request['status'] is not None:
        assignment.status = request['status']
    
    if 'validation_status' in request and request['validation_status'] is not None:
        assignment.validation_status = request['validation_status']
    
    try:
        await db.commit()
        await db.refresh(assignment)
        
        # Get related data for response
        resident_stmt = select(Resident).filter(Resident.id == assignment.resident_id)
        block_stmt = select(Block).filter(Block.id == assignment.block_id)
        rotation_stmt = select(Rotation).filter(Rotation.id == assignment.rotation_id)
        
        resident_result = await db.execute(resident_stmt)
        block_result = await db.execute(block_stmt)
        rotation_result = await db.execute(rotation_stmt)
        
        resident = resident_result.scalar_one()
        block = block_result.scalar_one()
        rotation = rotation_result.scalar_one()
        
        return {
            'assignment_id': assignment.id,
            'schedule_run_id': assignment.schedule_run_id,
            'resident_id': resident.id,
            'resident_name': f"{resident.first_name} {resident.last_name}",
            'rotation_id': rotation.id,
            'rotation_code': rotation.code,
            'rotation_name': rotation.name,
            'block_id': block.id,
            'block_number': block.block_number,
            'academic_year': block.academic_year,
            'status': assignment.status,
            'source': assignment.source,
            'validation_status': assignment.validation_status,
            'created_at': assignment.created_at.isoformat() if assignment.created_at else None
        }
    except Exception as e:
        await db.rollback()
        raise Exception(f"Failed to update assignment: {str(e)}")


async def delete_assignment(
    db: AsyncSession,
    tenant_id: int,
    department_id: int,
    assignment_id: int
) -> bool:
    """Delete an assignment."""
    await set_tenant_schema_context(db, tenant_id)
    
    stmt = select(Assignment).filter(
        Assignment.id == assignment_id,
        Assignment.tenant_id == tenant_id,
        Assignment.department_id == department_id
    )
    
    result = await db.execute(stmt)
    assignment = result.scalar_one_or_none()
    
    if not assignment:
        return False
    
    try:
        delete_stmt = delete(Assignment).filter(Assignment.id == assignment_id)
        await db.execute(delete_stmt)
        await db.commit()
        return True
    except Exception as e:
        await db.rollback()
        raise Exception(f"Failed to delete assignment: {str(e)}")


async def get_assignments_by_block(
    db: AsyncSession,
    tenant_id: int,
    department_id: int,
    block_id: int,
    schedule_run_id: Optional[int] = None,
    limit: int = 100,
    offset: int = 0
) -> Dict[str, Any]:
    """Get assignments for a specific block."""
    return await list_assignments(
        db, tenant_id, department_id,
        schedule_run_id=schedule_run_id,
        block_id=block_id,
        limit=limit,
        offset=offset
    )


async def get_resident_block_assignment(
    db: AsyncSession,
    tenant_id: int,
    department_id: int,
    resident_id: int,
    block_id: int,
    schedule_run_id: Optional[int] = None
) -> Optional[Dict[str, Any]]:
    """Get assignment for a specific resident in a specific block."""
    await set_tenant_schema_context(db, tenant_id)
    
    from models import Resident, Block, Rotation
    
    stmt = select(Assignment, Resident, Block, Rotation).join(
        Resident, Assignment.resident_id == Resident.id
    ).join(
        Block, Assignment.block_id == Block.id
    ).join(
        Rotation, Assignment.rotation_id == Rotation.id
    ).filter(
        Assignment.tenant_id == tenant_id,
        Assignment.department_id == department_id,
        Assignment.resident_id == resident_id,
        Assignment.block_id == block_id
    )
    
    if schedule_run_id is not None:
        stmt = stmt.filter(Assignment.schedule_run_id == schedule_run_id)
    
    result = await db.execute(stmt)
    row = result.first()
    
    if not row:
        return None
    
    assignment, resident, block, rotation = row
    
    return {
        'assignment_id': assignment.id,
        'schedule_run_id': assignment.schedule_run_id,
        'resident_id': resident.id,
        'resident_name': f"{resident.first_name} {resident.last_name}",
        'rotation_id': rotation.id,
        'rotation_code': rotation.code,
        'rotation_name': rotation.name,
        'block_id': block.id,
        'block_number': block.block_number,
        'academic_year': block.academic_year,
        'status': assignment.status,
        'source': assignment.source,
        'validation_status': assignment.validation_status,
        'created_at': assignment.created_at.isoformat() if assignment.created_at else None
    }


async def bulk_update_assignments(
    db: AsyncSession,
    tenant_id: int,
    department_id: int,
    assignments: List[Dict[str, Any]]
) -> Dict[str, Any]:
    """Bulk update multiple assignments."""
    await set_tenant_schema_context(db, tenant_id)
    
    from models import Rotation, Resident
    
    updated = 0
    failed = 0
    errors = []
    
    for item in assignments:
        assignment_id = item.get('assignment_id')
        if not assignment_id:
            failed += 1
            errors.append({
                'assignment_id': None,
                'error': 'Missing assignment_id'
            })
            continue
        
        try:
            # Get assignment
            stmt = select(Assignment).filter(
                Assignment.id == assignment_id,
                Assignment.tenant_id == tenant_id,
                Assignment.department_id == department_id
            )
            result = await db.execute(stmt)
            assignment = result.scalar_one_or_none()
            
            if not assignment:
                failed += 1
                errors.append({
                    'assignment_id': assignment_id,
                    'error': f'Assignment {assignment_id} not found'
                })
                continue
            
            # Update fields
            if 'rotation_id' in item and item['rotation_id'] is not None:
                # Validate rotation
                rotation_stmt = select(Rotation).filter(
                    Rotation.id == item['rotation_id'],
                    Rotation.tenant_id == tenant_id,
                    Rotation.department_id == department_id,
                    Rotation.status == 'Active'
                )
                rotation_result = await db.execute(rotation_stmt)
                rotation = rotation_result.scalar_one_or_none()
                
                if not rotation:
                    failed += 1
                    errors.append({
                        'assignment_id': assignment_id,
                        'error': f'Rotation {item["rotation_id"]} not found or not active'
                    })
                    continue
                
                # Check PGY eligibility
                resident_stmt = select(Resident).filter(Resident.id == assignment.resident_id)
                resident_result = await db.execute(resident_stmt)
                resident = resident_result.scalar_one()
                
                if rotation.eligible_pgy and resident.pgy_level not in rotation.eligible_pgy:
                    failed += 1
                    errors.append({
                        'assignment_id': assignment_id,
                        'error': f'Rotation {rotation.code} is not eligible for PGY {resident.pgy_level}'
                    })
                    continue
                
                assignment.rotation_id = item['rotation_id']
            
            if 'status' in item and item['status'] is not None:
                assignment.status = item['status']
            
            if 'validation_status' in item and item['validation_status'] is not None:
                assignment.validation_status = item['validation_status']
            
            updated += 1
            
        except Exception as e:
            failed += 1
            errors.append({
                'assignment_id': assignment_id,
                'error': str(e)
            })
    
    try:
        await db.commit()
    except Exception as e:
        await db.rollback()
        raise Exception(f"Failed to bulk update assignments: {str(e)}")
    
    return {
        'total': len(assignments),
        'updated': updated,
        'failed': failed,
        'errors': errors
    }


# ================================================================
# Rules Management APIs
# ================================================================

async def get_rule(
    db: AsyncSession,
    tenant_id: int,
    department_id: int,
    rule_id: int
) -> Dict[str, Any]:
    """Get a single rule by ID."""
    await set_tenant_schema_context(db, tenant_id)
    
    stmt = select(Rule).filter(
        Rule.id == rule_id,
        Rule.tenant_id == tenant_id,
        Rule.department_id == department_id
    )
    
    result = await db.execute(stmt)
    rule = result.scalar_one_or_none()
    
    if not rule:
        raise Exception(f"Rule {rule_id} not found")
    
    return {
        'rule_id': rule.id,
        'rule_code': rule.rule_code,
        'rule_type': rule.rule_type,
        'description': rule.description,
        'severity': rule.severity,
        'parameters': rule.parameters or {},
        'active': rule.active,
        'created_at': rule.created_at.isoformat() if rule.created_at else None
    }


async def create_rule(
    db: AsyncSession,
    tenant_id: int,
    department_id: int,
    rule_code: str,
    rule_type: str,
    description: str,
    severity: Optional[str] = None,
    parameters: Optional[Dict[str, Any]] = None,
    active: bool = True
) -> Dict[str, Any]:
    """Create a new rule."""
    await set_tenant_schema_context(db, tenant_id)
    
    # Validate rule_type
    if rule_type not in ['Hard', 'Soft']:
        raise Exception(f"Invalid rule_type: {rule_type}. Must be 'Hard' or 'Soft'")
    
    # Validate severity if provided
    if severity and severity not in ['Critical', 'Major', 'Minor']:
        raise Exception(f"Invalid severity: {severity}. Must be 'Critical', 'Major', or 'Minor'")
    
    # Check if rule_code already exists
    existing_stmt = select(Rule).filter(
        Rule.rule_code == rule_code,
        Rule.tenant_id == tenant_id,
        Rule.department_id == department_id
    )
    existing_result = await db.execute(existing_stmt)
    existing_rule = existing_result.scalar_one_or_none()
    
    if existing_rule:
        raise Exception(f"Rule with code '{rule_code}' already exists")
    
    # Create new rule
    new_rule = Rule(
        tenant_id=tenant_id,
        department_id=department_id,
        rule_code=rule_code,
        rule_type=rule_type,
        description=description,
        severity=severity,
        parameters=parameters or {},
        active=active,
        created_at=datetime.utcnow()
    )
    
    db.add(new_rule)
    await db.commit()
    await db.refresh(new_rule)
    
    return {
        'rule_id': new_rule.id,
        'rule_code': new_rule.rule_code,
        'rule_type': new_rule.rule_type,
        'description': new_rule.description,
        'severity': new_rule.severity,
        'parameters': new_rule.parameters or {},
        'active': new_rule.active,
        'created_at': new_rule.created_at.isoformat() if new_rule.created_at else None
    }


async def list_rules(
    db: AsyncSession,
    tenant_id: int,
    department_id: int,
    active_only: bool = False,
    limit: int = 100,
    offset: int = 0
) -> Dict[str, Any]:
    """List rules for a department with pagination (limit/offset)."""
    await set_tenant_schema_context(db, tenant_id)

    filter_expr = and_(
        Rule.tenant_id == tenant_id,
        Rule.department_id == department_id
    )
    if active_only:
        filter_expr = and_(filter_expr, Rule.active == True)

    # Total count
    count_stmt = select(func.count()).select_from(Rule).filter(filter_expr)
    total_result = await db.execute(count_stmt)
    total = total_result.scalar() or 0

    # Paginated query
    stmt = select(Rule).filter(filter_expr).order_by(Rule.rule_code)
    stmt = stmt.offset(offset).limit(limit)

    result = await db.execute(stmt)
    rules = result.scalars().all()

    rules_list = [
        {
            'rule_id': rule.id,
            'rule_code': rule.rule_code,
            'rule_type': rule.rule_type,
            'description': rule.description,
            'severity': rule.severity,
            'parameters': rule.parameters or {},
            'active': rule.active,
            'created_at': rule.created_at.isoformat() if rule.created_at else None
        }
        for rule in rules
    ]

    return {
        'rules': rules_list,
        'total': total,
        'skip': offset,
        'limit': limit
    }


async def update_rule_parameters(
    db: AsyncSession,
    tenant_id: int,
    department_id: int,
    rule_id: int,
    parameters: Optional[Dict[str, Any]] = None,
    description: Optional[str] = None,
    severity: Optional[str] = None
) -> Dict[str, Any]:
    """Update rule parameters, description, or severity."""
    await set_tenant_schema_context(db, tenant_id)
    
    stmt = select(Rule).filter(
        Rule.id == rule_id,
        Rule.tenant_id == tenant_id,
        Rule.department_id == department_id
    )
    
    result = await db.execute(stmt)
    rule = result.scalar_one_or_none()
    
    if not rule:
        raise Exception(f"Rule {rule_id} not found")
    
    if parameters is not None:
        rule.parameters = parameters
    if description is not None:
        rule.description = description
    if severity is not None:
        if severity not in ['Critical', 'Major', 'Minor']:
            raise Exception(f"Invalid severity: {severity}. Must be Critical, Major, or Minor")
        rule.severity = severity
    
    await db.commit()
    await db.refresh(rule)
    
    return {
        'rule_id': rule.id,
        'rule_code': rule.rule_code,
        'rule_type': rule.rule_type,
        'description': rule.description,
        'severity': rule.severity,
        'parameters': rule.parameters or {},
        'active': rule.active,
        'created_at': rule.created_at.isoformat() if rule.created_at else None
    }


async def toggle_rule(
    db: AsyncSession,
    tenant_id: int,
    department_id: int,
    rule_id: int,
    active: bool
) -> Dict[str, Any]:
    """Enable or disable a rule."""
    await set_tenant_schema_context(db, tenant_id)
    
    stmt = select(Rule).filter(
        Rule.id == rule_id,
        Rule.tenant_id == tenant_id,
        Rule.department_id == department_id
    )
    
    result = await db.execute(stmt)
    rule = result.scalar_one_or_none()
    
    if not rule:
        raise Exception(f"Rule {rule_id} not found")
    
    rule.active = active
    await db.commit()
    await db.refresh(rule)
    
    return {
        'rule_id': rule.id,
        'rule_code': rule.rule_code,
        'active': rule.active,
        'message': f"Rule {rule.rule_code} {'enabled' if active else 'disabled'} successfully"
    }


# ================================================================
# Violations Management APIs
# ================================================================

async def list_violations(
    db: AsyncSession,
    tenant_id: int,
    department_id: int,
    schedule_run_id: Optional[int] = None,
    resolved: Optional[bool] = None,
    severity: Optional[str] = None,
    limit: int = 100,
    offset: int = 0
) -> Dict[str, Any]:
    """List violations with optional filters. If schedule_run_id not provided, uses published or latest completed schedule."""
    await set_tenant_schema_context(db, tenant_id)
    
    from models import Resident, Block
    
    # If schedule_run_id not provided, get published or latest completed schedule
    effective_schedule_run_id = schedule_run_id
    if effective_schedule_run_id is None:
        print(f"[LIST_VIOLATIONS] No schedule_run_id provided, using published or latest completed schedule")
        # Try to get published schedule first (check published flag, status can be PUBLISHED or COMPLETED)
        published_stmt = select(ScheduleRun).filter(
            ScheduleRun.tenant_id == tenant_id,
            ScheduleRun.department_id == department_id,
            ScheduleRun.published == True
        ).order_by(ScheduleRun.id.desc()).limit(1)
        
        published_result = await db.execute(published_stmt)
        published_schedule = published_result.scalars().first()
        
        if published_schedule:
            print(f"[LIST_VIOLATIONS] Using published schedule: {published_schedule.id}, status: {published_schedule.status}, published: {published_schedule.published}")
            effective_schedule_run_id = published_schedule.id
        else:
            # Fall back to latest completed schedule
            print(f"[LIST_VIOLATIONS] No published schedule found, looking for latest completed schedule")
            completed_stmt = select(ScheduleRun).filter(
                ScheduleRun.tenant_id == tenant_id,
                ScheduleRun.department_id == department_id,
                ScheduleRun.status == 'COMPLETED'
            ).order_by(ScheduleRun.id.desc()).limit(1)
            
            completed_result = await db.execute(completed_stmt)
            completed_schedule = completed_result.scalars().first()
            
            if completed_schedule:
                print(f"[LIST_VIOLATIONS] Using latest completed schedule: {completed_schedule.id}, status: {completed_schedule.status}")
                effective_schedule_run_id = completed_schedule.id
            else:
                print(f"[LIST_VIOLATIONS] No published or completed schedule found")

    print(f"[LIST_VIOLATIONS] Effective schedule_run_id: {effective_schedule_run_id}")
    
    if effective_schedule_run_id is None:
        print(f"[LIST_VIOLATIONS] No schedule found, returning empty list")
        return {
            'violations': [],
            'total': 0,
            'critical_count': 0,
            'major_count': 0,
            'minor_count': 0,
            'resolved_count': 0,
            'unresolved_count': 0
        }
    
    print(f"[LIST_VIOLATIONS] Querying violations for schedule_run_id: {effective_schedule_run_id}")
    print(f"[LIST_VIOLATIONS] Filters: resolved={resolved}, severity={severity}")
    
    # Check if violations exist for this schedule (without joins first)
    violation_check_stmt = select(func.count(Violation.id)).filter(
        Violation.tenant_id == tenant_id,
        Violation.department_id == department_id,
        Violation.schedule_run_id == effective_schedule_run_id
    )
    violation_check_result = await db.execute(violation_check_stmt)
    violation_count = violation_check_result.scalar() or 0
    print(f"[LIST_VIOLATIONS] Found {violation_count} total violations for schedule_run_id: {effective_schedule_run_id}")
    
    # Check violations by severity
    if violation_count > 0:
        severity_check_stmt = select(Violation.severity, func.count(Violation.id)).filter(
            Violation.tenant_id == tenant_id,
            Violation.department_id == department_id,
            Violation.schedule_run_id == effective_schedule_run_id
        ).group_by(Violation.severity)
        severity_result = await db.execute(severity_check_stmt)
        severity_counts = severity_result.all()
        print(f"[LIST_VIOLATIONS] Violations by severity: {dict(severity_counts)}")
    
    # Use outerjoin for Rule to avoid excluding violations if rule is missing
    stmt = select(Violation, Rule, Resident, Block).outerjoin(
        Rule, Violation.rule_id == Rule.id
    ).outerjoin(
        Resident, Violation.resident_id == Resident.id
    ).outerjoin(
        Block, Violation.block_id == Block.id
    ).filter(
        Violation.tenant_id == tenant_id,
        Violation.department_id == department_id,
        Violation.schedule_run_id == effective_schedule_run_id
    )
    
    if resolved is not None:
        stmt = stmt.filter(Violation.resolved == resolved)
    if severity is not None:
        stmt = stmt.filter(Violation.severity == severity)
    
    # Get total count (before pagination)
    count_stmt = select(func.count(Violation.id)).filter(
        Violation.tenant_id == tenant_id,
        Violation.department_id == department_id,
        Violation.schedule_run_id == effective_schedule_run_id
    )
    
    if resolved is not None:
        count_stmt = count_stmt.filter(Violation.resolved == resolved)
    if severity is not None:
        count_stmt = count_stmt.filter(Violation.severity == severity)
    
    total_result = await db.execute(count_stmt)
    total = total_result.scalar() or 0
    print(f"[LIST_VIOLATIONS] Total violations after filters: {total}")
    
    # Get paginated results
    stmt = stmt.order_by(Violation.created_at.desc()).limit(limit).offset(offset)
    result = await db.execute(stmt)
    rows = result.all()
    
    print(f"[LIST_VIOLATIONS] Retrieved {len(rows)} violation rows from database")  
    
    violations_list = []
    critical_count = 0
    major_count = 0
    minor_count = 0
    resolved_count = 0
    
    for violation, rule, resident, block in rows:
        print(f"[LIST_VIOLATIONS] Processing violation {violation.id}: severity={violation.severity}, rule_id={violation.rule_id}, resident_id={violation.resident_id}, block_id={violation.block_id}, schedule_run_id={violation.schedule_run_id}")
        if violation.severity == 'Critical':
            critical_count += 1
        elif violation.severity == 'Major':
            major_count += 1
        elif violation.severity == 'Minor':
            minor_count += 1
        else:
            print(f"[LIST_VIOLATIONS] WARNING: Unknown severity '{violation.severity}' for violation {violation.id}")
        
        if violation.resolved:
            resolved_count += 1
        
        violations_list.append({
            'violation_id': violation.id,
            'schedule_run_id': violation.schedule_run_id,
            'assignment_id': violation.assignment_id,
            'rule_id': violation.rule_id,
            'rule_code': rule.rule_code if rule else None,
            'resident_id': violation.resident_id,
            'resident_name': f"{resident.first_name} {resident.last_name}" if resident else None,
            'block_id': violation.block_id,
            'block_number': block.block_number if block else None,
            'message': violation.message,
            'severity': violation.severity,
            'resolved': violation.resolved,
            'created_at': violation.created_at.isoformat() if violation.created_at else None
        })
    
    return {
        'violations': violations_list,
        'total': total,
        'critical_count': critical_count,
        'major_count': major_count,
        'minor_count': minor_count,
        'resolved_count': resolved_count,
        'unresolved_count': total - resolved_count
    }


async def get_violation_details(
    db: AsyncSession,
    tenant_id: int,
    department_id: int,
    violation_id: int
) -> Optional[Dict[str, Any]]:
    """Get violation details by ID."""
    await set_tenant_schema_context(db, tenant_id)
    
    from models import Resident, Block, Rule
    
    stmt = select(Violation, Rule, Resident, Block).join(
        Rule, Violation.rule_id == Rule.id
    ).outerjoin(
        Resident, Violation.resident_id == Resident.id
    ).outerjoin(
        Block, Violation.block_id == Block.id
    ).filter(
        Violation.id == violation_id,
        Violation.tenant_id == tenant_id,
        Violation.department_id == department_id
    )
    
    result = await db.execute(stmt)
    row = result.first()
    
    if not row:
        return None
    
    violation, rule, resident, block = row
    
    return {
        'violation_id': violation.id,
        'schedule_run_id': violation.schedule_run_id,
        'assignment_id': violation.assignment_id,
        'rule_id': violation.rule_id,
        'rule_code': rule.rule_code if rule else None,
        'rule_type': rule.rule_type if rule else None,
        'rule_description': rule.description if rule else None,
        'resident_id': violation.resident_id,
        'resident_name': f"{resident.first_name} {resident.last_name}" if resident else None,
        'resident_email': resident.email if resident else None,
        'block_id': violation.block_id,
        'block_number': block.block_number if block else None,
        'academic_year': block.academic_year if block else None,
        'message': violation.message,
        'severity': violation.severity,
        'resolved': violation.resolved,
        'created_at': violation.created_at.isoformat() if violation.created_at else None
    }


async def get_violations_by_resident(
    db: AsyncSession,
    tenant_id: int,
    department_id: int,
    resident_id: int,
    resolved: Optional[bool] = None,
    severity: Optional[str] = None,
    limit: int = 100,
    offset: int = 0
) -> Dict[str, Any]:
    """Get violations for a specific resident."""
    await set_tenant_schema_context(db, tenant_id)
    
    from models import Resident, Block, Rule
    
    # First verify resident exists and get resident info
    resident_stmt = select(Resident).filter(
        Resident.id == resident_id,
        Resident.tenant_id == tenant_id,
        Resident.department_id == department_id
    )
    resident_result = await db.execute(resident_stmt)
    resident = resident_result.scalar_one_or_none()
    
    if not resident:
        # Return empty result if resident doesn't exist
        return {
            'resident_id': resident_id,
            'resident_name': None,
            'violations': [],
            'total': 0,
            'critical_count': 0,
            'major_count': 0,
            'minor_count': 0,
            'resolved_count': 0,
            'unresolved_count': 0
        }
    
    stmt = select(Violation, Rule, Resident, Block).join(
        Rule, Violation.rule_id == Rule.id
    ).outerjoin(
        Resident, Violation.resident_id == Resident.id
    ).outerjoin(
        Block, Violation.block_id == Block.id
    ).filter(
        Violation.tenant_id == tenant_id,
        Violation.department_id == department_id,
        Violation.resident_id == resident_id
    )
    
    if resolved is not None:
        stmt = stmt.filter(Violation.resolved == resolved)
    if severity is not None:
        stmt = stmt.filter(Violation.severity == severity)
    
    # Get total count
    count_stmt = select(func.count(Violation.id)).filter(
        Violation.tenant_id == tenant_id,
        Violation.department_id == department_id,
        Violation.resident_id == resident_id
    )
    
    if resolved is not None:
        count_stmt = count_stmt.filter(Violation.resolved == resolved)
    if severity is not None:
        count_stmt = count_stmt.filter(Violation.severity == severity)
    
    total_result = await db.execute(count_stmt)
    total = total_result.scalar() or 0
    
    # Get paginated results
    stmt = stmt.order_by(Violation.created_at.desc()).limit(limit).offset(offset)
    result = await db.execute(stmt)
    rows = result.all()
    
    violations_list = []
    critical_count = 0
    major_count = 0
    minor_count = 0
    resolved_count = 0
    
    for violation, rule, resident, block in rows:
        if violation.severity == 'Critical':
            critical_count += 1
        elif violation.severity == 'Major':
            major_count += 1
        elif violation.severity == 'Minor':
            minor_count += 1
        
        if violation.resolved:
            resolved_count += 1
        
        violations_list.append({
            'violation_id': violation.id,
            'schedule_run_id': violation.schedule_run_id,
            'assignment_id': violation.assignment_id,
            'rule_id': violation.rule_id,
            'rule_code': rule.rule_code if rule else None,
            'resident_id': violation.resident_id,
            'resident_name': f"{resident.first_name} {resident.last_name}" if resident else None,
            'block_id': violation.block_id,
            'block_number': block.block_number if block else None,
            'message': violation.message,
            'severity': violation.severity,
            'resolved': violation.resolved,
            'created_at': violation.created_at.isoformat() if violation.created_at else None
        })
    
    return {
        'resident_id': resident_id,
        'resident_name': f"{resident.first_name} {resident.last_name}",
        'violations': violations_list,
        'total': total,
        'critical_count': critical_count,
        'major_count': major_count,
        'minor_count': minor_count,
        'resolved_count': resolved_count,
        'unresolved_count': total - resolved_count
    }


async def get_violations_by_block(
    db: AsyncSession,
    tenant_id: int,
    department_id: int,
    block_id: int,
    resolved: Optional[bool] = None,
    severity: Optional[str] = None,
    limit: int = 100,
    offset: int = 0
) -> Dict[str, Any]:
    """Get violations for a specific block."""
    await set_tenant_schema_context(db, tenant_id)
    
    from models import Resident, Block, Rule
    
    # First verify block exists and get block info
    block_stmt = select(Block).filter(
        Block.id == block_id,
        Block.tenant_id == tenant_id,
        Block.department_id == department_id
    )
    block_result = await db.execute(block_stmt)
    block = block_result.scalar_one_or_none()
    
    if not block:
        # Return empty result if block doesn't exist
        return {
            'block_id': block_id,
            'block_number': None,
            'academic_year': None,
            'violations': [],
            'total': 0,
            'critical_count': 0,
            'major_count': 0,
            'minor_count': 0,
            'resolved_count': 0,
            'unresolved_count': 0
        }
    
    stmt = select(Violation, Rule, Resident, Block).join(
        Rule, Violation.rule_id == Rule.id
    ).outerjoin(
        Resident, Violation.resident_id == Resident.id
    ).outerjoin(
        Block, Violation.block_id == Block.id
    ).filter(
        Violation.tenant_id == tenant_id,
        Violation.department_id == department_id,
        Violation.block_id == block_id
    )
    
    if resolved is not None:
        stmt = stmt.filter(Violation.resolved == resolved)
    if severity is not None:
        stmt = stmt.filter(Violation.severity == severity)
    
    # Get total count
    count_stmt = select(func.count(Violation.id)).filter(
        Violation.tenant_id == tenant_id,
        Violation.department_id == department_id,
        Violation.block_id == block_id
    )
    
    if resolved is not None:
        count_stmt = count_stmt.filter(Violation.resolved == resolved)
    if severity is not None:
        count_stmt = count_stmt.filter(Violation.severity == severity)
    
    total_result = await db.execute(count_stmt)
    total = total_result.scalar() or 0
    
    # Get paginated results
    stmt = stmt.order_by(Violation.created_at.desc()).limit(limit).offset(offset)
    result = await db.execute(stmt)
    rows = result.all()
    
    violations_list = []
    critical_count = 0
    major_count = 0
    minor_count = 0
    resolved_count = 0
    
    for violation, rule, resident, block in rows:
        if violation.severity == 'Critical':
            critical_count += 1
        elif violation.severity == 'Major':
            major_count += 1
        elif violation.severity == 'Minor':
            minor_count += 1
        
        if violation.resolved:
            resolved_count += 1
        
        violations_list.append({
            'violation_id': violation.id,
            'schedule_run_id': violation.schedule_run_id,
            'assignment_id': violation.assignment_id,
            'rule_id': violation.rule_id,
            'rule_code': rule.rule_code if rule else None,
            'resident_id': violation.resident_id,
            'resident_name': f"{resident.first_name} {resident.last_name}" if resident else None,
            'block_id': violation.block_id,
            'block_number': block.block_number if block else None,
            'message': violation.message,
            'severity': violation.severity,
            'resolved': violation.resolved,
            'created_at': violation.created_at.isoformat() if violation.created_at else None
        })
    
    return {
        'block_id': block_id,
        'block_number': block.block_number,
        'academic_year': block.academic_year,
        'violations': violations_list,
        'total': total,
        'critical_count': critical_count,
        'major_count': major_count,
        'minor_count': minor_count,
        'resolved_count': resolved_count,
        'unresolved_count': total - resolved_count
    }


async def resolve_violation(
    db: AsyncSession,
    tenant_id: int,
    department_id: int,
    violation_id: int,
    resolved: bool
) -> Dict[str, Any]:
    """Mark a violation as resolved or unresolved."""
    await set_tenant_schema_context(db, tenant_id)
    
    stmt = select(Violation).filter(
        Violation.id == violation_id,
        Violation.tenant_id == tenant_id,
        Violation.department_id == department_id
    )
    
    result = await db.execute(stmt)
    violation = result.scalar_one_or_none()
    
    if not violation:
        raise Exception(f"Violation {violation_id} not found")
    
    violation.resolved = resolved
    await db.commit()
    await db.refresh(violation)
    
    return {
        'violation_id': violation.id,
        'resolved': violation.resolved,
        'message': f"Violation {violation_id} marked as {'resolved' if resolved else 'unresolved'}"
    }


# ================================================================
# Conflicts Management APIs
# ================================================================

async def fetch_conflicts(
    db: AsyncSession,
    tenant_id: int,
    department_id: int,
    schedule_run_id: Optional[int] = None
) -> Dict[str, Any]:
    """Fetch all conflicts in assignments."""
    await set_tenant_schema_context(db, tenant_id)
    
    from models import Resident, Block, Rotation
    
    # Find conflicts: same resident assigned to multiple rotations in same block
    conflict_stmt = select(
        Assignment.resident_id,
        Assignment.block_id,
        func.count(Assignment.id).label('assignment_count'),
        func.array_agg(Assignment.id).label('assignment_ids'),
        func.array_agg(Assignment.rotation_id).label('rotation_ids')
    ).filter(
        Assignment.tenant_id == tenant_id,
        Assignment.department_id == department_id
    )
    
    if schedule_run_id is not None:
        conflict_stmt = conflict_stmt.filter(Assignment.schedule_run_id == schedule_run_id)
    
    conflict_stmt = conflict_stmt.group_by(
        Assignment.resident_id,
        Assignment.block_id
    ).having(func.count(Assignment.id) > 1)
    
    result = await db.execute(conflict_stmt)
    conflict_rows = result.all()
    
    conflicts_list = []
    auto_resolvable_count = 0
    
    for row in conflict_rows:
        resident_id, block_id, count, assignment_ids, rotation_ids = row
        
        # Get resident details
        resident_stmt = select(Resident).filter(Resident.id == resident_id)
        resident_result = await db.execute(resident_stmt)
        resident = resident_result.scalar_one_or_none()
        
        # Get block details
        block_stmt = select(Block).filter(Block.id == block_id)
        block_result = await db.execute(block_stmt)
        block = block_result.scalar_one_or_none()
        
        # Get rotation details
        conflicting_assignments = []
        for assignment_id, rotation_id in zip(assignment_ids, rotation_ids):
            rotation_stmt = select(Rotation).filter(Rotation.id == rotation_id)
            rotation_result = await db.execute(rotation_stmt)
            rotation = rotation_result.scalar_one_or_none()
            
            conflicting_assignments.append({
                'assignment_id': assignment_id,
                'rotation_id': rotation_id,
                'rotation_code': rotation.code if rotation else None,
                'rotation_name': rotation.name if rotation else None
            })
        
        # Check if any conflicting rotation is elective
        rotation_ids_list = list(rotation_ids) if rotation_ids else []
        elective_rotations_stmt = select(Rotation).filter(
            Rotation.id.in_(rotation_ids_list),
            Rotation.is_elective == True
        )
        elective_result = await db.execute(elective_rotations_stmt)
        elective_rotations = elective_result.scalars().all()
        
        auto_resolvable = len(elective_rotations) > 0
        
        if auto_resolvable:
            auto_resolvable_count += 1
        
        conflicts_list.append({
            'conflict_id': f"conflict_{resident_id}_{block_id}",
            'conflict_type': 'Multiple Assignments',
            'resident_id': resident_id,
            'resident_name': f"{resident.first_name} {resident.last_name}" if resident else None,
            'block_id': block_id,
            'block_number': block.block_number if block else None,
            'rotation_id': rotation_ids[0] if rotation_ids else None,
            'rotation_code': conflicting_assignments[0]['rotation_code'] if conflicting_assignments else None,
            'conflicting_assignments': conflicting_assignments,
            'severity': 'Critical',
            'message': f"Resident has {count} assignments in block {block.block_number if block else block_id}",
            'auto_resolvable': auto_resolvable
        })
    
    return {
        'conflicts': conflicts_list,
        'total': len(conflicts_list),
        'auto_resolvable_count': auto_resolvable_count,
        'manual_resolution_required': len(conflicts_list) - auto_resolvable_count
    }


async def auto_resolve_conflicts(
    db: AsyncSession,
    tenant_id: int,
    department_id: int,
    schedule_run_id: Optional[int] = None,
    conflict_types: Optional[List[str]] = None
) -> Dict[str, Any]:
    """Auto-resolve conflicts by removing elective assignments when conflicts exist."""
    await set_tenant_schema_context(db, tenant_id)
    
    # Fetch conflicts first
    conflicts_data = await fetch_conflicts(db, tenant_id, department_id, schedule_run_id)
    conflicts = conflicts_data['conflicts']
    
    resolved_count = 0
    failed_count = 0
    resolved_conflicts = []
    
    for conflict in conflicts:
        if not conflict['auto_resolvable']:
            failed_count += 1
            continue
        
        # Find elective assignments to remove
        conflicting_assignments = conflict['conflicting_assignments']
        elective_assignments = []
        
        for assignment_info in conflicting_assignments:
            rotation_id = assignment_info.get('rotation_id')
            if rotation_id:
                rotation_stmt = select(Rotation).filter(Rotation.id == rotation_id)
                rotation_result = await db.execute(rotation_stmt)
                rotation = rotation_result.scalar_one_or_none()
                
                if rotation and rotation.is_elective:
                    elective_assignments.append(assignment_info)
        
        if not elective_assignments:
            failed_count += 1
            continue
        
        # Remove the first elective assignment
        assignment_to_remove = elective_assignments[0]
        
        try:
            stmt = select(Assignment).filter(Assignment.id == assignment_to_remove['assignment_id'])
            result = await db.execute(stmt)
            assignment = result.scalar_one_or_none()
            
            if assignment:
                await db.delete(assignment)
                resolved_count += 1
                resolved_conflicts.append({
                    'conflict_id': conflict['conflict_id'],
                    'removed_assignment_id': assignment_to_remove['assignment_id'],
                    'rotation_code': assignment_to_remove['rotation_code']
                })
        except Exception as e:
            failed_count += 1
            print(f"Failed to resolve conflict {conflict['conflict_id']}: {str(e)}")
    
    await db.commit()
    
    return {
        'resolved_count': resolved_count,
        'failed_count': failed_count,
        'total_conflicts': len(conflicts),
        'message': f"Auto-resolved {resolved_count} conflicts, {failed_count} failed",
        'resolved_conflicts': resolved_conflicts
    }


# ================================================================
# Elective/Rotation APIs
# ================================================================

async def validate_pgy_eligibility(
    db: AsyncSession,
    tenant_id: int,
    department_id: int,
    rotation_id: int,
    pgy_level: int
) -> Dict[str, Any]:
    """Validate if a PGY level is eligible for a rotation."""
    await set_tenant_schema_context(db, tenant_id)
    
    stmt = select(Rotation).filter(
        Rotation.id == rotation_id,
        Rotation.tenant_id == tenant_id,
        Rotation.department_id == department_id
    )
    
    result = await db.execute(stmt)
    rotation = result.scalar_one_or_none()
    
    if not rotation:
        raise Exception(f"Rotation {rotation_id} not found")
    
    eligible_pgy = rotation.eligible_pgy or []
    if isinstance(eligible_pgy, str):
        import json
        eligible_pgy = json.loads(eligible_pgy)
    
    is_eligible = pgy_level in eligible_pgy
    
    return {
        'rotation_id': rotation.id,
        'rotation_code': rotation.code,
        'rotation_name': rotation.name,
        'eligible_pgy': eligible_pgy,
        'is_eligible': is_eligible,
        'message': f"PGY {pgy_level} is {'eligible' if is_eligible else 'not eligible'} for rotation {rotation.code}"
    }


async def get_elective_rules_summary(
    db: AsyncSession,
    tenant_id: int,
    department_id: int
) -> Dict[str, Any]:
    """Get summary of elective-related rules."""
    await set_tenant_schema_context(db, tenant_id)
    
    # Get all elective rotations
    elective_stmt = select(Rotation).filter(
        Rotation.tenant_id == tenant_id,
        Rotation.department_id == department_id,
        Rotation.is_elective == True,
        Rotation.status == 'Active'
    )
    
    result = await db.execute(elective_stmt)
    electives = result.scalars().all()
    
    # Get elective-related rules (E001, E002, E003)
    rules_stmt = select(Rule).filter(
        Rule.tenant_id == tenant_id,
        Rule.department_id == department_id,
        Rule.rule_code.in_(['E001', 'E002', 'E003']),
        Rule.active == True
    )
    
    rules_result = await db.execute(rules_stmt)
    rules = rules_result.scalars().all()
    
    elective_rules = []
    for rule in rules:
        # Get affected rotations
        affected_rotations = []
        for elective in electives:
            if rule.rule_code == 'E001':  # PGY eligibility
                affected_rotations.append(elective.code)
            elif rule.rule_code == 'E002':  # Weekend coverage
                if elective.requires_weekend_coverage:
                    affected_rotations.append(elective.code)
            elif rule.rule_code == 'E003':  # Exclusive assignments
                if elective.exclusive_rule == 'E003':
                    affected_rotations.append(elective.code)
        
        elective_rules.append({
            'rule_code': rule.rule_code,
            'rule_name': rule.description,
            'description': rule.description,
            'affected_rotations': affected_rotations,
            'constraints': rule.parameters or {}
        })
    
    return {
        'elective_rules': elective_rules,
        'total_electives': len(electives),
        'total_rules': len(elective_rules)
    }


async def validate_elective_assignment(
    db: AsyncSession,
    tenant_id: int,
    department_id: int,
    resident_id: int,
    rotation_id: int,
    block_id: int,
    pgy_level: Optional[int] = None
) -> Dict[str, Any]:
    """Validate if an elective assignment is valid."""
    await set_tenant_schema_context(db, tenant_id)
    
    from models import Resident
    
    # Get resident if pgy_level not provided
    if pgy_level is None:
        resident_stmt = select(Resident).filter(
            Resident.id == resident_id,
            Resident.tenant_id == tenant_id,
            Resident.department_id == department_id
        )
        resident_result = await db.execute(resident_stmt)
        resident = resident_result.scalar_one_or_none()
        
        if not resident:
            raise Exception(f"Resident {resident_id} not found")
        
        pgy_level = resident.pgy_level
    
    # Get rotation
    rotation_stmt = select(Rotation).filter(
        Rotation.id == rotation_id,
        Rotation.tenant_id == tenant_id,
        Rotation.department_id == department_id
    )
    rotation_result = await db.execute(rotation_stmt)
    rotation = rotation_result.scalar_one_or_none()
    
    if not rotation:
        raise Exception(f"Rotation {rotation_id} not found")
    
    if not rotation.is_elective:
        return {
            'valid': False,
            'resident_id': resident_id,
            'rotation_id': rotation_id,
            'rotation_code': rotation.code,
            'block_id': block_id,
            'pgy_level': pgy_level,
            'eligible': False,
            'conflicts': ['Rotation is not an elective'],
            'warnings': [],
            'message': f"Rotation {rotation.code} is not an elective"
        }
    
    # Check PGY eligibility
    eligible_pgy = rotation.eligible_pgy or []
    if isinstance(eligible_pgy, str):
        import json
        eligible_pgy = json.loads(eligible_pgy)
    
    is_eligible = pgy_level in eligible_pgy
    
    conflicts = []
    warnings = []
    
    if not is_eligible:
        conflicts.append(f"PGY {pgy_level} is not eligible for rotation {rotation.code}")
    
    # Check for existing assignments in same block
    existing_stmt = select(Assignment).filter(
        Assignment.resident_id == resident_id,
        Assignment.block_id == block_id,
        Assignment.tenant_id == tenant_id,
        Assignment.department_id == department_id
    )
    existing_result = await db.execute(existing_stmt)
    existing_assignments = existing_result.scalars().all()
    
    if len(existing_assignments) > 0:
        conflicts.append(f"Resident already has {len(existing_assignments)} assignment(s) in this block")
    
    # Check exclusive rule
    if rotation.exclusive_rule == 'E003':
        # Check if another resident is already assigned
        exclusive_stmt = select(Assignment).filter(
            Assignment.rotation_id == rotation_id,
            Assignment.block_id == block_id,
            Assignment.tenant_id == tenant_id,
            Assignment.department_id == department_id
        )
        exclusive_result = await db.execute(exclusive_stmt)
        exclusive_assignments = exclusive_result.scalars().all()
        
        if len(exclusive_assignments) > 0:
            conflicts.append(f"Rotation {rotation.code} allows only 1 resident per block (exclusive rule)")
    
    valid = len(conflicts) == 0
    
    return {
        'valid': valid,
        'resident_id': resident_id,
        'rotation_id': rotation_id,
        'rotation_code': rotation.code,
        'block_id': block_id,
        'pgy_level': pgy_level,
        'eligible': is_eligible,
        'conflicts': conflicts,
        'warnings': warnings,
        'message': 'Assignment is valid' if valid else f"Assignment has {len(conflicts)} conflict(s)"
    }


async def seed_preset_rules(
    db: AsyncSession,
    tenant_id: int,
    department_id: int
) -> Dict[str, Any]:
    """
    Seed preset/default rules using cohort-based seed script.
    This is useful for first-time setup when there are 0 rules.
    
    Returns:
        Dict with counts of rules seeded
    """
    import os
    from pathlib import Path
    from sqlalchemy import text
    
    await set_tenant_schema_context(db, tenant_id)
    
    # Check current count
    rules_count_stmt = select(func.count(Rule.id)).filter(
        Rule.tenant_id == tenant_id,
        Rule.department_id == department_id
    )
    
    rules_result = await db.execute(rules_count_stmt)
    rules_count_before = rules_result.scalar() or 0
    
    rules_seeded = 0
    
    # Always seed rules (SQL file has DELETE statement to clear existing rules first)
    # This allows re-seeding to update rules with latest definitions
    # Read and execute the cohort-based seed script
    script_path = Path(__file__).parent.parent / "scripts" / "dml" / "seed_rules_v3_cohort.sql"
    
    if not script_path.exists():
        raise Exception(f"Seed script not found: {script_path}")
    
    with open(script_path, 'r') as f:
        sql_content = f.read()
    
    # Replace placeholders
    schema_name = f"tenant_{tenant_id}"
    sql_content = sql_content.replace("{SCHEMA}", schema_name)
    sql_content = sql_content.replace("{TENANT_ID}", str(tenant_id))
    sql_content = sql_content.replace("{DEPARTMENT_ID}", str(department_id))
    
    # Set search path and execute
    await db.execute(text(f"SET search_path TO {schema_name}, core, public"))
    
    # Remove single-line comments and empty lines, then split by semicolons
    lines = sql_content.split('\n')
    cleaned_lines = []
    for line in lines:
        # Remove inline comments (-- style)
        if '--' in line:
            line = line[:line.index('--')]
        cleaned_lines.append(line)
    
    cleaned_sql = '\n'.join(cleaned_lines)
    # Split by semicolons and filter out empty statements
    statements = [s.strip() for s in cleaned_sql.split(';') if s.strip()]
    
    for statement in statements:
        if statement and not statement.startswith('/*') and not statement.startswith('*'):
            try:
                await db.execute(text(statement))
            except Exception as e:
                # Log but don't fail on minor errors (like duplicate key violations that are handled by ON CONFLICT)
                error_str = str(e).lower()
                if 'duplicate' not in error_str and 'already exists' not in error_str:
                    raise
    
    await db.commit()
    
    # Get new count after seeding
    rules_result = await db.execute(rules_count_stmt)
    rules_count_after = rules_result.scalar() or 0
    rules_seeded = rules_count_after - rules_count_before
    
    return {
        'rules_seeded': rules_seeded,
        'rules_count_before': rules_count_before,
        'rules_count_after': rules_count_after,
        'message': f'Seeded {rules_seeded} rules'
    }


async def get_rule_parameter_metadata(
    db: AsyncSession,
    tenant_id: int,
    department_id: int
) -> Dict[str, Any]:
    """
    Get metadata for all rule parameters including data types and possible values.
    This is used to dynamically generate forms for creating/updating rules.
    
    Args:
        db: Database session
        tenant_id: Tenant ID
        department_id: Department ID
        
    Returns:
        Dictionary containing parameter metadata and reference data
    """
    from .utils.schema import set_tenant_schema_context
    
    # Set tenant schema context
    await set_tenant_schema_context(db, tenant_id)
    
    # Get rotation codes from database
    rotation_stmt = select(Rotation.code).filter(
        Rotation.tenant_id == tenant_id,
        Rotation.department_id == department_id,
        Rotation.status == "Active"
    ).order_by(Rotation.code)
    
    rotation_result = await db.execute(rotation_stmt)
    rotation_codes = [row[0] for row in rotation_result.fetchall()]
    
    # Define all possible parameters with their metadata
    parameters = [
        {
            "name": "category",
            "data_type": "String",
            "description": "Rule category identifier",
            "possible_values": [
                "BLOCK_STRUCTURE",
                "VACATION",
                "COHORT",
                "PGY_QUANTITY",
                "PGY_ELIGIBILITY",
                "MANDATORY",
                "CONSECUTIVE",
                "PREFERENCE",
                "FAIRNESS"
            ],
            "is_required": True,
            "example": "PGY_QUANTITY"
        },
        {
            "name": "applicable_pgy",
            "data_type": "Array[Integer]",
            "description": "PGY levels this rule applies to",
            "possible_values": [1, 2, 3],
            "is_required": False,
            "example": [1, 2]
        },
        {
            "name": "applicable_track",
            "data_type": "Array[String]",
            "description": "Resident tracks this rule applies to",
            "possible_values": ["CATEGORICAL", "PRELIM"],
            "is_required": False,
            "example": ["CATEGORICAL"]
        },
        {
            "name": "applicable_role",
            "data_type": "Array[String]",
            "description": "Roles this rule applies to",
            "possible_values": ["CHIEF", "RESIDENT"],
            "is_required": False,
            "example": ["CHIEF"]
        },
        {
            "name": "rotation_code",
            "data_type": "String",
            "description": "Specific rotation code this rule applies to",
            "possible_values": rotation_codes,
            "is_required": False,
            "example": "CCU"
        },
        {
            "name": "rotation_type",
            "data_type": "String",
            "description": "Type of rotation (ELECTIVE, CLINIC, etc.)",
            "possible_values": ["ELECTIVE", "CLINIC", "INPATIENT", "OUTPATIENT", "VACATION", "NIGHT", "JEOPARDY"],
            "is_required": False,
            "example": "ELECTIVE"
        },
        {
            "name": "affected_codes",
            "data_type": "Array[String]",
            "description": "List of rotation codes affected by this rule",
            "possible_values": rotation_codes,
            "is_required": False,
            "example": ["GMF", "TELE", "ICU"]
        },
        {
            "name": "forbidden_codes",
            "data_type": "Array[String]",
            "description": "List of rotation codes that are forbidden",
            "possible_values": rotation_codes,
            "is_required": False,
            "example": ["HOSP", "CCU", "ED"]
        },
        {
            "name": "forbidden_rotation_types",
            "data_type": "Array[String]",
            "description": "List of rotation types that are forbidden",
            "possible_values": ["CLINIC", "ELECTIVE", "INPATIENT", "OUTPATIENT", "VACATION", "NIGHT", "JEOPARDY"],
            "is_required": False,
            "example": ["CLINIC"]
        },
        {
            "name": "min_blocks",
            "data_type": "Integer",
            "description": "Minimum number of blocks required",
            "possible_values": None,
            "is_required": False,
            "example": 2
        },
        {
            "name": "max_blocks",
            "data_type": "Integer",
            "description": "Maximum number of blocks allowed",
            "possible_values": None,
            "is_required": False,
            "example": 4
        },
        {
            "name": "target_blocks",
            "data_type": "Integer",
            "description": "Target/exact number of blocks required",
            "possible_values": None,
            "is_required": False,
            "example": 2
        },
        {
            "name": "mandatory_block",
            "data_type": "Integer",
            "description": "Specific block number where rotation is mandatory (1-26)",
            "possible_values": list(range(1, 27)),
            "is_required": False,
            "example": 1
        },
        {
            "name": "mandatory_pgy",
            "data_type": "Array[Integer]",
            "description": "PGY levels for which rotation is mandatory",
            "possible_values": [1, 2, 3],
            "is_required": False,
            "example": [2, 3]
        },
        {
            "name": "requires_pairing",
            "data_type": "Boolean",
            "description": "Whether this rotation requires pairing residents together",
            "possible_values": [True, False],
            "is_required": False,
            "example": True
        },
        {
            "name": "pairing_count",
            "data_type": "Integer",
            "description": "Number of residents that must be paired together",
            "possible_values": None,
            "is_required": False,
            "example": 2
        },
        {
            "name": "pairing_pgy",
            "data_type": "Array[Integer]",
            "description": "PGY levels that must be paired together",
            "possible_values": [1, 2, 3],
            "is_required": False,
            "example": [3]
        },
        {
            "name": "max_consecutive",
            "data_type": "Integer",
            "description": "Maximum number of consecutive blocks allowed",
            "possible_values": None,
            "is_required": False,
            "example": 1
        },
        {
            "name": "day_only",
            "data_type": "Boolean",
            "description": "Whether only day shifts are allowed (no night shifts)",
            "possible_values": [True, False],
            "is_required": False,
            "example": True
        },
        {
            "name": "one_each",
            "data_type": "Boolean",
            "description": "Whether exactly one of each rotation code is required",
            "possible_values": [True, False],
            "is_required": False,
            "example": True
        },
        {
            "name": "telen_count",
            "data_type": "Integer",
            "description": "Specific count for TELEN rotation",
            "possible_values": None,
            "is_required": False,
            "example": 1
        },
        {
            "name": "all_pgy_together",
            "data_type": "Boolean",
            "description": "Whether all PGY levels must be together",
            "possible_values": [True, False],
            "is_required": False,
            "example": True
        },
        {
            "name": "clinic_codes",
            "data_type": "Array[String]",
            "description": "List of clinic rotation codes",
            "possible_values": rotation_codes,
            "is_required": False,
            "example": ["CLINIC"]
        },
        {
            "name": "vacation_count",
            "data_type": "Integer",
            "description": "Number of vacation blocks required",
            "possible_values": None,
            "is_required": False,
            "example": 2
        },
        {
            "name": "vacation_codes",
            "data_type": "Array[String]",
            "description": "List of vacation rotation codes",
            "possible_values": rotation_codes,
            "is_required": False,
            "example": ["VAC", "VACATION"]
        },
        {
            "name": "first_half_count",
            "data_type": "Integer",
            "description": "Number of vacation blocks in first half of academic year",
            "possible_values": None,
            "is_required": False,
            "example": 1
        },
        {
            "name": "second_half_count",
            "data_type": "Integer",
            "description": "Number of vacation blocks in second half of academic year",
            "possible_values": None,
            "is_required": False,
            "example": 1
        },
        {
            "name": "first_half_end",
            "data_type": "Integer",
            "description": "Last block number of first half (1-26)",
            "possible_values": list(range(1, 27)),
            "is_required": False,
            "example": 13
        },
        {
            "name": "second_half_start",
            "data_type": "Integer",
            "description": "First block number of second half (1-26)",
            "possible_values": list(range(1, 27)),
            "is_required": False,
            "example": 14
        },
        {
            "name": "min_gap_blocks",
            "data_type": "Integer",
            "description": "Minimum gap in blocks between occurrences",
            "possible_values": None,
            "is_required": False,
            "example": 1
        },
        {
            "name": "inpatient_weeks",
            "data_type": "Integer",
            "description": "Number of inpatient weeks in cycle",
            "possible_values": None,
            "is_required": False,
            "example": 6
        },
        {
            "name": "outpatient_weeks",
            "data_type": "Integer",
            "description": "Number of outpatient weeks in cycle",
            "possible_values": None,
            "is_required": False,
            "example": 2
        },
        {
            "name": "cycle_blocks",
            "data_type": "Integer",
            "description": "Number of blocks in a cycle",
            "possible_values": None,
            "is_required": False,
            "example": 4
        },
        {
            "name": "clinic_position",
            "data_type": "Integer",
            "description": "Position of clinic block in cycle (1-4)",
            "possible_values": [1, 2, 3, 4],
            "is_required": False,
            "example": 4
        },
        {
            "name": "total_blocks",
            "data_type": "Integer",
            "description": "Total number of blocks in academic year",
            "possible_values": None,
            "is_required": False,
            "example": 26
        },
        {
            "name": "block_duration_days",
            "data_type": "Integer",
            "description": "Duration of each block in days",
            "possible_values": None,
            "is_required": False,
            "example": 14
        },
        {
            "name": "last_block_days",
            "data_type": "Integer",
            "description": "Duration of last block in days",
            "possible_values": None,
            "is_required": False,
            "example": 15
        },
        {
            "name": "preference_weight",
            "data_type": "Float",
            "description": "Weight for preference satisfaction (0.0-1.0)",
            "possible_values": None,
            "is_required": False,
            "example": 1.0
        },
        {
            "name": "penalty_weight",
            "data_type": "Integer",
            "description": "Penalty weight for soft rule violations",
            "possible_values": None,
            "is_required": False,
            "example": 200
        },
        {
            "name": "fairness_weight",
            "data_type": "Float",
            "description": "Weight for fairness calculation (0.0-1.0)",
            "possible_values": None,
            "is_required": False,
            "example": 0.7
        },
        {
            "name": "critical_codes",
            "data_type": "Array[String]",
            "description": "List of critical rotation codes for fairness calculation",
            "possible_values": rotation_codes,
            "is_required": False,
            "example": ["ICU", "ICUN", "HOSPN", "JEOP"]
        }
    ]
    
    return {
        "parameters": parameters,
        "categories": [
            "BLOCK_STRUCTURE",
            "VACATION",
            "COHORT",
            "PGY_QUANTITY",
            "PGY_ELIGIBILITY",
            "MANDATORY",
            "CONSECUTIVE",
            "PREFERENCE",
            "FAIRNESS"
        ],
        "rotation_codes": rotation_codes,
        "rotation_types": [
            "ELECTIVE",
            "CLINIC",
            "INPATIENT",
            "OUTPATIENT",
            "VACATION",
            "NIGHT",
            "JEOPARDY"
        ],
        "pgy_levels": [1, 2, 3],
        "tracks": ["CATEGORICAL", "PRELIM"],
        "roles": ["CHIEF", "RESIDENT"]
    }


async def generate_scheduler_guide_pdf(
    db: AsyncSession,
    tenant_id: int,
    department_id: int,
    user_id: Optional[int] = None,
    generated_by_name: str = "System",
    version: Optional[str] = None,
    description: Optional[str] = None,
    store_in_db: bool = True
) -> Dict[str, Any]:
    """
    Generate Scheduler Guide PDF and optionally store in database.
    
    Args:
        db: Async database session
        tenant_id: Tenant ID
        department_id: Department ID
        user_id: Optional user ID
        generated_by_name: Name of person generating the guide
        version: Document version (e.g., "1.0", "2.0"). If not provided, auto-increments
        description: Optional description for the document
        store_in_db: Whether to store the document in database (default: True)
    
    Returns:
        Dictionary with base64 encoded PDF and metadata
    """
    import base64
    import tempfile
    import os
    import shutil
    from models import Department
    from report_service.others.pdf_utils import PDFGenerator
    from report_service.others.local_storage import LocalStorage
    from scheduling_service.utils.schema import set_tenant_schema_context
    
    # Set tenant schema context
    await set_tenant_schema_context(db, tenant_id)
    
    # Get department name
    stmt = select(Department).filter(
        Department.id == int(department_id),
        Department.tenant_id == int(tenant_id)
    )
    result = await db.execute(stmt)
    department = result.scalar_one_or_none()
    department_name = department.name if department else ""
    
    # Determine version if not provided
    if not version:
        # Get latest version for this document type
        latest_doc_stmt = select(SchedulerDocument).filter(
            SchedulerDocument.tenant_id == tenant_id,
            SchedulerDocument.department_id == department_id,
            SchedulerDocument.document_type == 'SCHEDULER_GUIDE',
            SchedulerDocument.status == 'COMPLETED'
        ).order_by(SchedulerDocument.id.desc())
        latest_result = await db.execute(latest_doc_stmt)
        latest_doc = latest_result.scalar_one_or_none()
        if latest_doc and latest_doc.version:
            try:
                # Try to increment version number
                version_num = float(latest_doc.version)
                version = f"{version_num + 1.0:.1f}"
            except (ValueError, TypeError):
                version = "1.0"
        else:
            version = "1.0"
    
    # Generate PDF
    pdf_gen = PDFGenerator()
    
    # Create temporary file
    with tempfile.NamedTemporaryFile(delete=False, suffix='.pdf') as tmp_file:
        tmp_path = tmp_file.name
    
    try:
        # Generate PDF
        pdf_gen.generate_scheduler_guide(
            file_path=tmp_path,
            department_name=department_name,
            generated_by_name=generated_by_name
        )
        
        # Read PDF and encode as base64
        with open(tmp_path, 'rb') as pdf_file:
            pdf_bytes = pdf_file.read()
            pdf_base64 = base64.b64encode(pdf_bytes).decode('utf-8')
        
        # Get file size
        file_size_bytes = len(pdf_bytes)
        file_size_kb = file_size_bytes // 1024
        file_name = f"scheduler_guide_v{version}.pdf"
        
        generated_at = datetime.utcnow()
        
        # Store in database if requested
        document_id = None
        file_path = None
        if store_in_db:
            # Create document record first to get ID
            document = SchedulerDocument(
                tenant_id=tenant_id,
                department_id=department_id,
                document_type='SCHEDULER_GUIDE',
                document_name=f"Scheduler Guide v{version}",
                version=version,
                description=description or f"Scheduler guide document version {version}",
                file_name=file_name,
                file_format='pdf',
                file_size_kb=file_size_kb,
                file_size_bytes=file_size_bytes,
                base64_content=pdf_base64,
                status='GENERATING',  # Set to GENERATING first, then COMPLETED after file is saved
                generated_by=user_id,
                generated_at=generated_at,
                meta_data={
                    "department_name": department_name,
                    "generated_by_name": generated_by_name
                }
            )
            db.add(document)
            await db.commit()
            await db.refresh(document)
            document_id = document.id
            
            # Save physical file to storage
            try:
                storage = LocalStorage()
                # Use documents folder structure: storage/documents/tenant-X/department-Y/documents/{document_id}/
                storage_path = f"storage/documents/tenant-{tenant_id}/department-{department_id}/documents/{document_id}"
                full_file_path = storage.save_file(storage_path, file_name)
                
                # Copy file from temp location to storage
                shutil.copy2(tmp_path, full_file_path)
                
                # Update document with file path
                document.file_path = full_file_path
                document.status = 'COMPLETED'
                await db.commit()
                
                file_path = full_file_path
            except Exception as file_error:
                # If file save fails, mark document as failed but keep the record
                document.status = 'FAILED'
                document.meta_data = document.meta_data or {}
                document.meta_data['file_save_error'] = str(file_error)[:500]
                await db.commit()
                # Re-raise to notify caller
                raise Exception(f"Failed to save document file: {str(file_error)}")
        
        return {
            "success": True,
            "document_id": document_id,
            "file_name": file_name,
            "file_format": "pdf",
            "file_size_bytes": file_size_bytes,
            "file_size_kb": file_size_kb,
            "file_path": file_path,
            "base64_content": pdf_base64,
            "department_name": department_name,
            "version": version,
            "generated_at": generated_at.isoformat() + "Z",
            "generated_by": generated_by_name
        }
    finally:
        # Clean up temporary file
        if os.path.exists(tmp_path):
            os.unlink(tmp_path)


async def list_scheduler_documents(
    db: AsyncSession,
    tenant_id: int,
    department_id: int,
    document_type: Optional[str] = None
) -> List[Dict[str, Any]]:
    """
    List all scheduler documents for a department.
    
    Args:
        db: Async database session
        tenant_id: Tenant ID
        department_id: Department ID
        document_type: Optional filter by document type
    
    Returns:
        List of document dictionaries
    """
    from scheduling_service.utils.schema import set_tenant_schema_context
    
    # Set tenant schema context
    await set_tenant_schema_context(db, tenant_id)
    
    stmt = select(SchedulerDocument).filter(
        SchedulerDocument.tenant_id == tenant_id,
        SchedulerDocument.department_id == department_id
    )
    
    if document_type:
        stmt = stmt.filter(SchedulerDocument.document_type == document_type)
    
    stmt = stmt.order_by(SchedulerDocument.created_at.desc())
    
    result = await db.execute(stmt)
    documents = result.scalars().all()
    
    return [
        {
            "id": doc.id,
            "document_type": doc.document_type,
            "document_name": doc.document_name,
            "version": doc.version,
            "description": doc.description,
            "file_name": doc.file_name,
            "file_format": doc.file_format,
            "file_size_kb": doc.file_size_kb,
            "file_size_bytes": doc.file_size_bytes,
            "status": doc.status,
            "generated_by": doc.generated_by,
            "generated_at": doc.generated_at.isoformat() + "Z" if doc.generated_at else None,
            "created_at": doc.created_at.isoformat() + "Z" if doc.created_at else None,
            "updated_at": doc.updated_at.isoformat() + "Z" if doc.updated_at else None,
            "metadata": doc.meta_data or {}
        }
        for doc in documents
    ]


async def get_scheduler_document(
    db: AsyncSession,
    tenant_id: int,
    department_id: int,
    document_id: int
) -> Optional[Dict[str, Any]]:
    """
    Get a single scheduler document with PDF content.
    
    Args:
        db: Async database session
        tenant_id: Tenant ID
        department_id: Department ID
        document_id: Document ID
    
    Returns:
        Document dictionary with base64 content, or None if not found
    """
    from scheduling_service.utils.schema import set_tenant_schema_context
    
    # Set tenant schema context
    await set_tenant_schema_context(db, tenant_id)
    
    stmt = select(SchedulerDocument).filter(
        SchedulerDocument.id == document_id,
        SchedulerDocument.tenant_id == tenant_id,
        SchedulerDocument.department_id == department_id
    )
    
    result = await db.execute(stmt)
    document = result.scalar_one_or_none()
    
    if not document:
        return None
    
    return {
        "id": document.id,
        "document_type": document.document_type,
        "document_name": document.document_name,
        "version": document.version,
        "description": document.description,
        "file_name": document.file_name,
        "file_format": document.file_format,
        "file_size_kb": document.file_size_kb,
        "file_size_bytes": document.file_size_bytes,
        "base64_content": document.base64_content,
        "status": document.status,
        "generated_by": document.generated_by,
        "generated_at": document.generated_at.isoformat() + "Z" if document.generated_at else None,
        "created_at": document.created_at.isoformat() + "Z" if document.created_at else None,
        "updated_at": document.updated_at.isoformat() + "Z" if document.updated_at else None,
        "metadata": document.meta_data or {}
    }
