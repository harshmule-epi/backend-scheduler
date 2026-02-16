"""
Block Service
Business logic for block management.
Uses SQLAlchemy ORM for all database operations.
Uses tenant-specific schemas for data isolation.
"""

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update, and_, func, delete as sql_delete
from typing import Dict, Any, List, Optional
from datetime import datetime, date, timedelta

from models import Block
from .utils import set_tenant_schema_context


async def get_current_block(
    db: AsyncSession,
    tenant_id: int,
    department_id: int
) -> Dict[str, Any]:
    """Get the current active block (block that contains today's date)."""
    await set_tenant_schema_context(db, tenant_id)
    
    today = date.today()
    
    stmt = select(Block).filter(
        Block.tenant_id == tenant_id,
        Block.department_id == department_id,
        Block.is_active == True,
        Block.start_date <= today,
        Block.end_date >= today
    ).order_by(Block.block_number.desc()).limit(1)
    
    result = await db.execute(stmt)
    block = result.scalar_one_or_none()
    
    if not block:
        return {
            'block': None,
            'message': 'No active block found for today'
        }
    
    return {
        'block': {
            'block_id': block.id,
            'academic_year': block.academic_year,
            'block_number': block.block_number,
            'start_date': block.start_date.isoformat() if block.start_date else None,
            'end_date': block.end_date.isoformat() if block.end_date else None,
            'is_active': block.is_active,
            'created_at': block.created_at.isoformat() if block.created_at else None
        },
        'message': f'Current block: Block {block.block_number} ({block.academic_year})'
    }


async def list_blocks(
    db: AsyncSession,
    tenant_id: int,
    department_id: int,
    academic_year: Optional[str] = None,
    is_active: Optional[bool] = None,
    limit: int = 100,
    offset: int = 0
) -> Dict[str, Any]:
    """List blocks with optional filters."""
    await set_tenant_schema_context(db, tenant_id)
    
    stmt = select(Block).filter(
        Block.tenant_id == tenant_id,
        Block.department_id == department_id
    )
    
    if academic_year:
        stmt = stmt.filter(Block.academic_year == academic_year)
    if is_active is not None:
        stmt = stmt.filter(Block.is_active == is_active)
    
    # Get total count
    count_stmt = select(func.count(Block.id)).filter(
        Block.tenant_id == tenant_id,
        Block.department_id == department_id
    )
    if academic_year:
        count_stmt = count_stmt.filter(Block.academic_year == academic_year)
    if is_active is not None:
        count_stmt = count_stmt.filter(Block.is_active == is_active)
    
    total_result = await db.execute(count_stmt)
    total = total_result.scalar() or 0
    
    # Get paginated results
    stmt = stmt.order_by(Block.academic_year.desc(), Block.block_number.asc()).limit(limit).offset(offset)
    result = await db.execute(stmt)
    blocks = result.scalars().all()
    
    blocks_list = []
    for block in blocks:
        blocks_list.append({
            'block_id': block.id,
            'academic_year': block.academic_year,
            'block_number': block.block_number,
            'start_date': block.start_date.isoformat() if block.start_date else None,
            'end_date': block.end_date.isoformat() if block.end_date else None,
            'is_active': block.is_active,
            'created_at': block.created_at.isoformat() if block.created_at else None
        })
    
    return {
        'blocks': blocks_list,
        'total': total,
        'academic_year': academic_year
    }


async def get_block_details(
    db: AsyncSession,
    tenant_id: int,
    department_id: int,
    block_id: int
) -> Dict[str, Any]:
    """Get details of a specific block."""
    await set_tenant_schema_context(db, tenant_id)
    
    stmt = select(Block).filter(
        Block.id == block_id,
        Block.tenant_id == tenant_id,
        Block.department_id == department_id
    )
    
    result = await db.execute(stmt)
    block = result.scalar_one_or_none()
    
    if not block:
        raise Exception(f"Block {block_id} not found")
    
    return {
        'block_id': block.id,
        'academic_year': block.academic_year,
        'block_number': block.block_number,
        'start_date': block.start_date.isoformat() if block.start_date else None,
        'end_date': block.end_date.isoformat() if block.end_date else None,
        'is_active': block.is_active,
        'created_at': block.created_at.isoformat() if block.created_at else None
    }


