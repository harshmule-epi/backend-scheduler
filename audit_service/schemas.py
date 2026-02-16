"""
Pydantic schemas for Audit Log Service
"""
from typing import Optional, Dict, Any, List
from datetime import datetime
from pydantic import BaseModel, Field, field_validator


# =====================================================
# Request Schemas
# =====================================================

class AuditLogCreate(BaseModel):
    """Schema for creating an audit log entry"""
    tenant_id: Optional[int] = None
    department_id: Optional[int] = None
    user_id: Optional[int] = None
    username: Optional[str] = None
    
    resource_type: str = Field(..., description="Type of resource (e.g., 'user', 'schedule', 'rule')")
    resource_id: Optional[int] = Field(None, description="ID of the resource being audited")
    
    action_type: str = Field(..., description="Type of action (CREATE, UPDATE, DELETE, VIEW, SCHEDULE_RUN, etc.)")
    action_category: Optional[str] = Field(None, description="Category (AUTH, SCHEDULING, RULE_MANAGEMENT, etc.)")
    severity: str = Field("INFO", description="Severity level (DEBUG, INFO, WARNING, ERROR, CRITICAL)")
    
    old_value: Optional[Dict[str, Any]] = Field(None, description="Previous state (for UPDATE/DELETE)")
    new_value: Optional[Dict[str, Any]] = Field(None, description="New state (for CREATE/UPDATE)")
    description: Optional[str] = None
    
    ip_address: Optional[str] = None
    user_agent: Optional[str] = None
    session_id: Optional[str] = None
    request_id: Optional[str] = None
    endpoint: Optional[str] = None
    http_method: Optional[str] = None
    
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Additional context as JSON")
    
    @field_validator("severity")
    @classmethod
    def validate_severity(cls, v):
        allowed = ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]
        if v not in allowed:
            raise ValueError(f"Severity must be one of {allowed}")
        return v
    
    @field_validator("action_type")
    @classmethod
    def validate_action_type(cls, v):
        if not v or len(v) > 50:
            raise ValueError("action_type must be non-empty and <= 50 characters")
        return v.upper()
    
    @field_validator("resource_type")
    @classmethod
    def validate_resource_type(cls, v):
        if not v or len(v) > 50:
            raise ValueError("resource_type must be non-empty and <= 50 characters")
        return v.lower()


# =====================================================
# Response Schemas
# =====================================================

class AuditLogResponse(BaseModel):
    """Schema for audit log entry response"""
    id: int
    tenant_id: Optional[int] = None
    department_id: Optional[int] = None
    user_id: Optional[int] = None
    username: Optional[str] = None
    
    resource_type: str
    resource_id: Optional[int] = None
    
    action_type: str
    action_category: Optional[str] = None
    severity: str
    
    old_value: Optional[Dict[str, Any]] = None
    new_value: Optional[Dict[str, Any]] = None
    description: Optional[str] = None
    
    ip_address: Optional[str] = None
    user_agent: Optional[str] = None
    session_id: Optional[str] = None
    request_id: Optional[str] = None
    endpoint: Optional[str] = None
    http_method: Optional[str] = None
    
    metadata: Dict[str, Any] = Field(default_factory=dict, alias="meta_data")
    created_at: datetime
    
    class Config:
        from_attributes = True
        populate_by_name = True  # Allow both 'metadata' and 'meta_data' to work


class AuditLogListResponse(BaseModel):
    """Schema for paginated audit log list response"""
    items: List[AuditLogResponse]
    total: int
    page: int
    page_size: int
    total_pages: int


class AuditLogFilterParams(BaseModel):
    """Schema for audit log filter parameters"""
    tenant_id: Optional[int] = None
    department_id: Optional[int] = None
    user_id: Optional[int] = None
    resource_type: Optional[str] = None
    resource_id: Optional[int] = None
    action_type: Optional[str] = None
    action_category: Optional[str] = None
    severity: Optional[str] = None
    start_date: Optional[datetime] = None
    end_date: Optional[datetime] = None
    search: Optional[str] = Field(None, description="Search in description and metadata")


class AuditLogExportRequest(BaseModel):
    """Schema for audit log export request"""
    format: str = Field("csv", description="Export format: csv or json")
    filters: Optional[AuditLogFilterParams] = None
    limit: Optional[int] = Field(None, ge=1, le=100000, description="Maximum records to export")


# =====================================================
# Action Type Constants
# =====================================================

class ActionType:
    """Standard action types"""
    CREATE = "CREATE"
    UPDATE = "UPDATE"
    DELETE = "DELETE"
    VIEW = "VIEW"
    SCHEDULE_RUN = "SCHEDULE_RUN"
    RULE_CHANGE = "RULE_CHANGE"
    CROSS_DEPT_ACCESS = "CROSS_DEPT_ACCESS"
    AUTH_LOGIN = "AUTH_LOGIN"
    AUTH_LOGOUT = "AUTH_LOGOUT"
    AUTH_FAILED = "AUTH_FAILED"
    PERMISSION_DENIED = "PERMISSION_DENIED"


class ActionCategory:
    """Standard action categories"""
    AUTH = "AUTH"
    SCHEDULING = "SCHEDULING"
    RULE_MANAGEMENT = "RULE_MANAGEMENT"
    USER_MANAGEMENT = "USER_MANAGEMENT"
    ROLE_MANAGEMENT = "ROLE_MANAGEMENT"
    DEPARTMENT_MANAGEMENT = "DEPARTMENT_MANAGEMENT"
    TENANT_MANAGEMENT = "TENANT_MANAGEMENT"
    CROSS_DEPT_ACCESS = "CROSS_DEPT_ACCESS"
    SYSTEM = "SYSTEM"
    API = "API"
    REPORT_GENERATION = "REPORT_GENERATION"


class ResourceType:
    """Standard resource types"""
    USER = "user"
    SCHEDULE = "schedule"
    RULE = "rule"
    DEPARTMENT = "department"
    RESIDENT = "resident"
    ROTATION = "rotation"
    ASSIGNMENT = "assignment"
    TENANT = "tenant"
    ROLE = "role"


class Severity:
    """Severity levels"""
    DEBUG = "DEBUG"
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"
    CRITICAL = "CRITICAL"

