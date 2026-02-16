"""
Reports Service Routes
API endpoints for report generation and management.
"""
from fastapi import APIRouter, Depends, HTTPException, status, Request, Query
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from sqlalchemy import and_
from typing import Optional, Union

from config.database import get_db
from rbac.middleware.dependencies import require_role, extract_user_context_from_jwt
from rbac.schema import RBACContext, UserContext
from utils.response import success_response
from utils.audit_logger import log_audit_event
from audit_service.schemas import ActionType, ActionCategory

from ..schema.report_schema import (
    MasterGridRequest,
    MasterGridResponse,
    MasterGridViewResponse,
    ComplianceReportRequest,
    ComplianceReportResponse,
    ComplianceViewResponse,
    ResidentSummaryRequest,
    ResidentSummaryResponse,
    ResidentSummaryViewResponse,
    RotationCoverageReportRequest,
    RotationCoverageReportResponse,
    RotationCoverageViewResponse,
    ScheduleReportRequest,
    ScheduleReportResponse,
    ScheduleViewResponse,
    CustomReportRequest,
    CustomReportResponse,
    CustomViewResponse,
    HospitalWideReportRequest,
    HospitalWideReportResponse,
    HospitalWideViewResponse,
    RotationReportRequest,
    RotationReportResponse,
    RotationViewResponse,
)
from ..service.report_service import ReportService
from models.user_access_control import UserAccessControl
from models.user import User

router = APIRouter(prefix="/api/v1/reports", tags=["Reports"])

# Role requirement for report operations
require_report_role = require_role([
    "PROGRAM_DIRECTOR",
    "DEPARTMENT_ADMIN",
    "RESIDENT",
    "PLATFORM_ADMIN",
    "TENANT_ADMIN",
    "TENANT_ADMIN"
])


def get_department_id(db: Session, user_context: UserContext, department_id: Optional[int] = None) -> int:
    """
    Get department_id with fallback logic.
    
    Priority:
    1. Provided department_id parameter
    2. department_id from user_context
    3. Primary department from UserAccessControl
    """
    final_department_id = department_id
    
    # If not provided, try from user_context
    if not final_department_id and hasattr(user_context, 'department_id') and user_context.department_id:
        final_department_id = user_context.department_ids
    
    # If still not found, get from UserAccessControl
    if not final_department_id:
        access = db.query(UserAccessControl).filter(
            and_(
                UserAccessControl.user_id == user_context.user_id,
                UserAccessControl.status == "ACTIVE",
                UserAccessControl.is_primary == True
            )
        ).first()
        if access:
            final_department_id = access.department_id
    
    if not final_department_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Department ID is required. Provide it as a query parameter (?department_id=1) or ensure your user has a primary department assigned in UserAccessControl."
        )
    
    return int(final_department_id)


# =====================================================
# Master Grid Report
# =====================================================

@router.post("/master-grid")
def generate_master_grid(
    request: MasterGridRequest,
    http_request: Request,
    department_id: Optional[int] = Query(None, description="Department ID (optional, defaults to user's primary department)"),
    page: Optional[int] = Query(1, ge=1, description="Page number (default: 1, only applies to view mode)"),
    page_size: Optional[int] = Query(50, ge=1, le=100, description="Items per page (default: 50, max: 100, only applies to view mode)"),
    db: Session = Depends(get_db),
    user_context: UserContext = Depends(extract_user_context_from_jwt),
    rbac_context: RBACContext = Depends(require_report_role)
):
    """
    Generate Master Grid report (XLSX) or view Master Grid data (JSON).
    
    Permissions: PROGRAM_DIRECTOR, DEPARTMENT_ADMIN, RESIDENT, PLATFORM_ADMIN, TENANT_ADMIN
    
    Request body:
    - academic_year: str (e.g., "2025-2026")
    - include_fairness: bool (optional, default: false)
    - include_violations: bool (optional, default: false)
    - action_type: str (optional, "view" or "download", default: "download")
    
    Query parameters:
    - department_id: Department ID (optional, defaults to user's primary department from UserAccessControl)
    - page: int (optional, default: 1, min: 1, only applies to view mode)
    - page_size: int (optional, default: 50, min: 1, max: 100, only applies to view mode)
    
    Modes:
    - action_type="view": Returns JSON data with pagination (if page/page_size provided)
    - action_type="download": Generates Excel file and returns for immediate download (no pagination)
    """
    tenant_id = user_context.tenant_id
    user_id = user_context.user_id
    
    if not tenant_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Missing tenant_id in user context. Please ensure your JWT token includes tenant_id."
        )
    
    # Validate action_type
    action_type = (request.action_type or "download").lower()
    if action_type not in ["view", "download"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid action_type. Must be 'view' or 'download'."
        )
    
    # Fallback: If department_id query parameter wasn't parsed, try reading from request directly
    if department_id is None:
        dept_id_str = http_request.query_params.get("department_id")
        if dept_id_str:
            try:
                department_id = int(dept_id_str)
            except (ValueError, TypeError):
                pass
    
    # Get department_id with fallback logic - mandatory for Master Grid
    try:
        final_department_id = get_department_id(db, user_context, department_id)
    except HTTPException:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Department ID is required for Master Grid. Provide it as a query parameter (?department_id=1) or ensure your user has a primary department assigned in UserAccessControl."
        )
    
    try:
        service = ReportService(db)
        
        # Get user name for report header
        generated_by_name = user_context.username or "System"
        if user_id:
            user = db.query(User).filter(User.id == user_id).first()
            if user:
                generated_by_name = f"{user.first_name} {user.last_name}".strip() or user.username
        
        if action_type == "view":
            # View mode: Return JSON data without generating file
            # Apply pagination only for view mode (from query parameters)
            result = service.get_master_grid_data(
                tenant_id=int(tenant_id),
                department_id=final_department_id,
                academic_year=request.academic_year,
                include_fairness=request.include_fairness or False,
                include_violations=request.include_violations or False,
                page=page,
                page_size=page_size,
                rotation_code=request.rotation_code,
            )
            
            # Audit log
            log_audit_event(
                db=db,
                user_context=user_context,
                resource_type="report",
                resource_id=None,
                action_type=ActionType.VIEW,
                action_category=ActionCategory.REPORT_GENERATION,
                description=f"Viewed Master Grid data for academic year {request.academic_year}",
                request=http_request,
                metadata={"report_type": "master_grid_view", "academic_year": request.academic_year}
            )
            
            return success_response(
                message="Master Grid data retrieved successfully",
                data=result,
                tenant_id=int(tenant_id),
                department_ids=final_department_id
            )
        else:
            # Download mode: Generate Excel file
            result = service.generate_master_grid(
                tenant_id=int(tenant_id),
                department_id=final_department_id,
                user_id=int(user_id) if user_id else None,
                academic_year=request.academic_year,
                include_fairness=request.include_fairness or False,
                include_violations=request.include_violations or False,
                generated_by_name=generated_by_name,
                rotation_code=request.rotation_code,
            )
            
            # Audit log
            log_audit_event(
                db=db,
                user_context=user_context,
                resource_type="report",
                resource_id=result.get("report_id"),
                action_type=ActionType.CREATE,
                action_category=ActionCategory.REPORT_GENERATION,
                description=f"Generated Master Grid report for academic year {request.academic_year}",
                request=http_request,
                metadata={"report_type": "master_grid_download", "academic_year": request.academic_year}
            )
            
            # Immediately return the generated file for direct download
            return FileResponse(
                path=result.get("file_path"),
                filename=result.get("file_name"),
                media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                headers={"X-Report-ID": str(result.get("report_id"))}
            )
    except HTTPException:
        raise
    except Exception as e:
        # Audit log failure
        log_audit_event(
            db=db,
            user_context=user_context,
            resource_type="report",
            resource_id=None,
            action_type=ActionType.CREATE if action_type == "download" else ActionType.VIEW,
            action_category=ActionCategory.REPORT_GENERATION,
            description=f"Failed to {'generate' if action_type == 'download' else 'view'} Master Grid: {str(e)}",
            request=http_request,
            success=False,
            error_message=str(e),
            metadata={"report_type": "master_grid", "academic_year": request.academic_year, "action_type": action_type}
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to {'generate' if action_type == 'download' else 'view'} Master Grid: {str(e)}"
        )


