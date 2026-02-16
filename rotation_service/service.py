"""
Rotation Service
Business logic for rotation management.
Uses SQLAlchemy ORM for all database operations.
Uses tenant-specific schemas (tenant_1, tenant_2, etc.) for data isolation.
"""

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update, func, and_, or_
from sqlalchemy.dialects.postgresql import insert as pg_insert
from typing import Dict, Any, List, Optional
from datetime import datetime
import io
import json
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter

from models import Rotation, Assignment, Block, Resident
from sqlalchemy.orm import selectinload
from .schemas import (
    RotationCreate, RotationUpdate, RotationResponse,
    RotationCapacityResponse, RotationCapacityBlock,
    RotationCoverageResponse, RotationCoverageBlock
)
from .utils import set_tenant_schema_context


async def list_rotations(
    db: AsyncSession,
    tenant_id: int,
    department_id: int,
    skip: int = 0,
    limit: int = 100,
    is_elective: Optional[bool] = None,
    status: str = "Active"
) -> Dict[str, Any]:
    """
    List rotations for the department using ORM from tenant schema.
    """
    # Set tenant schema context
    await set_tenant_schema_context(db, tenant_id)
    
    # Build query - exclude inactive/deleted rotations (only Active by default)
    default_status = status if status else "Active"
    stmt = select(Rotation).filter(
        Rotation.tenant_id == tenant_id,
        Rotation.department_id == department_id,
        Rotation.status == default_status  # Only return active rotations by default
    )
    
    # Apply filters (status already applied above, but allow override if explicitly provided)
    if status and status != default_status:
        stmt = stmt.filter(Rotation.status == status)
    
    if is_elective is not None:
        stmt = stmt.filter(Rotation.is_elective == is_elective)
    
    # Order by created_at DESC (latest first)
    stmt = stmt.order_by(Rotation.created_at.desc()).offset(skip).limit(limit)
    
    # Execute query
    result = await db.execute(stmt)
    rotations = result.scalars().all()
    
    # Get total count
    count_stmt = select(func.count(Rotation.id)).filter(
        Rotation.tenant_id == tenant_id,
        Rotation.department_id == department_id
    )
    if status:
        count_stmt = count_stmt.filter(Rotation.status == status)
    if is_elective is not None:
        count_stmt = count_stmt.filter(Rotation.is_elective == is_elective)
    
    total_result = await db.execute(count_stmt)
    total = total_result.scalar() or 0
    
    return {
        'rotations': rotations,
        'total': total,
        'skip': skip,
        'limit': limit
    }


async def get_rotation(
    db: AsyncSession,
    rotation_id: int,
    tenant_id: int,
    department_id: int
) -> Optional[Rotation]:
    """
    Get a single rotation by ID using ORM from tenant schema.
    """
    # Set tenant schema context
    await set_tenant_schema_context(db, tenant_id)
    
    stmt = select(Rotation).filter(
        Rotation.id == rotation_id,
        Rotation.tenant_id == tenant_id,
        Rotation.department_id == department_id,
        Rotation.status == 'Active'  # Only return active rotations
    )
    
    result = await db.execute(stmt)
    return result.scalar_one_or_none()


