"""
Custom exceptions for tenant service
"""
from typing import Optional
from fastapi import HTTPException, status
from utils.response import error_response


class TenantNotFoundError(HTTPException):
    """Raised when tenant is not found"""
    def __init__(self, tenant_id: int):
        super().__init__(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=error_response(
                message=f"Tenant with ID {tenant_id} not found",
                error_code="TENANT_NOT_FOUND",
                tenant_id=tenant_id
            ).model_dump()
        )


class TenantAlreadyExistsError(HTTPException):
    """Raised when tenant code or domain already exists"""
    def __init__(self, field: str, value: str, tenant_id: Optional[int] = None):
        super().__init__(
            status_code=status.HTTP_409_CONFLICT,
            detail=error_response(
                message=f"Tenant with {field} '{value}' already exists",
                error_code="TENANT_ALREADY_EXISTS",
                tenant_id=tenant_id
            ).model_dump()
        )


class TenantValidationError(HTTPException):
    """Raised when tenant validation fails"""
    def __init__(self, message: str, tenant_id: Optional[int] = None):
        super().__init__(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=error_response(
                message=message,
                error_code="VALIDATION_ERROR",
                tenant_id=tenant_id
            ).model_dump()
        )


class TenantOperationError(HTTPException):
    """Raised when tenant operation fails"""
    def __init__(self, message: str, error_code: str = "OPERATION_ERROR", tenant_id: Optional[int] = None):
        super().__init__(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=error_response(
                message=message,
                error_code=error_code,
                tenant_id=tenant_id
            ).model_dump()
        )

