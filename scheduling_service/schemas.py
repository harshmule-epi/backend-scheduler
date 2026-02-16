"""
Scheduling Service Schemas
Pydantic models for request/response validation.
"""

from pydantic import BaseModel, Field
from typing import Optional, Dict, Any, List


class ScheduleGenerateRequest(BaseModel):
    academic_year: str = Field(..., example="2025-2026", description="Academic year for schedule generation")
    start_block: int = Field(..., ge=1, le=26, example=1, description="Starting block number (1-26)")
    end_block: int = Field(..., ge=1, le=26, example=26, description="Ending block number (1-26)")
    preferences_weight: Optional[float] = Field(0.3, ge=0.0, le=1.0, description="Weight for preference satisfaction (0.0-1.0)")
    fairness_weight: Optional[float] = Field(0.7, ge=0.0, le=1.0, description="Weight for fairness/workload distribution (0.0-1.0)")
    configuration: Optional[Dict[str, Any]] = Field(None, description="Additional configuration options")
    
    class Config:
        json_schema_extra = {
            "example": {
                "academic_year": "2025-2026",
                "start_block": 1,
                "end_block": 26,
                "preferences_weight": 0.3,
                "fairness_weight": 0.7,
                "configuration": {}
            }
        }


class ScheduleGenerateResponse(BaseModel):
    run_id: str = Field(..., description="Unique identifier for the schedule generation run")
    status: str = Field(..., description="Status of the generation: INITIATED, RUNNING, COMPLETED, FAILED, CANCELLED")
    message: str = Field(..., description="Human-readable status message")
    fairness_score: Optional[float] = Field(None, description="Objective value/fairness score from solver")
    total_assignments: Optional[int] = Field(None, description="Total number of assignments created")
    total_violations: Optional[int] = Field(None, description="Total number of rule violations found")
    success_rate: Optional[float] = Field(None, description="Success/accuracy rate percentage (0-100), calculated as ((total_assignments - total_violations) / total_assignments) * 100")
    execution_time: Optional[float] = Field(None, description="Execution time in seconds")
    
    class Config:
        json_schema_extra = {
            "example": {
                "run_id": "550e8400-e29b-41d4-a716-446655440000",
                "status": "COMPLETED",
                "message": "Schedule generation completed",
                "fairness_score": 1250.5,
                "total_assignments": 650,
                "total_violations": 0,
                "execution_time": 45.2
            }
        }


class ScheduleRunStatus(BaseModel):
    run_id: str
    status: str
    academic_year: Optional[str] = None
    start_block: Optional[int] = None
    end_block: Optional[int] = None
    execution_time_seconds: Optional[float] = None
    fairness_score: Optional[float] = None
    total_assignments: Optional[int] = None
    total_violations: Optional[int] = None
    critical_violations: Optional[int] = None
    success_rate: Optional[float] = Field(None, description="Success/accuracy rate percentage (0-100), calculated as ((total_assignments - total_violations) / total_assignments) * 100")
    created_at: Optional[str] = None
    completed_at: Optional[str] = None
    error_message: Optional[str] = None


class ScheduleRunListResponse(BaseModel):
    """Response for listing schedule runs with pagination"""
    schedules: List[ScheduleRunStatus] = Field(..., description="List of schedule runs")
    total: int = Field(..., description="Total count of schedule runs")
    skip: int = Field(..., description="Number of records skipped")
    limit: int = Field(..., description="Maximum number of records returned")


class BlockInfo(BaseModel):
    block_id: int
    block_number: int
    start_date: str
    end_date: str
    academic_year: str
    is_active: bool


class ResidentAssignment(BaseModel):
    assignment_id: Optional[int] = None
    rotation_id: int
    rotation_code: str
    rotation_name: str
    status: Optional[str] = None
    source: Optional[str] = None


class ResidentSchedule(BaseModel):
    resident_id: int
    first_name: str
    last_name: str
    email: str
    pgy_level: int
    cohort: Optional[str] = None
    track: Optional[str] = None
    assignments: Dict[str, Optional[ResidentAssignment]] = Field(..., description="Block number as key, assignment as value. Null if no assignment for that block.")


class CohortSchedule(BaseModel):
    cohort: str
    residents: List[ResidentSchedule]