async def create_rotation(
    db: AsyncSession,
    rotation_data: RotationCreate,
    tenant_id: int,
    department_id: int,
    user_id: Optional[int] = None
) -> Rotation:
    """
    Create a new rotation using ORM in tenant schema.
    """
    # Set tenant schema context
    await set_tenant_schema_context(db, tenant_id)
    
    # Check if code already exists in this department
    existing = await db.execute(
        select(Rotation).filter(
            Rotation.code == rotation_data.code.upper(),
            Rotation.tenant_id == tenant_id,
            Rotation.department_id == department_id
        )
    )
    if existing.scalar_one_or_none():
        raise ValueError(f"Rotation with code '{rotation_data.code}' already exists in this department")
    
    # Validate capacity
    if rotation_data.max_capacity is not None and rotation_data.min_capacity is not None:
        if rotation_data.max_capacity < rotation_data.min_capacity:
            raise ValueError("max_capacity must be >= min_capacity")
    
    # Create rotation object
    rotation = Rotation(
        tenant_id=tenant_id,
        department_id=department_id,
        code=rotation_data.code.upper(),
        name=rotation_data.name,
        min_capacity=rotation_data.min_capacity,
        max_capacity=rotation_data.max_capacity,
        duration_weeks=rotation_data.duration_weeks,
        is_elective=rotation_data.is_elective,
        eligible_pgy=rotation_data.eligible_pgy,
        requires_weekend_coverage=rotation_data.requires_weekend_coverage,
        exclusive_rule=rotation_data.exclusive_rule,
        rules=rotation_data.rules,
        duty_hours_per_week=rotation_data.duty_hours_per_week,
        min_required=rotation_data.min_required,
        max_allowed=rotation_data.max_allowed,
        status=rotation_data.status or 'Active',
        # New cohort-based fields
        rotation_category=rotation_data.rotation_category,
        shift_type=rotation_data.shift_type,
        is_clinic=rotation_data.is_clinic,
        is_floor=rotation_data.is_floor,
        pgy_block_limits=rotation_data.pgy_block_limits,
        forbidden_pgy=rotation_data.forbidden_pgy,
        is_mandatory=rotation_data.is_mandatory,
        mandatory_block=rotation_data.mandatory_block,
        mandatory_pgy=rotation_data.mandatory_pgy,
        requires_pairing=rotation_data.requires_pairing,
        pairing_count=rotation_data.pairing_count,
        pairing_pgy=rotation_data.pairing_pgy,
        allows_night=rotation_data.allows_night,
        night_rotation_code=rotation_data.night_rotation_code,
        day_rotation_code=rotation_data.day_rotation_code,
        track_eligibility=rotation_data.track_eligibility,
        display_order=rotation_data.display_order,
        created_at=datetime.utcnow()
    )
    
    try:
        db.add(rotation)
        await db.commit()
        await db.refresh(rotation)
        return rotation
    except Exception as e:
        await db.rollback()
        raise Exception(f"Failed to create rotation: {str(e)}")


async def update_rotation(
    db: AsyncSession,
    rotation_id: int,
    rotation_data: RotationUpdate,
    tenant_id: int,
    department_id: int
) -> Optional[Rotation]:
    """
    Update rotation using ORM in tenant schema.
    """
    # Set tenant schema context
    await set_tenant_schema_context(db, tenant_id)
    
    # Get existing rotation
    stmt = select(Rotation).filter(
        Rotation.id == rotation_id,
        Rotation.tenant_id == tenant_id,
        Rotation.department_id == department_id
    )
    result = await db.execute(stmt)
    rotation = result.scalar_one_or_none()
    
    if not rotation:
        return None
    
    # Check code uniqueness if code is being updated
    if rotation_data.code and rotation_data.code.upper() != rotation.code:
        existing = await db.execute(
            select(Rotation).filter(
                Rotation.code == rotation_data.code.upper(),
                Rotation.tenant_id == tenant_id,
                Rotation.department_id == department_id,
                Rotation.id != rotation_id
            )
        )
        if existing.scalar_one_or_none():
            raise ValueError(f"Rotation with code '{rotation_data.code}' already exists in this department")
    
    # Update fields
    update_data = rotation_data.dict(exclude_unset=True)
    
    # Validate capacity if both are being updated
    if 'max_capacity' in update_data or 'min_capacity' in update_data:
        new_min = update_data.get('min_capacity', rotation.min_capacity)
        new_max = update_data.get('max_capacity', rotation.max_capacity)
        if new_min is not None and new_max is not None and new_max < new_min:
            raise ValueError("max_capacity must be >= min_capacity")
    
    # Apply updates
    for key, value in update_data.items():
        if key == 'code' and value:
            setattr(rotation, key, value.upper())
        else:
            setattr(rotation, key, value)
    
    rotation.updated_at = datetime.utcnow()
    
    try:
        await db.commit()
        await db.refresh(rotation)
        return rotation
    except Exception as e:
        await db.rollback()
        raise Exception(f"Failed to update rotation: {str(e)}")


async def delete_rotation(
    db: AsyncSession,
    rotation_id: int,
    tenant_id: int,
    department_id: int
) -> bool:
    """
    Soft delete rotation (set status to Inactive) using ORM in tenant schema.
    """
    # Set tenant schema context
    await set_tenant_schema_context(db, tenant_id)
    
    stmt = update(Rotation).filter(
        Rotation.id == rotation_id,
        Rotation.tenant_id == tenant_id,
        Rotation.department_id == department_id
    ).values(
        status='Inactive'
    )
    
    try:
        result = await db.execute(stmt)
        await db.commit()
        return result.rowcount > 0
    except Exception as e:
        await db.rollback()
        raise Exception(f"Failed to delete rotation: {str(e)}")


