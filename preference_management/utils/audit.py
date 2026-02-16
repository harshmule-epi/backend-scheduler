"""
Audit logging utilities for Preference Management
"""
from typing import Optional, Dict, Any
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Session
from fastapi import Request

from audit_service.service import AuditLogService
from audit_service.schemas import AuditLogCreate, ActionType, ActionCategory, ResourceType
from rbac.schema import UserContext


async def log_preference_audit(
    db: AsyncSession,
    action_type: str,
    user_id: Optional[int],
    tenant_id: Optional[int],
    department_id: Optional[int],
    preference_id: Optional[str] = None,
    description: Optional[str] = None,
    old_values: Optional[Dict[str, Any]] = None,
    new_values: Optional[Dict[str, Any]] = None,
    metadata: Optional[Dict[str, Any]] = None,
    user_context: Optional[UserContext] = None,
    request: Optional[Request] = None,
    success: bool = True
) -> None:
    """
    Log preference-related audit event using the audit log service.
    
    Args:
        db: Async database session (will be converted to sync for audit service)
        action_type: Type of action (e.g., "PREFERENCE_CREATED", "PREFERENCE_UPDATED", "PREFERENCE_DELETED")
        user_id: User ID performing the action
        tenant_id: Tenant ID
        department_id: Department ID
        preference_id: Preference ID (if applicable)
        description: Human-readable description
        old_values: Previous values (for updates)
        new_values: New values (for updates)
        metadata: Additional metadata
        user_context: User context from JWT (optional)
        request: FastAPI Request object (optional)
        success: Whether the operation succeeded
    """
    try:
        # Convert async session to sync for audit service
        from config.database import SessionLocal
        sync_db = SessionLocal()
        
        try:
            service = AuditLogService(sync_db)
            
            log_data = AuditLogCreate(
                resource_type="preference",
                resource_id=int(preference_id) if preference_id and isinstance(preference_id, (int, str)) and str(preference_id).isdigit() else None,
                action_type=action_type,
                action_category=ActionCategory.USER_MANAGEMENT,
                old_value=old_values,
                new_value=new_values,
                description=description,
                ip_address=request.client.host if request and request.client else None,
                user_agent=request.headers.get("user-agent") if request else None,
                endpoint=str(request.url.path) if request else None,
                http_method=request.method if request else None,
                metadata=metadata or {}
            )
            
            user_context_dict = None
            if user_context:
                user_context_dict = {
                    "tenant_id": user_context.tenant_id or tenant_id,
                    "user_id": user_context.user_id or user_id,
                    "username": user_context.username,
                    "department_id": user_context.department_ids or department_id
                }
            elif user_id:
                user_context_dict = {
                    "tenant_id": tenant_id,
                    "user_id": user_id,
                    "department_id": department_id
                }
            
            service.create_log(log_data, user_context_dict)
        finally:
            sync_db.close()
                
    except Exception as e:
        # Never fail the main operation if logging fails
        import logging
        logger = logging.getLogger(__name__)
        logger.error(f"Failed to log preference audit event: {str(e)}", exc_info=True)


