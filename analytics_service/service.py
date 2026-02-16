"""
Analytics Service
Business logic for analytics and dashboard APIs.
"""

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_, or_, case, distinct
from sqlalchemy.orm import selectinload
from typing import Dict, Any, List, Optional
from datetime import datetime, date, timedelta
from collections import defaultdict

from models import (
    Resident, Rotation, Block, ScheduleRun, Assignment, Violation, Rule
)
from .utils import set_tenant_schema_context
from scheduling_service.service import calculate_success_rate


async def get_dashboard_statistics(
    db: AsyncSession,
    tenant_id: int,
    department_id: int,
    academic_year: Optional[str] = None
) -> Dict[str, Any]:
    """
    Get overall dashboard statistics for the department.
    
    Args:
        db: Database session
        tenant_id: Tenant ID
        department_id: Department ID
        academic_year: Optional academic year filter (e.g., "2025-2026")
    
    Returns:
        Dictionary with dashboard statistics
    """
    # Set tenant schema context
    await set_tenant_schema_context(db, tenant_id)
    
    # Get total active residents
    residents_stmt = select(func.count(Resident.id)).filter(
        Resident.tenant_id == tenant_id,
        Resident.department_id == department_id,
        Resident.status == 'Active'
    )
    if academic_year:
        residents_stmt = residents_stmt.filter(Resident.academic_year == academic_year)
    total_residents = (await db.execute(residents_stmt)).scalar() or 0
    
    # Get total active rotations
    rotations_stmt = select(func.count(Rotation.id)).filter(
        Rotation.tenant_id == tenant_id,
        Rotation.department_id == department_id,
        Rotation.status == 'Active'
    )
    total_rotations = (await db.execute(rotations_stmt)).scalar() or 0
    
    # Get total blocks
    blocks_stmt = select(func.count(Block.id)).filter(
        Block.tenant_id == tenant_id,
        Block.department_id == department_id
    )
    total_blocks = (await db.execute(blocks_stmt)).scalar() or 0
    
    # Get active (published) schedules
    published_schedules_stmt = select(func.count(ScheduleRun.id)).filter(
        ScheduleRun.tenant_id == tenant_id,
        ScheduleRun.department_id == department_id,
        ScheduleRun.published == True
    )
    active_schedules = (await db.execute(published_schedules_stmt)).scalar() or 0
    
    # Get total assignments from published schedules
    assignments_stmt = select(func.count(Assignment.id)).join(
        ScheduleRun, Assignment.schedule_run_id == ScheduleRun.id
    ).filter(
        ScheduleRun.tenant_id == tenant_id,
        ScheduleRun.department_id == department_id,
        ScheduleRun.published == True
    )
    total_assignments = (await db.execute(assignments_stmt)).scalar() or 0
    
    # Get total violations from published schedules
    violations_stmt = select(func.count(Violation.id)).join(
        ScheduleRun, Violation.schedule_run_id == ScheduleRun.id
    ).filter(
        ScheduleRun.tenant_id == tenant_id,
        ScheduleRun.department_id == department_id,
        ScheduleRun.published == True
    )
    total_violations = (await db.execute(violations_stmt)).scalar() or 0
    
    # Get unresolved violations
    unresolved_violations_stmt = select(func.count(Violation.id)).join(
        ScheduleRun, Violation.schedule_run_id == ScheduleRun.id
    ).filter(
        ScheduleRun.tenant_id == tenant_id,
        ScheduleRun.department_id == department_id,
        ScheduleRun.published == True,
        Violation.resolved == False
    )
    unresolved_violations = (await db.execute(unresolved_violations_stmt)).scalar() or 0
    
    # Get average success rate from published schedules
    success_rates_stmt = select(
        ScheduleRun.total_assignments,
        ScheduleRun.total_violations
    ).filter(
        ScheduleRun.tenant_id == tenant_id,
        ScheduleRun.department_id == department_id,
        ScheduleRun.published == True,
        ScheduleRun.total_assignments > 0
    )
    success_rates_result = await db.execute(success_rates_stmt)
    success_rates_data = success_rates_result.all()
    
    success_rates = []
    for row in success_rates_data:
        rate = calculate_success_rate(row.total_assignments, row.total_violations)
        if rate is not None:
            success_rates.append(rate)
    
    average_success_rate = sum(success_rates) / len(success_rates) if success_rates else None
    
    # Get residents by PGY level
    pgy_stmt = select(
        Resident.pgy_level,
        func.count(Resident.id).label('count')
    ).filter(
        Resident.tenant_id == tenant_id,
        Resident.department_id == department_id,
        Resident.status == 'Active'
    )
    if academic_year:
        pgy_stmt = pgy_stmt.filter(Resident.academic_year == academic_year)
    pgy_stmt = pgy_stmt.group_by(Resident.pgy_level)
    
    pgy_result = await db.execute(pgy_stmt)
    residents_by_pgy = {f"PGY{row.pgy_level}": row.count for row in pgy_result}
    
    # Get violations by severity from published schedules
    severity_stmt = select(
        Violation.severity,
        func.count(Violation.id).label('count')
    ).join(
        ScheduleRun, Violation.schedule_run_id == ScheduleRun.id
    ).filter(
        ScheduleRun.tenant_id == tenant_id,
        ScheduleRun.department_id == department_id,
        ScheduleRun.published == True
    ).group_by(Violation.severity)
    
    severity_result = await db.execute(severity_stmt)
    violations_by_severity = {row.severity or 'Unknown': row.count for row in severity_result}
    
    return {
        'total_residents': total_residents,
        'total_rotations': total_rotations,
        'total_blocks': total_blocks,
        'active_schedules': active_schedules,
        'total_assignments': total_assignments,
        'total_violations': total_violations,
        'unresolved_violations': unresolved_violations,
        'average_success_rate': round(average_success_rate, 2) if average_success_rate else None,
        'residents_by_pgy': residents_by_pgy,
        'violations_by_severity': violations_by_severity
    }


