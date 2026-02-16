"""
FastAPI routes for Audit Log Service
"""
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query, Path, Request, Response
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
import csv
import json
from io import StringIO
from datetime import datetime

from config.database import get_db
from rbac.middleware.dependencies import (
    extract_user_context_from_jwt,
    require_permission,
    get_rbac_context
)
from rbac.schema import UserContext, RBACContext
from rbac.core.role_hierarchy import RoleHierarchy
from audit_service.service import AuditLogService
from audit_service.schemas import (
    AuditLogCreate,
    AuditLogResponse,
    AuditLogListResponse,
    AuditLogFilterParams,
    AuditLogExportRequest
)
from shared.response import SuccessResponse


router = APIRouter(prefix="/api/v1/audit", tags=["Audit Log"])


def get_audit_service(db: Session = Depends(get_db)) -> AuditLogService:
    """Dependency to get audit log service"""
    return AuditLogService(db)


def check_audit_write_permission(
    user_context: UserContext = Depends(extract_user_context_from_jwt),
    db: Session = Depends(get_db)
) -> UserContext:
    """
    Check if user has audit:write permission or is a service token.
    Used for POST /audit/logs endpoint.
    """
    from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
    from fastapi import Header
    
    # Check if it's a service token (via header or permission)
    # Service tokens should have a special header or be authenticated differently
    # For now, we check for audit:write permission
    
    role_hierarchy = RoleHierarchy()
    has_permission = role_hierarchy.has_permission(
        role_code=user_context.role,
        permission="audit:write",
        custom_permissions=user_context.permissions
    )
    
    if not has_permission and user_context.role not in ["PLATFORM_ADMIN", "TENANT_ADMIN"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Insufficient permissions. Requires audit:write permission or service token."
        )
    
    return user_context


def check_audit_read_permission(
    rbac_context: RBACContext = Depends(get_rbac_context),
    db: Session = Depends(get_db)
) -> RBACContext:
    """
    Check if user has audit:read permission.
    Used for GET endpoints.
    """
    from rbac.core.service import RBACService
    
    rbac_service = RBACService(db)
    role_hierarchy = RoleHierarchy()
    
    has_permission = role_hierarchy.has_permission(
        role_code=rbac_context.user.role,
        permission="audit:read",
        custom_permissions=rbac_context.user.permissions
    )
    
    # Platform and tenant admins always have read access
        if not has_permission and rbac_context.user.role not in ["PLATFORM_ADMIN", "TENANT_ADMIN"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Insufficient permissions. Requires audit:read permission."
        )
    
    return rbac_context


def check_audit_export_permission(
    rbac_context: RBACContext = Depends(get_rbac_context),
    db: Session = Depends(get_db)
) -> RBACContext:
    """
    Check if user has permission to export audit logs.
    Only platform/hospital admins can export.
    """
    if rbac_context.user.role not in ["PLATFORM_ADMIN", "TENANT_ADMIN"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Insufficient permissions. Only platform/hospital admins can export audit logs."
        )
    
    return rbac_context


