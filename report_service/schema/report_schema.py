"""
Report Service Schemas
Pydantic models for report requests and responses.
"""
from typing import Optional, Dict, Any, List
from datetime import datetime
from pydantic import BaseModel, Field


# =====================================================
# Pagination Schemas
# =====================================================

class PaginationMetadata(BaseModel):
    """Pagination metadata for paginated responses"""
    page: int = Field(..., description="Current page number")
    page_size: int = Field(..., description="Number of items per page")
    total_records: int = Field(..., description="Total number of records")
    total_pages: int = Field(..., description="Total number of pages")


# =====================================================
# Request Schemas
# =====================================================

class MasterGridRequest(BaseModel):
    """Request schema for Master Grid report generation"""
    academic_year: str = Field(..., description="Academic year (e.g., '2025-2026')")
    include_fairness: Optional[bool] = Field(False, description="Include fairness metrics")
    include_violations: Optional[bool] = Field(False, description="Include violations")
    action_type: Optional[str] = Field("download", description="Action type: 'view' (JSON) or 'download' (Excel file)")
    rotation_code: Optional[str] = Field(
        None,
        description=(
            "Optional rotation code filter. When provided, the Master Grid (view/download) "
            "will only include assignments for this rotation code; other blocks will be empty."
        ),
    )


class ComplianceReportRequest(BaseModel):
    """Request schema for Compliance report generation"""
    academic_year: str = Field(..., description="Academic year (e.g., '2025-2026')")
    action_type: Optional[str] = Field("download", description="Action type: 'view' (JSON) or 'download' (PDF file)")


class ResidentSummaryRequest(BaseModel):
    """Request schema for Resident Summary report generation"""
    academic_year: str = Field(..., description="Academic year (required)")
    action_type: Optional[str] = Field("download", description="Action type: 'view' (JSON) or 'download' (PDF)")


# =====================================================
# Response Schemas - Master Grid
# =====================================================

class ResidentAssignment(BaseModel):
    """Resident assignment in master grid view"""
    block_id: int
    block_number: int
    rotation_name: Optional[str]
    rotation_id: Optional[int]


class ResidentGridItem(BaseModel):
    """Resident item in master grid view"""
    resident_id: int
    name: str
    pgy: str
    track: Optional[str]
    cohort: Optional[str]
    assignments: Dict[str, str]  # Key: "block_1", "block_2", etc. Value: rotation name
    fairness_score: Optional[float] = None
    violations: Optional[int] = None


class MasterGridViewResponse(BaseModel):
    """Response schema for Master Grid view mode (JSON)"""
    page: Optional[int] = Field(None, description="Current page number (only present when paginated)")
    page_size: Optional[int] = Field(None, description="Items per page (only present when paginated)")
    total_records: Optional[int] = Field(None, description="Total number of records (only present when paginated)")
    total_pages: Optional[int] = Field(None, description="Total number of pages (only present when paginated)")
    data: Dict[str, Any] = Field(..., description="Master Grid data including residents, blocks, academic_year, department_id, generated_at")


class MasterGridResponse(BaseModel):
    """Response schema for Master Grid report generation (download mode)"""
    report_id: int
    report_type: str = "master_grid"
    file_name: str
    file_path: str
    file_size_kb: Optional[int]
    status: str
    message: str


# =====================================================
# Response Schemas - Compliance
# =====================================================

class ComplianceViolationRow(BaseModel):
    """Single compliance violation row with exact columns"""
    resident_name: str
    pgy_level: str
    block_number: int
    rotation: str
    rule_violated: str
    rule_category: str  # Duty Hours, ICU Requirement, Elective, Vacation, Required Rotation, Consecutive Block
    violation_description: str
    severity: str  # Low, Medium, High, Critical
    violation_count: int
    timestamp_of_detection: str


class ComplianceViewResponse(BaseModel):
    """Response schema for Compliance view mode (JSON)"""
    page: Optional[int] = Field(None, description="Current page number (only present when paginated)")
    page_size: Optional[int] = Field(None, description="Items per page (only present when paginated)")
    total_records: Optional[int] = Field(None, description="Total number of records (only present when paginated)")
    total_pages: Optional[int] = Field(None, description="Total number of pages (only present when paginated)")
    data: Dict[str, Any] = Field(..., description="Compliance data including violations, academic_year, department_id, summaries, generated_at")


class ComplianceReportResponse(BaseModel):
    """Response schema for Compliance report generation (download mode)"""
    report_id: int
    report_type: str = "compliance"
    file_name: str
    file_path: str
    file_size_kb: Optional[int]
    status: str
    message: str


# =====================================================
# Response Schemas - Resident Summary
# =====================================================