# =====================================================
# Compliance Report
# =====================================================

@router.post("/compliance")
def generate_compliance_report(
    request: ComplianceReportRequest,
    http_request: Request,
    department_id: Optional[int] = Query(None, description="Department ID (optional, defaults to user's primary department)"),
    page: Optional[int] = Query(1, ge=1, description="Page number (default: 1, only applies to view mode)"),
    page_size: Optional[int] = Query(50, ge=1, le=100, description="Items per page (default: 50, max: 100, only applies to view mode)"),
    db: Session = Depends(get_db),
    user_context: UserContext = Depends(extract_user_context_from_jwt),
    rbac_context: RBACContext = Depends(require_report_role)
):
    """
    Generate Compliance report (PDF) or view Compliance data (JSON).
    
    Permissions: PROGRAM_DIRECTOR, DEPARTMENT_ADMIN, RESIDENT, PLATFORM_ADMIN, TENANT_ADMIN
    
    Request body:
    - academic_year: str (e.g., "2025-2026")
    - action_type: str (optional, "view" or "download", default: "download")
    
    Query parameters:
    - department_id: Department ID (optional, defaults to user's primary department from UserAccessControl)
    - page: int (optional, default: 1, min: 1, only applies to view mode)
    - page_size: int (optional, default: 50, min: 1, max: 100, only applies to view mode)
    
    Modes:
    - action_type="view": Returns JSON data with pagination (if page/page_size provided)
    - action_type="download": Generates PDF file and returns for immediate download (no pagination)
    """
    tenant_id = user_context.tenant_id
    user_id = user_context.user_id
    
    if not tenant_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Missing tenant_id in user context. Please ensure your JWT token includes tenant_id."
        )
    
    # Validate action_type
    action_type = (request.action_type or "download").lower()
    if action_type not in ["view", "download"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid action_type. Must be 'view' or 'download'."
        )
    
    # Get department_id with fallback logic - mandatory for Compliance Report
    try:
        final_department_id = get_department_id(db, user_context, department_id)
    except HTTPException:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Department ID is required for Compliance Report. Provide it as a query parameter (?department_id=1) or ensure your user has a primary department assigned in UserAccessControl."
        )
    
    try:
        service = ReportService(db)
        
        # Get user name for PDF header
        generated_by_name = user_context.username or "System"
        if user_id:
            user = db.query(User).filter(User.id == user_id).first()
            if user:
                generated_by_name = f"{user.first_name} {user.last_name}".strip() or user.username
        
        if action_type == "view":
            # View mode: Return JSON data without generating file
            # Apply pagination only for view mode (from query parameters)
            result = service.get_compliance_data(
                tenant_id=int(tenant_id),
                department_id=final_department_id,
                academic_year=request.academic_year,
                page=page,
                page_size=page_size
            )
            
            # Audit log
            log_audit_event(
                db=db,
                user_context=user_context,
                resource_type="report",
                resource_id=None,
                action_type=ActionType.VIEW,
                action_category=ActionCategory.REPORT_GENERATION,
                description=f"Viewed Compliance data for academic year {request.academic_year}",
                request=http_request,
                metadata={"report_type": "compliance_view", "academic_year": request.academic_year}
            )
            
            return success_response(
                message="Compliance data retrieved successfully",
                data=result,
                tenant_id=int(tenant_id),
                department_ids=final_department_id
            )
        else:
            # Download mode: Generate PDF file
            result = service.generate_compliance_report(
                tenant_id=int(tenant_id),
                department_id=final_department_id,
                user_id=int(user_id) if user_id else None,
                academic_year=request.academic_year,
                generated_by_name=generated_by_name
            )
            
            # Audit log
            log_audit_event(
                db=db,
                user_context=user_context,
                resource_type="report",
                resource_id=result.get("report_id"),
                action_type=ActionType.CREATE,
                action_category=ActionCategory.REPORT_GENERATION,
                description=f"Generated Compliance report for academic year {request.academic_year}",
                request=http_request,
                metadata={"report_type": "compliance_download", "academic_year": request.academic_year}
            )
            
            # Return file for immediate download
            return FileResponse(
                path=result["file_path"],
                filename=result["file_name"],
                media_type="application/pdf",
                headers={"X-Report-ID": str(result["report_id"])}
            )
    except HTTPException:
        raise
    except Exception as e:
        # Audit log failure
        log_audit_event(
            db=db,
            user_context=user_context,
            resource_type="report",
            resource_id=None,
            action_type=ActionType.CREATE if action_type == "download" else ActionType.VIEW,
            action_category=ActionCategory.REPORT_GENERATION,
            description=f"Failed to {'generate' if action_type == 'download' else 'view'} Compliance report: {str(e)}",
            request=http_request,
            success=False,
            error_message=str(e),
            metadata={"report_type": "compliance", "academic_year": request.academic_year, "action_type": action_type}
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to {'generate' if action_type == 'download' else 'view'} Compliance report: {str(e)}"
        )