@router.post(
    "/logs",
    response_model=SuccessResponse[AuditLogResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Create audit log entry",
    description="Create a new audit log entry (internal/service only, requires audit:write permission)"
)
def create_audit_log(
    log_data: AuditLogCreate,
    request: Request,
    service: AuditLogService = Depends(get_audit_service),
    user_context: UserContext = Depends(check_audit_write_permission),
    db: Session = Depends(get_db)
):
    """
    Create a new audit log entry.
    
    This endpoint is primarily for internal/service use.
    Regular users should use the auto-logging middleware instead.
    """
    # Auto-fill request context if not provided
    if not log_data.ip_address:
        log_data.ip_address = request.client.host if request.client else None
    if not log_data.user_agent:
        log_data.user_agent = request.headers.get("user-agent")
    if not log_data.endpoint:
        log_data.endpoint = str(request.url.path)
    if not log_data.http_method:
        log_data.http_method = request.method
    
    # Create user context dict
    user_context_dict = {
        "tenant_id": user_context.tenant_id,
        "user_id": user_context.user_id,
        "username": user_context.username,
        "department_id": user_context.department_id
    }
    
    audit_log = service.create_log(log_data, user_context_dict)
    
    return SuccessResponse(
        success=True,
        message="Audit log created successfully",
        data=audit_log
    )


@router.get(
    "/logs",
    response_model=SuccessResponse[AuditLogListResponse],
    status_code=status.HTTP_200_OK,
    summary="List audit logs",
    description="Get paginated list of audit logs with filtering (requires audit:read permission)"
)
def list_audit_logs(
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(50, ge=1, le=100, description="Items per page"),
    tenant_id: Optional[int] = Query(None, description="Filter by tenant ID"),
    department_id: Optional[int] = Query(None, description="Filter by department ID"),
    user_id: Optional[int] = Query(None, description="Filter by user ID"),
    resource_type: Optional[str] = Query(None, description="Filter by resource type"),
    resource_id: Optional[int] = Query(None, description="Filter by resource ID"),
    action_type: Optional[str] = Query(None, description="Filter by action type"),
    action_category: Optional[str] = Query(None, description="Filter by action category"),
    severity: Optional[str] = Query(None, description="Filter by severity"),
    start_date: Optional[datetime] = Query(None, description="Filter by start date"),
    end_date: Optional[datetime] = Query(None, description="Filter by end date"),
    search: Optional[str] = Query(None, description="Search in description and metadata"),
    service: AuditLogService = Depends(get_audit_service),
    rbac_context: RBACContext = Depends(check_audit_read_permission),
    db: Session = Depends(get_db)
):
    """
    List audit logs with filtering and pagination.
    
    Results are automatically scoped to the user's tenant and department based on RBAC.
    """
    # Build filters
    filters = AuditLogFilterParams(
        tenant_id=tenant_id or rbac_context.user.tenant_id,  # Default to user's tenant
        department_id=department_id or rbac_context.user.department_id,
        user_id=user_id,
        resource_type=resource_type,
        resource_id=resource_id,
        action_type=action_type,
        action_category=action_category,
        severity=severity,
        start_date=start_date,
        end_date=end_date,
        search=search
    )
    
    result = service.list_logs(filters=filters, page=page, page_size=page_size)
    
    return SuccessResponse(
        success=True,
        message=f"Retrieved {len(result.items)} audit log(s)",
        data=result
    )


@router.get(
    "/logs/{log_id}",
    response_model=SuccessResponse[AuditLogResponse],
    status_code=status.HTTP_200_OK,
    summary="Get audit log by ID",
    description="Get a single audit log entry by ID (requires audit:read permission)"
)
def get_audit_log(
    log_id: int = Path(..., description="Audit log ID"),
    service: AuditLogService = Depends(get_audit_service),
    rbac_context: RBACContext = Depends(check_audit_read_permission),
    db: Session = Depends(get_db)
):
    """
    Get a single audit log entry by ID.
    
    Access is automatically scoped to the user's tenant and department.
    """
    audit_log = service.get_log_by_id(
        log_id=log_id,
        tenant_id=rbac_context.user.tenant_id,
        department_id=rbac_context.user.department_id
    )
    
    if not audit_log:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Audit log with ID {log_id} not found"
        )
    
    return SuccessResponse(
        success=True,
        message="Audit log retrieved successfully",
        data=audit_log
    )