async def get_schedule_analytics(
    db: AsyncSession,
    tenant_id: int,
    department_id: int,
    schedule_run_id: Optional[int] = None
) -> Dict[str, Any]:
    """
    Get schedule analytics for the department.
    Returns schedule data for current block + next 6 blocks (7 blocks total).
    Data is formatted cohort-wise and block-wise for UI display.
    
    Args:
        schedule_run_id: Optional schedule run ID (uses latest published if not provided)
        
    Returns:
        Dictionary with schedule analytics including:
        - Current block and next 6 blocks
        - Cohort-wise resident assignments
        - Block information
    """
    # Set tenant schema context
    await set_tenant_schema_context(db, tenant_id)
    
    # Get current block based on today's date
    today = date.today()
    current_block_stmt = select(Block).filter(
        Block.tenant_id == tenant_id,
        Block.department_id == department_id,
        Block.is_active == True,
        Block.start_date <= today,
        Block.end_date >= today
    ).order_by(Block.block_number).limit(1)
    
    current_block_result = await db.execute(current_block_stmt)
    current_block = current_block_result.scalar_one_or_none()
    
    if not current_block:
        return {
            'current_block': None,
            'blocks': [],
            'cohorts': [],
            'message': 'No active block found for today'
        }
    
    # Get next 6 blocks (current block + next 6 = 7 blocks total)
    blocks_stmt = select(Block).filter(
        Block.tenant_id == tenant_id,
        Block.department_id == department_id,
        Block.academic_year == current_block.academic_year,
        Block.block_number >= current_block.block_number,
        Block.block_number <= current_block.block_number + 6
    ).order_by(Block.block_number)
    
    blocks_result = await db.execute(blocks_stmt)
    blocks = blocks_result.scalars().all()
    
    # Get latest published schedule or specified schedule
    if schedule_run_id:
        schedule_stmt = select(ScheduleRun).filter(
            ScheduleRun.id == schedule_run_id,
            ScheduleRun.tenant_id == tenant_id,
            ScheduleRun.department_id == department_id
        )
    else:
        # Get latest published schedule
        schedule_stmt = select(ScheduleRun).filter(
            ScheduleRun.tenant_id == tenant_id,
            ScheduleRun.department_id == department_id,
            ScheduleRun.published == True
        ).order_by(ScheduleRun.published_at.desc()).limit(1)
    
    schedule_result = await db.execute(schedule_stmt)
    schedule_run = schedule_result.scalar_one_or_none()
    
    if not schedule_run:
        # Return blocks without assignments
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
        
        return {
            'current_block': {
                'block_id': current_block.id,
                'block_number': current_block.block_number,
                'start_date': current_block.start_date.isoformat() if current_block.start_date else None,
                'end_date': current_block.end_date.isoformat() if current_block.end_date else None,
                'academic_year': current_block.academic_year
            },
            'blocks': blocks_list,
            'cohorts': [],
            'schedule_id': None,
            'message': 'No published schedule found'
        }
    
    # Get all active residents for the department
    residents_stmt = select(Resident).filter(
        Resident.tenant_id == tenant_id,
        Resident.department_id == department_id,
        Resident.status == 'Active'
    )
    # Filter by academic_year from schedule if available
    if schedule_run and schedule_run.academic_year:
        residents_stmt = residents_stmt.filter(Resident.academic_year == schedule_run.academic_year)
    residents_stmt = residents_stmt.order_by(Resident.cohort, Resident.pgy_level, Resident.last_name, Resident.first_name)
    
    residents_result = await db.execute(residents_stmt)
    residents = residents_result.scalars().all()
    
    # Get all assignments for this schedule run, filtered by the 7 blocks
    block_ids = [block.id for block in blocks]
    assignments_stmt = select(Assignment, Rotation).join(
        Rotation, Assignment.rotation_id == Rotation.id
    ).filter(
        Assignment.schedule_run_id == schedule_run.id,
        Assignment.tenant_id == tenant_id,
        Assignment.department_id == department_id,
        Assignment.block_id.in_(block_ids)
    )
    
    assignments_result = await db.execute(assignments_stmt)
    assignments_with_rotations = assignments_result.all()
    
    # Map assignments for quick lookup: (resident_id, block_id) -> assignment_data
    assignments_map = {}
    for assignment, rotation in assignments_with_rotations:
        key = (assignment.resident_id, assignment.block_id)
        assignments_map[key] = {
            'assignment_id': assignment.id,
            'rotation_id': assignment.rotation_id,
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
            assignment = assignments_map.get(key)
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
    
    # Sort cohorts (e.g., A, B, C, D, U)
    sorted_cohorts = sorted(cohorts_dict.keys())
    cohorts_list = []
    for cohort_name in sorted_cohorts:
        cohorts_list.append({
            'cohort': cohort_name,
            'residents': sorted(cohorts_dict[cohort_name], key=lambda r: (r['pgy_level'], r['last_name'], r['first_name']))
        })
    
    return {
        'current_block': {
            'block_id': current_block.id,
            'block_number': current_block.block_number,
            'start_date': current_block.start_date.isoformat() if current_block.start_date else None,
            'end_date': current_block.end_date.isoformat() if current_block.end_date else None,
            'academic_year': current_block.academic_year
        },
        'blocks': blocks_list,
        'cohorts': cohorts_list,
        'schedule_id': str(schedule_run.id),
        'academic_year': schedule_run.academic_year,
        'total_assignments': schedule_run.total_assignments,
        'total_violations': schedule_run.total_violations,
        'success_rate': calculate_success_rate(schedule_run.total_assignments, schedule_run.total_violations)
    }


async def get_violation_trends(
    db: AsyncSession,
    tenant_id: int,
    department_id: int,
    period_type: str = "block-wise",
    academic_year: Optional[str] = None
) -> Dict[str, Any]:
    """
    Get violation trends for the department.
    
    Args:
        period_type: Type of period ("block-wise", "monthly", "academic-year")
        academic_year: Optional academic year filter
        
    Returns:
        Dictionary with violation trends
    """
    # Set tenant schema context
    await set_tenant_schema_context(db, tenant_id)
    
    # Base query for violations from published schedules
    base_filter = [
        ScheduleRun.tenant_id == tenant_id,
        ScheduleRun.department_id == department_id,
        ScheduleRun.published == True,
        Violation.schedule_run_id == ScheduleRun.id
    ]
    
    if academic_year:
        base_filter.append(ScheduleRun.academic_year == academic_year)
    
    if period_type == "block-wise":
        # Group by block
        trends_stmt = select(
            Block.block_number,
            func.count(Violation.id).label('total'),
            func.sum(case((Violation.severity == 'Critical', 1), else_=0)).label('critical'),
            func.sum(case((Violation.severity == 'Major', 1), else_=0)).label('major'),
            func.sum(case((Violation.severity == 'Minor', 1), else_=0)).label('minor'),
            func.sum(case((Violation.resolved == True, 1), else_=0)).label('resolved'),
            func.sum(case((Violation.resolved == False, 1), else_=0)).label('unresolved')
        ).join(
            ScheduleRun, Violation.schedule_run_id == ScheduleRun.id
        ).join(
            Block, Violation.block_id == Block.id
        ).filter(
            *base_filter
        ).group_by(Block.block_number).order_by(Block.block_number)
        
        trends_result = await db.execute(trends_stmt)
        trends = []
        for row in trends_result:
            trends.append({
                'period': f"Block {row.block_number}",
                'total_violations': row.total or 0,
                'critical_violations': row.critical or 0,
                'major_violations': row.major or 0,
                'minor_violations': row.minor or 0,
                'resolved_violations': row.resolved or 0,
                'unresolved_violations': row.unresolved or 0
            })
    
    elif period_type == "monthly":
        # Group by month
        trends_stmt = select(
            func.to_char(Violation.created_at, 'YYYY-MM').label('month'),
            func.count(Violation.id).label('total'),
            func.sum(case((Violation.severity == 'Critical', 1), else_=0)).label('critical'),
            func.sum(case((Violation.severity == 'Major', 1), else_=0)).label('major'),
            func.sum(case((Violation.severity == 'Minor', 1), else_=0)).label('minor'),
            func.sum(case((Violation.resolved == True, 1), else_=0)).label('resolved'),
            func.sum(case((Violation.resolved == False, 1), else_=0)).label('unresolved')
        ).join(
            ScheduleRun, Violation.schedule_run_id == ScheduleRun.id
        ).filter(
            *base_filter
        ).group_by('month').order_by('month')
        
        trends_result = await db.execute(trends_stmt)
        trends = []
        for row in trends_result:
            trends.append({
                'period': row.month,
                'total_violations': row.total or 0,
                'critical_violations': row.critical or 0,
                'major_violations': row.major or 0,
                'minor_violations': row.minor or 0,
                'resolved_violations': row.resolved or 0,
                'unresolved_violations': row.unresolved or 0
            })
    else:
        # Academic year grouping
        trends_stmt = select(
            ScheduleRun.academic_year,
            func.count(Violation.id).label('total'),
            func.sum(case((Violation.severity == 'Critical', 1), else_=0)).label('critical'),
            func.sum(case((Violation.severity == 'Major', 1), else_=0)).label('major'),
            func.sum(case((Violation.severity == 'Minor', 1), else_=0)).label('minor'),
            func.sum(case((Violation.resolved == True, 1), else_=0)).label('resolved'),
            func.sum(case((Violation.resolved == False, 1), else_=0)).label('unresolved')
        ).join(
            ScheduleRun, Violation.schedule_run_id == ScheduleRun.id
        ).filter(
            *base_filter
        ).group_by(ScheduleRun.academic_year).order_by(ScheduleRun.academic_year)
        
        trends_result = await db.execute(trends_stmt)
        trends = []
        for row in trends_result:
            trends.append({
                'period': row.academic_year,
                'total_violations': row.total or 0,
                'critical_violations': row.critical or 0,
                'major_violations': row.major or 0,
                'minor_violations': row.minor or 0,
                'resolved_violations': row.resolved or 0,
                'unresolved_violations': row.unresolved or 0
            })
    
    # Get total violations
    total_violations_stmt = select(func.count(Violation.id)).join(
        ScheduleRun, Violation.schedule_run_id == ScheduleRun.id
    ).filter(*base_filter)
    total_violations = (await db.execute(total_violations_stmt)).scalar() or 0
    
    # Get violations by rule
    rule_stmt = select(
        Rule.rule_code,
        func.count(Violation.id).label('count')
    ).join(
        Violation, Rule.id == Violation.rule_id
    ).join(
        ScheduleRun, Violation.schedule_run_id == ScheduleRun.id
    ).filter(
        *base_filter
    ).group_by(Rule.rule_code)
    
    rule_result = await db.execute(rule_stmt)
    # Fetch all rows immediately to avoid "result object is closed" error
    rule_rows = rule_result.all()
    violations_by_rule = {row.rule_code: row.count for row in rule_rows}
    
    # Get violations by severity
    severity_stmt = select(
        Violation.severity,
        func.count(Violation.id).label('count')
    ).join(
        ScheduleRun, Violation.schedule_run_id == ScheduleRun.id
    ).filter(
        *base_filter
    ).group_by(Violation.severity)
    
    severity_result = await db.execute(severity_stmt)
    violations_by_severity = {row.severity or 'Unknown': row.count for row in severity_result}
    
    return {
        'period_type': period_type,
        'total_violations': total_violations,
        'trends': trends,
        'violations_by_rule': violations_by_rule,
        'violations_by_severity': violations_by_severity
    }


async def get_resident_workload_analytics(
    db: AsyncSession,
    tenant_id: int,
    department_id: int,
    schedule_run_id: Optional[int] = None,
    academic_year: Optional[str] = None
) -> Dict[str, Any]:
    """
    Get resident workload analytics for the department.
    
    Args:
        schedule_run_id: Optional schedule run ID to filter by (uses published schedule if not provided)
        
    Returns:
        Dictionary with resident workload analytics
    """
    # Set tenant schema context
    await set_tenant_schema_context(db, tenant_id)
    
    # If no schedule_run_id provided, use the latest published schedule
    if not schedule_run_id:
        latest_schedule_stmt = select(ScheduleRun.id).filter(
            ScheduleRun.tenant_id == tenant_id,
            ScheduleRun.department_id == department_id,
            ScheduleRun.published == True
        ).order_by(ScheduleRun.created_at.desc()).limit(1)
        
        latest_result = await db.execute(latest_schedule_stmt)
        latest_schedule = latest_result.scalar_one_or_none()
        if not latest_schedule:
            return {
                'total_residents': 0,
                'residents': [],
                'average_assignments_per_resident': 0.0,
                'average_workload_score': None,
                'workload_by_pgy': {},
                'residents_by_workload': {}
            }
        schedule_run_id = latest_schedule
    
    # Get all residents
    residents_stmt = select(Resident).filter(
        Resident.tenant_id == tenant_id,
        Resident.department_id == department_id,
        Resident.status == 'Active'
    )
    # Filter by academic_year if provided, otherwise use schedule's academic_year
    if academic_year:
        residents_stmt = residents_stmt.filter(Resident.academic_year == academic_year)
    elif schedule_run_id:
        # Get academic_year from schedule
        schedule_stmt = select(ScheduleRun.academic_year).filter(
            ScheduleRun.id == schedule_run_id,
            ScheduleRun.tenant_id == tenant_id,
            ScheduleRun.department_id == department_id
        )
        schedule_result = await db.execute(schedule_stmt)
        schedule_academic_year = schedule_result.scalar_one_or_none()
        if schedule_academic_year:
            residents_stmt = residents_stmt.filter(Resident.academic_year == schedule_academic_year)
    residents_result = await db.execute(residents_stmt)
    residents = residents_result.scalars().all()
    
    # Get assignments for this schedule
    assignments_stmt = select(Assignment).filter(
        Assignment.tenant_id == tenant_id,
        Assignment.department_id == department_id,
        Assignment.schedule_run_id == schedule_run_id
    )
    assignments_result = await db.execute(assignments_stmt)
    assignments = assignments_result.scalars().all()
    
    # Group assignments by resident
    assignments_by_resident = defaultdict(list)
    for assignment in assignments:
        assignments_by_resident[assignment.resident_id].append(assignment)
    
    # Critical rotation codes (ICU, Night shifts, etc.)
    critical_rotation_codes = {'ICU', 'ICUN', 'HOSPN', 'TELEN', 'GMFN'}
    vacation_codes = {'VAC', 'VACATION'}
    
    # Get all unique rotation IDs from assignments
    all_rotation_ids = list(set(a.rotation_id for a in assignments))
    
    # Fetch all rotation codes in bulk to avoid lazy loading issues
    rotation_codes_map = {}
    if all_rotation_ids:
        rotations_stmt = select(Rotation.id, Rotation.code).filter(
            Rotation.id.in_(all_rotation_ids),
            Rotation.tenant_id == tenant_id,
            Rotation.department_id == department_id
        )
        rotations_result = await db.execute(rotations_stmt)
        rotation_codes_map = {row.id: row.code for row in rotations_result.all()}
    
    # Get violations by resident
    violations_stmt = select(
        Violation.resident_id,
        func.count(Violation.id).label('count')
    ).filter(
        Violation.tenant_id == tenant_id,
        Violation.department_id == department_id,
        Violation.schedule_run_id == schedule_run_id
    ).group_by(Violation.resident_id)
    
    violations_result = await db.execute(violations_stmt)
    violations_by_resident = {row.resident_id: row.count for row in violations_result.all()}
    
    # Build resident workload data
    resident_items = []
    total_assignments = 0
    workload_scores = []
    
    for resident in residents:
        resident_assignments = assignments_by_resident.get(resident.id, [])
        total_assignments += len(resident_assignments)
        
        # Count unique blocks
        unique_blocks = set(a.block_id for a in resident_assignments)
        total_blocks_assigned = len(unique_blocks)
        
        # Count critical rotations and vacation blocks using pre-fetched rotation codes
        critical_count = 0
        vacation_blocks = 0
        
        for a in resident_assignments:
            rotation_code = rotation_codes_map.get(a.rotation_id)
            if rotation_code:
                if rotation_code in critical_rotation_codes:
                    critical_count += 1
                if rotation_code in vacation_codes:
                    vacation_blocks += 1
        
        # Calculate average assignments per block
        avg_per_block = len(resident_assignments) / total_blocks_assigned if total_blocks_assigned > 0 else 0
        
        # Calculate workload score (simplified: assignments + critical rotations - vacations)
        workload_score = len(resident_assignments) + (critical_count * 0.5) - (vacation_blocks * 0.3)
        workload_scores.append(workload_score)
        
        violations_count = violations_by_resident.get(resident.id, 0)
        
        resident_items.append({
            'resident_id': resident.id,
            'resident_name': f"{resident.first_name} {resident.last_name}",
            'pgy_level': resident.pgy_level,
            'cohort': resident.cohort,
            'total_assignments': len(resident_assignments),
            'total_blocks_assigned': total_blocks_assigned,
            'average_assignments_per_block': round(avg_per_block, 2),
            'critical_rotations_count': critical_count,
            'vacation_blocks': vacation_blocks,
            'violations_count': violations_count,
            'workload_score': round(workload_score, 2)
        })
    
    # Calculate averages
    avg_assignments_per_resident = total_assignments / len(residents) if residents else 0
    avg_workload_score = sum(workload_scores) / len(workload_scores) if workload_scores else None
    
    # Group by PGY
    workload_by_pgy = defaultdict(lambda: {'total_residents': 0, 'total_assignments': 0, 'avg_workload_score': 0.0})
    for item in resident_items:
        pgy = f"PGY{item['pgy_level']}"
        workload_by_pgy[pgy]['total_residents'] += 1
        workload_by_pgy[pgy]['total_assignments'] += item['total_assignments']
        workload_by_pgy[pgy]['avg_workload_score'] += item['workload_score']
    
    for pgy in workload_by_pgy:
        count = workload_by_pgy[pgy]['total_residents']
        if count > 0:
            workload_by_pgy[pgy]['avg_workload_score'] = round(workload_by_pgy[pgy]['avg_workload_score'] / count, 2)
    
    # Categorize by workload
    residents_by_workload = {'High': 0, 'Medium': 0, 'Low': 0}
    if avg_workload_score:
        for item in resident_items:
            score = item['workload_score']
            if score > avg_workload_score * 1.2:
                residents_by_workload['High'] += 1
            elif score < avg_workload_score * 0.8:
                residents_by_workload['Low'] += 1
            else:
                residents_by_workload['Medium'] += 1
    
    return {
        'total_residents': len(residents),
        'residents': resident_items,
        'average_assignments_per_resident': round(avg_assignments_per_resident, 2),
        'average_workload_score': round(avg_workload_score, 2) if avg_workload_score else None,
        'workload_by_pgy': dict(workload_by_pgy),
        'residents_by_workload': residents_by_workload
    }


async def get_rotation_utilization(
    db: AsyncSession,
    tenant_id: int,
    department_id: int,
    schedule_run_id: Optional[int] = None
) -> Dict[str, Any]:
    """
    Get rotation utilization analytics for the department.
    
    Args:
        schedule_run_id: Optional schedule run ID to filter by (uses published schedule if not provided)
        
    Returns:
        Dictionary with rotation utilization analytics
    """
    # Set tenant schema context
    await set_tenant_schema_context(db, tenant_id)
    
    # If no schedule_run_id provided, use the latest published schedule
    if not schedule_run_id:
        latest_schedule_stmt = select(ScheduleRun.id).filter(
            ScheduleRun.tenant_id == tenant_id,
            ScheduleRun.department_id == department_id,
            ScheduleRun.published == True
        ).order_by(ScheduleRun.created_at.desc()).limit(1)
        
        latest_result = await db.execute(latest_schedule_stmt)
        latest_schedule = latest_result.scalar_one_or_none()
        if not latest_schedule:
            return {
                'total_rotations': 0,
                'rotations': [],
                'average_utilization': 0.0,
                'under_utilized_count': 0,
                'over_utilized_count': 0,
                'optimally_utilized_count': 0,
                'utilization_by_category': {}
            }
        schedule_run_id = latest_schedule
    
    # Get all active rotations
    rotations_stmt = select(Rotation).filter(
        Rotation.tenant_id == tenant_id,
        Rotation.department_id == department_id,
        Rotation.status == 'Active'
    )
    rotations_result = await db.execute(rotations_stmt)
    rotations = rotations_result.scalars().all()
    
    # Get assignments for this schedule
    assignments_stmt = select(Assignment).filter(
        Assignment.tenant_id == tenant_id,
        Assignment.department_id == department_id,
        Assignment.schedule_run_id == schedule_run_id
    )
    assignments_result = await db.execute(assignments_stmt)
    assignments = assignments_result.scalars().all()
    
    # Group assignments by rotation and block
    assignments_by_rotation_block = defaultdict(lambda: defaultdict(int))
    assignments_by_rotation = defaultdict(list)
    
    for assignment in assignments:
        assignments_by_rotation[assignment.rotation_id].append(assignment)
        assignments_by_rotation_block[assignment.rotation_id][assignment.block_id] += 1
    
    # Get unique blocks per rotation
    blocks_by_rotation = defaultdict(set)
    for assignment in assignments:
        blocks_by_rotation[assignment.rotation_id].add(assignment.block_id)
    
    # Build rotation utilization data
    rotation_items = []
    total_utilization = 0
    under_utilized = 0
    over_utilized = 0
    optimally_utilized = 0
    
    for rotation in rotations:
        rotation_assignments = assignments_by_rotation.get(rotation.id, [])
        total_assignments = len(rotation_assignments)
        blocks_covered = len(blocks_by_rotation.get(rotation.id, set()))
        
        # Calculate average assignments per block
        avg_per_block = total_assignments / blocks_covered if blocks_covered > 0 else 0
        
        # Calculate utilization percentage (can exceed 100% to show over-utilization intensity)
        # Use average assignments per block divided by capacity
        if rotation.max_capacity and rotation.max_capacity > 0:
            # Utilization = (average assignments per block / max capacity) * 100
            # Can exceed 100% to show intensity of over-utilization
            utilization_percentage = (avg_per_block / rotation.max_capacity) * 100
        elif rotation.min_capacity and rotation.min_capacity > 0:
            # If no max capacity, use min capacity as reference
            # Can exceed 100% to show intensity of over-utilization
            utilization_percentage = (avg_per_block / rotation.min_capacity) * 100
        else:
            utilization_percentage = 0.0
        
        total_utilization += utilization_percentage
        
        # Check if under/over utilized based on average per block
        is_under = False
        is_over = False
        
        if rotation.min_capacity and avg_per_block < rotation.min_capacity:
            is_under = True
            under_utilized += 1
        elif rotation.max_capacity and avg_per_block > rotation.max_capacity:
            is_over = True
            over_utilized += 1
        else:
            optimally_utilized += 1
        
        rotation_items.append({
            'rotation_id': rotation.id,
            'rotation_code': rotation.code,
            'rotation_name': rotation.name,
            'min_capacity': rotation.min_capacity,
            'max_capacity': rotation.max_capacity,
            'total_assignments': total_assignments,
            'utilization_percentage': round(utilization_percentage, 2),
            'blocks_covered': blocks_covered,
            'average_assignments_per_block': round(avg_per_block, 2),
            'is_under_utilized': is_under,
            'is_over_utilized': is_over
        })
    
    # Calculate average utilization
    avg_utilization = total_utilization / len(rotations) if rotations else 0
    
    # Categorize utilization
    utilization_by_category = {'Under-utilized': under_utilized, 'Over-utilized': over_utilized, 'Optimal': optimally_utilized}
    
    return {
        'total_rotations': len(rotations),
        'rotations': rotation_items,
        'average_utilization': round(avg_utilization, 2),
        'under_utilized_count': under_utilized,
        'over_utilized_count': over_utilized,
        'optimally_utilized_count': optimally_utilized,
        'utilization_by_category': utilization_by_category
    }


async def get_fairness_score_trends(
    db: AsyncSession,
    tenant_id: int,
    department_id: int,
    period_type: str = "academic-year"
) -> Dict[str, Any]:
    """
    Get fairness score trends for the department.
    
    Args:
        period_type: Type of period ("academic-year", "monthly")
        
    Returns:
        Dictionary with fairness score trends
    """
    # Set tenant schema context
    await set_tenant_schema_context(db, tenant_id)
    
    # Base filters
    completed_filter = [
        ScheduleRun.tenant_id == tenant_id,
        ScheduleRun.department_id == department_id,
        ScheduleRun.status == 'COMPLETED'
    ]
    published_filter = completed_filter + [ScheduleRun.published == True]
    
    # Initialize variables
    trends = []
    fairness_by_year = {}
    
    if period_type == "academic-year":
        # Group by academic year
        # Fetch published completed runs (priority) and all completed as fallback
        published_stmt = select(
            ScheduleRun.id,
            ScheduleRun.academic_year,
            ScheduleRun.fairness_score,
            ScheduleRun.total_assignments,
            ScheduleRun.total_violations,
            ScheduleRun.created_at,
            ScheduleRun.published
        ).filter(
            *published_filter
        ).order_by(ScheduleRun.academic_year, ScheduleRun.created_at.desc())

        completed_stmt = select(
            ScheduleRun.id,
            ScheduleRun.academic_year,
            ScheduleRun.fairness_score,
            ScheduleRun.total_assignments,
            ScheduleRun.total_violations,
            ScheduleRun.created_at,
            ScheduleRun.published
        ).filter(
            *completed_filter
        ).order_by(ScheduleRun.academic_year, ScheduleRun.created_at.desc())

        published_rows = (await db.execute(published_stmt)).all()
        completed_rows = (await db.execute(completed_stmt)).all()

        schedules_by_year = defaultdict(list)

        def add_rows(rows):
            for row in rows:
                schedule_id = str(row.id)
                academic_year = row.academic_year
                fairness_score = float(row.fairness_score) if row.fairness_score else None
                total_assignments = row.total_assignments
                total_violations = row.total_violations
                created_at = row.created_at.isoformat() if row.created_at else None
                schedules_by_year[academic_year].append({
                    'schedule_id': schedule_id,
                    'academic_year': academic_year,
                    'fairness_score': fairness_score,
                    'total_assignments': total_assignments,
                    'total_violations': total_violations,
                    'success_rate': calculate_success_rate(total_assignments, total_violations),
                    'created_at': created_at,
                    'published': bool(row.published)
                })

        add_rows(published_rows)
        add_rows(completed_rows)

        # Per academic year, pick latest published if present; else latest completed
        for year, schedules in schedules_by_year.items():
            published_first = [s for s in schedules if s['published']]
            chosen = published_first[0] if published_first else schedules[0]  # lists already sorted by created_at desc
            trends.append({
                'period': year,
                'schedule_id': chosen['schedule_id'],
                'academic_year': chosen['academic_year'],
                'fairness_score': chosen['fairness_score'],
                'total_assignments': chosen['total_assignments'],
                'total_violations': chosen['total_violations'],
                'success_rate': chosen['success_rate'],
                'created_at': chosen['created_at']
            })
            fairness_by_year[year] = chosen['fairness_score']
        
        trends.sort(key=lambda x: x['academic_year'])
    
    else:  # monthly
        # Group by month
        # Monthly grouping
        published_stmt = select(
            ScheduleRun.id,
            ScheduleRun.academic_year,
            func.to_char(ScheduleRun.created_at, 'YYYY-MM').label('month'),
            ScheduleRun.fairness_score,
            ScheduleRun.total_assignments,
            ScheduleRun.total_violations,
            ScheduleRun.created_at,
            ScheduleRun.published
        ).filter(
            *published_filter
        ).order_by('month', ScheduleRun.created_at.desc())

        completed_stmt = select(
            ScheduleRun.id,
            ScheduleRun.academic_year,
            func.to_char(ScheduleRun.created_at, 'YYYY-MM').label('month'),
            ScheduleRun.fairness_score,
            ScheduleRun.total_assignments,
            ScheduleRun.total_violations,
            ScheduleRun.created_at,
            ScheduleRun.published
        ).filter(
            *completed_filter
        ).order_by('month', ScheduleRun.created_at.desc())

        published_rows = (await db.execute(published_stmt)).all()
        completed_rows = (await db.execute(completed_stmt)).all()

        schedules_by_month = defaultdict(list)

        def add_rows_month(rows):
            for row in rows:
                schedule_id = str(row.id)
                academic_year = row.academic_year
                month = row.month
                fairness_score = float(row.fairness_score) if row.fairness_score else None
                total_assignments = row.total_assignments
                total_violations = row.total_violations
                created_at = row.created_at.isoformat() if row.created_at else None
                schedules_by_month[month].append({
                    'schedule_id': schedule_id,
                    'academic_year': academic_year,
                    'fairness_score': fairness_score,
                    'total_assignments': total_assignments,
                    'total_violations': total_violations,
                    'success_rate': calculate_success_rate(total_assignments, total_violations),
                    'created_at': created_at,
                    'published': bool(row.published)
                })

        add_rows_month(published_rows)
        add_rows_month(completed_rows)

        for month, schedules in sorted(schedules_by_month.items()):
            published_first = [s for s in schedules if s['published']]
            chosen = published_first[0] if published_first else schedules[0]
            trends.append({
                'period': month,
                'schedule_id': chosen['schedule_id'],
                'academic_year': chosen['academic_year'],
                'fairness_score': chosen['fairness_score'],
                'total_assignments': chosen['total_assignments'],
                'total_violations': chosen['total_violations'],
                'success_rate': chosen['success_rate'],
                'created_at': chosen['created_at']
            })
    
    # Calculate average fairness score
    avg_stmt = select(func.avg(ScheduleRun.fairness_score)).filter(*completed_filter)
    avg_result = await db.execute(avg_stmt)
    avg_value = avg_result.scalar()
    average_fairness_score = float(avg_value) if avg_value is not None else None
    
    # Score distribution
    distribution_stmt = select(
        case(
            (ScheduleRun.fairness_score < 1000, '0-1000'),
            (ScheduleRun.fairness_score < 5000, '1000-5000'),
            (ScheduleRun.fairness_score < 10000, '5000-10000'),
            (ScheduleRun.fairness_score < 20000, '10000-20000'),
            else_='20000+'
        ).label('range'),
        func.count(ScheduleRun.id).label('count')
    ).filter(
        *completed_filter,
        ScheduleRun.fairness_score.isnot(None)
    ).group_by('range')
    
    distribution_result = await db.execute(distribution_stmt)
    # Fetch all rows and extract data immediately to avoid "result object is closed" error
    distribution_rows = distribution_result.all()
    # Extract data immediately into plain Python structures
    score_distribution = {}
    for row in distribution_rows:
        range_key = row.range
        count = row.count
        score_distribution[range_key] = count
    
    return {
        'period_type': period_type,
        'average_fairness_score': round(average_fairness_score, 2) if average_fairness_score else None,
        'trends': trends,
        'fairness_by_academic_year': fairness_by_year,
        'score_distribution': score_distribution
    }


async def get_fairness_breakdown(
    db: AsyncSession,
    tenant_id: int,
    department_id: int,
    schedule_run_id: Optional[int] = None
) -> Dict[str, Any]:
    """
    Compute fairness breakdown per resident for a schedule run.
    If schedule_run_id not provided: use latest published, else latest completed.
    Dimensions: workload, night, weekend, icu, elective, vacation, overall (0-1, higher is better).
    """
    await set_tenant_schema_context(db, tenant_id)

    # Choose schedule run: latest published (PUBLISHED or COMPLETED with published=True) -> latest completed
    schedule_stmt = None
    if schedule_run_id:
        schedule_stmt = select(ScheduleRun).filter(
            ScheduleRun.id == schedule_run_id,
            ScheduleRun.tenant_id == tenant_id,
            ScheduleRun.department_id == department_id,
            ScheduleRun.status.in_(["PUBLISHED", "COMPLETED"])
        )
    else:
        schedule_stmt = select(ScheduleRun).filter(
            ScheduleRun.tenant_id == tenant_id,
            ScheduleRun.department_id == department_id,
            ScheduleRun.published == True,
            ScheduleRun.status.in_(["PUBLISHED", "COMPLETED"])
        ).order_by(ScheduleRun.published_at.desc(), ScheduleRun.created_at.desc()).limit(1)

    schedule_result = await db.execute(schedule_stmt)
    schedule_run = schedule_result.scalar_one_or_none()

    if not schedule_run:
        # fallback to latest completed
        fallback_stmt = select(ScheduleRun).filter(
            ScheduleRun.tenant_id == tenant_id,
            ScheduleRun.department_id == department_id,
            ScheduleRun.status == 'COMPLETED'
        ).order_by(ScheduleRun.created_at.desc()).limit(1)
        fb_res = await db.execute(fallback_stmt)
        schedule_run = fb_res.scalar_one_or_none()

    if not schedule_run:
        return {
            'schedule_id': None,
            'academic_year': None,
            'dimensions': ['workload', 'night', 'weekend', 'icu', 'elective', 'vacation', 'overall'],
            'residents': [],
            'averages': {
                'workload': 0.0, 'night': 0.0, 'weekend': 0.0, 'icu': 0.0, 'elective': 0.0, 'vacation': 0.0, 'overall': 0.0
            },
            'resident_count': 0,
            'message': 'No completed schedule found'
        }

    # Load residents (active)
    residents_stmt = select(Resident).filter(
        Resident.tenant_id == tenant_id,
        Resident.department_id == department_id,
        Resident.status == 'Active'
    )
    # Filter by academic_year from schedule if available
    if schedule_run and schedule_run.academic_year:
        residents_stmt = residents_stmt.filter(Resident.academic_year == schedule_run.academic_year)
    elif academic_year:
        residents_stmt = residents_stmt.filter(Resident.academic_year == academic_year)
    residents_res = await db.execute(residents_stmt)
    residents = residents_res.scalars().all()
    resident_map = {r.id: r for r in residents}

    if not residents:
        return {
            'schedule_id': str(schedule_run.id),
            'academic_year': schedule_run.academic_year,
            'dimensions': ['workload', 'night', 'weekend', 'icu', 'elective', 'vacation', 'overall'],
            'residents': [],
            'averages': {
                'workload': 0.0, 'night': 0.0, 'weekend': 0.0, 'icu': 0.0, 'elective': 0.0, 'vacation': 0.0, 'overall': 0.0
            },
            'resident_count': 0,
            'message': 'No active residents'
        }

    # Load rotations
    rotations_stmt = select(Rotation).filter(
        Rotation.tenant_id == tenant_id,
        Rotation.department_id == department_id
    )
    rotations_res = await db.execute(rotations_stmt)
    rotations = rotations_res.scalars().all()
    rotation_map = {r.id: r for r in rotations}

    # Night / ICU / vacation codes
    night_codes = {'HOSPN', 'TELEN', 'GMFN', 'ICUN'}
    icu_codes = {'ICU', 'ICUN'}
    vacation_codes = {'VAC', 'VACAY', 'VACATION'}

    # Assignments for this run
    assignments_stmt = select(Assignment).filter(
        Assignment.schedule_run_id == schedule_run.id,
        Assignment.tenant_id == tenant_id,
        Assignment.department_id == department_id
    )
    assignments_res = await db.execute(assignments_stmt)
    assignments = assignments_res.scalars().all()

    # Counters per resident
    per_res_counts = {}
    for a in assignments:
        rid = a.resident_id
        rot = rotation_map.get(a.rotation_id)
        if not rot:
            continue
        code = (rot.code or '').upper()
        entry = per_res_counts.setdefault(rid, {
            'total': 0,
            'night': 0,
            'weekend': 0,
            'icu': 0,
            'elective': 0,
            'vacation': 0
        })
        entry['total'] += 1
        if code in night_codes:
            entry['night'] += 1
        if rot.requires_weekend_coverage:
            entry['weekend'] += 1
        if code in icu_codes:
            entry['icu'] += 1
        if rot.is_elective:
            entry['elective'] += 1
        if code in vacation_codes:
            entry['vacation'] += 1

    # Averages across residents (only those with entries; if none, use all residents)
    resident_ids = per_res_counts.keys() if per_res_counts else resident_map.keys()
    def avg(metric):
        vals = [per_res_counts.get(rid, {}).get(metric, 0) for rid in resident_ids]
        return sum(vals) / len(vals) if vals else 0

    avg_total = avg('total')
    avg_night = avg('night')
    avg_weekend = avg('weekend')
    avg_icu = avg('icu')
    avg_elective = avg('elective')
    avg_vacation = avg('vacation')

    def score(value, target):
        # Simple balance: 1 - deviation ratio; clamp to [0,1]
        if target <= 0:
            return 1.0 if value == 0 else max(0.0, 1 - value * 0.1)
        return max(0.0, min(1.0, 1 - abs(value - target) / (target if target else 1)))

    residents_scores = []
    for rid in resident_ids:
        r = resident_map.get(rid)
        counts = per_res_counts.get(rid, {'total': 0, 'night': 0, 'weekend': 0, 'icu': 0, 'elective': 0, 'vacation': 0})
        workload_s = score(counts['total'], avg_total)
        night_s = score(counts['night'], avg_night)
        weekend_s = score(counts['weekend'], avg_weekend)
        icu_s = score(counts['icu'], avg_icu)
        elective_s = score(counts['elective'], avg_elective)
        vacation_s = score(counts['vacation'], avg_vacation)
        # Overall: simple average of dimensions
        overall_s = (workload_s + night_s + weekend_s + icu_s + elective_s + vacation_s) / 6

        residents_scores.append({
            'resident_id': rid,
            'resident_name': f"{getattr(r, 'first_name', '')} {getattr(r, 'last_name', '')}".strip(),
            'pgy_level': getattr(r, 'pgy_level', None),
            'cohort': getattr(r, 'cohort', None),
            'scores': {
                'workload': round(workload_s, 2),
                'night': round(night_s, 2),
                'weekend': round(weekend_s, 2),
                'icu': round(icu_s, 2),
                'elective': round(elective_s, 2),
                'vacation': round(vacation_s, 2),
                'overall': round(overall_s, 2)
            }
        })

    # Averages of scores
    def avg_score(key):
        vals = [r['scores'][key] for r in residents_scores]
        return round(sum(vals) / len(vals), 2) if vals else 0.0

    averages_scores = {
        'workload': avg_score('workload'),
        'night': avg_score('night'),
        'weekend': avg_score('weekend'),
        'icu': avg_score('icu'),
        'elective': avg_score('elective'),
        'vacation': avg_score('vacation'),
        'overall': avg_score('overall')
    }
    overall_schedule_score = averages_scores['overall']

    return {
        'schedule_id': str(schedule_run.id),
        'academic_year': schedule_run.academic_year,
        'dimensions': ['workload', 'night', 'weekend', 'icu', 'elective', 'vacation', 'overall'],
        'residents': residents_scores,
        'averages': averages_scores,
        'resident_count': len(residents_scores),
        'overall_score': overall_schedule_score,
        'message': None
    }

async def get_violation_summary(
    db: AsyncSession,
    tenant_id: int,
    department_id: int,
    schedule_run_id: Optional[int] = None
) -> Dict[str, Any]:
    """
    Get violation summary for the department.
    Groups violations by rule type/description for dashboard display.
    
    Args:
        schedule_run_id: Optional schedule run ID (uses latest published if not provided)
        
    Returns:
        Dictionary with violation summary grouped by type
    """
    # Set tenant schema context
    await set_tenant_schema_context(db, tenant_id)
    
    # Get latest published schedule or specified schedule
    if schedule_run_id:
        schedule_stmt = select(ScheduleRun).filter(
            ScheduleRun.id == schedule_run_id,
            ScheduleRun.tenant_id == tenant_id,
            ScheduleRun.department_id == department_id
        )
    else:
        # Get latest published schedule
        schedule_stmt = select(ScheduleRun).filter(
            ScheduleRun.tenant_id == tenant_id,
            ScheduleRun.department_id == department_id,
            ScheduleRun.published == True
        ).order_by(ScheduleRun.published_at.desc()).limit(1)
    
    schedule_result = await db.execute(schedule_stmt)
    schedule_run = schedule_result.scalar_one_or_none()
    
    if not schedule_run:
        return {
            'total_violations': 0,
            'unresolved_violations': 0,
            'violations': [],
            'message': 'No published schedule found'
        }
    
    # Get violations with rule information
    violations_stmt = select(
        Violation,
        Rule.rule_code,
        Rule.description,
        Rule.severity
    ).join(
        Rule, Violation.rule_id == Rule.id
    ).filter(
        Violation.schedule_run_id == schedule_run.id,
        Violation.tenant_id == tenant_id,
        Violation.department_id == department_id
    )
    
    violations_result = await db.execute(violations_stmt)
    violations_rows = violations_result.all()
    
    # Group violations by rule description/type
    violations_by_type = defaultdict(lambda: {'count': 0, 'severity': None, 'rule_code': None})
    total_violations = 0
    unresolved_violations = 0
    
    # Map rule descriptions to user-friendly names
    violation_type_mapping = {
        'No consecutive ICU or Night blocks': 'Consecutive Night Shifts',
        'Maximum ICU blocks per year': 'Overallocated ICU',
        'Minimum gap between vacation blocks': 'Vacation Overlap',
        'ACGME duty hour compliance (≤80 hours/week)': 'Duty Hour Violations',
        'Rotation capacity limits (min/max residents)': 'Capacity Violations',
        'PGY-level eligibility for rotations': 'PGY Eligibility Violations',
        'No night shifts before/after clinic blocks': 'Clinic-Night Conflicts',
        'Jeopardy coverage requirements per block': 'Jeopardy Coverage Violations',
        'Elective PGY eligibility': 'Elective Eligibility Violations'
    }
    
    for violation, rule_code, rule_description, rule_severity in violations_rows:
        total_violations += 1
        if not violation.resolved:
            unresolved_violations += 1
        
        # Use mapped name or fallback to rule description
        violation_type = violation_type_mapping.get(rule_description, rule_description)
        
        if violation_type not in violations_by_type:
            violations_by_type[violation_type] = {
                'count': 0,
                'severity': rule_severity or 'Major',
                'rule_code': rule_code
            }
        
        violations_by_type[violation_type]['count'] += 1
    
    # Convert to list format
    violations_list = []
    for violation_type, data in sorted(violations_by_type.items(), key=lambda x: x[1]['count'], reverse=True):
        violations_list.append({
            'violation_type': violation_type,
            'count': data['count'],
            'severity': data['severity'],
            'rule_code': data['rule_code']
        })
    
    return {
        'total_violations': total_violations,
        'unresolved_violations': unresolved_violations,
        'violations': violations_list
    }