async def create_blocks_for_academic_year(
    db: AsyncSession,
    tenant_id: int,
    department_id: int,
    academic_year: str,
    start_date: str,
    block_duration_days: int = 14,
    total_blocks: int = 26,
    is_active: bool = True
) -> Dict[str, Any]:
    """
    Create all blocks for an academic year.
    This generates multiple blocks (typically 26) for the given academic year.
    
    Note: The last block includes all remaining days to cover the full academic year.
    For example, if 14 days × 26 blocks = 364 days, but the year has 365 days,
    the last block will be 15 days to include June 30.
    """
    await set_tenant_schema_context(db, tenant_id)
    
    # Parse start date
    try:
        start = datetime.strptime(start_date, '%Y-%m-%d').date()
    except ValueError:
        raise Exception(f"Invalid date format: {start_date}. Expected YYYY-MM-DD")
    
    # Calculate academic year end date (typically June 30 of the second year)
    # Academic year format: "YYYY-YYYY" (e.g., "2025-2026")
    try:
        year_parts = academic_year.split('-')
        if len(year_parts) != 2:
            raise ValueError("Invalid academic year format")
        end_year = int(year_parts[1])
        # Academic year ends on June 30 of the second year
        academic_year_end = date(end_year, 6, 30)
    except (ValueError, IndexError):
        raise Exception(f"Invalid academic year format: {academic_year}. Expected YYYY-YYYY (e.g., 2025-2026)")
    
    # Check if blocks already exist for this academic year
    existing_stmt = select(Block).filter(
        Block.tenant_id == tenant_id,
        Block.department_id == department_id,
        Block.academic_year == academic_year
    )
    existing_result = await db.execute(existing_stmt)
    existing_blocks = existing_result.scalars().all()
    
    if existing_blocks:
        raise Exception(f"Blocks already exist for academic year {academic_year}. Use update or delete existing blocks first.")
    
    # Generate blocks
    blocks_created = []
    current_date = start
    
    # Calculate how many days the first (total_blocks - 1) blocks will cover
    # This helps us determine where the last block should start
    days_covered_by_standard_blocks = (total_blocks - 1) * block_duration_days
    last_block_start_date = start + timedelta(days=days_covered_by_standard_blocks)
    
    # Validate that last block start is before or on academic year end
    if last_block_start_date > academic_year_end:
        raise Exception(
            f"Cannot create {total_blocks} blocks: Last block would start on {last_block_start_date} "
            f"which is after academic year end ({academic_year_end}). "
            f"Reduce total_blocks or increase block_duration_days."
        )
    
    for block_num in range(1, total_blocks + 1):
        block_start = current_date
        
        # For the last block, start from calculated start date and end on academic year end
        # This ensures all remaining days are included
        if block_num == total_blocks:
            block_start = last_block_start_date
            block_end = academic_year_end
        else:
            # For blocks 1-25, use standard duration
            block_end = current_date + timedelta(days=block_duration_days - 1)  # -1 because start_date is day 1
        
        block = Block(
            tenant_id=tenant_id,
            department_id=department_id,
            academic_year=academic_year,
            block_number=block_num,
            start_date=block_start,
            end_date=block_end,
            is_active=is_active,
            created_at=datetime.utcnow()
        )
        
        db.add(block)
        blocks_created.append({
            'block_id': None,  # Will be set after commit
            'academic_year': academic_year,
            'block_number': block_num,
            'start_date': block_start.isoformat(),
            'end_date': block_end.isoformat(),
            'is_active': is_active,
            'created_at': datetime.utcnow().isoformat()
        })
        
        # Move to next block (start of next block is day after current block ends)
        # Only move if not the last block
        if block_num < total_blocks:
            current_date = block_end + timedelta(days=1)
    
    try:
        await db.commit()
        
        # Refresh to get IDs
        for i, block in enumerate(blocks_created):
            # We can't easily get IDs without querying, so we'll return what we have
            pass
        
        return {
            'academic_year': academic_year,
            'blocks_created': total_blocks,
            'total_blocks': total_blocks,
            'message': f'Successfully created {total_blocks} blocks for academic year {academic_year}',
            'blocks': blocks_created
        }
    except Exception as e:
        await db.rollback()
        raise Exception(f"Failed to create blocks: {str(e)}")