async def get_rotation_capacity(
    db: AsyncSession,
    rotation_id: int,
    tenant_id: int,
    department_id: int,
    academic_year: Optional[str] = None,
    block_id: Optional[int] = None
) -> Optional[RotationCapacityResponse]:
    """
    Get rotation capacity per block using ORM from tenant schema.
    """
    # Set tenant schema context
    await set_tenant_schema_context(db, tenant_id)
    
    # Get rotation
    rotation = await get_rotation(db, rotation_id, tenant_id, department_id)
    if not rotation:
        return None
    
    # Get blocks
    blocks_stmt = select(Block).filter(
        Block.tenant_id == tenant_id,
        Block.department_id == department_id
    )
    
    if academic_year:
        blocks_stmt = blocks_stmt.filter(Block.academic_year == academic_year)
    
    if block_id:
        blocks_stmt = blocks_stmt.filter(Block.id == block_id)
    
    blocks_stmt = blocks_stmt.order_by(Block.block_number)
    
    blocks_result = await db.execute(blocks_stmt)
    blocks = blocks_result.scalars().all()
    
    if not blocks:
        return RotationCapacityResponse(
            rotation_id=rotation.id,
            rotation_code=rotation.code,
            rotation_name=rotation.name,
            min_capacity=rotation.min_capacity,
            max_capacity=rotation.max_capacity,
            blocks=[],
            total_blocks=0,
            total_assigned=0,
            average_assigned=0.0
        )
    
    # Get assignments per block
    capacity_blocks = []
    total_assigned = 0
    
    for block in blocks:
        # Count assignments for this rotation in this block
        assignments_stmt = select(func.count(Assignment.id)).filter(
            Assignment.rotation_id == rotation_id,
            Assignment.block_id == block.id,
            Assignment.tenant_id == tenant_id,
            Assignment.department_id == department_id
        )
        
        assigned_result = await db.execute(assignments_stmt)
        assigned = assigned_result.scalar() or 0
        total_assigned += assigned
        
        # Calculate available slots
        available = (rotation.max_capacity - assigned) if rotation.max_capacity else None
        if available is not None and available < 0:
            available = 0
        
        # Check if under/over capacity
        is_under = rotation.min_capacity is not None and assigned < rotation.min_capacity
        is_over = rotation.max_capacity is not None and assigned > rotation.max_capacity
        
        capacity_blocks.append(
            RotationCapacityBlock(
                block_id=block.id,
                block_number=block.block_number,
                academic_year=block.academic_year,
                assigned=assigned,
                available=available if available is not None else 999,
                min_required=rotation.min_capacity,
                is_under_capacity=is_under,
                is_over_capacity=is_over
            )
        )
    
    average_assigned = total_assigned / len(blocks) if blocks else 0.0
    
    return RotationCapacityResponse(
        rotation_id=rotation.id,
        rotation_code=rotation.code,
        rotation_name=rotation.name,
        min_capacity=rotation.min_capacity,
        max_capacity=rotation.max_capacity,
        blocks=capacity_blocks,
        total_blocks=len(blocks),
        total_assigned=total_assigned,
        average_assigned=round(average_assigned, 2)
    )


