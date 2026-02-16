"""
Analytics Service Schemas
Pydantic models for analytics and dashboard API responses.
"""

from pydantic import BaseModel, Field
from typing import Optional, Dict, Any, List
from datetime import date, datetime


# ================================================================
# Dashboard Statistics
# ================================================================

class DashboardStatisticsResponse(BaseModel):
    """Overall dashboard statistics"""
    total_residents: int = Field(..., description="Total number of active residents")
    total_rotations: int = Field(..., description="Total number of active rotations")
    total_blocks: int = Field(..., description="Total number of blocks")
    active_schedules: int = Field(..., description="Number of published schedules")
    total_assignments: int = Field(..., description="Total number of assignments")
    total_violations: int = Field(..., description="Total number of violations")
    unresolved_violations: int = Field(..., description="Number of unresolved violations")
    average_success_rate: Optional[float] = Field(None, description="Average success rate across all schedules")
    residents_by_pgy: Dict[str, int] = Field(default_factory=dict, description="Resident count by PGY level")
    violations_by_severity: Dict[str, int] = Field(default_factory=dict, description="Violation count by severity")


# ================================================================
# Schedule Analytics
# ================================================================

class BlockInfo(BaseModel):
    """Block information"""
    block_id: int
    block_number: int
    start_date: Optional[str]
    end_date: Optional[str]
    academic_year: str
    is_active: bool


class ResidentAssignment(BaseModel):
    """Resident assignment for a block"""
    assignment_id: Optional[int] = None
    rotation_id: int
    rotation_code: str
    rotation_name: str
    status: Optional[str] = None
    source: Optional[str] = None


class ResidentSchedule(BaseModel):
    """Resident schedule data"""
    resident_id: int
    first_name: str
    last_name: str
    email: str
    pgy_level: int
    cohort: Optional[str] = None
    track: Optional[str] = None
    assignments: Dict[str, Optional[ResidentAssignment]] = Field(..., description="Block number as key, assignment as value. Null if no assignment for that block.")


class CohortSchedule(BaseModel):
    """Cohort schedule data"""
    cohort: str
    residents: List[ResidentSchedule]


class CurrentBlockInfo(BaseModel):
    """Current block information"""
    block_id: int
    block_number: int
    start_date: Optional[str]
    end_date: Optional[str]
    academic_year: str


class ScheduleAnalyticsResponse(BaseModel):
    """Schedule analytics response - shows current block + next 6 blocks"""
    current_block: Optional[CurrentBlockInfo] = Field(None, description="Current active block based on today's date")
    blocks: List[BlockInfo] = Field(default_factory=list, description="List of blocks (current + next 6)")
    cohorts: List[CohortSchedule] = Field(default_factory=list, description="Cohort-wise resident assignments")
    schedule_id: Optional[str] = Field(None, description="Schedule run ID")
    academic_year: Optional[str] = Field(None, description="Academic year")
    total_assignments: Optional[int] = Field(None, description="Total assignments in the schedule")
    total_violations: Optional[int] = Field(None, description="Total violations in the schedule")
    success_rate: Optional[float] = Field(None, description="Success rate percentage")
    message: Optional[str] = Field(None, description="Optional message")


# ================================================================
# Violation Trends
# ================================================================

class ViolationTrendItem(BaseModel):
    """Violation trend data point"""
    period: str = Field(..., description="Time period (e.g., '2025-07', 'Block 1')")
    total_violations: int
    critical_violations: int
    major_violations: int
    minor_violations: int
    resolved_violations: int
    unresolved_violations: int


class ViolationTrendsResponse(BaseModel):
    """Violation trends response"""
    period_type: str = Field(..., description="Type of period (monthly, block-wise, etc.)")
    total_violations: int = Field(..., description="Total violations in the period")
    trends: List[ViolationTrendItem] = Field(default_factory=list, description="Trend data points")
    violations_by_rule: Dict[str, int] = Field(default_factory=dict, description="Violation count by rule code")
    violations_by_severity: Dict[str, int] = Field(default_factory=dict, description="Violation count by severity")


# ================================================================
# Resident Workload Analytics
# ================================================================

class ResidentWorkloadItem(BaseModel):
    """Individual resident workload data"""
    resident_id: int
    resident_name: str
    pgy_level: int
    cohort: Optional[str]
    total_assignments: int
    total_blocks_assigned: int
    average_assignments_per_block: float
    critical_rotations_count: int = Field(..., description="Number of critical rotations (ICU, Night, etc.)")
    vacation_blocks: int = Field(..., description="Number of vacation blocks")
    violations_count: int
    workload_score: Optional[float] = Field(None, description="Calculated workload score")