# =====================================================
# Resident Summary Report
# =====================================================

@router.post("/resident-summary/{resident_id}")
def generate_resident_summary(
    resident_id: int,
    request: ResidentSummaryRequest,
    http_request: Request,
    department_id: Optional[int] = Query(None, description="Department ID (optional, defaults to user's primary department)"),
    page: Optional[int] = Query(1, ge=1, description="Page number (default: 1, only applies to view mode for list sections)"),
    page_size: Optional[int] = Query(50, ge=1, le=100, description="Items per page (default: 50, max: 100, only applies to view mode for list sections)"),
    db: Session = Depends(get_db),
    user_context: UserContext = Depends(extract_user_context_from_jwt),
    rbac_context: RBACContext = Depends(require_report_role)
):
    """
    Generate Resident Summary report (PDF) or view Resident Summary data (JSON).
    
    Permissions: PROGRAM_DIRECTOR, DEPARTMENT_ADMIN, RESIDENT, PLATFORM_ADMIN, TENANT_ADMIN
    
    Path parameters:
    - resident_id: int
    
    Request body:
    - academic_year: str (required)
    - action_type: str (optional, "view" or "download", default: "download")
    
    Query parameters:
    - department_id: Department ID (optional, defaults to user's primary department from UserAccessControl)
    - page: int (optional, default: 1, min: 1, only applies to view mode for list sections)
    - page_size: int (optional, default: 50, min: 1, max: 100, only applies to view mode for list sections)
    
    Modes:
    - action_type="view": Returns structured JSON data with pagination (if page/page_size provided)
    - action_type="download": Generates PDF file and returns for immediate download (no pagination)
    """
    tenant_id = user_context.tenant_id
    user_id = user_context.user_id
    
    if not tenant_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Missing tenant_id in user context. Please ensure your JWT token includes tenant_id."
        )
    
    # Validate action_type
    action_type = (request.action_type or "download").lower()
    if action_type not in ["view", "download"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid action_type. Must be 'view' or 'download'."
        )
    
    # Get department_id with fallback logic
    try:
        final_department_id = get_department_id(db, user_context, department_id)
    except HTTPException:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Department ID is required. Provide it as a query parameter (?department_id=1) or ensure your user has a primary department assigned in UserAccessControl."
        )
    
    try:
        service = ReportService(db)
        
        # Get user name for PDF header
        generated_by_name = user_context.username or "System"
        if user_id:
            user = db.query(User).filter(User.id == user_id).first()
            if user:
                generated_by_name = f"{user.first_name} {user.last_name}".strip() or user.username
        
        if action_type == "view":
            # View mode: Return JSON data without generating file
            # Apply pagination only for view mode (from query parameters)
            result = service.get_resident_summary_data(
                tenant_id=int(tenant_id),
                department_id=final_department_id,
                resident_id=resident_id,
                academic_year=request.academic_year,
                page=page,
                page_size=page_size
            )
            
            # Audit log
            log_audit_event(
                db=db,
                user_context=user_context,
                resource_type="report",
                resource_id=None,
                action_type=ActionType.VIEW,
                action_category=ActionCategory.REPORT_GENERATION,
                description=f"Viewed Resident Summary data for resident {resident_id}",
                request=http_request,
                metadata={"report_type": "resident_summary_view", "resident_id": resident_id, "academic_year": request.academic_year}
            )
            
            return success_response(
                message="Resident Summary data retrieved successfully",
                data=result,
                tenant_id=int(tenant_id),
                department_ids=final_department_id
            )
        else:
            # Download mode: Generate PDF file
            result = service.generate_resident_summary(
                tenant_id=int(tenant_id),
                department_id=final_department_id,
                user_id=int(user_id) if user_id else None,
                resident_id=resident_id,
                academic_year=request.academic_year,
                generated_by_name=generated_by_name
            )
            
            # Audit log
            log_audit_event(
                db=db,
                user_context=user_context,
                resource_type="report",
                resource_id=result.get("report_id"),
                action_type=ActionType.CREATE,
                action_category=ActionCategory.REPORT_GENERATION,
                description=f"Generated Resident Summary report for resident {resident_id}",
                request=http_request,
                metadata={"report_type": "resident_summary_download", "resident_id": resident_id, "academic_year": request.academic_year}
            )
            
            # Return file for immediate download
            return FileResponse(
                path=result["file_path"],
                filename=result["file_name"],
                media_type="application/pdf",
                headers={"X-Report-ID": str(result["report_id"])}
            )
    except HTTPException:
        raise
    except Exception as e:
        # Audit log failure
        log_audit_event(
            db=db,
            user_context=user_context,
            resource_type="report",
            resource_id=None,
            action_type=ActionType.CREATE if action_type == "download" else ActionType.VIEW,
            action_category=ActionCategory.REPORT_GENERATION,
            description=f"Failed to {'generate' if action_type == 'download' else 'view'} Resident Summary: {str(e)}",
            request=http_request,
            success=False,
            error_message=str(e),
            metadata={"report_type": "resident_summary", "resident_id": resident_id, "action_type": action_type}
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to {'generate' if action_type == 'download' else 'view'} Resident Summary: {str(e)}"
        )