class ScheduleDetailResponse(BaseModel):
    schedule_id: str
    run_id: str
    academic_year: str
    start_block: int
    end_block: int
    status: str
    total_assignments: int
    total_violations: int
    critical_violations: int
    success_rate: Optional[float] = Field(None, description="Success/accuracy rate percentage (0-100), calculated as ((total_assignments - total_violations) / total_assignments) * 100")
    fairness_score: Optional[float] = None
    published: bool = False
    published_at: Optional[str] = None
    created_at: str
    blocks: List[BlockInfo] = Field(..., description="List of blocks for the academic year, ordered by block_number")
    cohorts: List[CohortSchedule] = Field(..., description="List of cohorts with their residents and block-wise assignments")


class ResidentInfo(BaseModel):
    """Resident information in schedule response"""
    resident_id: int
    first_name: str
    last_name: str
    email: str
    pgy_level: int
    cohort: Optional[str] = None
    track: Optional[str] = None


class ResidentScheduleResponse(BaseModel):
    """Response model for resident's own schedule"""
    schedule_id: str
    run_id: str
    academic_year: str
    start_block: int
    end_block: int
    status: str
    published: bool = False
    published_at: Optional[str] = None
    created_at: str
    resident: ResidentInfo = Field(..., description="Resident information")
    blocks: List[BlockInfo] = Field(..., description="List of blocks for the academic year, ordered by block_number")
    assignments: Dict[str, Optional[ResidentAssignment]] = Field(..., description="Block number as key, assignment as value. Null if no assignment for that block.")


class ScheduleValidateRequest(BaseModel):
    schedule_id: str = Field(..., description="Schedule ID to validate")


class ScheduleValidateResponse(BaseModel):
    schedule_id: str
    valid: bool
    total_violations: int
    critical_violations: int
    major_violations: int
    minor_violations: int
    violations: List[Dict[str, Any]] = Field(default_factory=list)
    message: str


class SchedulePublishRequest(BaseModel):
    schedule_id: str = Field(..., description="Schedule ID to publish")


class SchedulePublishResponse(BaseModel):
    schedule_id: str
    published: bool
    published_at: str
    message: str


class ScheduleRollbackRequest(BaseModel):
    schedule_id: str = Field(..., description="Schedule ID to rollback to")


class ScheduleRollbackResponse(BaseModel):
    schedule_id: str
    rolled_back: bool
    message: str
    previous_schedule_id: Optional[str] = None


class ScheduleCloneRequest(BaseModel):
    source_schedule_id: str = Field(..., description="Source schedule ID to clone from")
    target_department_id: Optional[str] = Field(None, description="Target department ID (if cloning to different dept)")
    academic_year: Optional[str] = Field(None, description="Target academic year (if different)")
    start_block: Optional[int] = Field(None, description="Target start block")
    end_block: Optional[int] = Field(None, description="Target end block")


class ScheduleCloneResponse(BaseModel):
    new_schedule_id: str
    source_schedule_id: str
    message: str


# ================================================================
# Rules APIs Schemas
# ================================================================

class RuleResponse(BaseModel):
    rule_id: int
    rule_code: str
    rule_type: str
    description: str
    severity: Optional[str] = None
    parameters: Dict[str, Any] = Field(default_factory=dict)
    active: bool
    created_at: str


class RuleListResponse(BaseModel):
    rules: List[RuleResponse]
    total: int
    skip: int = 0
    limit: int = 100


class RuleCreateRequest(BaseModel):
    rule_code: str = Field(..., max_length=10, description="Unique rule code (e.g., 'R001', 'R002')")
    rule_type: str = Field(..., description="Rule type: 'Hard' or 'Soft'")
    description: str = Field(..., description="Rule description")
    severity: Optional[str] = Field(None, description="Severity: 'Critical', 'Major', or 'Minor'")
    parameters: Optional[Dict[str, Any]] = Field(default_factory=dict, description="Rule parameters as JSON object")
    active: bool = Field(True, description="Whether the rule is active (default: true)")


class RuleUpdateRequest(BaseModel):
    parameters: Optional[Dict[str, Any]] = Field(None, description="Updated rule parameters")
    description: Optional[str] = Field(None, description="Updated rule description")
    severity: Optional[str] = Field(None, description="Updated severity (Critical, Major, Minor)")