async def update_block(
    db: AsyncSession,
    tenant_id: int,
    department_id: int,
    block_id: int,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    is_active: Optional[bool] = None
) -> Dict[str, Any]:
    """Update a specific block."""
    await set_tenant_schema_context(db, tenant_id)
    
    stmt = select(Block).filter(
        Block.id == block_id,
        Block.tenant_id == tenant_id,
        Block.department_id == department_id
    )
    
    result = await db.execute(stmt)
    block = result.scalar_one_or_none()
    
    if not block:
        raise Exception(f"Block {block_id} not found")
    
    # Update fields
    if start_date is not None:
        try:
            block.start_date = datetime.strptime(start_date, '%Y-%m-%d').date()
        except ValueError:
            raise Exception(f"Invalid date format: {start_date}. Expected YYYY-MM-DD")
    
    if end_date is not None:
        try:
            block.end_date = datetime.strptime(end_date, '%Y-%m-%d').date()
        except ValueError:
            raise Exception(f"Invalid date format: {end_date}. Expected YYYY-MM-DD")
    
    if is_active is not None:
        block.is_active = is_active
    
    # Validate dates
    if block.start_date and block.end_date and block.end_date <= block.start_date:
        raise Exception("end_date must be greater than start_date")
    
    try:
        await db.commit()
        await db.refresh(block)
        
        return {
            'block_id': block.id,
            'academic_year': block.academic_year,
            'block_number': block.block_number,
            'start_date': block.start_date.isoformat() if block.start_date else None,
            'end_date': block.end_date.isoformat() if block.end_date else None,
            'is_active': block.is_active,
            'message': f'Block {block.block_number} updated successfully'
        }
    except Exception as e:
        await db.rollback()
        raise Exception(f"Failed to update block: {str(e)}")


async def get_blocks_by_academic_year(
    db: AsyncSession,
    tenant_id: int,
    department_id: int,
    academic_year: str
) -> Dict[str, Any]:
    """Get all blocks for a specific academic year."""
    await set_tenant_schema_context(db, tenant_id)
    
    stmt = select(Block).filter(
        Block.tenant_id == tenant_id,
        Block.department_id == department_id,
        Block.academic_year == academic_year
    ).order_by(Block.block_number.asc())
    
    result = await db.execute(stmt)
    blocks = result.scalars().all()
    
    blocks_list = []
    for block in blocks:
        blocks_list.append({
            'block_id': block.id,
            'academic_year': block.academic_year,
            'block_number': block.block_number,
            'start_date': block.start_date.isoformat() if block.start_date else None,
            'end_date': block.end_date.isoformat() if block.end_date else None,
            'is_active': block.is_active,
            'created_at': block.created_at.isoformat() if block.created_at else None
        })
    
    return {
        'blocks': blocks_list,
        'total': len(blocks_list),
        'academic_year': academic_year
    }


