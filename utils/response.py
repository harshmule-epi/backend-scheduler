"""
Standard API response schemas and utilities
"""
from typing import Optional, Any, Generic, TypeVar, Dict
from datetime import datetime
from pydantic import BaseModel, Field

T = TypeVar('T')


class ResponseMeta(BaseModel):
    """Metadata for API responses"""
    tenant_id: Optional[str] = Field(None, description="Tenant ID")
    department_ids: Optional[Any] = Field(None, description="Department IDs")
    timestamp: str = Field(default_factory=lambda: datetime.utcnow().isoformat() + "Z", description="ISO timestamp")

    class Config:
        json_schema_extra = {
            "example": {
                "tenant_id": "1",
                "department_ids": [1, 2, 3],
                "timestamp": "2025-11-13T10:30:00Z"
            }
        }


class SuccessResponse(BaseModel, Generic[T]):
    """Standard success response format"""
    success: bool = True
    message: str
    data: Optional[T] = None
    meta: ResponseMeta = Field(default_factory=ResponseMeta)

    class Config:
        json_schema_extra = {
            "example": {
                "success": True,
                "message": "Request successful",
                "data": {},
                "meta": {
                    "tenant_id": "1",
                    "department_ids": [1, 2, 3],
                    "timestamp": "2025-11-13T10:30:00Z"
                }
            }
        }


class ErrorResponse(BaseModel):
    """Standard error response format"""
    success: bool = False
    message: str
    error_code: Optional[str] = None
    meta: ResponseMeta = Field(default_factory=ResponseMeta)

    class Config:
        json_schema_extra = {
            "example": {
                "success": False,
                "message": "Invalid token or missing field",
                "error_code": "AUTH_401",
                "meta": {
                    "tenant_id": "1",
                    "timestamp": "2025-11-13T10:30:00Z"
                }
            }
        }


def success_response(
    message: str = "Request successful",
    data: Any = None,
    tenant_id: Optional[int] = None,
    department_ids: Optional[Any] = None
) -> SuccessResponse:
    """
    Create a standard success response.
    
    Args:
        message: Success message
        data: Response data
        tenant_id: Optional tenant ID for meta
        department_ids: Optional department IDs for meta (list or None)
        
    Returns:
        SuccessResponse object
    """
    meta = ResponseMeta(
        tenant_id=str(tenant_id) if tenant_id else None,
        department_ids=department_ids,
        timestamp=datetime.utcnow().isoformat() + "Z"
    )
    return SuccessResponse(success=True, message=message, data=data, meta=meta)


def error_response(
    message: str,
    error_code: Optional[str] = None,
    tenant_id: Optional[int] = None,
    department_id: Optional[int] = None
) -> ErrorResponse:
    """
    Create a standard error response.
    
    Args:
        message: Error message
        error_code: Optional error code
        tenant_id: Optional tenant ID for meta
        department_id: Optional department ID for meta
        
    Returns:
        ErrorResponse object
    """
    meta = ResponseMeta(
        tenant_id=str(tenant_id) if tenant_id else None,
        department_id=str(department_id) if department_id else None,
        timestamp=datetime.utcnow().isoformat() + "Z"
    )
    return ErrorResponse(success=False, message=message, error_code=error_code, meta=meta)

