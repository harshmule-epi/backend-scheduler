"""
Audit Logging Utility
Reusable utility for logging audit events across all microservices
"""
from typing import Optional, Dict, Any
from sqlalchemy.orm import Session
from fastapi import Request
import logging

from audit_service.service import AuditLogService
from audit_service.schemas import (
    AuditLogCreate,
    ActionType,
    ActionCategory,
    ResourceType,
    Severity
)
from rbac.schema import UserContext

logger = logging.getLogger(__name__)


def log_audit_event(
    db: Session,
    user_context: Optional[UserContext],
    resource_type: str,
    resource_id: Optional[int],
    action_type: str,
    action_category: Optional[str] = None,
    old_value: Optional[Dict[str, Any]] = None,
    new_value: Optional[Dict[str, Any]] = None,
    description: Optional[str] = None,
    request: Optional[Request] = None,
    severity: str = Severity.INFO,
    metadata: Optional[Dict[str, Any]] = None,
    success: bool = True,
    error_message: Optional[str] = None
) -> Optional[Any]:
    """
    Log an audit event to the audit log service.
    
    This is a safe wrapper that won't fail the main operation if logging fails.
    
    Args:
        db: Database session
        user_context: User context from JWT (optional for system events)
        resource_type: Type of resource (e.g., 'user', 'schedule', 'department')
        resource_id: ID of the resource being audited
        action_type: Action type (CREATE, UPDATE, DELETE, etc.)
        action_category: Action category (AUTH, USER_MANAGEMENT, etc.)
        old_value: Previous state (for UPDATE/DELETE)
        new_value: New state (for CREATE/UPDATE)
        description: Human-readable description
        request: FastAPI Request object (for IP, user agent, endpoint)
        severity: Severity level (default: INFO)
        metadata: Additional context
        success: Whether the operation succeeded
        error_message: Error message if operation failed
        
    Returns:
        Created audit log entry or None if logging failed
    """
    try:
        # Adjust severity based on success/failure
        if not success:
            if severity == Severity.INFO:
                severity = Severity.ERROR
            elif severity == Severity.WARNING:
                severity = Severity.ERROR
        
        # Add error message to metadata if present
        final_metadata = metadata or {}
        if error_message:
            final_metadata["error"] = error_message
        final_metadata["success"] = success
        
        # Build description if not provided
        if not description:
            description = f"{action_type} {resource_type}"
            if resource_id:
                description += f" {resource_id}"
            if not success:
                description += " (FAILED)"
        
        service = AuditLogService(db)
        
        log_data = AuditLogCreate(
            resource_type=resource_type,
            resource_id=resource_id,
            action_type=action_type,
            action_category=action_category,
            severity=severity,
            old_value=old_value,
            new_value=new_value,
            description=description,
            ip_address=request.client.host if request and request.client else None,
            user_agent=request.headers.get("user-agent") if request else None,
            endpoint=str(request.url.path) if request else None,
            http_method=request.method if request else None,
            metadata=final_metadata
        )
        
        # Build user context dict
        user_context_dict = None
        if user_context:
            user_context_dict = {
                "tenant_id": user_context.tenant_id,
                "user_id": user_context.user_id,
                "username": user_context.username,
                "department_ids": user_context.department_ids
            }
        
        return service.create_log(log_data, user_context_dict)
        
    except Exception as e:
        # Never fail the main operation if logging fails
        logger.error(f"Failed to create audit log entry: {str(e)}", exc_info=True)
        return None


def log_user_operation(
    db: Session,
    user_context: Optional[UserContext],
    action_type: str,
    user_id: Optional[int] = None,
    old_value: Optional[Dict[str, Any]] = None,
    new_value: Optional[Dict[str, Any]] = None,
    description: Optional[str] = None,
    request: Optional[Request] = None,
    success: bool = True,
    error_message: Optional[str] = None,
    metadata: Optional[Dict[str, Any]] = None
):
    """Convenience function for logging user management operations"""
    return log_audit_event(
        db=db,
        user_context=user_context,
        resource_type=ResourceType.USER,
        resource_id=user_id,
        action_type=action_type,
        action_category=ActionCategory.USER_MANAGEMENT,
        old_value=old_value,
        new_value=new_value,
        description=description,
        request=request,
        success=success,
        error_message=error_message,
        metadata=metadata
    )


