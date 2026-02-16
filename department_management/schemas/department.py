"""
Pydantic v2 schemas for Department Management
"""
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field, field_validator, model_validator, computed_field, model_serializer
from datetime import datetime


# ============================================================================
# Configuration Schemas
# ============================================================================

class DepartmentConfiguration(BaseModel):
    """Department configuration schema with validation"""
    pgy_levels: List[int] = Field(..., description="Array of PGY levels (e.g., [1, 2, 3, 4])")
    cohorts: List[str] = Field(..., description="Array of cohort letters (e.g., ['A', 'B', 'C'])")
    blocks_per_year: int = Field(..., description="Number of blocks per year (13 or 26)")
    academic_year_start: str = Field(..., description="Academic year start date (ISO format)")
    max_icu_blocks: Optional[int] = Field(None, description="Maximum ICU blocks per resident")
    min_vacation_gap_weeks: Optional[int] = Field(None, description="Minimum vacation gap in weeks")
    
    @field_validator("pgy_levels")
    @classmethod
    def validate_pgy_levels(cls, v: List[int]) -> List[int]:
        """Validate PGY levels are positive and sort them in ascending order"""
        if not v:
            raise ValueError("pgy_levels cannot be empty")
        if any(level < 1 for level in v):
            raise ValueError("pgy_levels must be positive integers")
        # Sort in ascending order automatically
        return sorted(v)
    
    @field_validator("cohorts")
    @classmethod
    def validate_cohorts(cls, v: List[str]) -> List[str]:
        """Validate cohorts are uppercase single letters, no duplicates"""
        if not v:
            raise ValueError("cohorts cannot be empty")
        # Convert to uppercase and check format
        upper_v = [c.upper() for c in v]
        if any(len(c) != 1 or not c.isalpha() for c in upper_v):
            raise ValueError("cohorts must be single uppercase letters (A-Z)")
        if len(upper_v) != len(set(upper_v)):
            raise ValueError("cohorts must not contain duplicates")
        return upper_v
    
    @field_validator("blocks_per_year")
    @classmethod
    def validate_blocks_per_year(cls, v: int) -> int:
        """Validate blocks_per_year is 13 or 26"""
        if v not in [13, 26]:
            raise ValueError("blocks_per_year must be either 13 or 26")
        return v
    
    @field_validator("academic_year_start")
    @classmethod
    def validate_academic_year_start(cls, v: str) -> str:
        """Validate academic_year_start is a valid ISO date"""
        try:
            datetime.fromisoformat(v.replace("Z", "+00:00"))
        except ValueError:
            raise ValueError("academic_year_start must be a valid ISO 8601 date")
        return v


# ============================================================================
# Request Schemas
# ============================================================================

class DepartmentCreate(BaseModel):
    """Schema for creating a new department"""
    name: str = Field(..., min_length=1, max_length=100, description="Department name")
    code: str = Field(..., min_length=1, max_length=20, description="Department code (unique per tenant)")
    specialty: Optional[str] = Field(None, max_length=100, description="Department specialty")
    configuration: DepartmentConfiguration = Field(..., description="Department configuration")
    
    class Config:
        json_schema_extra = {
            "example": {
                "name": "Internal Medicine",
                "code": "IM",
                "specialty": "Internal Medicine",
                "configuration": {
                    "pgy_levels": [1, 2, 3],
                    "cohorts": ["A", "B", "C"],
                    "blocks_per_year": 13,
                    "academic_year_start": "2024-07-01",
                    "max_icu_blocks": 2,
                    "min_vacation_gap_weeks": 2
                }
            }
        }


class DepartmentUpdate(BaseModel):
    """Schema for updating a department"""
    name: Optional[str] = Field(None, min_length=1, max_length=100, description="Department name")
    code: Optional[str] = Field(None, min_length=1, max_length=20, description="Department code")
    specialty: Optional[str] = Field(None, max_length=100, description="Department specialty")
    status: Optional[str] = Field(None, pattern="^(ACTIVE|INACTIVE)$", description="Department status")
    
    @model_validator(mode="after")
    def validate_update(self):
        """Ensure at least one field is provided"""
        if not any([self.name, self.code, self.specialty, self.status]):
            raise ValueError("At least one field must be provided for update")
        return self
    
    class Config:
        json_schema_extra = {
            "example": {
                "name": "Internal Medicine - Updated",
                "specialty": "General Internal Medicine"
            }
        }


class DepartmentConfigUpdate(BaseModel):
    """Schema for updating department configuration"""
    configuration: DepartmentConfiguration = Field(..., description="Updated department configuration")
    
    class Config:
        json_schema_extra = {
            "example": {
                "configuration": {
                    "pgy_levels": [1, 2, 3, 4],
                    "cohorts": ["A", "B", "C", "D"],
                    "blocks_per_year": 26,
                    "academic_year_start": "2024-07-01",
                    "max_icu_blocks": 3,
                    "min_vacation_gap_weeks": 3
                }
            }
        }


# ============================================================================
# Response Schemas
# ============================================================================

