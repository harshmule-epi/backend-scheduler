"""
Rollover (Move Resident to Next Academic Year) Service

Design principles:
- We do NOT update the existing resident row. History is preserved.
- We CREATE a new resident row for the next academic year.
- Both rows are linked by resident_master_id (same person, different year instances).
- Assignments, preferences, violations stay tied to the year-specific resident row (unchanged).
"""

import logging
import uuid
from typing import Tuple, Optional

from sqlalchemy import select, text, and_
from sqlalchemy.ext.asyncio import AsyncSession

from models.resident import Resident
from department_management.utils.schema import get_tenant_schema_name
from core.exceptions import NotFoundError, ConflictError, ValidationError

logger = logging.getLogger(__name__)

# PGY cap (do not auto-promote beyond this; Chief/year transitions are not automatic)
MAX_PGY_LEVEL = 7


def _next_academic_year(current: str) -> str:
    """
    Compute next academic year from current.
    Format: "YYYY-YYYY" e.g. "2025-2026" -> "2026-2027".
    """
    if not current or "-" not in current:
        raise ValidationError(f"Invalid academic year format: {current}. Expected YYYY-YYYY.")
    parts = current.strip().split("-")
    if len(parts) != 2:
        raise ValidationError(f"Invalid academic year format: {current}. Expected YYYY-YYYY.")
    try:
        start_year = int(parts[0])
        end_year = int(parts[1])
    except ValueError:
        raise ValidationError(f"Invalid academic year format: {current}. Expected YYYY-YYYY.")
    if end_year != start_year + 1:
        raise ValidationError(f"Academic year end must be start+1: {current}")
    return f"{start_year + 1}-{end_year + 1}"


def _resolve_track_for_rollover(current_pgy: int, current_track: Optional[str]) -> Optional[str]:
    """
    Track transition rule: PGY1 PRELIM -> PGY2 CATEGORICAL.
    All other cases: keep same track.
    """
    track_upper = (current_track or "").strip().upper()
    if current_pgy == 1 and track_upper in ("PRELIM", "PRELIMINARY"):
        logger.info("Rollover: PGY1 PRELIM -> PGY2 CATEGORICAL (automatic track conversion)")
        return "CATEGORICAL"
    return current_track


async def rollover_resident_to_next_year(
    db: AsyncSession,
    tenant_id: int,
    department_id: int,
    resident_id: int,
    *,
    allow_inactive: bool = False,
    copy_base_preferences: bool = False,
) -> Tuple[int, str]:
    """
    Create a new resident row for the next academic year (rollover). Leaves the
    existing resident row unchanged. Both rows share the same resident_master_id.

    Args:
        db: Async session (will be committed on success).
        tenant_id: Tenant ID (tenant isolation).
        department_id: Department ID.
        resident_id: Current (source) resident row ID.
        allow_inactive: If False, resident must be Active to rollover.
        copy_base_preferences: If True, copy preferences JSON to new row (empty or reset counts).

    Returns:
        (new_resident_id, next_academic_year).

    Raises:
        NotFoundError: Resident not found.
        ValidationError: Invalid state (e.g. no academic year, invalid format).
        ConflictError: Resident already exists in next academic year (cannot rollover twice).
    """
    schema_name = get_tenant_schema_name(tenant_id)
    await db.execute(text(f"SET search_path TO {schema_name}, core, public"))

    # Load source resident (include Inactive if allow_inactive)
    stmt = select(Resident).where(
        and_(
            Resident.id == resident_id,
            Resident.tenant_id == tenant_id,
            Resident.department_id == department_id,
        )
    )
    result = await db.execute(stmt)
    source = result.scalar_one_or_none()
    if not source:
        raise NotFoundError(f"Resident with ID {resident_id} not found")

    if not allow_inactive and source.status == "Inactive":
        raise ValidationError("Cannot rollover an inactive resident. Use allow_inactive=True to override.")

    current_year = source.academic_year
    if not current_year:
        raise ValidationError("Resident has no academic year set; cannot compute next year.")

    next_year = _next_academic_year(current_year)

    # Ensure source has a resident_master_id (backfill for rows created before migration)
    master_id = source.resident_master_id
    if master_id is None:
        master_id = uuid.uuid4()
        source.resident_master_id = master_id
        await db.flush()
        logger.info("Rollover: backfilled resident_master_id for resident_id=%s", resident_id)

    # Block if already rolled over: a row for this person in next year already exists
    exists_stmt = select(Resident.id).where(
        and_(
            Resident.tenant_id == tenant_id,
            Resident.department_id == department_id,
            Resident.academic_year == next_year,
            Resident.resident_master_id == master_id,
        )
    )
    existing = (await db.execute(exists_stmt)).first()
    if existing:
        raise ConflictError(
            f"Resident already has a record for academic year {next_year} (resident_id={existing[0]}). Cannot rollover twice."
        )

    # New PGY: current + 1, cap at MAX_PGY_LEVEL (no automatic Chief promotion)
    new_pgy = min(source.pgy_level + 1, MAX_PGY_LEVEL)
    new_track = _resolve_track_for_rollover(source.pgy_level, source.track)

    # Cohort: keep same (recomputed/reassigned could be a future option)
    new_cohort = source.cohort

    # Build new resident row (copy base details; do NOT copy assignments, violations, etc.)
    new_resident = Resident(
        tenant_id=tenant_id,
        department_id=department_id,
        resident_master_id=master_id,
        core_user_id=source.core_user_id,
        first_name=source.first_name,
        last_name=source.last_name,
        email=source.email,
        phone=source.phone,
        avatar=source.avatar,
        password_hash=source.password_hash,
        auth_provider=source.auth_provider or "LOCAL",
        cognito_user_id=source.cognito_user_id,
        pgy_level=new_pgy,
        cohort=new_cohort,
        track=new_track,
        academic_year=next_year,
        status="Active",
        preferences=source.preferences if copy_base_preferences else {},
        meta_data=source.meta_data or {},
        last_login=None,
        failed_login_attempts=0,
        account_locked_until=None,
        password_reset_token=None,
        password_reset_expires=None,
        email_verified=getattr(source, "email_verified", False),
        two_factor_enabled=getattr(source, "two_factor_enabled", False),
        two_factor_secret=getattr(source, "two_factor_secret", None),
    )
    db.add(new_resident)
    await db.flush()
    new_id = new_resident.id
    await db.commit()

    logger.info(
        "Rollover: created resident_id=%s for academic_year=%s (source_id=%s, resident_master_id=%s, pgy %s->%s, track %s->%s)",
        new_id,
        next_year,
        resident_id,
        master_id,
        source.pgy_level,
        new_pgy,
        source.track,
        new_track,
    )
    return new_id, next_year