# =====================================================
# Rotation Coverage Report
# =====================================================

@router.post("/rotation-coverage")
def generate_rotation_coverage(
    request: RotationCoverageReportRequest,
    http_request: Request,
    department_id: Optional[int] = Query(None, description="Department ID (optional, defaults to user's primary department)"),
    page: Optional[int] = Query(1, ge=1, description="Page number (default: 1, only applies to view mode)"),
    page_size: Optional[int] = Query(50, ge=1, le=100, description="Items per page (default: 50, max: 100, only applies to view mode)"),
    db: Session = Depends(get_db),
    user_context: UserContext = Depends(extract_user_context_from_jwt),
    rbac_context: RBACContext = Depends(require_report_role)
):
    """
    Generate Rotation Coverage report (XLSX) or view Rotation Coverage data (JSON).
    
    Permissions: PROGRAM_DIRECTOR, DEPARTMENT_ADMIN, RESIDENT, PLATFORM_ADMIN, TENANT_ADMIN
    
    Request body:
    - academic_year: str (e.g., "2025-2026")
    - include_capacity: bool (optional, default: true, include capacity information)
    - action_type: str (optional, "view" or "download", default: "download")
    
    Query parameters:
    - department_id: Department ID (optional, defaults to user's primary department from UserAccessControl)
    - page: int (optional, default: 1, min: 1, only applies to view mode)
    - page_size: int (optional, default: 50, min: 1, max: 100, only applies to view mode)
    
    Modes:
    - action_type="view": Returns JSON data with pagination (if page/page_size provided) - includes all rotations for the department
    - action_type="download": Generates Excel file and returns for immediate download (no pagination) - includes all rotations for the department
    """
    tenant_id = user_context.tenant_id
    user_id = user_context.user_id
    
    if not tenant_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Missing tenant_id in user context. Please ensure your JWT token includes tenant_id."
        )
    
    # Validate action_type
    action_type = (request.action_type or "download").lower()
    if action_type not in ["view", "download"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid action_type. Must be 'view' or 'download'."
        )
    
    # Get department_id with fallback logic
    try:
        final_department_id = get_department_id(db, user_context, department_id)
    except HTTPException:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Department ID is required for Rotation Coverage Report. Provide it as a query parameter (?department_id=1) or ensure your user has a primary department assigned in UserAccessControl."
        )
    
    try:
        service = ReportService(db)
        
        # Get user name for report header
        generated_by_name = user_context.username or "System"
        if user_id:
            user = db.query(User).filter(User.id == user_id).first()
            if user:
                generated_by_name = f"{user.first_name} {user.last_name}".strip() or user.username
        
        if action_type == "view":
            # View mode: Return JSON data without generating file
            result = service.get_rotation_coverage_data(
                tenant_id=int(tenant_id),
                department_id=final_department_id,
                academic_year=request.academic_year,
                include_capacity=request.include_capacity or True,
                page=page,
                page_size=page_size
            )
            
            # Audit log
            log_audit_event(
                db=db,
                user_context=user_context,
                resource_type="report",
                resource_id=None,
                action_type=ActionType.VIEW,
                action_category=ActionCategory.REPORT_GENERATION,
                description=f"Viewed Rotation Coverage data for academic year {request.academic_year}",
                request=http_request,
                metadata={"report_type": "rotation_coverage_view", "academic_year": request.academic_year}
            )
            
            return success_response(
                message="Rotation Coverage data retrieved successfully",
                data=result,
                tenant_id=int(tenant_id),
                department_ids=final_department_id
            )
        else:
            # Download mode: Generate Excel file
            result = service.generate_rotation_coverage(
                tenant_id=int(tenant_id),
                department_id=final_department_id,
                user_id=int(user_id) if user_id else None,
                academic_year=request.academic_year,
                include_capacity=request.include_capacity or True,
                generated_by_name=generated_by_name
            )
            
            # Audit log
            log_audit_event(
                db=db,
                user_context=user_context,
                resource_type="report",
                resource_id=result.get("report_id"),
                action_type=ActionType.CREATE,
                action_category=ActionCategory.REPORT_GENERATION,
                description=f"Generated Rotation Coverage report for academic year {request.academic_year}",
                request=http_request,
                metadata={"report_type": "rotation_coverage_download", "academic_year": request.academic_year}
            )
            
            # Immediately return the generated file for direct download
            return FileResponse(
                path=result.get("file_path"),
                filename=result.get("file_name"),
                media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                headers={"X-Report-ID": str(result.get("report_id"))}
            )
    except HTTPException:
        raise
    except Exception as e:
        # Audit log failure
        log_audit_event(
            db=db,
            user_context=user_context,
            resource_type="report",
            resource_id=None,
            action_type=ActionType.CREATE if action_type == "download" else ActionType.VIEW,
            action_category=ActionCategory.REPORT_GENERATION,
            description=f"Failed to {'generate' if action_type == 'download' else 'view'} Rotation Coverage: {str(e)}",
            request=http_request,
            success=False,
            error_message=str(e),
            metadata={"report_type": "rotation_coverage", "academic_year": request.academic_year, "action_type": action_type}
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to {'generate' if action_type == 'download' else 'view'} Rotation Coverage: {str(e)}"
        )


