"""
Main FastAPI application entry point for Multi-Tenant Scheduling System
"""
from datetime import datetime
import time
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager

from config.database import engine, Base
from config.settings import settings
from core.exception_handlers import register_exception_handlers
from tenant_service.routes import tenant_routes
from authentication_service import routes as auth_routes
from user_management.routes import router as user_management_router
from department_management.routes import router as department_router
from resident_management.routes.resident_routes import router as resident_router
# from audit_service import routes as audit_routes
from scheduling_service.routes import router as scheduling_router
from rotation_service.routes import router as rotation_router
from block_service.routes import router as block_router
from role_management.routes import router as role_management_router
from preference_management.routes.preference_routes import router as preference_router
from analytics_service.routes import router as analytics_router
from report_service.routes import router as reports_router
from help_service.routes import router as help_router
# from chief_resident_management.routes import router as chief_resident_router



@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan events"""
    # Startup: Create database tables
    Base.metadata.create_all(bind=engine)
    yield
    # Shutdown: Cleanup if needed
    pass


# Initialize FastAPI app
app = FastAPI(
    title=settings.APP_NAME,
    description="Microservice architecture for medical residency scheduling",
    version=settings.APP_VERSION,
    docs_url=settings.DOCS_URL,
    redoc_url=settings.REDOC_URL,
    openapi_url=settings.OPENAPI_URL,
    lifespan=lifespan,
    debug=settings.DEBUG
)

# CORS middleware - MUST be added IMMEDIATELY after app creation, before any other middleware
# Handle CORS configuration properly
# Settings parser already converts CORS_ORIGINS to a list
cors_origins = settings.CORS_ORIGINS if isinstance(settings.CORS_ORIGINS, list) else [settings.CORS_ORIGINS]

# Validate: Cannot use "*" with credentials enabled (browser security restriction)
if settings.CORS_ALLOW_CREDENTIALS and "*" in cors_origins:
    import logging
    logger = logging.getLogger(__name__)
    logger.warning(
        "CORS_ALLOW_CREDENTIALS is True but CORS_ORIGINS contains '*'. "
        "This is not allowed by browsers. Please specify exact origins in CORS_ORIGINS. "
        "Falling back to allowing all origins without credentials."
    )
    # Disable credentials if wildcard is used
    cors_allow_credentials = False
else:
    cors_allow_credentials = settings.CORS_ALLOW_CREDENTIALS

# Parse methods and headers
cors_methods = settings.CORS_ALLOW_METHODS if isinstance(settings.CORS_ALLOW_METHODS, list) else ["*"]
cors_headers = settings.CORS_ALLOW_HEADERS if isinstance(settings.CORS_ALLOW_HEADERS, list) else ["*"]

# Add CORS middleware FIRST - This handles OPTIONS preflight requests
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Add middleware to explicitly handle OPTIONS requests and bypass auth
# This ensures OPTIONS preflight requests always succeed before route handlers
# CORSMiddleware will add CORS headers, this just ensures we don't hit route dependencies
@app.middleware("http")
async def handle_options_requests(request: Request, call_next):
    """Handle OPTIONS preflight requests - bypass authentication and route handlers"""
    if request.method == "OPTIONS":
        from fastapi.responses import Response
        # Let the request go through CORSMiddleware first to add CORS headers
        response = await call_next(request)
        # Ensure we return a proper 200 for OPTIONS
        if response.status_code != 200:
            return Response(status_code=200, headers=dict(response.headers))
        return response
    return await call_next(request)

# Register exception handlers
register_exception_handlers(app)

# Include routers
app.include_router(auth_routes.router, prefix="/api/v1")
app.include_router(tenant_routes.router, prefix="/api/v1/tenants", tags=["Tenants"])
app.include_router(user_management_router)
app.include_router(department_router)
app.include_router(resident_router)  # Resident management routes
# app.include_router(audit_routes.router)
app.include_router(scheduling_router)  # Scheduling service routes
app.include_router(rotation_router)  # Rotation management routes
app.include_router(block_router)  # Block management routes
app.include_router(role_management_router)
app.include_router(preference_router)  # Preference management routes
app.include_router(analytics_router)  # Analytics and dashboard routes
app.include_router(reports_router)  # Report service routes
app.include_router(help_router)  # Help service routes
# app.include_router(chief_resident_router)  # Chief Resident management routes



@app.get("/")
async def root():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "service": settings.APP_NAME,
        "version": settings.APP_VERSION
    }

# Request timing middleware
@app.middleware("http")
async def add_process_time_header(request: Request, call_next):
    start_time = time.time()
    response = await call_next(request)
    process_time = time.time() - start_time
    response.headers["X-Process-Time"] = str(round(process_time, 4))
    return response

@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat(),
        "service": "scheduling-system",
        "uptime": "active"
    }

@app.get("/info")
async def info():
    """Application information endpoint"""
    return {
        "service": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "status": "running",
        "timestamp": datetime.utcnow().isoformat(),
        "docs": settings.DOCS_URL,
        "health": "/health",
        "debug": settings.DEBUG
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host=settings.HOST,
        port=settings.PORT,
        reload=settings.RELOAD,
        workers=settings.WORKERS if not settings.RELOAD else 1
    )