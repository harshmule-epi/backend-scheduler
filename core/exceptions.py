"""
Custom exceptions for the application
"""
from fastapi import HTTPException, status
from utils.response import error_response


class BaseAPIException(HTTPException):
    """Base exception for API errors"""
    def __init__(self, status_code: int, message: str, error_code: str):
        super().__init__(
            status_code=status_code,
            detail=error_response(message=message, error_code=error_code).model_dump()
        )


class UnauthorizedError(BaseAPIException):
    """Raised when authentication is required or invalid"""
    def __init__(self, message: str = "Authentication required"):
        super().__init__(
            status_code=status.HTTP_401_UNAUTHORIZED,
            message=message,
            error_code="UNAUTHORIZED"
        )


class ForbiddenError(BaseAPIException):
    """Raised when user doesn't have required permissions"""
    def __init__(self, message: str = "Access denied"):
        super().__init__(
            status_code=status.HTTP_403_FORBIDDEN,
            message=message,
            error_code="FORBIDDEN"
        )


class NotFoundError(BaseAPIException):
    """Raised when resource is not found"""
    def __init__(self, message: str = "Resource not found", error_code: str = "NOT_FOUND"):
        super().__init__(
            status_code=status.HTTP_404_NOT_FOUND,
            message=message,
            error_code=error_code
        )


class ValidationError(BaseAPIException):
    """Raised when validation fails"""
    def __init__(self, message: str = "Validation error"):
        super().__init__(
            status_code=status.HTTP_400_BAD_REQUEST,
            message=message,
            error_code="VALIDATION_ERROR"
        )


class ConflictError(BaseAPIException):
    """Raised when resource conflict occurs"""
    def __init__(self, message: str = "Resource conflict", error_code: str = "CONFLICT"):
        super().__init__(
            status_code=status.HTTP_409_CONFLICT,
            message=message,
            error_code=error_code
        )

