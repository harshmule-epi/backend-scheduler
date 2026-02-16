"""
Service layer for Preference Management
"""
from typing import Optional, List, Dict, Any
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, or_, func, text
from sqlalchemy.exc import IntegrityError
from datetime import datetime

from models.preference import Preference
from models.resident import Resident
from models.rotation import Rotation
from preference_management.schemas.preference_schema import (
    PreferenceCreate,
    PreferenceUpdate,
    PreferenceRead,
    PreferenceListResponse,
    PreferenceSummaryResponse,
    RotationPreferenceStats,
)
from preference_management.utils.schema import set_tenant_schema_context, set_rls_context
from core.exceptions import NotFoundError, ConflictError, ValidationError


class PreferenceService:
    """
    Service for preference business logic.
    Uses schema-per-tenant architecture with RLS for data isolation.
    """
    
    def __init__(self, db: AsyncSession, tenant_id: int, department_id: int):
        """
        Initialize service with tenant and department context.
        
        Args:
            db: Async database session
            tenant_id: Tenant ID for schema resolution
            department_id: Department ID (enforced from JWT)
        """
        self.db = db
        self.tenant_id = tenant_id
        self.department_id = department_id
    
    async def _set_context(self, user_id: Optional[int] = None):
        """Set schema context and RLS context"""
        await set_tenant_schema_context(self.db, self.tenant_id)
        await set_rls_context(self.db, self.tenant_id, self.department_id, user_id)
    
    async def _validate_resident(self, resident_id: int) -> Resident:
        """Validate resident exists and belongs to tenant/department"""
        await self._set_context()
        stmt = select(Resident).where(
            and_(
                Resident.id == resident_id,
                Resident.tenant_id == self.tenant_id,
                Resident.department_id == self.department_id
            )
        )
        result = await self.db.execute(stmt)
        resident = result.scalar_one_or_none()
        if not resident:
            raise NotFoundError(f"Resident with ID {resident_id} not found in tenant {self.tenant_id}, department {self.department_id}")
        return resident
    
    async def _validate_rotation(self, rotation_id: int) -> Rotation:
        """Validate rotation exists and belongs to tenant/department"""
        await self._set_context()
        stmt = select(Rotation).where(
            and_(
                Rotation.id == rotation_id,
                Rotation.tenant_id == self.tenant_id,
                Rotation.department_id == self.department_id
            )
        )
        result = await self.db.execute(stmt)
        rotation = result.scalar_one_or_none()
        if not rotation:
            raise NotFoundError(f"Rotation with ID {rotation_id} not found in tenant {self.tenant_id}, department {self.department_id}")
        return rotation
    
    async def _check_duplicate(
        self,
        resident_id: int,
        rotation_id: int,
        academic_year: Optional[str] = None,
        exclude_preference_id: Optional[int] = None
    ) -> bool:
        """Check if preference already exists"""
        await self._set_context()
        conditions = [
            Preference.tenant_id == self.tenant_id,
            Preference.department_id == self.department_id,
            Preference.resident_id == resident_id,
            Preference.rotation_id == rotation_id
        ]
        
        # Add academic_year to check if it exists in table
        if academic_year:
            conditions.append(Preference.academic_year == academic_year)
        
        stmt = select(Preference).where(and_(*conditions))
        
        if exclude_preference_id:
            stmt = stmt.where(Preference.id != exclude_preference_id)
        
        result = await self.db.execute(stmt)
        existing = result.scalar_one_or_none()
        return existing is not None
    
    async def create_preference(
        self,
        preference_data: PreferenceCreate,
        user_id: int,
        upsert: bool = True
    ) -> tuple[PreferenceRead, bool]:
        """
        Create a new preference or update existing one (upsert).
        
        Args:
            preference_data: Preference creation data
            user_id: User ID creating the preference
            upsert: If True, update existing preference instead of raising ConflictError
            
        Returns:
            Tuple of (Created or updated preference, is_update: bool)
            - is_update=True if an existing preference was updated
            - is_update=False if a new preference was created
            
        Raises:
            NotFoundError: If resident or rotation not found
            ConflictError: If duplicate preference exists and upsert=False
            ValidationError: If validation fails
        """
        await self._set_context(user_id)
        
        # Validate resident and rotation exist and belong to tenant/department
        await self._validate_resident(preference_data.resident_id)
        await self._validate_rotation(preference_data.rotation_id)
        
        # Check for existing preference (this is the specific preference being created/updated)
        existing_preference = None
        conditions = [
            Preference.tenant_id == self.tenant_id,
            Preference.department_id == self.department_id,
            Preference.resident_id == preference_data.resident_id,
            Preference.rotation_id == preference_data.rotation_id
        ]
        
        if preference_data.academic_year:
            conditions.append(Preference.academic_year == preference_data.academic_year)
        
        stmt = select(Preference).where(and_(*conditions))
        result = await self.db.execute(stmt)
        existing_preference = result.scalar_one_or_none()
        
        # Enforce maximum 3 preferences per resident (only if creating a NEW preference)
        if not existing_preference:  # Only check limit when creating new preference, not updating
            count_conditions = [
                Preference.tenant_id == self.tenant_id,
                Preference.department_id == self.department_id,
                Preference.resident_id == preference_data.resident_id
            ]
            count_stmt = select(func.count()).select_from(Preference).where(and_(*count_conditions))
            count_result = await self.db.execute(count_stmt)
            preference_count = count_result.scalar() or 0
            
            if preference_count >= 3:
                raise ValidationError(
                    "Residents can have a maximum of 3 preferences. "
                    "Please remove an existing preference before adding a new one."
                )
        
        if existing_preference:
            if upsert:
                # Update existing preference
                existing_preference.rank = preference_data.rank
                existing_preference.weight = preference_data.weight
                existing_preference.notes = preference_data.notes
                # academic_year shouldn't change, but update if provided
                if preference_data.academic_year:
                    existing_preference.academic_year = preference_data.academic_year
                
                try:
                    await self.db.commit()
                    await self.db.refresh(existing_preference)
                    return (PreferenceRead.model_validate(existing_preference), True)  # is_update=True
                except Exception as e:
                    await self.db.rollback()
                    raise ValidationError(f"Failed to update preference: {str(e)}")
            else:
                # Raise conflict error
                raise ConflictError(
                    f"Preference already exists for resident {preference_data.resident_id}, "
                    f"rotation {preference_data.rotation_id}"
                    + (f", academic year {preference_data.academic_year}" if preference_data.academic_year else "")
                )
        
        # Create new preference
        preference = Preference(
            tenant_id=self.tenant_id,
            department_id=self.department_id,
            resident_id=preference_data.resident_id,
            rotation_id=preference_data.rotation_id,
            academic_year=preference_data.academic_year,
            rank=preference_data.rank,
            weight=preference_data.weight,
            notes=preference_data.notes
        )
        
        self.db.add(preference)
        try:
            await self.db.commit()
            await self.db.refresh(preference)
            return (PreferenceRead.model_validate(preference), False)  # is_update=False
        except IntegrityError as e:
            await self.db.rollback()
            if "uq_preference_unique" in str(e) or "unique" in str(e).lower():
                # If upsert is enabled and we hit a unique constraint, try to update
                if upsert:
                    # Try to get the existing preference and update it
                    result = await self.db.execute(stmt)
                    existing = result.scalar_one_or_none()
                    if existing:
                        existing.rank = preference_data.rank
                        existing.weight = preference_data.weight
                        existing.notes = preference_data.notes
                        if preference_data.academic_year:
                            existing.academic_year = preference_data.academic_year
                        await self.db.commit()
                        await self.db.refresh(existing)
                        return (PreferenceRead.model_validate(existing), True)  # is_update=True
                raise ConflictError(
                    f"Preference already exists for resident {preference_data.resident_id}, "
                    f"rotation {preference_data.rotation_id}, academic year {preference_data.academic_year}"
                )
            raise ValidationError(f"Failed to create preference: {str(e)}")
    
    async def get_preference(self, preference_id: int) -> PreferenceRead:
        """
        Get a preference by ID.
        
        Args:
            preference_id: Preference ID
            
        Returns:
            Preference
            
        Raises:
            NotFoundError: If preference not found
        """
        await self._set_context()
        stmt = select(Preference).where(
            and_(
                Preference.id == preference_id,
                Preference.tenant_id == self.tenant_id,
                Preference.department_id == self.department_id
            )
        )
        result = await self.db.execute(stmt)
        preference = result.scalar_one_or_none()
        if not preference:
            raise NotFoundError(f"Preference with ID {preference_id} not found")
        return PreferenceRead.model_validate(preference)
    
    async def list_preferences_by_resident(
        self,
        resident_id: int,
        academic_year: Optional[str] = None
    ) -> List[PreferenceRead]:
        """
        List all preferences for a given resident.
        
        Args:
            resident_id: Resident ID
            academic_year: Optional academic year filter
            
        Returns:
            List of preferences ordered by rank
        """
        await self._set_context()
        
        # Validate resident exists
        await self._validate_resident(resident_id)
        
        stmt = select(Preference).where(
            and_(
                Preference.tenant_id == self.tenant_id,
                Preference.department_id == self.department_id,
                Preference.resident_id == resident_id
            )
        )
        
        if academic_year:
            stmt = stmt.where(Preference.academic_year == academic_year)
        
        stmt = stmt.order_by(Preference.rank)
        
        result = await self.db.execute(stmt)
        preferences = result.scalars().all()
        return [PreferenceRead.model_validate(p) for p in preferences]
    
    async def list_preferences(
        self,
        resident_id: Optional[int] = None,
        rotation_id: Optional[int] = None,
        academic_year: Optional[str] = None,
        page: int = 1,
        page_size: int = 50
    ) -> PreferenceListResponse:
        """
        List preferences with filters and pagination.
        
        Args:
            resident_id: Optional resident ID filter
            rotation_id: Optional rotation ID filter
            academic_year: Optional academic year filter
            page: Page number (1-indexed)
            page_size: Items per page
            
        Returns:
            Paginated list of preferences
        """
        await self._set_context()
        
        # Build query
        conditions = [
            Preference.tenant_id == self.tenant_id,
            Preference.department_id == self.department_id
        ]
        
        if resident_id:
            conditions.append(Preference.resident_id == resident_id)
        if rotation_id:
            conditions.append(Preference.rotation_id == rotation_id)
        if academic_year:
            conditions.append(Preference.academic_year == academic_year)
        
        # Count total
        count_stmt = select(func.count()).select_from(Preference).where(and_(*conditions))
        count_result = await self.db.execute(count_stmt)
        total = count_result.scalar() or 0
        
        # Get items - order by created_at DESC (latest first)
        stmt = select(Preference).where(and_(*conditions)).order_by(
            Preference.created_at.desc()
        )
        
        # Pagination
        offset = (page - 1) * page_size
        stmt = stmt.offset(offset).limit(page_size)
        
        result = await self.db.execute(stmt)
        preferences = result.scalars().all()
        
        total_pages = (total + page_size - 1) // page_size if total > 0 else 0
        
        return PreferenceListResponse(
            items=[PreferenceRead.model_validate(p) for p in preferences],
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages
        )
    
    async def update_preference(
        self,
        preference_id: int,
        preference_data: PreferenceUpdate,
        user_id: int
    ) -> PreferenceRead:
        """
        Update a preference.
        
        Args:
            preference_id: Preference ID
            preference_data: Update data
            user_id: User ID performing the update
            
        Returns:
            Updated preference
            
        Raises:
            NotFoundError: If preference not found
            ValidationError: If validation fails
        """
        await self._set_context(user_id)
        
        # Get existing preference
        stmt = select(Preference).where(
            and_(
                Preference.id == preference_id,
                Preference.tenant_id == self.tenant_id,
                Preference.department_id == self.department_id
            )
        )
        result = await self.db.execute(stmt)
        preference = result.scalar_one_or_none()
        if not preference:
            raise NotFoundError(f"Preference with ID {preference_id} not found")
        
        # Update fields
        if preference_data.rank is not None:
            preference.rank = preference_data.rank
        if preference_data.weight is not None:
            preference.weight = preference_data.weight
        if preference_data.notes is not None:
            preference.notes = preference_data.notes
        
        try:
            await self.db.commit()
            await self.db.refresh(preference)
            return PreferenceRead.model_validate(preference)
        except IntegrityError as e:
            await self.db.rollback()
            raise ValidationError(f"Failed to update preference: {str(e)}")
    
    async def delete_preference(
        self,
        preference_id: int,
        user_id: int,
        soft_delete: bool = True
    ) -> None:
        """
        Delete a preference (soft delete by default).
        
        Args:
            preference_id: Preference ID
            user_id: User ID performing the delete
            soft_delete: If True, mark as deleted (if supported), else hard delete
            
        Raises:
            NotFoundError: If preference not found
        """
        await self._set_context(user_id)
        
        # Get existing preference
        stmt = select(Preference).where(
            and_(
                Preference.id == preference_id,
                Preference.tenant_id == self.tenant_id,
                Preference.department_id == self.department_id
            )
        )
        result = await self.db.execute(stmt)
        preference = result.scalar_one_or_none()
        if not preference:
            raise NotFoundError(f"Preference with ID {preference_id} not found")
        
        if soft_delete:
            # For now, we'll do hard delete since there's no deleted_at field
            # In production, you might want to add a deleted_at field for soft delete
            await self.db.delete(preference)
        else:
            await self.db.delete(preference)
        
        await self.db.commit()
    
    async def get_preferences_summary(
        self,
        academic_year: Optional[str] = None
    ) -> PreferenceSummaryResponse:
        """
        Get aggregated summary of preferences for the department.
        
        Args:
            academic_year: Optional filter by academic year
            
        Returns:
            PreferenceSummaryResponse with aggregated statistics
        """
        await self._set_context()
        
        # Base query
        conditions = [
            Preference.tenant_id == self.tenant_id,
            Preference.department_id == self.department_id
        ]
        
        if academic_year:
            conditions.append(Preference.academic_year == academic_year)
        
        base_stmt = select(Preference).where(and_(*conditions))
        
        # Total count
        total_count_stmt = select(func.count(Preference.id)).where(and_(*conditions))
        total_result = await self.db.execute(total_count_stmt)
        total_count = total_result.scalar() or 0
        
        # Get all preferences for aggregation
        result = await self.db.execute(base_stmt)
        preferences = result.scalars().all()
        
        if total_count == 0:
            return PreferenceSummaryResponse(
                total_preferences=0,
                preferences_by_resident={},
                preferences_by_rotation={},
                preferences_by_academic_year={},
                average_rank=0.0,
                average_weight=0.0,
                top_preferred_rotations=[],
                residents_with_preferences=0,
                rotations_with_preferences=0
            )
        
        # Aggregate by resident
        by_resident: Dict[int, int] = {}
        # Aggregate by rotation
        by_rotation: Dict[int, int] = {}
        # Aggregate by academic year
        by_academic_year: Dict[str, int] = {}
        # Sum for averages
        total_rank = 0
        total_weight = 0.0
        rank_count = 0
        weight_count = 0
        
        for pref in preferences:
            # By resident
            if pref.resident_id:
                by_resident[pref.resident_id] = by_resident.get(pref.resident_id, 0) + 1
            
            # By rotation
            if pref.rotation_id:
                by_rotation[pref.rotation_id] = by_rotation.get(pref.rotation_id, 0) + 1
            
            # By academic year
            if pref.academic_year:
                by_academic_year[pref.academic_year] = by_academic_year.get(pref.academic_year, 0) + 1
            
            # For averages
            if pref.rank:
                total_rank += pref.rank
                rank_count += 1
            if pref.weight:
                total_weight += float(pref.weight)
                weight_count += 1
        
        # Calculate averages
        avg_rank = total_rank / rank_count if rank_count > 0 else 0.0
        avg_weight = total_weight / weight_count if weight_count > 0 else 0.0
        
        # Top preferred rotations (by count, then by average rank)
        rotation_stats: Dict[int, Dict[str, Any]] = {}
        for pref in preferences:
            if pref.rotation_id:
                if pref.rotation_id not in rotation_stats:
                    rotation_stats[pref.rotation_id] = {
                        "rotation_id": pref.rotation_id,
                        "count": 0,
                        "total_rank": 0,
                        "rank_count": 0
                    }
                rotation_stats[pref.rotation_id]["count"] += 1
                if pref.rank:
                    rotation_stats[pref.rotation_id]["total_rank"] += pref.rank
                    rotation_stats[pref.rotation_id]["rank_count"] += 1
        
        # Sort by count (descending), then by average rank (ascending - lower rank is better)
        top_rotations = sorted(
            rotation_stats.values(),
            key=lambda x: (-x["count"], x["total_rank"] / x["rank_count"] if x["rank_count"] > 0 else 999)
        )[:10]  # Top 10
        
        top_rotations_list = [
            RotationPreferenceStats(
                rotation_id=r["rotation_id"],
                preference_count=r["count"],
                average_rank=round(r["total_rank"] / r["rank_count"], 2) if r["rank_count"] > 0 else 0.0
            )
            for r in top_rotations
        ]
        
        return PreferenceSummaryResponse(
            total_preferences=total_count,
            preferences_by_resident=by_resident,
            preferences_by_rotation=by_rotation,
            preferences_by_academic_year=by_academic_year,
            average_rank=round(avg_rank, 2),
            average_weight=round(avg_weight, 2),
            top_preferred_rotations=top_rotations_list,
            residents_with_preferences=len(by_resident),
            rotations_with_preferences=len(by_rotation)
        )


