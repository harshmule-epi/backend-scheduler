"""
Response utility functions for Department Management
"""
from typing import Optional, Any
from utils.response import success_response as base_success_response, error_response as base_error_response


def create_department_response(
    message: str,
    data: Any = None,
    tenant_id: Optional[int] = None,
    department_id: Optional[int] = None
):
    """
    Create a standardized success response for department operations.
    
    Args:
        message: Success message
        data: Response data
        tenant_id: Tenant ID (Integer) for meta
        department_id: Department ID (Integer) for meta
        
    Returns:
        SuccessResponse object
    """
    return base_success_response(
        message=message,
        data=data,
        tenant_id=tenant_id,
        # department_id=str(department_id) if department_id else None
    )


def create_department_error_response(
    message: str,
    error_code: Optional[str] = None,
    tenant_id: Optional[int] = None,
    department_id: Optional[int] = None
):
    """
    Create a standardized error response for department operations.
    
    Args:
        message: Error message
        error_code: Error code
        tenant_id: Tenant ID (Integer) for meta
        department_id: Department ID (Integer) for meta
        
    Returns:
        ErrorResponse object
    """
    return base_error_response(
        message=message,
        error_code=error_code,
        tenant_id=tenant_id,
        department_id=str(department_id) if department_id else None
    )