def log_auth_event(
    db: Session,
    user_context: Optional[UserContext],
    action_type: str,
    user_id: Optional[int] = None,
    description: Optional[str] = None,
    request: Optional[Request] = None,
    success: bool = True,
    error_message: Optional[str] = None,
    metadata: Optional[Dict[str, Any]] = None
):
    """Convenience function for logging authentication events"""
    return log_audit_event(
        db=db,
        user_context=user_context,
        resource_type=ResourceType.USER,
        resource_id=user_id,
        action_type=action_type,
        action_category=ActionCategory.AUTH,
        description=description,
        request=request,
        severity=Severity.WARNING if not success else Severity.INFO,
        success=success,
        error_message=error_message,
        metadata=metadata
    )


def log_department_operation(
    db: Session,
    user_context: Optional[UserContext],
    action_type: str,
    department_id: Optional[int] = None,
    old_value: Optional[Dict[str, Any]] = None,
    new_value: Optional[Dict[str, Any]] = None,
    description: Optional[str] = None,
    request: Optional[Request] = None,
    success: bool = True,
    error_message: Optional[str] = None
):
    """Convenience function for logging department operations"""
    return log_audit_event(
        db=db,
        user_context=user_context,
        resource_type=ResourceType.DEPARTMENT,
        resource_id=department_id,
        action_type=action_type,
        action_category=ActionCategory.DEPARTMENT_MANAGEMENT,
        old_value=old_value,
        new_value=new_value,
        description=description,
        request=request,
        success=success,
        error_message=error_message
    )


def log_schedule_operation(
    db: Session,
    user_context: Optional[UserContext],
    action_type: str,
    schedule_id: Optional[int] = None,
    run_id: Optional[str] = None,
    description: Optional[str] = None,
    request: Optional[Request] = None,
    success: bool = True,
    error_message: Optional[str] = None,
    metadata: Optional[Dict[str, Any]] = None
):
    """Convenience function for logging scheduling operations"""
    final_metadata = metadata or {}
    if run_id:
        final_metadata["run_id"] = run_id
    
    return log_audit_event(
        db=db,
        user_context=user_context,
        resource_type=ResourceType.SCHEDULE,
        resource_id=schedule_id,
        action_type=action_type,
        action_category=ActionCategory.SCHEDULING,
        description=description,
        request=request,
        success=success,
        error_message=error_message,
        metadata=final_metadata
    )


def log_rule_operation(
    db: Session,
    user_context: Optional[UserContext],
    action_type: str,
    rule_id: Optional[int] = None,
    old_value: Optional[Dict[str, Any]] = None,
    new_value: Optional[Dict[str, Any]] = None,
    description: Optional[str] = None,
    request: Optional[Request] = None,
    success: bool = True,
    error_message: Optional[str] = None
):
    """Convenience function for logging rule operations"""
    return log_audit_event(
        db=db,
        user_context=user_context,
        resource_type=ResourceType.RULE,
        resource_id=rule_id,
        action_type=action_type,
        action_category=ActionCategory.RULE_MANAGEMENT,
        old_value=old_value,
        new_value=new_value,
        description=description,
        request=request,
        success=success,
        error_message=error_message
    )


def log_cross_department_access(
    db: Session,
    user_context: Optional[UserContext],
    old_department_id: Optional[int],
    new_department_id: Optional[int],
    request: Optional[Request] = None,
    success: bool = True
):
    """Log cross-department access events"""
    return log_audit_event(
        db=db,
        user_context=user_context,
        resource_type=ResourceType.USER,
        resource_id=user_context.user_id if user_context else None,
        action_type=ActionType.CROSS_DEPT_ACCESS,
        action_category=ActionCategory.CROSS_DEPT_ACCESS,
        old_value={"department_id": old_department_id} if old_department_id else None,
        new_value={"department_id": new_department_id} if new_department_id else None,
        description=f"User switched from department {old_department_id} to {new_department_id}",
        request=request,
        success=success
    )