async def get_rotation_coverage(
    db: AsyncSession,
    rotation_id: int,
    tenant_id: int,
    department_id: int,
    academic_year: Optional[str] = None
) -> Optional[RotationCoverageResponse]:
    """
    Get rotation coverage per block with resident details using ORM from tenant schema.
    """
    # Set tenant schema context
    await set_tenant_schema_context(db, tenant_id)
    
    # Get rotation
    rotation = await get_rotation(db, rotation_id, tenant_id, department_id)
    if not rotation:
        return None
    
    # Get blocks
    blocks_stmt = select(Block).filter(
        Block.tenant_id == tenant_id,
        Block.department_id == department_id
    )
    
    if academic_year:
        blocks_stmt = blocks_stmt.filter(Block.academic_year == academic_year)
    
    blocks_stmt = blocks_stmt.order_by(Block.block_number)
    
    blocks_result = await db.execute(blocks_stmt)
    blocks = blocks_result.scalars().all()
    
    if not blocks:
        return RotationCoverageResponse(
            rotation_id=rotation.id,
            rotation_code=rotation.code,
            rotation_name=rotation.name,
            min_capacity=rotation.min_capacity,
            max_capacity=rotation.max_capacity,
            blocks=[],
            total_blocks=0,
            blocks_with_adequate_coverage=0,
            blocks_under_coverage=0,
            blocks_over_capacity=0,
            overall_coverage_status='Adequate'
        )
    
    # Get assignments with resident details per block
    coverage_blocks = []
    blocks_adequate = 0
    blocks_under = 0
    blocks_over = 0
    
    for block in blocks:
        # Get assignments for this rotation in this block
        assignments_stmt = select(Assignment, Resident).join(
            Resident, Assignment.resident_id == Resident.id
        ).filter(
            Assignment.rotation_id == rotation_id,
            Assignment.block_id == block.id,
            Assignment.tenant_id == tenant_id,
            Assignment.department_id == department_id
        )
        
        assignments_result = await db.execute(assignments_stmt)
        assignments = assignments_result.all()
        
        assigned_count = len(assignments)
        required_coverage = rotation.min_capacity if rotation.min_capacity else 1
        
        # Determine coverage status
        if rotation.max_capacity and assigned_count > rotation.max_capacity:
            coverage_status = 'Over'
            blocks_over += 1
        elif assigned_count < required_coverage:
            coverage_status = 'Under'
            blocks_under += 1
        else:
            coverage_status = 'Adequate'
            blocks_adequate += 1
        
        # Get resident details
        residents = []
        for assignment, resident in assignments:
            residents.append({
                'resident_id': resident.id,
                'first_name': resident.first_name,
                'last_name': resident.last_name,
                'pgy_level': resident.pgy_level,
                'email': resident.email
            })
        
        coverage_blocks.append(
            RotationCoverageBlock(
                block_id=block.id,
                block_number=block.block_number,
                academic_year=block.academic_year,
                start_date=block.start_date.isoformat() if block.start_date else None,
                end_date=block.end_date.isoformat() if block.end_date else None,
                assigned_residents=assigned_count,
                required_coverage=required_coverage,
                coverage_status=coverage_status,
                residents=residents
            )
        )
    
    # Determine overall coverage status
    if blocks_over > 0:
        overall_status = 'Over'
    elif blocks_under > blocks_adequate:
        overall_status = 'Under'
    else:
        overall_status = 'Adequate'
    
    return RotationCoverageResponse(
        rotation_id=rotation.id,
        rotation_code=rotation.code,
        rotation_name=rotation.name,
        min_capacity=rotation.min_capacity,
        max_capacity=rotation.max_capacity,
        blocks=coverage_blocks,
        total_blocks=len(blocks),
        blocks_with_adequate_coverage=blocks_adequate,
        blocks_under_coverage=blocks_under,
        blocks_over_capacity=blocks_over,
        overall_coverage_status=overall_status
    )


