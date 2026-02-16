"""
Pydantic schemas for rotation APIs
"""

from pydantic import BaseModel, Field, validator
from typing import Optional, List, Dict, Any
from datetime import datetime


class RotationBase(BaseModel):
    code: str = Field(..., max_length=20, description="Rotation code (e.g., 'ICU', 'CLINIC')")
    name: str = Field(..., max_length=100, description="Rotation name")
    min_capacity: Optional[int] = Field(None, ge=0, description="Minimum residents required per block")
    max_capacity: Optional[int] = Field(None, ge=0, description="Maximum residents allowed per block")
    duration_weeks: Optional[int] = Field(None, ge=1, description="Duration in weeks")
    is_elective: bool = Field(False, description="Whether this is an elective rotation")
    eligible_pgy: Optional[List[int]] = Field(None, description="List of eligible PGY levels (e.g., [1, 2, 3])")
    requires_weekend_coverage: bool = Field(False, description="Whether weekend coverage is required")
    exclusive_rule: Optional[str] = Field(None, max_length=50, description="Exclusive rule code if applicable")
    rules: Optional[dict] = Field(None, description="Additional rules as JSON (legacy field)")
    duty_hours_per_week: Optional[int] = Field(None, ge=0, le=168, description="Duty hours per week")
    min_required: Optional[int] = Field(None, ge=0, description="Minimum required assignments")
    max_allowed: Optional[int] = Field(None, ge=0, description="Maximum allowed assignments")
    status: str = Field("Active", description="Rotation status (Active/Inactive)")
    
    # ===== NEW COHORT-BASED FIELDS =====
    rotation_category: Optional[str] = Field(None, description="Category: INPATIENT, OUTPATIENT, ELECTIVE, CLINIC, VACATION, NIGHT, JEOPARDY")
    shift_type: Optional[str] = Field(None, description="Shift type: DAY or NIGHT")
    is_clinic: bool = Field(False, description="True for clinic/outpatient blocks in 6+2 model")
    is_floor: bool = Field(False, description="True for floor rotations (GMF, TELE, HOSP, etc.)")
    pgy_block_limits: Optional[Dict[str, Any]] = Field(None, description="PGY-specific min/max/target block counts as JSON")
    forbidden_pgy: Optional[List[int]] = Field(None, description="List of PGY levels that cannot do this rotation")
    is_mandatory: bool = Field(False, description="True if mandatory for certain PGY levels")
    mandatory_block: Optional[int] = Field(None, ge=1, le=26, description="Fixed block number if rotation must occur at specific block")
    mandatory_pgy: Optional[List[int]] = Field(None, description="PGY levels for which this rotation is mandatory")
    requires_pairing: bool = Field(False, description="True if residents must be paired (e.g., ED requires 2 PGY3)")
    pairing_count: Optional[int] = Field(None, ge=2, description="Number of residents that must be paired together")
    pairing_pgy: Optional[List[int]] = Field(None, description="PGY levels that must be paired")
    allows_night: bool = Field(False, description="True if this rotation has a night version")
    night_rotation_code: Optional[str] = Field(None, max_length=20, description="Code of the corresponding night rotation")
    day_rotation_code: Optional[str] = Field(None, max_length=20, description="Code of the corresponding day rotation")
    track_eligibility: Optional[List[str]] = Field(None, description="Tracks eligible for this rotation: ['CATEGORICAL', 'PRELIM']")
    display_order: Optional[int] = Field(None, description="For UI ordering")

    @validator('max_capacity')
    def validate_capacity(cls, v, values):
        """Ensure max_capacity >= min_capacity if both are set"""
        if v is not None and 'min_capacity' in values and values['min_capacity'] is not None:
            if v < values['min_capacity']:
                raise ValueError('max_capacity must be >= min_capacity')
        return v

    @validator('code')
    def validate_code(cls, v):
        """Convert code to uppercase"""
        return v.upper() if v else v

    @validator('status')
    def validate_status(cls, v):
        """Validate status value"""
        allowed = ['Active', 'Inactive']
        if v not in allowed:
            raise ValueError(f'status must be one of {allowed}')
        return v
    
    @validator('rotation_category')
    def validate_rotation_category(cls, v):
        """Validate rotation category"""
        if v is not None:
            allowed = ['INPATIENT', 'OUTPATIENT', 'ELECTIVE', 'CLINIC', 'VACATION', 'NIGHT', 'JEOPARDY']
            if v not in allowed:
                raise ValueError(f'rotation_category must be one of {allowed}')
        return v
    
    @validator('shift_type')
    def validate_shift_type(cls, v):
        """Validate shift type"""
        if v is not None:
            allowed = ['DAY', 'NIGHT']
            if v not in allowed:
                raise ValueError(f'shift_type must be one of {allowed}')
        return v
    
    @validator('track_eligibility')
    def validate_track_eligibility(cls, v):
        """Validate track eligibility"""
        if v is not None:
            allowed = ['CATEGORICAL', 'PRELIM']
            for track in v:
                if track not in allowed:
                    raise ValueError(f'track_eligibility must contain only: {allowed}')
        return v