@router.get(
    "/logs/user/{user_id}",
    response_model=SuccessResponse[AuditLogListResponse],
    status_code=status.HTTP_200_OK,
    summary="Get audit logs for a user",
    description="Get audit logs for a specific user (requires audit:read permission)"
)
def get_user_audit_logs(
    user_id: int = Path(..., description="User ID"),
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(50, ge=1, le=100, description="Items per page"),
    service: AuditLogService = Depends(get_audit_service),
    rbac_context: RBACContext = Depends(check_audit_read_permission),
    db: Session = Depends(get_db)
):
    """
    Get audit logs for a specific user.
    
    Users can only see their own logs unless they have admin permissions.
    """
    # Check if user is viewing their own logs or has admin permissions
    if user_id != rbac_context.user.user_id:
        if rbac_context.user.role not in ["PLATFORM_ADMIN", "TENANT_ADMIN"]:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You can only view your own audit logs"
            )
    
    result = service.get_user_logs(
        user_id=user_id,
        tenant_id=rbac_context.user.tenant_id,
        page=page,
        page_size=page_size
    )
    
    return SuccessResponse(
        success=True,
        message=f"Retrieved {len(result.items)} audit log(s) for user {user_id}",
        data=result
    )


@router.get(
    "/logs/export",
    summary="Export audit logs",
    description="Export audit logs to CSV or JSON (platform/hospital admins only)"
)
def export_audit_logs(
    format: str = Query("csv", description="Export format: csv or json"),
    tenant_id: Optional[int] = Query(None, description="Filter by tenant ID"),
    department_id: Optional[int] = Query(None, description="Filter by department ID"),
    user_id: Optional[int] = Query(None, description="Filter by user ID"),
    resource_type: Optional[str] = Query(None, description="Filter by resource type"),
    action_type: Optional[str] = Query(None, description="Filter by action type"),
    start_date: Optional[datetime] = Query(None, description="Filter by start date"),
    end_date: Optional[datetime] = Query(None, description="Filter by end date"),
    limit: Optional[int] = Query(None, ge=1, le=100000, description="Maximum records to export"),
    service: AuditLogService = Depends(get_audit_service),
    rbac_context: RBACContext = Depends(check_audit_export_permission),
    db: Session = Depends(get_db)
):
    """
    Export audit logs to CSV or JSON format.
    
    Only platform/hospital admins can export audit logs.
    """
    # Build filters
    filters = AuditLogFilterParams(
        tenant_id=tenant_id or rbac_context.user.tenant_id,
        department_id=department_id or rbac_context.user.department_id,
        user_id=user_id,
        resource_type=resource_type,
        action_type=action_type,
        start_date=start_date,
        end_date=end_date
    )
    
    logs = service.export_logs(filters=filters, limit=limit)
    
    if format.lower() == "csv":
        return generate_csv_response(logs)
    elif format.lower() == "json":
        return generate_json_response(logs)
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Format must be 'csv' or 'json'"
        )


def generate_csv_response(logs: list) -> StreamingResponse:
    """Generate CSV response from audit logs"""
    output = StringIO()
    writer = csv.DictWriter(output, fieldnames=[
        "id", "tenant_id", "department_id", "user_id", "username",
        "resource_type", "resource_id", "action_type", "action_category",
        "severity", "description", "ip_address", "endpoint", "http_method",
        "created_at"
    ])
    
    writer.writeheader()
    for log in logs:
        writer.writerow({
            "id": log.id,
            "tenant_id": log.tenant_id or "",
            "department_id": log.department_id or "",
            "user_id": log.user_id or "",
            "username": log.username or "",
            "resource_type": log.resource_type,
            "resource_id": log.resource_id or "",
            "action_type": log.action_type,
            "action_category": log.action_category or "",
            "severity": log.severity,
            "description": log.description or "",
            "ip_address": log.ip_address or "",
            "endpoint": log.endpoint or "",
            "http_method": log.http_method or "",
            "created_at": log.created_at.isoformat() if log.created_at else ""
        })
    
    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=audit_logs.csv"}
    )


def generate_json_response(logs: list) -> Response:
    """Generate JSON response from audit logs"""
    return Response(
        content=json.dumps([log.model_dump() for log in logs], default=str),
        media_type="application/json",
        headers={"Content-Disposition": "attachment; filename=audit_logs.json"}
    )

