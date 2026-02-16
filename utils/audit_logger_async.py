"""
Async-compatible Audit Logging Utility
Wrapper for async services to use the audit logger
"""
from typing import Optional, Dict, Any
from sqlalchemy.ext.asyncio import AsyncSession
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
from config.database import SessionLocal

logger = logging.getLogger(__name__)


async def log_audit_event_async(
    async_db: AsyncSession,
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
    Async-compatible wrapper for log_audit_event.
    
    Creates a sync session from the async session's bind to log the audit event.
    """
    try:
        # Get sync session from async session's bind
        sync_db = None
        try:
            # Try to get the underlying sync session bind
            if hasattr(async_db, 'sync_session'):
                sync_db = Session(bind=async_db.sync_session.bind)
            elif hasattr(async_db, 'bind'):
                # Create sync session from async session's bind
                sync_db = Session(bind=async_db.bind.sync_engine if hasattr(async_db.bind, 'sync_engine') else async_db.bind)
        except:
            pass
        
        if not sync_db:
            # Fallback: create a new sync session
            sync_db = SessionLocal()
        
        try:
            from utils.audit_logger import log_audit_event
            return log_audit_event(
                db=sync_db,
                user_context=user_context,
                resource_type=resource_type,
                resource_id=resource_id,
                action_type=action_type,
                action_category=action_category,
                old_value=old_value,
                new_value=new_value,
                description=description,
                request=request,
                severity=severity,
                metadata=metadata,
                success=success,
                error_message=error_message
            )
        finally:
            if sync_db and not hasattr(async_db, 'sync_session'):
                sync_db.close()
    except Exception as e:
        logger.error(f"Failed to create audit log entry (async): {str(e)}", exc_info=True)
        return None


async def log_schedule_operation_async(
    async_db: AsyncSession,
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
    """Async-compatible wrapper for schedule operations"""
    final_metadata = metadata or {}
    if run_id:
        final_metadata["run_id"] = run_id
    
    return await log_audit_event_async(
        async_db=async_db,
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