class RotationCreate(RotationBase):
    """Schema for creating a new rotation"""
    pass


class RotationUpdate(BaseModel):
    """Schema for updating a rotation (all fields optional)"""
    code: Optional[str] = Field(None, max_length=20)
    name: Optional[str] = Field(None, max_length=100)
    min_capacity: Optional[int] = Field(None, ge=0)
    max_capacity: Optional[int] = Field(None, ge=0)
    duration_weeks: Optional[int] = Field(None, ge=1)
    is_elective: Optional[bool] = None
    eligible_pgy: Optional[List[int]] = None
    requires_weekend_coverage: Optional[bool] = None
    exclusive_rule: Optional[str] = Field(None, max_length=50)
    rules: Optional[dict] = None
    duty_hours_per_week: Optional[int] = Field(None, ge=0, le=168)
    min_required: Optional[int] = Field(None, ge=0)
    max_allowed: Optional[int] = Field(None, ge=0)
    status: Optional[str] = None
    
    # ===== NEW COHORT-BASED FIELDS =====
    rotation_category: Optional[str] = None
    shift_type: Optional[str] = None
    is_clinic: Optional[bool] = None
    is_floor: Optional[bool] = None
    pgy_block_limits: Optional[Dict[str, Any]] = None
    forbidden_pgy: Optional[List[int]] = None
    is_mandatory: Optional[bool] = None
    mandatory_block: Optional[int] = Field(None, ge=1, le=26)
    mandatory_pgy: Optional[List[int]] = None
    requires_pairing: Optional[bool] = None
    pairing_count: Optional[int] = Field(None, ge=2)
    pairing_pgy: Optional[List[int]] = None
    allows_night: Optional[bool] = None
    night_rotation_code: Optional[str] = Field(None, max_length=20)
    day_rotation_code: Optional[str] = Field(None, max_length=20)
    track_eligibility: Optional[List[str]] = None
    display_order: Optional[int] = None

    @validator('code')
    def validate_code(cls, v):
        """Convert code to uppercase"""
        return v.upper() if v else v

    @validator('status')
    def validate_status(cls, v):
        """Validate status value"""
        if v is not None:
            allowed = ['Active', 'Inactive']
            if v not in allowed:
                raise ValueError(f'status must be one of {allowed}')
        return v
    
    @validator('rotation_category')
    def validate_rotation_category(cls, v):
        """Validate rotation category"""
        if v is not None:
            allowed = ['INPATIENT', 'OUTPATIENT', 'ELECTIVE', 'CLINIC', 'VACATION', 'NIGHT', 'JEOPARDY']
            if v not in allowed:
                raise ValueError(f'rotation_category must be one of {allowed}')
        return v
    
    @validator('shift_type')
    def validate_shift_type(cls, v):
        """Validate shift type"""
        if v is not None:
            allowed = ['DAY', 'NIGHT']
            if v not in allowed:
                raise ValueError(f'shift_type must be one of {allowed}')
        return v
    
    @validator('track_eligibility')
    def validate_track_eligibility(cls, v):
        """Validate track eligibility"""
        if v is not None:
            allowed = ['CATEGORICAL', 'PRELIM']
            for track in v:
                if track not in allowed:
                    raise ValueError(f'track_eligibility must contain only: {allowed}')
        return v


