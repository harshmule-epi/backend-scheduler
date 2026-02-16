"""
Pydantic schemas for Preference Management
"""
from typing import Optional, List, Dict
from pydantic import BaseModel, Field, field_validator
from datetime import datetime


# ============================================================================
# Request Schemas
# ============================================================================

class PreferenceCreate(BaseModel):
    """Schema for creating a preference"""
    resident_id: int = Field(..., description="Resident ID")
    rotation_id: int = Field(..., description="Rotation ID")
    academic_year: str = Field(..., max_length=20, description="Academic year (e.g., '2025-2026')")
    rank: int = Field(..., ge=1, description="Preference rank (>= 1)")
    weight: float = Field(..., ge=0.0, le=1.0, description="Preference weight (0.0-1.0)")
    notes: Optional[str] = Field(None, description="Optional notes")
    
    @field_validator("academic_year")
    @classmethod
    def validate_academic_year(cls, v: str) -> str:
        """Validate academic year format"""
        v = v.strip()
        # Expected format: "2025-2026" or "2025-26"
        if not v or len(v) < 7:
            raise ValueError("Academic year must be in format 'YYYY-YYYY' or 'YYYY-YY'")
        # Basic validation - can be enhanced
        return v


class PreferenceUpdate(BaseModel):
    """Schema for updating a preference"""
    rank: Optional[int] = Field(None, ge=1, description="Preference rank (>= 1)")
    weight: Optional[float] = Field(None, ge=0.0, le=1.0, description="Preference weight (0.0-1.0)")
    notes: Optional[str] = Field(None, description="Optional notes")


# ============================================================================
# Response Schemas
# ============================================================================

class PreferenceRead(BaseModel):
    """Schema for preference response"""
    id: int
    tenant_id: int
    department_id: int
    resident_id: Optional[int] = None
    rotation_id: Optional[int] = None
    academic_year: Optional[str] = None
    rank: Optional[int] = None
    weight: Optional[float] = None
    notes: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True


class PreferenceListResponse(BaseModel):
    """Schema for paginated preference list response"""
    items: List[PreferenceRead]
    total: int
    page: int
    page_size: int
    total_pages: int


# ============================================================================
# Filter Schemas
# ============================================================================

class PreferenceFilterParams(BaseModel):
    """Schema for preference filter parameters"""
    resident_id: Optional[int] = Field(None, description="Filter by resident ID")
    rotation_id: Optional[int] = Field(None, description="Filter by rotation ID")
    academic_year: Optional[str] = Field(None, description="Filter by academic year")
    tenant_id: Optional[int] = Field(None, description="Filter by tenant ID (platform_admin only)")


# ============================================================================
# Summary Schemas
# ============================================================================

class RotationPreferenceStats(BaseModel):
    """Statistics for a rotation's preferences"""
    rotation_id: int
    preference_count: int
    average_rank: float


class PreferenceSummaryResponse(BaseModel):
    """Schema for preferences summary response"""
    total_preferences: int
    preferences_by_resident: Dict[int, int] = Field(..., description="Map of resident_id to preference count")
    preferences_by_rotation: Dict[int, int] = Field(..., description="Map of rotation_id to preference count")
    preferences_by_academic_year: Dict[str, int] = Field(..., description="Map of academic_year to preference count")
    average_rank: float = Field(..., description="Average rank across all preferences")
    average_weight: float = Field(..., description="Average weight across all preferences")
    top_preferred_rotations: List[RotationPreferenceStats] = Field(..., description="Top 10 most preferred rotations")
    residents_with_preferences: int = Field(..., description="Number of unique residents with preferences")
    rotations_with_preferences: int = Field(..., description="Number of unique rotations with preferences")