class ResidentWorkloadAnalyticsResponse(BaseModel):
    """Resident workload analytics response"""
    total_residents: int
    residents: List[ResidentWorkloadItem] = Field(default_factory=list)
    average_assignments_per_resident: float
    average_workload_score: Optional[float]
    workload_by_pgy: Dict[str, Dict[str, Any]] = Field(default_factory=dict, description="Workload statistics by PGY level")
    residents_by_workload: Dict[str, int] = Field(default_factory=dict, description="Resident count by workload category (High, Medium, Low)")


# ================================================================
# Rotation Utilization
# ================================================================

class RotationUtilizationItem(BaseModel):
    """Individual rotation utilization data"""
    rotation_id: int
    rotation_code: str
    rotation_name: str
    min_capacity: Optional[int]
    max_capacity: Optional[int]
    total_assignments: int
    utilization_percentage: float = Field(..., description="Percentage of capacity utilized (0-100% for normal, >100% for over-utilized to show intensity)")
    blocks_covered: int = Field(..., description="Number of blocks with assignments")
    average_assignments_per_block: float
    is_under_utilized: bool = Field(..., description="True if below min_capacity")
    is_over_utilized: bool = Field(..., description="True if above max_capacity")


class RotationUtilizationResponse(BaseModel):
    """Rotation utilization analytics response"""
    total_rotations: int
    rotations: List[RotationUtilizationItem] = Field(default_factory=list)
    average_utilization: float
    under_utilized_count: int
    over_utilized_count: int
    optimally_utilized_count: int
    utilization_by_category: Dict[str, int] = Field(default_factory=dict, description="Rotation count by utilization category")


# ================================================================
# Fairness Score Trends
# ================================================================

class FairnessScoreTrendItem(BaseModel):
    """Fairness score trend data point"""
    period: str = Field(..., description="Time period (e.g., '2025-07', 'Block 1')")
    schedule_id: str
    academic_year: str
    fairness_score: Optional[float]
    total_assignments: int
    total_violations: int
    success_rate: Optional[float]
    created_at: str


class FairnessScoreTrendsResponse(BaseModel):
    """Fairness score trends response"""
    period_type: str = Field(..., description="Type of period (monthly, block-wise, etc.)")
    average_fairness_score: Optional[float]
    trends: List[FairnessScoreTrendItem] = Field(default_factory=list, description="Trend data points")
    fairness_by_academic_year: Dict[str, Optional[float]] = Field(default_factory=dict, description="Average fairness score by academic year")
    score_distribution: Dict[str, int] = Field(default_factory=dict, description="Distribution of scores by range")


# ================================================================
# Fairness Breakdown (per resident)
# ================================================================

class FairnessDimensionScores(BaseModel):
    """Fairness component scores (0-1, higher is better)"""
    workload: float
    night: float
    weekend: float
    icu: float
    elective: float
    vacation: float
    overall: float


class FairnessBreakdownResident(BaseModel):
    """Per-resident fairness breakdown"""
    resident_id: int
    resident_name: str
    pgy_level: Optional[int] = None
    cohort: Optional[str] = None
    scores: FairnessDimensionScores


class FairnessBreakdownResponse(BaseModel):
    """Fairness breakdown response"""
    schedule_id: Optional[str] = Field(None, description="Schedule run ID used")
    academic_year: Optional[str] = None
    dimensions: List[str] = Field(default_factory=list, description="List of fairness dimensions in the response")
    residents: List[FairnessBreakdownResident] = Field(default_factory=list, description="Per-resident fairness scores")
    averages: FairnessDimensionScores
    resident_count: int
    overall_score: float = Field(..., description="Overall fairness score for the schedule (average of overall per resident)")
    message: Optional[str] = None


# ================================================================
# Violation Summary
# ================================================================

class ViolationSummaryItem(BaseModel):
    """Individual violation summary item"""
    violation_type: str = Field(..., description="Type/category of violation (e.g., 'Consecutive Night Shifts', 'Overallocated ICU')")
    count: int = Field(..., description="Number of violations of this type")
    severity: str = Field(..., description="Severity level (Critical, Major, Minor)")
    rule_code: Optional[str] = Field(None, description="Rule code associated with this violation type")


class ViolationSummaryResponse(BaseModel):
    """Violation summary response"""
    total_violations: int = Field(..., description="Total number of violations")
    unresolved_violations: int = Field(..., description="Number of unresolved violations")
    violations: List[ViolationSummaryItem] = Field(default_factory=list, description="List of violation summaries grouped by type")