class RuleToggleRequest(BaseModel):
    active: bool = Field(..., description="True to enable, False to disable")


class RuleToggleResponse(BaseModel):
    rule_id: int
    rule_code: str
    active: bool
    message: str


# ================================================================
# Violations APIs Schemas
# ================================================================

class ViolationResponse(BaseModel):
    violation_id: int
    schedule_run_id: Optional[int] = None
    assignment_id: Optional[int] = None
    rule_id: int
    rule_code: str
    resident_id: Optional[int] = None
    resident_name: Optional[str] = None
    block_id: Optional[int] = None
    block_number: Optional[int] = None
    message: str
    severity: str
    resolved: bool
    created_at: str


class ViolationListResponse(BaseModel):
    violations: List[ViolationResponse]
    total: int
    critical_count: int
    major_count: int
    minor_count: int
    resolved_count: int
    unresolved_count: int


class ViolationResolveRequest(BaseModel):
    resolved: bool = Field(True, description="True to mark as resolved, False to mark as unresolved")


class ViolationResolveResponse(BaseModel):
    violation_id: int
    resolved: bool
    message: str


class ViolationDetailResponse(BaseModel):
    violation_id: int
    schedule_run_id: Optional[int] = None
    assignment_id: Optional[int] = None
    rule_id: int
    rule_code: str
    rule_type: Optional[str] = None
    rule_description: Optional[str] = None
    resident_id: Optional[int] = None
    resident_name: Optional[str] = None
    resident_email: Optional[str] = None
    block_id: Optional[int] = None
    block_number: Optional[int] = None
    academic_year: Optional[str] = None
    message: str
    severity: str
    resolved: bool
    created_at: str


class ViolationsByResidentResponse(BaseModel):
    resident_id: int
    resident_name: Optional[str] = None
    violations: List[ViolationResponse]
    total: int
    critical_count: int
    major_count: int
    minor_count: int
    resolved_count: int
    unresolved_count: int


class ViolationsByBlockResponse(BaseModel):
    block_id: int
    block_number: Optional[int] = None
    academic_year: Optional[str] = None
    violations: List[ViolationResponse]
    total: int
    critical_count: int
    major_count: int
    minor_count: int
    resolved_count: int
    unresolved_count: int


# ================================================================
# Conflicts APIs Schemas
# ================================================================

class ConflictResponse(BaseModel):
    conflict_id: str
    conflict_type: str
    resident_id: int
    resident_name: str
    block_id: int
    block_number: int
    rotation_id: int
    rotation_code: str
    conflicting_assignments: List[Dict[str, Any]]
    severity: str
    message: str
    auto_resolvable: bool


class ConflictListResponse(BaseModel):
    conflicts: List[ConflictResponse]
    total: int
    auto_resolvable_count: int
    manual_resolution_required: int


class AutoResolveConflictsRequest(BaseModel):
    schedule_run_id: Optional[int] = Field(None, description="Specific schedule run ID, or None for all")
    conflict_types: Optional[List[str]] = Field(None, description="Types of conflicts to auto-resolve")


class AutoResolveConflictsResponse(BaseModel):
    resolved_count: int
    failed_count: int
    total_conflicts: int
    message: str
    resolved_conflicts: List[Dict[str, Any]] = Field(default_factory=list)


# ================================================================
# Elective/Rotation APIs Schemas
# ================================================================

class PGYEligibilityRequest(BaseModel):
    pgy_level: int = Field(..., ge=1, le=7, description="PGY level to check (1-7)")


class PGYEligibilityResponse(BaseModel):
    rotation_id: int
    rotation_code: str
    rotation_name: str
    eligible_pgy: List[int]
    is_eligible: bool
    message: str


class ElectiveRuleSummary(BaseModel):
    rule_code: str
    rule_name: str
    description: str
    affected_rotations: List[str]
    constraints: Dict[str, Any]


class ElectiveRulesSummaryResponse(BaseModel):
    elective_rules: List[ElectiveRuleSummary]
    total_electives: int
    total_rules: int


class ElectiveValidationRequest(BaseModel):
    resident_id: int = Field(..., description="Resident ID")
    rotation_id: int = Field(..., description="Elective rotation ID")
    block_id: int = Field(..., description="Block ID")
    pgy_level: Optional[int] = Field(None, description="PGY level (if not provided, will be fetched from resident)")


