"""
Block Service Schemas
Pydantic models for block management APIs.
"""

from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import date


class BlockResponse(BaseModel):
    block_id: int
    academic_year: str
    block_number: int
    start_date: str
    end_date: str
    is_active: bool
    created_at: str
    
    class Config:
        from_attributes = True


class BlockListResponse(BaseModel):
    blocks: List[BlockResponse]
    total: int
    academic_year: Optional[str] = None


class BlockCreateRequest(BaseModel):
    academic_year: str = Field(..., example="2025-2026", description="Academic year (format: YYYY-YYYY)")
    start_date: str = Field(..., example="2025-07-01", description="Start date of the academic year (first day of block 1)")
    block_duration_days: int = Field(14, ge=1, le=30, description="Duration of each block in days (default: 14 for 2 weeks)")
    total_blocks: int = Field(26, ge=1, le=52, description="Total number of blocks to generate (default: 26)")
    is_active: bool = Field(True, description="Set all blocks as active (default: true)")
    
    class Config:
        json_schema_extra = {
            "example": {
                "academic_year": "2025-2026",
                "start_date": "2025-07-01",
                "block_duration_days": 14,
                "total_blocks": 26,
                "is_active": True
            }
        }


class BlockCreateResponse(BaseModel):
    academic_year: str
    blocks_created: int
    total_blocks: int
    message: str
    blocks: List[BlockResponse] = Field(default_factory=list)


class BlockUpdateRequest(BaseModel):
    start_date: Optional[str] = Field(None, description="Updated start date")
    end_date: Optional[str] = Field(None, description="Updated end date")
    is_active: Optional[bool] = Field(None, description="Updated active status")


class BlockUpdateResponse(BaseModel):
    block_id: int
    academic_year: str
    block_number: int
    start_date: str
    end_date: str
    is_active: bool
    message: str


class CurrentBlockResponse(BaseModel):
    block: Optional[BlockResponse] = None
    message: str


class GenerateBlocksRequest(BaseModel):
    academic_year: str = Field(..., example="2025-2026", description="Academic year (format: YYYY-YYYY)")
    start_date: str = Field(..., example="2025-07-01", description="Start date of the academic year")
    block_duration_days: int = Field(14, ge=1, le=30, description="Duration of each block in days (default: 14)")
    total_blocks: int = Field(26, ge=1, le=52, description="Total number of blocks (default: 26)")
    overwrite_existing: bool = Field(False, description="Overwrite existing blocks for this academic year (default: false)")


class GenerateBlocksResponse(BaseModel):
    success: bool = True
    academic_year: str
    blocks_created: int
    blocks_updated: int
    total_blocks: int
    message: str