async def bulk_import_rotations(
    db: AsyncSession,
    file_content: bytes,
    tenant_id: int,
    department_id: int,
    user_id: Optional[int] = None
) -> Dict[str, Any]:
    """
    Import rotations from Excel file.
    
    Expected Excel format:
    - Row 1: Headers (Code, Name, Min Capacity, Max Capacity, Duration Weeks,
             Is Elective, Eligible PGY, Weekend Coverage, Status, Duty Hours, Min Required, Max Allowed)
    - Row 2+: Data rows
    
    Returns:
    - Dict with total, success, failed counts and errors list
    """
    # Set tenant schema context
    await set_tenant_schema_context(db, tenant_id)
    
    # Load workbook from bytes
    workbook = load_workbook(io.BytesIO(file_content), data_only=True)
    sheet = workbook.active
    
    # Expected column headers (case-insensitive)
    expected_headers = {
        'code': 'Code',
        'name': 'Name',
        'min_capacity': 'Min Capacity',
        'max_capacity': 'Max Capacity',
        'duration_weeks': 'Duration Weeks',
        'is_elective': 'Is Elective',
        'eligible_pgy': 'Eligible PGY',
        'requires_weekend_coverage': 'Weekend Coverage',
        'status': 'Status',
        'duty_hours_per_week': 'Duty Hours',
        'min_required': 'Min Required',
        'max_allowed': 'Max Allowed'
    }
    
    # Find header row and column indices
    header_row = None
    column_indices = {}
    
    for row_idx, row in enumerate(sheet.iter_rows(min_row=1, max_row=10, values_only=False), start=1):
        row_values = [cell.value for cell in row if cell.value]
        if any(header.lower() in str(val).lower() for val in row_values for header in expected_headers.values()):
            header_row = row_idx
            # Map headers to column indices
            for col_idx, cell in enumerate(row, start=1):
                if cell.value:
                    cell_value = str(cell.value).strip()
                    for key, header in expected_headers.items():
                        if header.lower() in cell_value.lower():
                            column_indices[key] = col_idx
                            break
            break
    
    if not header_row:
        raise ValueError("Could not find header row in Excel file. Expected headers: Code, Name, Min Capacity, etc.")
    
    # Process data rows
    total = 0
    success = 0
    failed = 0
    errors = []
    
    for row_idx, row in enumerate(sheet.iter_rows(min_row=header_row + 1, values_only=False), start=header_row + 1):
        # Skip empty rows
        if not any(cell.value for cell in row):
            continue
        
        total += 1
        
        try:
            # Extract values from columns
            def get_value(key, default=None):
                col_idx = column_indices.get(key)
                if col_idx and col_idx <= len(row):
                    value = row[col_idx - 1].value
                    return value if value is not None else default
                return default
            
            code = get_value('code')
            if not code:
                raise ValueError("Code is required")
            
            name = get_value('name', code)
            min_capacity = get_value('min_capacity')
            max_capacity = get_value('max_capacity')
            duration_weeks = get_value('duration_weeks')
            is_elective = get_value('is_elective', False)
            eligible_pgy_str = get_value('eligible_pgy')
            weekend_coverage = get_value('requires_weekend_coverage', False)
            status = get_value('status', 'Active')
            duty_hours = get_value('duty_hours_per_week')
            min_required = get_value('min_required')
            max_allowed = get_value('max_allowed')
            
            # Convert types
            if min_capacity is not None:
                min_capacity = int(min_capacity)
            if max_capacity is not None:
                max_capacity = int(max_capacity)
            if duration_weeks is not None:
                duration_weeks = int(duration_weeks)
            if isinstance(is_elective, str):
                is_elective = is_elective.lower() in ('true', 'yes', '1', 'y')
            if isinstance(weekend_coverage, str):
                weekend_coverage = weekend_coverage.lower() in ('true', 'yes', '1', 'y')
            if duty_hours is not None:
                duty_hours = int(duty_hours)
            if min_required is not None:
                min_required = int(min_required)
            if max_allowed is not None:
                max_allowed = int(max_allowed)
            
            # Parse eligible_pgy (can be comma-separated or JSON array)
            eligible_pgy = None
            if eligible_pgy_str:
                if isinstance(eligible_pgy_str, str):
                    # Try to parse as JSON array first
                    try:
                        eligible_pgy = json.loads(eligible_pgy_str)
                    except:
                        # Parse as comma-separated
                        eligible_pgy = [int(x.strip()) for x in eligible_pgy_str.split(',') if x.strip().isdigit()]
                elif isinstance(eligible_pgy_str, list):
                    eligible_pgy = [int(x) for x in eligible_pgy_str if isinstance(x, (int, str)) and str(x).isdigit()]
            
            # Validate capacity
            if min_capacity is not None and max_capacity is not None and max_capacity < min_capacity:
                raise ValueError(f"max_capacity ({max_capacity}) must be >= min_capacity ({min_capacity})")
            
            # Create rotation data
            rotation_data = RotationCreate(
                code=str(code).strip(),
                name=str(name).strip(),
                min_capacity=min_capacity,
                max_capacity=max_capacity,
                duration_weeks=duration_weeks,
                is_elective=bool(is_elective),
                eligible_pgy=eligible_pgy,
                requires_weekend_coverage=bool(weekend_coverage),
                status=str(status).strip() if status else 'Active',
                duty_hours_per_week=duty_hours,
                min_required=min_required,
                max_allowed=max_allowed
            )
            
            # Create rotation
            await create_rotation(db, rotation_data, tenant_id, department_id, user_id)
            success += 1
            
        except Exception as e:
            failed += 1
            errors.append({
                "row": row_idx,
                "error": str(e),
                "code": str(get_value('code', 'N/A'))
            })
    
    return {
        "total_rows": total,
        "successful_imports": success,
        "failed_imports": failed,
        "errors": errors
    }


