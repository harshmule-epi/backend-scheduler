"""
Audit logging utilities for Department Management
Updated to use the new audit log service
"""
from typing import Optional, Dict, Any
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Session
from fastapi import Request
import logging

from audit_service.service import AuditLogService
from audit_service.schemas import AuditLogCreate, ActionType, ActionCategory, ResourceType
from rbac.schema import UserContext

logger = logging.getLogger(__name__)


async def log_department_audit(
    db: AsyncSession,
    action_type: str,
    user_id: Optional[int],
    tenant_id: Optional[int],
    department_id: Optional[int] = None,
    description: Optional[str] = None,
    old_values: Optional[Dict[str, Any]] = None,
    new_values: Optional[Dict[str, Any]] = None,
    metadata: Optional[Dict[str, Any]] = None,
    user_context: Optional[UserContext] = None,
    request: Optional[Request] = None,
    success: bool = True
) -> None:
    """
    Log department-related audit event using the new audit log service.
    
    Args:
        db: Async database session (will be converted to sync for audit service)
        action_type: Type of action (e.g., "CREATE", "UPDATE", "DELETE")
        user_id: User ID performing the action
        tenant_id: Tenant ID
        department_id: Department ID (if applicable)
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
        # Note: This is a workaround - in production, consider making audit service async
        from sqlalchemy import create_engine
        from sqlalchemy.orm import sessionmaker
        
        # Get sync session from async session's bind
        sync_db = Session(bind=db.sync_session.bind) if hasattr(db, 'sync_session') else None
        
        if not sync_db:
            # Fallback: create a new sync session
            from config.database import SessionLocal
            sync_db = SessionLocal()
        
        try:
            service = AuditLogService(sync_db)
            
            log_data = AuditLogCreate(
                resource_type=ResourceType.DEPARTMENT,
                resource_id=department_id,
                action_type=action_type,
                action_category=ActionCategory.DEPARTMENT_MANAGEMENT,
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
                    "department_id": user_context.department_id
                }
            elif user_id:
                user_context_dict = {
                    "tenant_id": tenant_id,
                    "user_id": user_id
                }
            
            service.create_log(log_data, user_context_dict)
        finally:
            if sync_db and not hasattr(db, 'sync_session'):
                sync_db.close()
                
    except Exception as e:
        # Never fail the main operation if logging fails
        logger.error(f"Failed to log department audit event: {str(e)}", exc_info=True)