# =====================================================
# Schedule Report
# =====================================================

@router.post("/schedule")
def generate_schedule_report(
    request: ScheduleReportRequest,
    http_request: Request,
    department_id: Optional[int] = Query(None, description="Department ID (optional, defaults to user's primary department)"),
    page: Optional[int] = Query(1, ge=1, description="Page number (default: 1, only applies to view mode)"),
    page_size: Optional[int] = Query(50, ge=1, le=100, description="Items per page (default: 50, max: 100, only applies to view mode)"),
    db: Session = Depends(get_db),
    user_context: UserContext = Depends(extract_user_context_from_jwt),
    rbac_context: RBACContext = Depends(require_report_role)
):
    """
    Generate Schedule report (XLSX) or view Schedule data (JSON).
    
    Permissions: PROGRAM_DIRECTOR, DEPARTMENT_ADMIN, RESIDENT, PLATFORM_ADMIN, TENANT_ADMIN
    
    Request body:
    - schedule_run_id: int (optional, uses latest published if not provided)
    - academic_year: str (optional, used if schedule_run_id not provided)
    - include_violations: bool (optional, default: false, include violations in report)
    - include_fairness: bool (optional, default: false, include fairness metrics)
    - action_type: str (optional, "view" or "download", default: "download")
    
    Query parameters:
    - department_id: Department ID (optional, defaults to user's primary department from UserAccessControl)
    - page: int (optional, default: 1, min: 1, only applies to view mode)
    - page_size: int (optional, default: 50, min: 1, max: 100, only applies to view mode)
    
    Modes:
    - action_type="view": Returns JSON data with pagination (if page/page_size provided)
    - action_type="download": Generates Excel file and returns for immediate download (no pagination)
    """
    tenant_id = user_context.tenant_id
    user_id = user_context.user_id
    
    if not tenant_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Missing tenant_id in user context. Please ensure your JWT token includes tenant_id."
        )
    
    # Validate action_type
    action_type = (request.action_type or "download").lower()
    if action_type not in ["view", "download"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid action_type. Must be 'view' or 'download'."
        )
    
    # Get department_id with fallback logic
    try:
        final_department_id = get_department_id(db, user_context, department_id)
    except HTTPException:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Department ID is required for Schedule Report. Provide it as a query parameter (?department_id=1) or ensure your user has a primary department assigned in UserAccessControl."
        )
    
    try:
        service = ReportService(db)
        
        # Get user name for report header
        generated_by_name = user_context.username or "System"
        if user_id:
            user = db.query(User).filter(User.id == user_id).first()
            if user:
                generated_by_name = f"{user.first_name} {user.last_name}".strip() or user.username
        
        if action_type == "view":
            # View mode: Return JSON data without generating file
            result = service.get_schedule_data(
                tenant_id=int(tenant_id),
                department_id=final_department_id,
                schedule_run_id=request.schedule_run_id,
                academic_year=request.academic_year,
                include_violations=request.include_violations or False,
                include_fairness=request.include_fairness or False,
                page=page,
                page_size=page_size
            )
            
            # Audit log
            log_audit_event(
                db=db,
                user_context=user_context,
                resource_type="report",
                resource_id=None,
                action_type=ActionType.VIEW,
                action_category=ActionCategory.REPORT_GENERATION,
                description=f"Viewed Schedule data for schedule_run_id {request.schedule_run_id or 'latest'}",
                request=http_request,
                metadata={"report_type": "schedule_view", "schedule_run_id": request.schedule_run_id, "academic_year": request.academic_year}
            )
            
            return success_response(
                message="Schedule data retrieved successfully",
                data=result,
                tenant_id=int(tenant_id),
                department_ids=final_department_id
            )
        else:
            # Download mode: Generate Excel file
            result = service.generate_schedule_report(
                tenant_id=int(tenant_id),
                department_id=final_department_id,
                user_id=int(user_id) if user_id else None,
                schedule_run_id=request.schedule_run_id,
                academic_year=request.academic_year,
                include_violations=request.include_violations or False,
                include_fairness=request.include_fairness or False,
                generated_by_name=generated_by_name
            )
            
            # Audit log
            log_audit_event(
                db=db,
                user_context=user_context,
                resource_type="report",
                resource_id=result.get("report_id"),
                action_type=ActionType.CREATE,
                action_category=ActionCategory.REPORT_GENERATION,
                description=f"Generated Schedule report for schedule_run_id {request.schedule_run_id or 'latest'}",
                request=http_request,
                metadata={"report_type": "schedule_download", "schedule_run_id": request.schedule_run_id, "academic_year": request.academic_year}
            )
            
            # Immediately return the generated file for direct download
            return FileResponse(
                path=result.get("file_path"),
                filename=result.get("file_name"),
                media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                headers={"X-Report-ID": str(result.get("report_id"))}
            )
    except HTTPException:
        raise
    except Exception as e:
        # Audit log failure
        log_audit_event(
            db=db,
            user_context=user_context,
            resource_type="report",
            resource_id=None,
            action_type=ActionType.CREATE if action_type == "download" else ActionType.VIEW,
            action_category=ActionCategory.REPORT_GENERATION,
            description=f"Failed to {'generate' if action_type == 'download' else 'view'} Schedule report: {str(e)}",
            request=http_request,
            success=False,
            error_message=str(e),
            metadata={"report_type": "schedule", "schedule_run_id": request.schedule_run_id, "action_type": action_type}
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to {'generate' if action_type == 'download' else 'view'} Schedule report: {str(e)}"
        )