class ResidentProfileSummary(BaseModel):
    full_name: str
    pgy_level: str
    track: Optional[str] = None
    cohort: Optional[str] = None
    total_blocks: int
    total_completed_rotations: Optional[int] = None


class ResidentRotationHistoryItem(BaseModel):
    block_number: int
    date_range: Optional[str] = None
    rotation_name: str
    rotation_category: Optional[str] = None


class ResidentRotationSummary(BaseModel):
    total_icu_blocks: int
    total_night_float_blocks: int
    total_wards_blocks: int
    total_electives: int
    total_vacations: int
    total_clinic_blocks: int
    total_research_blocks: int
    mandatory_requirements: Optional[Dict[str, Any]] = None


class ResidentViolationSummary(BaseModel):
    total_violations: int
    violation_types: List[str]
    last_violation_at: Optional[str] = None
    compliance_snapshot: Dict[str, Any]


class ResidentPreferenceSummary(BaseModel):
    rotation_preferences: List[Dict[str, Any]]
    elective_preferences: List[Dict[str, Any]]
    vacation_preferences: List[Dict[str, Any]]
    preferences_satisfied: Optional[bool] = None
    preference_satisfaction_pct: Optional[float] = None


class ResidentFairnessSummary(BaseModel):
    elective_fairness_score: Optional[float] = None
    icu_night_float_balance: Optional[float] = None
    workload_balance_score: Optional[float] = None
    other_metrics: Optional[Dict[str, Any]] = None


class ResidentSummaryViewResponse(BaseModel):
    page: Optional[int] = Field(None, description="Current page number (only present when paginated)")
    page_size: Optional[int] = Field(None, description="Items per page (only present when paginated)")
    total_records: Optional[int] = Field(None, description="Total number of records (only present when paginated)")
    total_pages: Optional[int] = Field(None, description="Total number of pages (only present when paginated)")
    data: Dict[str, Any] = Field(..., description="Resident summary data including all sections: resident_profile, rotation_history, rotation_summary, violations, preferences, fairness, academic_year, department_id, generated_at")


class ResidentSummaryResponse(BaseModel):
    """Response schema for Resident Summary report generation"""
    report_id: int
    report_type: str = "resident_summary"
    file_name: str
    file_path: str
    file_size_kb: Optional[int]
    status: str
    message: str


# =====================================================
# Request Schemas - New Reports
# =====================================================

class RotationCoverageReportRequest(BaseModel):
    """Request schema for Rotation Coverage report generation"""
    academic_year: str = Field(..., description="Academic year (e.g., '2025-2026')")
    include_capacity: Optional[bool] = Field(True, description="Include capacity information")
    action_type: Optional[str] = Field("download", description="Action type: 'view' (JSON) or 'download' (Excel file)")


class ScheduleReportRequest(BaseModel):
    """Request schema for Schedule Report generation"""
    schedule_run_id: Optional[int] = Field(None, description="Schedule run ID (optional, uses latest published if not provided)")
    academic_year: Optional[str] = Field(None, description="Academic year (optional, used if schedule_run_id not provided)")
    include_violations: Optional[bool] = Field(False, description="Include violations in report")
    include_fairness: Optional[bool] = Field(False, description="Include fairness metrics")
    action_type: Optional[str] = Field("download", description="Action type: 'view' (JSON) or 'download' (Excel file)")


class CustomReportRequest(BaseModel):
    """Request schema for Custom Report generation"""
    academic_year: str = Field(..., description="Academic year (e.g., '2025-2026')")
    report_type: str = Field(..., description="Report type: 'callouts', 'overworked', 'underworked', 'compensation', 'understaffed'")
    time_period: Optional[str] = Field("weekly", description="Time period: 'today', 'weekly', 'monthly', 'yearly'")
    filters: Optional[Dict[str, Any]] = Field(None, description="Additional filters (e.g., pgy_levels, cohorts, rotation_ids)")
    action_type: Optional[str] = Field("download", description="Action type: 'view' (JSON) or 'download' (Excel file)")


class RotationReportRequest(BaseModel):
    """Request schema for Rotation Report generation"""
    academic_year: str = Field(..., description="Academic year (e.g., '2025-2026')")
    rotation_code: Optional[str] = Field(None, description="Rotation code to filter (optional, e.g., 'GMF', 'CLINIC', 'TELE'). If not provided, shows all rotations.")
    block_number: Optional[int] = Field(None, description="Specific block number to filter (optional, if not provided shows all blocks)")
    schedule_run_id: Optional[int] = Field(None, description="Schedule run ID (optional, uses latest published if not provided)")
    action_type: Optional[str] = Field("download", description="Action type: 'view' (JSON) or 'download' (Excel file)")