class ElectiveValidationResponse(BaseModel):
    valid: bool
    resident_id: int
    rotation_id: int
    rotation_code: str
    block_id: int
    pgy_level: int
    eligible: bool
    conflicts: List[str] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)
    message: str


# ================================================================
# Assignment Management APIs Schemas
# ================================================================

class AssignmentResponse(BaseModel):
    assignment_id: int
    schedule_run_id: Optional[int] = None
    resident_id: int
    resident_name: Optional[str] = None
    rotation_id: int
    rotation_code: Optional[str] = None
    rotation_name: Optional[str] = None
    block_id: int
    block_number: Optional[int] = None
    academic_year: Optional[str] = None
    status: str
    source: str
    validation_status: Optional[str] = None
    created_at: str


class AssignmentListResponse(BaseModel):
    assignments: List[AssignmentResponse]
    total: int
    skip: int
    limit: int


class AssignmentCreateRequest(BaseModel):
    resident_id: int = Field(..., description="Resident ID")
    rotation_id: int = Field(..., description="Rotation ID")
    block_id: int = Field(..., description="Block ID")
    schedule_run_id: Optional[int] = Field(None, description="Schedule run ID (optional, for manual overrides)")
    status: str = Field("Assigned", description="Assignment status (Assigned, Confirmed, Validated)")
    source: str = Field("Manual", description="Assignment source (Manual, Auto-generated)")


class AssignmentUpdateRequest(BaseModel):
    rotation_id: Optional[int] = Field(None, description="New rotation ID")
    status: Optional[str] = Field(None, description="New status (Assigned, Confirmed, Validated)")
    validation_status: Optional[str] = Field(None, description="Validation status (Pass, Warning, Failed)")


class BulkUpdateAssignmentItem(BaseModel):
    assignment_id: int
    rotation_id: Optional[int] = None
    status: Optional[str] = None
    validation_status: Optional[str] = None


class BulkUpdateAssignmentsRequest(BaseModel):
    assignments: List[BulkUpdateAssignmentItem] = Field(..., description="List of assignments to update")


class BulkUpdateAssignmentsResponse(BaseModel):
    total: int
    updated: int
    failed: int
    errors: List[Dict[str, Any]] = Field(default_factory=list)


class RulesPresetSeedResponse(BaseModel):
    """Response for rules preset seed API"""
    rules_seeded: int = Field(..., description="Number of rules seeded")
    rules_count_before: int = Field(..., description="Rules count before seeding")
    rules_count_after: int = Field(..., description="Rules count after seeding")
    message: str = Field(..., description="Summary message")


# ================================================================
# Rule Parameters Metadata API Schemas
# ================================================================

class ParameterMetadata(BaseModel):
    """Metadata for a single rule parameter"""
    name: str = Field(..., description="Parameter name")
    data_type: str = Field(..., description="Data type: 'String', 'Integer', 'Float', 'Boolean', 'Array[String]', 'Array[Integer]'")
    description: Optional[str] = Field(None, description="Parameter description")
    possible_values: Optional[List[Any]] = Field(None, description="List of possible values (for enums/selects)")
    is_required: bool = Field(False, description="Whether this parameter is required")
    default_value: Optional[Any] = Field(None, description="Default value if any")
    example: Optional[Any] = Field(None, description="Example value")


class RuleParameterMetadataResponse(BaseModel):
    """Response containing all available rule parameter metadata"""
    parameters: List[ParameterMetadata] = Field(..., description="List of all available parameters")
    categories: List[str] = Field(..., description="Available rule categories")
    rotation_codes: List[str] = Field(..., description="Available rotation codes from database")
    rotation_types: List[str] = Field(..., description="Available rotation types")
    pgy_levels: List[int] = Field(..., description="Available PGY levels")
    tracks: List[str] = Field(..., description="Available resident tracks")
    roles: List[str] = Field(..., description="Available roles")