# =====================================================
# Custom Report
# =====================================================

@router.post("/custom")
def generate_custom_report(
    request: CustomReportRequest,
    http_request: Request,
    department_id: Optional[int] = Query(None, description="Department ID (optional, defaults to user's primary department)"),
    page: Optional[int] = Query(1, ge=1, description="Page number (default: 1, only applies to view mode)"),
    page_size: Optional[int] = Query(50, ge=1, le=100, description="Items per page (default: 50, max: 100, only applies to view mode)"),
    db: Session = Depends(get_db),
    user_context: UserContext = Depends(extract_user_context_from_jwt),
    rbac_context: RBACContext = Depends(require_report_role)
):
    """
    Generate Custom analytics report (XLSX) or view data (JSON).
    
    Permissions: PROGRAM_DIRECTOR, DEPARTMENT_ADMIN, RESIDENT, PLATFORM_ADMIN, TENANT_ADMIN
    
    Request body:
    - academic_year: str (required, e.g., "2025-2026")
    - report_type: str (required, one of: "callouts", "overworked", "underworked", "compensation", "understaffed")
    - time_period: str (optional, one of: "today", "weekly", "monthly", "yearly", default: "weekly")
    - filters: Dict (optional, e.g., {"pgy_levels": [1,2], "cohorts": ["A","B"]})
    - action_type: str (optional, "view" or "download", default: "download")
    
    Report Types:
    - callouts: Callout/absence tracking - who declined shifts
    - overworked: Residents exceeding target hours/blocks
    - underworked: Residents below target hours/blocks  
    - compensation: Workload balance and compensation tracking
    - understaffed: Departments/rotations with staffing gaps
    
    Query parameters:
    - department_id: Department ID (optional, defaults to user's primary department)
    - page: int (optional, default: 1, only applies to view mode)
    - page_size: int (optional, default: 50, max: 100, only applies to view mode)
    
    Modes:
    - action_type="view": Returns JSON data with pagination
    - action_type="download": Generates Excel file and returns for immediate download
    """
    tenant_id = user_context.tenant_id
    user_id = user_context.user_id
    
    if not tenant_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Missing tenant_id in user context. Please ensure your JWT token includes tenant_id."
        )
    
    # Validate action_type
    action_type = (request.action_type or "download").lower()
    if action_type not in ["view", "download"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid action_type. Must be 'view' or 'download'."
        )
    
    # Get department_id with fallback logic
    try:
        final_department_id = get_department_id(db, user_context, department_id)
    except HTTPException:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Department ID is required for Custom Report. Provide it as a query parameter (?department_id=1) or ensure your user has a primary department assigned in UserAccessControl."
        )
    
    try:
        service = ReportService(db)
        
        # Get user name for report header
        generated_by_name = user_context.username or "System"
        if user_id:
            user = db.query(User).filter(User.id == user_id).first()
            if user:
                generated_by_name = f"{user.first_name} {user.last_name}".strip() or user.username
        
        # Build report_config from new schema
        report_config = {
            "report_type": request.report_type,
            "time_period": request.time_period,
            "filters": request.filters or {},
            "output_format": "excel"
        }
        
        if action_type == "view":
            # View mode: Return JSON data without generating file
            result = service.get_custom_report_data(
                tenant_id=int(tenant_id),
                department_id=final_department_id,
                academic_year=request.academic_year,
                report_config=report_config,
                page=page,
                page_size=page_size
            )
            
            # Audit log
            log_audit_event(
                db=db,
                user_context=user_context,
                resource_type="report",
                resource_id=None,
                action_type=ActionType.VIEW,
                action_category=ActionCategory.REPORT_GENERATION,
                description=f"Viewed Custom report data for academic year {request.academic_year}",
                request=http_request,
                metadata={"report_type": request.report_type, "academic_year": request.academic_year, "time_period": request.time_period}
            )
            
            return success_response(
                message="Custom report data retrieved successfully",
                data=result,
                tenant_id=int(tenant_id),
                department_ids=final_department_id
            )
        else:
            # Download mode: Generate Excel file
            result = service.generate_custom_report(
                tenant_id=int(tenant_id),
                department_id=final_department_id,
                user_id=int(user_id) if user_id else None,
                academic_year=request.academic_year,
                report_config=report_config,
                generated_by_name=generated_by_name
            )
            
            # Media type for Excel
            file_format = "xlsx"
            media_type = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" if file_format == "xlsx" else "application/pdf"
            
            # Audit log
            log_audit_event(
                db=db,
                user_context=user_context,
                resource_type="report",
                resource_id=result.get("report_id"),
                action_type=ActionType.CREATE,
                action_category=ActionCategory.REPORT_GENERATION,
                description=f"Generated Custom report ({request.report_type}) for academic year {request.academic_year}",
                request=http_request,
                metadata={"report_type": request.report_type, "academic_year": request.academic_year, "file_format": file_format}
            )
            
            # Immediately return the generated file for direct download
            return FileResponse(
                path=result.get("file_path"),
                filename=result.get("file_name"),
                media_type=media_type,
                headers={"X-Report-ID": str(result.get("report_id"))}
            )
    except HTTPException:
        raise
    except Exception as e:
        # Audit log failure
        log_audit_event(
            db=db,
            user_context=user_context,
            resource_type="report",
            resource_id=None,
            action_type=ActionType.CREATE if action_type == "download" else ActionType.VIEW,
            action_category=ActionCategory.REPORT_GENERATION,
            description=f"Failed to {'generate' if action_type == 'download' else 'view'} Custom report: {str(e)}",
            request=http_request,
            success=False,
            error_message=str(e),
            metadata={"report_type": "custom", "academic_year": request.academic_year, "action_type": action_type}
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to {'generate' if action_type == 'download' else 'view'} Custom report: {str(e)}"
        )


