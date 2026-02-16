"""
Pydantic schemas for Resident Management
"""
from typing import Optional, List, Dict, Any
from uuid import UUID
from pydantic import BaseModel, Field, field_validator, field_serializer, EmailStr
from datetime import datetime, date


# ============================================================================
# Request Schemas
# ============================================================================

class ResidentCreate(BaseModel):
    """Schema for creating a resident"""
    first_name: str = Field(..., min_length=1, max_length=50, description="First name")
    last_name: str = Field(..., min_length=1, max_length=50, description="Last name")
    email: EmailStr = Field(..., description="Email address (unique per tenant+department)")
    password: Optional[str] = Field(None, min_length=8, description="Password (min 8 characters, required for authentication)")
    pgy_level: int = Field(..., ge=1, le=7, description="PGY level (1-7)")
    cohort: Optional[str] = Field(None, max_length=1, description="Cohort letter (A, B, C, D)")
    track: Optional[str] = Field(None, max_length=50, description="Track name")
    academic_year: Optional[str] = Field(None, max_length=10, description="Academic year (e.g., 2025-2026)")
    preferences: Optional[Dict[str, Any]] = Field(None, description="Resident preferences as JSON")
    
    @field_validator("cohort")
    @classmethod
    def validate_cohort(cls, v: Optional[str]) -> Optional[str]:
        """Validate cohort is one of allowed values"""
        if v is not None:
            v = v.upper()
            if v not in ['A', 'B', 'C', 'D']:
                raise ValueError("cohort must be one of: A, B, C, D")
        return v
    
    @field_validator("track")
    @classmethod
    def validate_track(cls, v: Optional[str]) -> Optional[str]:
        """Normalize track value to database format: CATEGORICAL or PRELIM
        
        Frontend may send: 'Categorical' or 'Preliminary'
        Database stores: 'CATEGORICAL' or 'PRELIM'
        """
        if v is not None:
            v_upper = v.upper().strip()
            # Normalize frontend values to database values
            if v_upper == 'CATEGORICAL':
                return 'CATEGORICAL'
            elif v_upper in ['PRELIM', 'PRELIMINARY']:
                return 'PRELIM'
            else:
                # If it's already in correct format or unknown, return uppercase
                return v_upper
        return v


class ResidentUpdate(BaseModel):
    """Schema for updating a resident"""
    first_name: Optional[str] = Field(None, min_length=1, max_length=50, description="First name")
    last_name: Optional[str] = Field(None, min_length=1, max_length=50, description="Last name")
    email: Optional[EmailStr] = Field(None, description="Email address")
    pgy_level: Optional[int] = Field(None, ge=1, le=7, description="PGY level (1-7)")
    cohort: Optional[str] = Field(None, max_length=1, description="Cohort letter (A, B, C, D)")
    track: Optional[str] = Field(None, max_length=50, description="Track name")
    academic_year: Optional[str] = Field(None, max_length=10, description="Academic year (e.g., 2025-2026)")
    preferences: Optional[Dict[str, Any]] = Field(None, description="Resident preferences as JSON")
    
    @field_validator("cohort")
    @classmethod
    def validate_cohort(cls, v: Optional[str]) -> Optional[str]:
        """Validate cohort is one of allowed values"""
        if v is not None:
            v = v.upper()
            if v not in ['A', 'B', 'C', 'D']:
                raise ValueError("cohort must be one of: A, B, C, D")
        return v
    
    @field_validator("track")
    @classmethod
    def validate_track(cls, v: Optional[str]) -> Optional[str]:
        """Normalize track value to database format: CATEGORICAL or PRELIM
        
        Frontend may send: 'Categorical' or 'Preliminary'
        Database stores: 'CATEGORICAL' or 'PRELIM'
        """
        if v is not None:
            v_upper = v.upper().strip()
            # Normalize frontend values to database values
            if v_upper == 'CATEGORICAL':
                return 'CATEGORICAL'
            elif v_upper in ['PRELIM', 'PRELIMINARY']:
                return 'PRELIM'
            else:
                # If it's already in correct format or unknown, return uppercase
                return v_upper
        return v


# ============================================================================
# Response Schemas
# ============================================================================

class ResidentResponse(BaseModel):
    """Schema for resident response"""
    id: int
    tenant_id: Optional[int] = None
    department_id: Optional[int] = None
    resident_master_id: Optional[UUID] = None
    first_name: str
    last_name: str
    email: str
    pgy_level: int
    cohort: Optional[str] = None
    track: Optional[str] = None
    academic_year: Optional[str] = None
    status: str
    preferences: Optional[Dict[str, Any]] = None
    created_at: datetime
    updated_at: datetime
    
    @field_serializer("track")
    def serialize_track(self, value: Optional[str]) -> Optional[str]:
        """Convert database track values to frontend format
        
        Database stores: CATEGORICAL, PRELIM
        Frontend expects: Categorical, Preliminary
        """
        if value is None:
            return None
        value_upper = value.upper().strip()
        if value_upper == 'CATEGORICAL':
            return 'Categorical'
        elif value_upper == 'PRELIM':
            return 'Preliminary'
        else:
            # If unknown format, return as-is (capitalize first letter)
            return value.capitalize() if value else None
    
    class Config:
        from_attributes = True


class ResidentListResponse(BaseModel):
    """Schema for paginated resident list response"""
    items: List[ResidentResponse]
    total: int
    page: int
    page_size: int
    total_pages: int


class RolloverResponse(BaseModel):
    """Schema for rollover (move to next academic year) response"""
    previous_resident_id: int = Field(..., description="Original resident row ID (unchanged)")
    new_resident_id: int = Field(..., description="New resident row ID for the next academic year")
    next_academic_year: str = Field(..., description="Academic year of the new record (e.g. 2026-2027)")
    message: str = Field(default="Resident rolled over to next academic year. Previous record preserved.")


# ============================================================================
# Filter Schemas
# ============================================================================

class ResidentFilterParams(BaseModel):
    """Schema for resident filter parameters"""
    cohort: Optional[str] = Field(None, description="Filter by cohort")
    pgy_level: Optional[int] = Field(None, ge=1, le=7, description="Filter by PGY level")
    status: Optional[str] = Field(None, description="Filter by status (Active/Inactive)")
    track: Optional[str] = Field(None, description="Filter by track")
    academic_year: Optional[str] = Field(None, description="Filter by academic year (e.g., 2025-2026)")
    search: Optional[str] = Field(None, description="Search in name or email")


# ============================================================================
# Bulk Import Schemas
# ============================================================================

class BulkImportItem(BaseModel):
    """Schema for a single bulk import item result"""
    row_number: int
    email: str
    success: bool
    resident_id: Optional[int] = None
    error: Optional[str] = None


class BulkImportResponse(BaseModel):
    """Schema for bulk import response"""
    total_rows: int
    successful: int
    failed: int
    items: List[BulkImportItem]