async def export_rotations_to_excel(
    db: AsyncSession,
    tenant_id: int,
    department_id: int,
    status_filter: str = "Active"
) -> bytes:
    """
    Export rotations to Excel file.
    
    Returns:
    - Excel file as bytes
    """
    # Set tenant schema context
    await set_tenant_schema_context(db, tenant_id)
    
    # Get all rotations
    result = await list_rotations(
        db, tenant_id, department_id,
        skip=0, limit=10000,
        is_elective=None, status=status_filter
    )
    
    rotations = result['rotations']
    
    # Create workbook
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Rotations"
    
    # Define headers
    headers = [
        "Code", "Name", "Min Capacity", "Max Capacity", "Duration Weeks",
        "Is Elective", "Eligible PGY", "Weekend Coverage", "Status",
        "Duty Hours/Week", "Min Required", "Max Allowed"
    ]
    
    # Style headers
    header_fill = PatternFill(start_color="366092", end_color="366092", fill_type="solid")
    header_font = Font(bold=True, color="FFFFFF")
    
    # Write headers
    for col_idx, header in enumerate(headers, start=1):
        cell = sheet.cell(row=1, column=col_idx, value=header)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center")
    
    # Write data rows
    for row_idx, rotation in enumerate(rotations, start=2):
        # Format eligible_pgy as comma-separated string
        eligible_pgy_str = ""
        if rotation.eligible_pgy:
            if isinstance(rotation.eligible_pgy, list):
                eligible_pgy_str = ", ".join(str(x) for x in rotation.eligible_pgy)
            else:
                eligible_pgy_str = str(rotation.eligible_pgy)
        
        row_data = [
            rotation.code,
            rotation.name,
            rotation.min_capacity,
            rotation.max_capacity,
            rotation.duration_weeks,
            "Yes" if rotation.is_elective else "No",
            eligible_pgy_str,
            "Yes" if rotation.requires_weekend_coverage else "No",
            rotation.status,
            rotation.duty_hours_per_week,
            rotation.min_required,
            rotation.max_allowed
        ]
        
        for col_idx, value in enumerate(row_data, start=1):
            sheet.cell(row=row_idx, column=col_idx, value=value)
    
    # Auto-adjust column widths
    for col_idx, header in enumerate(headers, start=1):
        column_letter = get_column_letter(col_idx)
        max_length = len(header)
        
        for row in sheet.iter_rows(min_row=2, max_row=sheet.max_row, min_col=col_idx, max_col=col_idx):
            for cell in row:
                if cell.value:
                    max_length = max(max_length, len(str(cell.value)))
        
        sheet.column_dimensions[column_letter].width = min(max_length + 2, 50)
    
    # Save to bytes
    excel_buffer = io.BytesIO()
    workbook.save(excel_buffer)
    excel_buffer.seek(0)
    
    return excel_buffer.getvalue()


async def seed_preset_rotations(
    db: AsyncSession,
    tenant_id: int,
    department_id: int
) -> Dict[str, Any]:
    """
    Seed preset/default rotations using cohort-based seed script.
    This is useful for first-time setup when there are 0 rotations.
    
    Returns:
        Dict with counts of rotations seeded
    """
    import os
    from pathlib import Path
    from sqlalchemy import select, func, text
    
    await set_tenant_schema_context(db, tenant_id)
    
    # Check current count
    rotations_count_stmt = select(func.count(Rotation.id)).filter(
        Rotation.tenant_id == tenant_id,
        Rotation.department_id == department_id
    )
    
    rotations_result = await db.execute(rotations_count_stmt)
    rotations_count_before = rotations_result.scalar() or 0
    
    rotations_seeded = 0
    
    # Always seed rotations (SQL uses ON CONFLICT DO UPDATE to handle existing rotations)
    # This allows re-seeding to update rotations with latest definitions
    # Read and execute the cohort-based seed script
    script_path = Path(__file__).parent.parent / "scripts" / "dml" / "seed_rotations_v3_cohort.sql"
    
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
    rotations_result = await db.execute(rotations_count_stmt)
    rotations_count_after = rotations_result.scalar() or 0
    rotations_seeded = rotations_count_after - rotations_count_before
    
    return {
        'rotations_seeded': rotations_seeded,
        'rotations_count_before': rotations_count_before,
        'rotations_count_after': rotations_count_after,
        'message': f'Seeded {rotations_seeded} rotations'
    }