# =====================================================
# Hospital-Wide Report
# =====================================================

@router.post("/hospital-wide")
def generate_hospital_wide_report(
    request: HospitalWideReportRequest,
    http_request: Request,
    page: Optional[int] = Query(1, ge=1, description="Page number (default: 1, only applies to view mode)"),
    page_size: Optional[int] = Query(50, ge=1, le=100, description="Items per page (default: 50, max: 100, only applies to view mode)"),
    db: Session = Depends(get_db),
    user_context: UserContext = Depends(extract_user_context_from_jwt),
    rbac_context: RBACContext = Depends(require_report_role)
):
    """
    Generate Hospital-Wide report (XLSX) or view Hospital-Wide data (JSON).
    
    Permissions: PROGRAM_DIRECTOR, DEPARTMENT_ADMIN, RESIDENT, PLATFORM_ADMIN, TENANT_ADMIN
    
    Request body:
    - academic_year: str (e.g., "2025-2026")
    - include_all_departments: bool (optional, default: true, include all departments if user has access)
    - department_ids: List[int] (optional, specific department IDs to include)
    - action_type: str (optional, "view" or "download", default: "download")
    
    Query parameters:
    - page: int (optional, default: 1, min: 1, only applies to view mode)
    - page_size: int (optional, default: 50, min: 1, max: 100, only applies to view mode)
    
    Note: Hospital-wide reports don't require department_id as they aggregate across departments.
    
    Modes:
    - action_type="view": Returns JSON data with pagination (if page/page_size provided)
    - action_type="download": Generates Excel file and returns for immediate download (no pagination)
    """
    tenant_id = user_context.tenant_id
    user_id = user_context.user_id
    
    if not tenant_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Missing tenant_id in user context. Please ensure your JWT token includes tenant_id."
        )
    
    # Validate action_type
    action_type = (request.action_type or "download").lower()
    if action_type not in ["view", "download"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid action_type. Must be 'view' or 'download'."
        )
    
    try:
        service = ReportService(db)
        
        # Get user name for report header
        generated_by_name = user_context.username or "System"
        if user_id:
            user = db.query(User).filter(User.id == user_id).first()
            if user:
                generated_by_name = f"{user.first_name} {user.last_name}".strip() or user.username
        
        if action_type == "view":
            # View mode: Return JSON data without generating file
            result = service.get_hospital_wide_data(
                tenant_id=int(tenant_id),
                academic_year=request.academic_year,
                include_all_departments=request.include_all_departments or True,
                department_ids=request.department_ids,
                page=page,
                page_size=page_size
            )
            
            # Audit log
            log_audit_event(
                db=db,
                user_context=user_context,
                resource_type="report",
                resource_id=None,
                action_type=ActionType.VIEW,
                action_category=ActionCategory.REPORT_GENERATION,
                description=f"Viewed Hospital-Wide data for academic year {request.academic_year}",
                request=http_request,
                metadata={"report_type": "hospital_wide_view", "academic_year": request.academic_year}
            )
            
            return success_response(
                message="Hospital-Wide data retrieved successfully",
                data=result,
                tenant_id=int(tenant_id),
                department_ids=None  # Hospital-wide reports don't have a specific department
            )
        else:
            # Download mode: Generate Excel file
            result = service.generate_hospital_wide(
                tenant_id=int(tenant_id),
                user_id=int(user_id) if user_id else None,
                academic_year=request.academic_year,
                include_all_departments=request.include_all_departments or True,
                department_ids=request.department_ids,
                generated_by_name=generated_by_name
            )
            
            # Audit log
            log_audit_event(
                db=db,
                user_context=user_context,
                resource_type="report",
                resource_id=result.get("report_id"),
                action_type=ActionType.CREATE,
                action_category=ActionCategory.REPORT_GENERATION,
                description=f"Generated Hospital-Wide report for academic year {request.academic_year}",
                request=http_request,
                metadata={"report_type": "hospital_wide_download", "academic_year": request.academic_year}
            )
            
            # Immediately return the generated file for direct download
            return FileResponse(
                path=result.get("file_path"),
                filename=result.get("file_name"),
                media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                headers={"X-Report-ID": str(result.get("report_id"))}
            )
    except HTTPException:
        raise
    except Exception as e:
        # Audit log failure
        log_audit_event(
            db=db,
            user_context=user_context,
            resource_type="report",
            resource_id=None,
            action_type=ActionType.CREATE if action_type == "download" else ActionType.VIEW,
            action_category=ActionCategory.REPORT_GENERATION,
            description=f"Failed to {'generate' if action_type == 'download' else 'view'} Hospital-Wide report: {str(e)}",
            request=http_request,
            success=False,
            error_message=str(e),
            metadata={"report_type": "hospital_wide", "academic_year": request.academic_year, "action_type": action_type}
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to {'generate' if action_type == 'download' else 'view'} Hospital-Wide report: {str(e)}"
        )


# =====================================================
# Rotation Report
# =====================================================