class DepartmentResponse(BaseModel):
    """Schema for department response"""
    id: int  # From model (Department.id) - used internally
    tenant_id: int
    name: str
    code: str
    specialty: Optional[str]
    configuration: Dict[str, Any]
    status: str
    created_at: datetime
    updated_at: datetime
    created_by: Optional[int]
    
    @computed_field
    @property
    def department_id(self) -> int:
        """API compatibility: expose id as department_id"""
        return self.id
    
    @model_serializer
    def serialize_model(self):
        """Custom serialization to include department_id"""
        # Access fields directly to avoid recursion
        return {
            "department_id": self.id,
            "tenant_id": self.tenant_id,
            "name": self.name,
            "code": self.code,
            "specialty": self.specialty,
            "configuration": self.configuration,
            "status": self.status,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "created_by": self.created_by,
        }
    
    class Config:
        from_attributes = True
        populate_by_name = True
        json_schema_extra = {
            "example": {
                "department_id": "123e4567-e89b-12d3-a456-426614174000",
                "tenant_id": "123e4567-e89b-12d3-a456-426614174001",
                "name": "Internal Medicine",
                "code": "IM",
                "specialty": "Internal Medicine",
                "configuration": {
                    "pgy_levels": [1, 2, 3],
                    "cohorts": ["A", "B", "C"],
                    "blocks_per_year": 13,
                    "academic_year_start": "2024-07-01",
                    "max_icu_blocks": 2,
                    "min_vacation_gap_weeks": 2
                },
                "status": "ACTIVE",
                "created_at": "2024-01-01T00:00:00Z",
                "updated_at": "2024-01-01T00:00:00Z",
                "created_by": "123e4567-e89b-12d3-a456-426614174003"
            }
        }


class DepartmentConfigResponse(BaseModel):
    """Schema for department configuration response"""
    id: int  # From model (Department.id) - used internally
    configuration: Dict[str, Any]
    
    @computed_field
    @property
    def department_id(self) -> int:
        """API compatibility: expose id as department_id"""
        return self.id
    
    @model_serializer
    def serialize_model(self):
        """Custom serialization to include department_id"""
        # Access fields directly to avoid recursion
        return {
            "department_id": self.id,
            "configuration": self.configuration,
        }
    
    class Config:
        from_attributes = True
        populate_by_name = True
        json_schema_extra = {
            "example": {
                "department_id": 1,
                "configuration": {
                    "pgy_levels": [1, 2, 3],
                    "cohorts": ["A", "B", "C"],
                    "blocks_per_year": 13,
                    "academic_year_start": "2024-07-01",
                    "max_icu_blocks": 2,
                    "min_vacation_gap_weeks": 2
                }
            }
        }


class DepartmentStatistics(BaseModel):
    """Schema for department statistics"""
    department_id: int  # Provided by service, not from model
    total_residents: int = Field(0, description="Total number of residents")
    active_residents: int = Field(0, description="Number of active residents")
    total_rotations: int = Field(0, description="Total number of rotations")
    active_rotations: int = Field(0, description="Number of active rotations")
    program_director_name: Optional[str] = Field(None, description="Program director name")
    
    class Config:
        json_schema_extra = {
            "example": {
                "department_id": "123e4567-e89b-12d3-a456-426614174000",
                "total_residents": 45,
                "active_residents": 42,
                "total_rotations": 12,
                "active_rotations": 10,
                "program_director_name": "Dr. John Smith"
            }
        }


# ============================================================================
# List/Filter Schemas
# ============================================================================

class DepartmentFilterParams(BaseModel):
    """Filter parameters for listing departments"""
    status: Optional[str] = Field(None, pattern="^(ACTIVE|INACTIVE)$", description="Filter by status")
    specialty: Optional[str] = Field(None, description="Filter by specialty")
    search: Optional[str] = Field(None, description="Search term (name or code)")


class PaginationParams(BaseModel):
    """Pagination parameters"""
    page: int = Field(1, ge=1, description="Page number")
    page_size: int = Field(10, ge=1, le=100, description="Items per page")


class DepartmentListResponse(BaseModel):
    """Schema for paginated department list response"""
    items: List[DepartmentResponse]
    total: int
    page: int
    page_size: int
    total_pages: int
    
    class Config:
        json_schema_extra = {
            "example": {
                "items": [],
                "total": 0,
                "page": 1,
                "page_size": 10,
                "total_pages": 0
            }
        }


# ============================================================================
# User Departments Schemas
# ============================================================================

class UserDepartmentItem(BaseModel):
    """Schema for a single department assigned to user"""
    department_id: int = Field(..., description="Department ID")
    name: str = Field(..., description="Department name")
    code: Optional[str] = Field(None, description="Department code")
    specialty: Optional[str] = Field(None, description="Department specialty")
    is_primary: bool = Field(False, description="Whether this is the user's primary department")
    
    class Config:
        json_schema_extra = {
            "example": {
                "department_id": 1,
                "name": "Internal Medicine",
                "code": "IM",
                "specialty": "General Internal Medicine",
                "is_primary": True
            }
        }


class UserDepartmentsResponse(BaseModel):
    """Schema for user's departments response"""
    user_id: int = Field(..., description="Core user ID")
    username: str = Field(..., description="Username")
    email: str = Field(..., description="User email")
    tenant_id: int = Field(..., description="Tenant ID")
    departments: List[UserDepartmentItem] = Field(..., description="List of departments assigned to user")
    total_departments: int = Field(..., description="Total number of departments assigned to user")
    
    class Config:
        json_schema_extra = {
            "example": {
                "user_id": 1,
                "username": "john_doe",
                "email": "john@example.com",
                "tenant_id": 1,
                "departments": [
                    {
                        "department_id": 1,
                        "name": "Internal Medicine",
                        "code": "IM",
                        "specialty": "General Internal Medicine",
                        "is_primary": True
                    },
                    {
                        "department_id": 2,
                        "name": "Cardiology",
                        "code": "CARD",
                        "specialty": "Cardiology",
                        "is_primary": False
                    }
                ],
                "total_departments": 2
            }
        }

