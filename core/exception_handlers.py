"""
Exception handlers for FastAPI application
"""
from fastapi import Request, HTTPException, status
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError

from utils.response import error_response
from core.exceptions import UnauthorizedError, ForbiddenError


async def unauthorized_exception_handler(request: Request, exc: UnauthorizedError):
    """Handle UnauthorizedError with 401 status"""
    error_resp = error_response(
        message=exc.detail.get("message", "Authentication required") if isinstance(exc.detail, dict) else str(exc.detail),
        error_code=exc.detail.get("error_code", "UNAUTHORIZED") if isinstance(exc.detail, dict) else "UNAUTHORIZED"
    )
    return JSONResponse(
        status_code=status.HTTP_401_UNAUTHORIZED,
        content=error_resp.model_dump()
    )


async def forbidden_exception_handler(request: Request, exc: ForbiddenError):
    """Handle ForbiddenError with 403 status"""
    error_resp = error_response(
        message=exc.detail.get("message", "Access denied") if isinstance(exc.detail, dict) else str(exc.detail),
        error_code=exc.detail.get("error_code", "FORBIDDEN") if isinstance(exc.detail, dict) else "FORBIDDEN"
    )
    return JSONResponse(
        status_code=status.HTTP_403_FORBIDDEN,
        content=error_resp.model_dump()
    )


async def http_exception_handler(request: Request, exc: HTTPException):
    """Handle HTTP exceptions with standard error format"""
    # If detail is already a dict (ErrorResponse), return it as-is
    if isinstance(exc.detail, dict):
        return JSONResponse(
            status_code=exc.status_code,
            content=exc.detail
        )
    # Otherwise, wrap in standard error format
    error_resp = error_response(
        message=exc.detail or "An error occurred",
        error_code=f"HTTP_{exc.status_code}"
    )
    return JSONResponse(
        status_code=exc.status_code,
        content=error_resp.model_dump()
    )


async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """Handle validation errors with standard error format"""
    import logging
    logger = logging.getLogger(__name__)
    
    logger.error(f"[VALIDATION_ERROR] URL: {request.url}")
    logger.error(f"[VALIDATION_ERROR] Query params: {request.query_params}")
    logger.error(f"[VALIDATION_ERROR] Errors: {exc.errors()}")
    
    error_resp = error_response(
        message="Validation error: " + ", ".join([str(err["msg"]) for err in exc.errors()]),
        error_code="VALIDATION_ERROR"
    )
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content=error_resp.model_dump()
    )


async def general_exception_handler(request: Request, exc: Exception):
    """Handle general exceptions with standard error format"""
    error_resp = error_response(
        message=f"Internal server error: {str(exc)}",
        error_code="INTERNAL_ERROR"
    )
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content=error_resp.model_dump()
    )


def register_exception_handlers(app):
    """
    Register all exception handlers with the FastAPI app.
    
    Args:
        app: FastAPI application instance
    """
    # Register custom exception handlers first (more specific)
    from core.exceptions import UnauthorizedError, ForbiddenError
    app.add_exception_handler(UnauthorizedError, unauthorized_exception_handler)
    app.add_exception_handler(ForbiddenError, forbidden_exception_handler)
    
    # Register standard exception handlers
    app.add_exception_handler(HTTPException, http_exception_handler)
    app.add_exception_handler(RequestValidationError, validation_exception_handler)
    app.add_exception_handler(Exception, general_exception_handler)