@router.post("/rotation")
def generate_rotation_report(
    request: RotationReportRequest,
    http_request: Request,
    department_id: Optional[int] = Query(None, description="Department ID (optional, defaults to user's primary department)"),
    page: Optional[int] = Query(1, ge=1, description="Page number (default: 1, only applies to view mode)"),
    page_size: Optional[int] = Query(50, ge=1, le=100, description="Items per page (default: 50, max: 100, only applies to view mode)"),
    db: Session = Depends(get_db),
    user_context: UserContext = Depends(extract_user_context_from_jwt),
    rbac_context: RBACContext = Depends(require_report_role)
):
    """
    Generate Rotation Report (XLSX) or view Rotation Report data (JSON).
    
    Permissions: PROGRAM_DIRECTOR, DEPARTMENT_ADMIN, RESIDENT, PLATFORM_ADMIN, TENANT_ADMIN
    
    Request body:
    - academic_year: str (required, e.g., "2025-2026")
    - rotation_code: str (optional, e.g., "GMF", "CLINIC", "TELE"). If not provided, shows all rotations.
    - block_number: int (optional, specific block number to filter)
    - schedule_run_id: int (optional, uses latest published if not provided)
    - action_type: str (optional, "view" or "download", default: "download")
    
    Query parameters:
    - department_id: Department ID (optional, defaults to user's primary department from UserAccessControl)
    - page: int (optional, default: 1, min: 1, only applies to view mode)
    - page_size: int (optional, default: 50, min: 1, max: 100, only applies to view mode)
    
    Modes:
    - action_type="view": Returns JSON data with pagination (if page/page_size provided) - shows all residents assigned to the rotation(s)
    - action_type="download": Generates Excel file and returns for immediate download (no pagination) - shows all residents assigned to the rotation(s)
    
    Note: If rotation_code is not provided, the report will include all rotations with rotation code and name columns.
    """
    tenant_id = user_context.tenant_id
    user_id = user_context.user_id
    
    if not tenant_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Missing tenant_id in user context. Please ensure your JWT token includes tenant_id."
        )
    
    # Validate action_type
    action_type = (request.action_type or "download").lower()
    if action_type not in ["view", "download"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid action_type. Must be 'view' or 'download'."
        )
    
    # Fallback: If department_id query parameter wasn't parsed, try reading from request directly
    if department_id is None:
        dept_id_str = http_request.query_params.get("department_id")
        if dept_id_str:
            try:
                department_id = int(dept_id_str)
            except (ValueError, TypeError):
                pass
    
    # Get department_id with fallback logic
    try:
        final_department_id = get_department_id(db, user_context, department_id)
    except HTTPException:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Department ID is required for Rotation Report. Provide it as a query parameter (?department_id=1) or ensure your user has a primary department assigned in UserAccessControl."
        )
    
    try:
        service = ReportService(db)
        
        # Get user name for report header
        generated_by_name = user_context.username or "System"
        if user_id:
            user = db.query(User).filter(User.id == user_id).first()
            if user:
                generated_by_name = f"{user.first_name} {user.last_name}".strip() or user.username
        
        if action_type == "view":
            # View mode: Return JSON data without generating file
            result = service.get_rotation_report_data(
                tenant_id=int(tenant_id),
                department_id=final_department_id,
                academic_year=request.academic_year,
                rotation_code=request.rotation_code,
                block_number=request.block_number,
                schedule_run_id=request.schedule_run_id,
                page=page,
                page_size=page_size
            )
            
            # Audit log
            rotation_desc = request.rotation_code if request.rotation_code else "All Rotations"
            log_audit_event(
                db=db,
                user_context=user_context,
                resource_type="report",
                resource_id=None,
                action_type=ActionType.VIEW,
                action_category=ActionCategory.REPORT_GENERATION,
                description=f"Viewed Rotation Report for {rotation_desc} (academic year {request.academic_year})",
                request=http_request,
                metadata={"report_type": "rotation_view", "rotation_code": request.rotation_code, "academic_year": request.academic_year, "block_number": request.block_number}
            )
            
            return success_response(
                message=f"Rotation Report data for {rotation_desc} retrieved successfully",
                data=result,
                tenant_id=int(tenant_id),
                department_ids=final_department_id
            )
        else:
            # Download mode: Generate Excel file
            result = service.generate_rotation_report(
                tenant_id=int(tenant_id),
                department_id=final_department_id,
                user_id=int(user_id) if user_id else None,
                academic_year=request.academic_year,
                rotation_code=request.rotation_code,
                block_number=request.block_number,
                schedule_run_id=request.schedule_run_id,
                generated_by_name=generated_by_name
            )
            
            # Audit log
            rotation_desc = request.rotation_code if request.rotation_code else "All Rotations"
            log_audit_event(
                db=db,
                user_context=user_context,
                resource_type="report",
                resource_id=result.get("report_id"),
                action_type=ActionType.CREATE,
                action_category=ActionCategory.REPORT_GENERATION,
                description=f"Generated Rotation Report for {rotation_desc} (academic year {request.academic_year})",
                request=http_request,
                metadata={"report_type": "rotation_download", "rotation_code": request.rotation_code, "academic_year": request.academic_year, "block_number": request.block_number}
            )
            
            # Immediately return the generated file for direct download
            return FileResponse(
                path=result.get("file_path"),
                filename=result.get("file_name"),
                media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                headers={"X-Report-ID": str(result.get("report_id"))}
            )
    except HTTPException:
        raise
    except Exception as e:
        # Audit log failure
        log_audit_event(
            db=db,
            user_context=user_context,
            resource_type="report",
            resource_id=None,
            action_type=ActionType.CREATE if action_type == "download" else ActionType.VIEW,
            action_category=ActionCategory.REPORT_GENERATION,
            description=f"Failed to {'generate' if action_type == 'download' else 'view'} Rotation Report: {str(e)}",
            request=http_request,
            success=False,
            error_message=str(e),
            metadata={"report_type": "rotation", "rotation_code": request.rotation_code, "academic_year": request.academic_year, "action_type": action_type}
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to {'generate' if action_type == 'download' else 'view'} Rotation Report: {str(e)}"
        )