class SchedulerDocumentCreateRequest(BaseModel):
    """Request schema for creating a scheduler document"""
    version: Optional[str] = Field(None, description="Document version (e.g., '1.0', '2.0'). If not provided, auto-increments")
    description: Optional[str] = Field(None, description="Optional description for the document")
    document_type: str = Field("SCHEDULER_GUIDE", description="Type of document (default: SCHEDULER_GUIDE)")
    
    class Config:
        json_schema_extra = {
            "example": {
                "version": "2.0",
                "description": "Updated scheduler guide with new features",
                "document_type": "SCHEDULER_GUIDE"
            }
        }


class SchedulerDocumentItem(BaseModel):
    """Schema for a document in the list (without base64 content)"""
    id: int = Field(..., description="Document ID")
    document_type: str = Field(..., description="Type of document")
    document_name: str = Field(..., description="Name of the document")
    version: str = Field(..., description="Document version")
    description: Optional[str] = Field(None, description="Document description")
    file_name: Optional[str] = Field(None, description="File name")
    file_format: str = Field(..., description="File format")
    file_size_kb: Optional[int] = Field(None, description="File size in kilobytes")
    file_size_bytes: Optional[int] = Field(None, description="File size in bytes")
    status: str = Field(..., description="Document status")
    generated_by: Optional[int] = Field(None, description="User ID who generated the document")
    generated_at: Optional[str] = Field(None, description="ISO timestamp when document was generated")
    created_at: Optional[str] = Field(None, description="ISO timestamp when document was created")
    updated_at: Optional[str] = Field(None, description="ISO timestamp when document was last updated")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Additional metadata")


class SchedulerDocumentListResponse(BaseModel):
    """Response schema for listing scheduler documents"""
    success: bool = Field(True, description="Whether the request was successful")
    documents: List[SchedulerDocumentItem] = Field(..., description="List of documents")
    total: int = Field(..., description="Total number of documents")
    
    class Config:
        json_schema_extra = {
            "example": {
                "success": True,
                "documents": [
                    {
                        "id": 1,
                        "document_type": "SCHEDULER_GUIDE",
                        "document_name": "Scheduler Guide v1.0",
                        "version": "1.0",
                        "file_name": "scheduler_guide_v1.0.pdf",
                        "file_format": "pdf",
                        "status": "COMPLETED"
                    }
                ],
                "total": 1
            }
        }


class SchedulerDocumentResponse(BaseModel):
    """Response schema for a single scheduler document (with base64 content)"""
    success: bool = Field(True, description="Whether the request was successful")
    id: int = Field(..., description="Document ID")
    document_type: str = Field(..., description="Type of document")
    document_name: str = Field(..., description="Name of the document")
    version: str = Field(..., description="Document version")
    description: Optional[str] = Field(None, description="Document description")
    file_name: Optional[str] = Field(None, description="File name")
    file_format: str = Field(..., description="File format")
    file_size_kb: Optional[int] = Field(None, description="File size in kilobytes")
    file_size_bytes: Optional[int] = Field(None, description="File size in bytes")
    base64_content: str = Field(..., description="Base64 encoded PDF content")
    status: str = Field(..., description="Document status")
    generated_by: Optional[int] = Field(None, description="User ID who generated the document")
    generated_at: Optional[str] = Field(None, description="ISO timestamp when document was generated")
    created_at: Optional[str] = Field(None, description="ISO timestamp when document was created")
    updated_at: Optional[str] = Field(None, description="ISO timestamp when document was last updated")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Additional metadata")
    
    class Config:
        json_schema_extra = {
            "example": {
                "success": True,
                "id": 1,
                "document_type": "SCHEDULER_GUIDE",
                "document_name": "Scheduler Guide v1.0",
                "version": "1.0",
                "file_name": "scheduler_guide_v1.0.pdf",
                "file_format": "pdf",
                "base64_content": "JVBERi0xLjQKJeLjz9MKMy...",
                "status": "COMPLETED"
            }
        }


class SchedulerDocumentCreateResponse(BaseModel):
    """Response schema for creating a scheduler document"""
    success: bool = Field(True, description="Whether the document was created successfully")
    document_id: int = Field(..., description="ID of the created document")
    message: str = Field(..., description="Success message")
    version: str = Field(..., description="Document version")
    
    class Config:
        json_schema_extra = {
            "example": {
                "success": True,
                "document_id": 1,
                "message": "Scheduler guide document created successfully",
                "version": "1.0"
            }
        }