class HospitalWideReportRequest(BaseModel):
    """Request schema for Hospital-Wide Report generation"""
    academic_year: str = Field(..., description="Academic year (e.g., '2025-2026')")
    include_all_departments: Optional[bool] = Field(True, description="Include all departments (if user has access)")
    department_ids: Optional[List[int]] = Field(None, description="Specific department IDs to include (optional)")
    action_type: Optional[str] = Field("download", description="Action type: 'view' (JSON) or 'download' (Excel file)")


# =====================================================
# Response Schemas - New Reports
# =====================================================

class RotationCoverageViewResponse(BaseModel):
    """Response schema for Rotation Coverage view mode (JSON)"""
    page: Optional[int] = Field(None, description="Current page number (only present when paginated)")
    page_size: Optional[int] = Field(None, description="Items per page (only present when paginated)")
    total_records: Optional[int] = Field(None, description="Total number of records (only present when paginated)")
    total_pages: Optional[int] = Field(None, description="Total number of pages (only present when paginated)")
    data: Dict[str, Any] = Field(..., description="Rotation coverage data including rotations, blocks, assignments, capacity, academic_year, department_id, generated_at")


class RotationCoverageReportResponse(BaseModel):
    """Response schema for Rotation Coverage report generation (download mode)"""
    report_id: int
    report_type: str = "rotation_coverage"
    file_name: str
    file_path: str
    file_size_kb: Optional[int]
    status: str
    message: str


class RotationViewResponse(BaseModel):
    """Response schema for Rotation Report view mode (JSON)"""
    page: Optional[int] = Field(None, description="Current page number (only present when paginated)")
    page_size: Optional[int] = Field(None, description="Items per page (only present when paginated)")
    total_records: Optional[int] = Field(None, description="Total number of records (only present when paginated)")
    total_pages: Optional[int] = Field(None, description="Total number of pages (only present when paginated)")
    data: Dict[str, Any] = Field(..., description="Rotation report data including residents, blocks, rotation_code, block_number, academic_year, generated_at")


class RotationReportResponse(BaseModel):
    """Response schema for Rotation Report generation (download mode)"""
    report_id: int
    report_type: str = "rotation"
    file_name: str
    file_path: str
    file_size_kb: Optional[int]
    status: str
    message: str


class ScheduleViewResponse(BaseModel):
    """Response schema for Schedule Report view mode (JSON)"""
    page: Optional[int] = Field(None, description="Current page number (only present when paginated)")
    page_size: Optional[int] = Field(None, description="Items per page (only present when paginated)")
    total_records: Optional[int] = Field(None, description="Total number of records (only present when paginated)")
    total_pages: Optional[int] = Field(None, description="Total number of pages (only present when paginated)")
    data: Dict[str, Any] = Field(..., description="Schedule data including schedule details, assignments, violations, fairness, academic_year, department_id, generated_at")


class ScheduleReportResponse(BaseModel):
    """Response schema for Schedule Report generation (download mode)"""
    report_id: int
    report_type: str = "schedule"
    file_name: str
    file_path: str
    file_size_kb: Optional[int]
    status: str
    message: str


class CustomViewResponse(BaseModel):
    """Response schema for Custom Report view mode (JSON)"""
    page: Optional[int] = Field(None, description="Current page number (only present when paginated)")
    page_size: Optional[int] = Field(None, description="Items per page (only present when paginated)")
    total_records: Optional[int] = Field(None, description="Total number of records (only present when paginated)")
    total_pages: Optional[int] = Field(None, description="Total number of pages (only present when paginated)")
    data: Dict[str, Any] = Field(..., description="Custom report data based on configuration, academic_year, department_id, generated_at")


class CustomReportResponse(BaseModel):
    """Response schema for Custom Report generation (download mode)"""
    report_id: int
    report_type: str = "custom"
    file_name: str
    file_path: str
    file_size_kb: Optional[int]
    status: str
    message: str


class HospitalWideViewResponse(BaseModel):
    """Response schema for Hospital-Wide Report view mode (JSON)"""
    page: Optional[int] = Field(None, description="Current page number (only present when paginated)")
    page_size: Optional[int] = Field(None, description="Items per page (only present when paginated)")
    total_records: Optional[int] = Field(None, description="Total number of records (only present when paginated)")
    total_pages: Optional[int] = Field(None, description="Total number of pages (only present when paginated)")
    data: Dict[str, Any] = Field(..., description="Hospital-wide data including all departments, schedules, statistics, academic_year, generated_at")


class HospitalWideReportResponse(BaseModel):
    """Response schema for Hospital-Wide Report generation (download mode)"""
    report_id: int
    report_type: str = "hospital_wide"
    file_name: str
    file_path: str
    file_size_kb: Optional[int]
    status: str
    message: str

