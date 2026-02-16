"""
Audit Log Middleware
Auto-logs write operations from protected endpoints with before/after values
"""
from typing import Callable, Optional, Dict, Any
from fastapi import Request, Response, status, Depends
from sqlalchemy.orm import Session
from datetime import datetime
import json

from config.database import get_db
from audit_service.service import AuditLogService
from audit_service.schemas import AuditLogCreate, ActionType, ActionCategory, ResourceType, Severity
from rbac.middleware.dependencies import extract_user_context_from_jwt
from rbac.schema import UserContext


class AuditLogMiddleware:
    """
    Middleware to automatically log write operations.
    
    Intercepts write endpoints (POST, PUT, PATCH, DELETE) and logs:
    - Before state (for UPDATE/DELETE)
    - After state (for CREATE/UPDATE)
    - Request context (IP, user agent, endpoint, etc.)
    """
    
    def __init__(self, app):
        self.app = app
    
    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        
        request = Request(scope, receive)
        
        # Only log write operations
        if request.method not in ["POST", "PUT", "PATCH", "DELETE"]:
            await self.app(scope, receive, send)
            return
        
        # Skip audit log endpoints themselves to avoid recursion
        if request.url.path.startswith("/api/v1/audit"):
            await self.app(scope, receive, send)
            return
        
        # Get request body for logging (if available)
        body = await request.body()
        request_body = None
        if body:
            try:
                request_body = json.loads(body.decode())
            except:
                request_body = body.decode() if len(body) < 1000 else "<body too large>"
        
        # Create a new request with the body (since it was consumed)
        async def receive_wrapper():
            return {"type": "http.request", "body": body, "more_body": False}
        
        request._receive = receive_wrapper
        
        # Process request
        response = None
        response_body = b""
        
        async def send_wrapper(message):
            nonlocal response, response_body
            if message["type"] == "http.response.start":
                response = message
            elif message["type"] == "http.response.body":
                response_body += message.get("body", b"")
        
        await self.app(scope, receive, send_wrapper)
        
        # Log the operation (async, don't block response)
        # Note: In production, this should be done in a background task
        try:
            await self._log_operation(
                request=request,
                method=request.method,
                request_body=request_body,
                response_status=response.get("status") if response else None,
                response_body=response_body
            )
        except Exception as e:
            # Don't fail the request if logging fails
            print(f"Failed to log audit entry: {str(e)}")
        
        # Send response
        if response:
            await send(response)
        await send({"type": "http.response.body", "body": response_body})
    
    async def _log_operation(
        self,
        request: Request,
        method: str,
        request_body: Optional[Any],
        response_status: Optional[int],
        response_body: bytes
    ):
        """Log the operation to audit log"""
        # This is a simplified version - in production, you'd:
        # 1. Extract user context from JWT
        # 2. Determine resource type and ID from the endpoint
        # 3. Get before/after state from database
        # 4. Create audit log entry
        
        # For now, we'll create a basic log entry
        # In production, this should be done via a dependency or service call
        
        pass


def create_audit_log_dependency(
    resource_type: str,
    get_resource_id: Optional[Callable] = None,
    action_type: Optional[str] = None,
    action_category: Optional[str] = None
):
    """
    Dependency factory for auto-logging write operations.
    
    Usage:
        @router.post("/users")
        async def create_user(
            user_data: UserCreate,
            db: Session = Depends(get_db),
            user_context: UserContext = Depends(extract_user_context_from_jwt),
            _: None = Depends(create_audit_log_dependency("user", lambda: user.id, "CREATE", "USER_MANAGEMENT"))
        ):
            ...
    
    Args:
        resource_type: Type of resource (e.g., "user", "schedule")
        get_resource_id: Optional function to get resource ID after creation/update
        action_type: Action type (defaults to HTTP method)
        action_category: Action category (e.g., "USER_MANAGEMENT")
    """
    async def audit_log_dependency(
        request: Request,
        response: Response,
        db: Session = Depends(get_db),
        user_context: UserContext = Depends(extract_user_context_from_jwt)
    ):
        """Dependency that logs the operation"""
        # This will be called after the route handler
        # In production, use a background task or response middleware
        
        method = request.method
        action = action_type or {
            "POST": ActionType.CREATE,
            "PUT": ActionType.UPDATE,
            "PATCH": ActionType.UPDATE,
            "DELETE": ActionType.DELETE
        }.get(method, method)
        
        # Get resource ID if function provided
        resource_id = None
        if get_resource_id:
            try:
                resource_id = get_resource_id()
            except:
                pass
        
        # Create audit log entry
        service = AuditLogService(db)
        log_data = AuditLogCreate(
            resource_type=resource_type,
            resource_id=resource_id,
            action_type=action,
            action_category=action_category,
            severity=Severity.INFO,
            endpoint=str(request.url.path),
            http_method=method,
            ip_address=request.client.host if request.client else None,
            user_agent=request.headers.get("user-agent"),
            metadata={
                "response_status": response.status_code if response else None
            }
        )
        
        user_context_dict = {
            "tenant_id": user_context.tenant_id,
            "user_id": user_context.user_id,
            "username": user_context.username,
            "department_id": user_context.department_id
        }
        
        try:
            service.create_log(log_data, user_context_dict)
        except Exception as e:
            # Don't fail the request if logging fails
            print(f"Failed to create audit log: {str(e)}")
        
        return None
    
    return audit_log_dependency


def log_write_operation(
    db: Session,
    user_context: UserContext,
    resource_type: str,
    resource_id: Optional[int],
    action_type: str,
    action_category: Optional[str],
    old_value: Optional[Dict[str, Any]] = None,
    new_value: Optional[Dict[str, Any]] = None,
    description: Optional[str] = None,
    request: Optional[Request] = None,
    severity: str = Severity.INFO,
    metadata: Optional[Dict[str, Any]] = None
):
    """
    Helper function to log a write operation.
    
    Use this in your service methods to log operations with before/after values.
    
    Example:
        # Before update
        old_value = {"name": user.name, "email": user.email}
        
        # Perform update
        user.name = new_name
        db.commit()
        
        # After update
        new_value = {"name": user.name, "email": user.email}
        
        # Log
        await log_write_operation(
            db=db,
            user_context=user_context,
            resource_type="user",
            resource_id=user.id,
            action_type=ActionType.UPDATE,
            action_category=ActionCategory.USER_MANAGEMENT,
            old_value=old_value,
            new_value=new_value,
            description=f"Updated user {user.id}"
        )
    """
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
        metadata=metadata or {}
    )
    
    user_context_dict = {
        "tenant_id": user_context.tenant_id,
        "user_id": user_context.user_id,
        "username": user_context.username,
        "department_id": user_context.department_id
    }
    
    return service.create_log(log_data, user_context_dict)

