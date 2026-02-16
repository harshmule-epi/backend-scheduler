"""
Preference Mapper
Maps existing preferences table format to engine-usable format.
Converts rank/weight to preference_value scale (-5 to +5).
"""

import logging
from typing import Dict, Any, List, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from models import Preference, Rotation, Block
from scheduling_service.utils.schema import set_tenant_schema_context

logger = logging.getLogger(__name__)


def convert_rank_weight_to_preference_value(rank: Optional[int], weight: Optional[float]) -> int:
    """
    Convert existing rank/weight format to preference_value (-5 to +5).
    
    Mapping strategy:
    - rank 1 (best) + weight 1.0 = +5 (strongly prefer)
    - rank 1 + weight 0.5 = +3 (prefer)
    - rank 5 + weight 1.0 = +1 (slightly prefer)
    - rank 10+ = -1 (slightly avoid)
    - No rank/weight = 0 (neutral)
    
    Formula: preference_value = round((max_rank - rank + 1) / max_rank * 5 * weight)
    Where max_rank = 10 (reasonable upper bound)
    """
    if rank is None or rank <= 0:
        return 0
    
    if weight is None:
        weight = 1.0
    else:
        weight = float(weight)
    
    # Normalize rank to preference_value scale
    # Rank 1 (best) should map to +5, rank 10+ should map to -1 or 0
    max_rank = 10
    normalized_rank = min(rank, max_rank)
    
    # Convert: lower rank (better) = higher preference_value
    # Rank 1 -> 5, rank 5 -> 2, rank 10 -> 0
    base_value = ((max_rank - normalized_rank + 1) / max_rank) * 5
    
    # Apply weight multiplier
    preference_value = round(base_value * weight)
    
    # Clamp to -5 to +5 range
    preference_value = max(-5, min(5, preference_value))
    
    return preference_value


async def load_resident_preferences(
    db: AsyncSession,
    tenant_id: int,
    department_id: int,
    academic_year: Optional[str] = None,
    rotations: Optional[List[Dict]] = None,
    blocks: Optional[List[Dict]] = None
) -> Dict[str, Dict[str, Any]]:
    """
    Load preferences from existing preferences table and map to engine format.
    
    Existing table structure:
    - resident_id (FK)
    - rotation_id (FK)
    - rank (1 = highest preference)
    - weight (0.0 to 1.0)
    - academic_year
    
    Engine format:
    {
        resident_id: {
            "rotation": {
                "ICU": 3,      # rotation_code -> preference_value
                "CLINIC": -2
            },
            "vacation": {
                "block_id_5": 5  # block_id -> preference_value (if rotation is VAC/VACAY/VACATION)
            }
        }
    }
    
    Args:
        db: Database session
        tenant_id: Tenant ID
        department_id: Department ID
        academic_year: Optional academic year filter
        rotations: Optional pre-loaded rotations list (for performance)
        blocks: Optional pre-loaded blocks list (for validation)
    
    Returns:
        Preferences in engine format
    """
    await set_tenant_schema_context(db, tenant_id)
    
    # Build query
    stmt = select(Preference).filter(
        Preference.tenant_id == tenant_id,
        Preference.department_id == department_id
    )
    
    if academic_year:
        stmt = stmt.filter(
            (Preference.academic_year == academic_year) |
            (Preference.academic_year.is_(None))
        )
    
    result = await db.execute(stmt)
    preferences_list = result.scalars().all()
    
    # Load rotations if not provided
    if rotations is None:
        rotation_stmt = select(Rotation).filter(
            Rotation.tenant_id == tenant_id,
            Rotation.department_id == department_id,
            Rotation.status == 'Active'
        )
        rotation_result = await db.execute(rotation_stmt)
        rotation_objects = rotation_result.scalars().all()
        rotations = [
            {
                'rotation_id': str(r.id),
                'code': r.code,
                'name': r.name
            }
            for r in rotation_objects
        ]
    
    # Create rotation_id -> rotation_code mapping
    rotation_id_to_code = {r['rotation_id']: r['code'] for r in rotations}
    rotation_codes_set = set(r['code'] for r in rotations)
    
    # Identify vacation rotation codes
    vacation_codes = {'VAC', 'VACAY', 'VACATION'}
    
    # Load blocks if needed for vacation preferences
    if blocks is None:
        block_stmt = select(Block).filter(
            Block.tenant_id == tenant_id,
            Block.department_id == department_id
        )
        if academic_year:
            block_stmt = block_stmt.filter(Block.academic_year == academic_year)
        block_result = await db.execute(block_stmt)
        block_objects = block_result.scalars().all()
        blocks = [
            {
                'block_id': str(b.id),
                'block_number': b.block_number,
                'academic_year': b.academic_year
            }
            for b in block_objects
        ]
    
    # Create block_id set for validation
    block_id_set = {b['block_id'] for b in blocks}
    
    # Build engine format preferences
    preferences_dict = {}
    valid_preferences = 0
    invalid_preferences = 0
    
    for pref in preferences_list:
        if not pref.resident_id or not pref.rotation_id:
            invalid_preferences += 1
            continue
        
        resident_id = str(pref.resident_id)
        rotation_id = str(pref.rotation_id)
        
        # Check if rotation_id exists
        if rotation_id not in rotation_id_to_code:
            invalid_preferences += 1
            logger.warning(f"Invalid preference: rotation_id {rotation_id} not found (preference id={pref.id})")
            continue
        
        rotation_code = rotation_id_to_code[rotation_id]
        
        # Convert rank/weight to preference_value
        preference_value = convert_rank_weight_to_preference_value(pref.rank, pref.weight)
        
        # Initialize resident dict if needed
        if resident_id not in preferences_dict:
            preferences_dict[resident_id] = {
                "rotation": {},
                "vacation": {},
                "block": {}  # Not supported by current schema, but structure for future
            }
        
        # Determine preference type based on rotation code
        if rotation_code in vacation_codes:
            # Vacation preference - need to determine block_id
            # Since current schema doesn't have block_id, we can't map vacation to specific blocks
            # For now, we'll treat it as a rotation preference for VAC rotation
            # If notes contain block info, we could parse it, but for now just use rotation
            preferences_dict[resident_id]["rotation"][rotation_code] = preference_value
            valid_preferences += 1
            logger.debug(f"Mapped vacation rotation preference: resident={resident_id}, rotation={rotation_code}, value={preference_value}")
        else:
            # Regular rotation preference
            # Last preference for same rotation wins (per unique constraint)
            preferences_dict[resident_id]["rotation"][rotation_code] = preference_value
            valid_preferences += 1
    
    logger.info(f"Loaded {valid_preferences} valid preferences, {invalid_preferences} invalid preferences")
    print(f"[PREFERENCE_MAPPER] Loaded {valid_preferences} valid preferences, {invalid_preferences} invalid preferences")
    
    return preferences_dict