async def generate_academic_year_blocks(
    db: AsyncSession,
    tenant_id: int,
    department_id: int,
    academic_year: str,
    start_date: str,
    block_duration_days: int = 14,
    total_blocks: int = 26,
    overwrite_existing: bool = False
) -> Dict[str, Any]:
    """
    Generate all blocks for an academic year.
    Similar to create_blocks but with option to overwrite existing blocks.
    
    Note: The last block includes all remaining days to cover the full academic year.
    For example, if 14 days × 26 blocks = 364 days, but the year has 365 days,
    the last block will be 15 days to include June 30.
    """
    await set_tenant_schema_context(db, tenant_id)
    
    # Parse start date
    try:
        start = datetime.strptime(start_date, '%Y-%m-%d').date()
    except ValueError:
        raise Exception(f"Invalid date format: {start_date}. Expected YYYY-MM-DD")
    
    # Calculate academic year end date (typically June 30 of the second year)
    # Academic year format: "YYYY-YYYY" (e.g., "2025-2026")
    try:
        year_parts = academic_year.split('-')
        if len(year_parts) != 2:
            raise ValueError("Invalid academic year format")
        end_year = int(year_parts[1])
        # Academic year ends on June 30 of the second year
        academic_year_end = date(end_year, 6, 30)
    except (ValueError, IndexError):
        raise Exception(f"Invalid academic year format: {academic_year}. Expected YYYY-YYYY (e.g., 2025-2026)")
    
    # Check existing blocks
    existing_stmt = select(Block).filter(
        Block.tenant_id == tenant_id,
        Block.department_id == department_id,
        Block.academic_year == academic_year
    )
    existing_result = await db.execute(existing_stmt)
    existing_blocks = existing_result.scalars().all()
    
    blocks_updated = 0
    blocks_created = 0
    
    if existing_blocks and not overwrite_existing:
        raise Exception(f"Blocks already exist for academic year {academic_year}. Set overwrite_existing=true to replace them.")
    
    # Delete existing blocks if overwriting
    if existing_blocks and overwrite_existing:
        delete_stmt = sql_delete(Block).filter(
            Block.tenant_id == tenant_id,
            Block.department_id == department_id,
            Block.academic_year == academic_year
        )
        await db.execute(delete_stmt)
        blocks_updated = len(existing_blocks)
    
    # Generate new blocks
    current_date = start
    
    # Calculate how many days the first (total_blocks - 1) blocks will cover
    # This helps us determine where the last block should start
    days_covered_by_standard_blocks = (total_blocks - 1) * block_duration_days
    last_block_start_date = start + timedelta(days=days_covered_by_standard_blocks)
    
    # Validate that last block start is before or on academic year end
    if last_block_start_date > academic_year_end:
        raise Exception(
            f"Cannot create {total_blocks} blocks: Last block would start on {last_block_start_date} "
            f"which is after academic year end ({academic_year_end}). "
            f"Reduce total_blocks or increase block_duration_days."
        )
    
    for block_num in range(1, total_blocks + 1):
        block_start = current_date
        
        # For the last block, start from calculated start date and end on academic year end
        # This ensures all remaining days are included
        if block_num == total_blocks:
            block_start = last_block_start_date
            block_end = academic_year_end
        else:
            # For blocks 1-25, use standard duration
            block_end = current_date + timedelta(days=block_duration_days - 1)
        
        block = Block(
            tenant_id=tenant_id,
            department_id=department_id,
            academic_year=academic_year,
            block_number=block_num,
            start_date=block_start,
            end_date=block_end,
            is_active=True,
            created_at=datetime.utcnow()
        )
        
        db.add(block)
        blocks_created += 1
        
        # Move to next block (only if not the last block)
        if block_num < total_blocks:
            current_date = block_end + timedelta(days=1)
    
    try:
        await db.commit()
        
        return {
            'success': True,
            'academic_year': academic_year,
            'blocks_created': blocks_created,
            'blocks_updated': blocks_updated,
            'total_blocks': total_blocks,
            'message': f'Successfully generated {blocks_created} blocks for academic year {academic_year}' + 
                      (f' (replaced {blocks_updated} existing blocks)' if blocks_updated > 0 else '')
        }
    except Exception as e:
        await db.rollback()
        raise Exception(f"Failed to generate blocks: {str(e)}")

