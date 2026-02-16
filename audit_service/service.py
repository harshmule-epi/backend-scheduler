"""
Audit Log Service
Service layer for creating and querying audit logs
"""
from typing import Optional, Dict, Any, List
from datetime import datetime
from sqlalchemy.orm import Session
from sqlalchemy import and_, or_, func, desc
from sqlalchemy import text

from models.audit_log import AuditLog
from audit_service.schemas import (
    AuditLogCreate,
    AuditLogResponse,
    AuditLogListResponse,
    AuditLogFilterParams
)


class AuditLogService:
    """Service for audit log operations"""
    
    def __init__(self, db: Session):
        self.db = db
    
    def create_log(
        self,
        log_data: AuditLogCreate,
        user_context: Optional[Dict[str, Any]] = None
    ) -> AuditLogResponse:
        """
        Create a new audit log entry.
        
        Args:
            log_data: Audit log data
            user_context: Optional user context from JWT (for auto-filling tenant_id, user_id, etc.)
            
        Returns:
            Created audit log entry
        """
        # Auto-fill from user context if provided
        if user_context:
            if not log_data.tenant_id:
                log_data.tenant_id = user_context.get("tenant_id")
            if not log_data.user_id:
                log_data.user_id = user_context.get("user_id")
            if not log_data.username:
                log_data.username = user_context.get("username")
            if not log_data.department_id:
                log_data.department_id = user_context.get("department_id")
        
        # Create audit log entry
        audit_log = AuditLog(
            tenant_id=log_data.tenant_id,
            department_id=log_data.department_id,
            user_id=log_data.user_id,
            username=log_data.username,
            resource_type=log_data.resource_type,
            resource_id=log_data.resource_id,
            action_type=log_data.action_type,
            action_category=log_data.action_category,
            severity=log_data.severity,
            old_value=log_data.old_value,
            new_value=log_data.new_value,
            description=log_data.description,
            ip_address=log_data.ip_address,
            user_agent=log_data.user_agent,
            session_id=log_data.session_id,
            request_id=log_data.request_id,
            endpoint=log_data.endpoint,
            http_method=log_data.http_method,
            meta_data=log_data.metadata or {}
        )
        
        self.db.add(audit_log)
        self.db.commit()
        self.db.refresh(audit_log)
        
        return AuditLogResponse.model_validate(audit_log)
    
    def get_log_by_id(
        self,
        log_id: int,
        tenant_id: Optional[int] = None,
        department_id: Optional[int] = None
    ) -> Optional[AuditLogResponse]:
        """
        Get audit log entry by ID with tenant/department scoping.
        
        Args:
            log_id: Audit log ID
            tenant_id: Tenant ID for scoping (enforced by RLS)
            department_id: Department ID for scoping (enforced by RLS)
            
        Returns:
            Audit log entry or None if not found
        """
        query = self.db.query(AuditLog).filter(AuditLog.id == log_id)
        
        # RLS will enforce tenant/department scoping, but we add explicit filters for clarity
        if tenant_id:
            query = query.filter(AuditLog.tenant_id == tenant_id)
        if department_id:
            query = query.filter(AuditLog.department_id == department_id)
        
        audit_log = query.first()
        if not audit_log:
            return None
        
        return AuditLogResponse.model_validate(audit_log)
    
    def list_logs(
        self,
        filters: AuditLogFilterParams,
        page: int = 1,
        page_size: int = 50
    ) -> AuditLogListResponse:
        """
        List audit logs with filtering and pagination.
        
        Args:
            filters: Filter parameters
            page: Page number (1-indexed)
            page_size: Items per page
            
        Returns:
            Paginated list of audit logs
        """
        query = self.db.query(AuditLog)
        
        # Apply filters
        if filters.tenant_id:
            query = query.filter(AuditLog.tenant_id == filters.tenant_id)
        if filters.department_id:
            query = query.filter(AuditLog.department_id == filters.department_id)
        if filters.user_id:
            query = query.filter(AuditLog.user_id == filters.user_id)
        if filters.resource_type:
            query = query.filter(AuditLog.resource_type == filters.resource_type.lower())
        if filters.resource_id:
            query = query.filter(AuditLog.resource_id == filters.resource_id)
        if filters.action_type:
            query = query.filter(AuditLog.action_type == filters.action_type.upper())
        if filters.action_category:
            query = query.filter(AuditLog.action_category == filters.action_category)
        if filters.severity:
            query = query.filter(AuditLog.severity == filters.severity.upper())
        if filters.start_date:
            query = query.filter(AuditLog.created_at >= filters.start_date)
        if filters.end_date:
            query = query.filter(AuditLog.created_at <= filters.end_date)
        if filters.search:
            search_term = f"%{filters.search}%"
            query = query.filter(
                or_(
                    AuditLog.description.ilike(search_term),
                    AuditLog.meta_data.cast(text).ilike(search_term)
                )
            )
        
        # Get total count
        total = query.count()
        
        # Apply pagination and ordering
        query = query.order_by(desc(AuditLog.created_at))
        query = query.offset((page - 1) * page_size).limit(page_size)
        
        # Execute query
        logs = query.all()
        
        # Calculate total pages
        total_pages = (total + page_size - 1) // page_size
        
        return AuditLogListResponse(
            items=[AuditLogResponse.model_validate(log) for log in logs],
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages
        )
    
    def get_user_logs(
        self,
        user_id: int,
        tenant_id: Optional[int] = None,
        page: int = 1,
        page_size: int = 50
    ) -> AuditLogListResponse:
        """
        Get audit logs for a specific user.
        
        Args:
            user_id: User ID
            tenant_id: Tenant ID for scoping
            page: Page number
            page_size: Items per page
            
        Returns:
            Paginated list of audit logs for the user
        """
        filters = AuditLogFilterParams(
            user_id=user_id,
            tenant_id=tenant_id
        )
        return self.list_logs(filters=filters, page=page, page_size=page_size)
    
    def export_logs(
        self,
        filters: Optional[AuditLogFilterParams] = None,
        limit: Optional[int] = None
    ) -> List[AuditLogResponse]:
        """
        Export audit logs (for CSV/JSON export).
        
        Args:
            filters: Optional filter parameters
            limit: Maximum number of records to export
            
        Returns:
            List of audit log entries
        """
        if filters is None:
            filters = AuditLogFilterParams()
        
        query = self.db.query(AuditLog)
        
        # Apply filters (same as list_logs)
        if filters.tenant_id:
            query = query.filter(AuditLog.tenant_id == filters.tenant_id)
        if filters.department_id:
            query = query.filter(AuditLog.department_id == filters.department_id)
        if filters.user_id:
            query = query.filter(AuditLog.user_id == filters.user_id)
        if filters.resource_type:
            query = query.filter(AuditLog.resource_type == filters.resource_type.lower())
        if filters.resource_id:
            query = query.filter(AuditLog.resource_id == filters.resource_id)
        if filters.action_type:
            query = query.filter(AuditLog.action_type == filters.action_type.upper())
        if filters.action_category:
            query = query.filter(AuditLog.action_category == filters.action_category)
        if filters.severity:
            query = query.filter(AuditLog.severity == filters.severity.upper())
        if filters.start_date:
            query = query.filter(AuditLog.created_at >= filters.start_date)
        if filters.end_date:
            query = query.filter(AuditLog.created_at <= filters.end_date)
        if filters.search:
            search_term = f"%{filters.search}%"
            query = query.filter(
                or_(
                    AuditLog.description.ilike(search_term),
                    AuditLog.meta_data.cast(text).ilike(search_term)
                )
            )
        
        # Apply limit and ordering
        query = query.order_by(desc(AuditLog.created_at))
        if limit:
            query = query.limit(limit)
        
        logs = query.all()
        return [AuditLogResponse.model_validate(log) for log in logs]