class RotationResponse(RotationBase):
    """Schema for rotation response"""
    id: int = Field(..., description="Rotation ID")
    tenant_id: int = Field(..., description="Tenant ID")
    department_id: int = Field(..., description="Department ID")
    created_at: datetime = Field(..., description="Creation timestamp")
    updated_at: Optional[datetime] = Field(None, description="Last update timestamp")

    class Config:
        from_attributes = True
        # Pydantic v2: use model_config = ConfigDict(from_attributes=True) if needed


class RotationListResponse(BaseModel):
    """Schema for paginated rotation list"""
    rotations: List[RotationResponse]
    total: int
    skip: int
    limit: int


class RotationCapacityBlock(BaseModel):
    """Schema for capacity per block"""
    block_id: int
    block_number: int
    academic_year: str
    assigned: int = Field(..., description="Number of residents currently assigned")
    available: int = Field(..., description="Available slots (max_capacity - assigned)")
    min_required: Optional[int] = Field(None, description="Minimum required")
    is_under_capacity: bool = Field(..., description="True if assigned < min_capacity")
    is_over_capacity: bool = Field(..., description="True if assigned > max_capacity")


class RotationCapacityResponse(BaseModel):
    """Schema for rotation capacity response"""
    rotation_id: int
    rotation_code: str
    rotation_name: str
    min_capacity: Optional[int]
    max_capacity: Optional[int]
    blocks: List[RotationCapacityBlock]
    total_blocks: int
    total_assigned: int
    average_assigned: float


class RotationCoverageBlock(BaseModel):
    """Schema for coverage per block"""
    block_id: int
    block_number: int
    academic_year: str
    start_date: Optional[str]
    end_date: Optional[str]
    assigned_residents: int
    required_coverage: int  # min_capacity or 1 if not set
    coverage_status: str = Field(..., description="'Adequate', 'Under', or 'Over'")
    residents: List[dict] = Field(default_factory=list, description="List of assigned residents")


class RotationCoverageResponse(BaseModel):
    """Schema for rotation coverage response"""
    rotation_id: int
    rotation_code: str
    rotation_name: str
    min_capacity: Optional[int]
    max_capacity: Optional[int]
    blocks: List[RotationCoverageBlock]
    total_blocks: int
    blocks_with_adequate_coverage: int
    blocks_under_coverage: int
    blocks_over_capacity: int
    overall_coverage_status: str = Field(..., description="'Adequate', 'Under', or 'Over'")


class BulkImportResult(BaseModel):
    """Schema for bulk import result"""
    total_rows: int = Field(..., description="Total rows processed")
    successful_imports: int = Field(..., description="Successfully imported")
    failed_imports: int = Field(..., description="Failed imports")
    errors: List[Dict[str, Any]] = Field(default_factory=list, description="List of errors with row numbers and details")


class RotationDeleteResponse(BaseModel):
    """Schema for rotation delete response"""
    success: bool = Field(True, description="Whether the deletion was successful")
    message: str = Field(..., description="Success message")
    rotation_id: int = Field(..., description="Deleted rotation ID")


class RotationsPresetSeedResponse(BaseModel):
    """Response for rotations preset seed API"""
    rotations_seeded: int = Field(..., description="Number of rotations seeded")
    rotations_count_before: int = Field(..., description="Rotations count before seeding")
    rotations_count_after: int = Field(..., description="Rotations count after seeding")
    message: str = Field(..., description="Summary message")

