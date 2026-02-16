"""
Analytics Service Routes
API endpoints for analytics and dashboard data.
"""

from fastapi import APIRouter, Depends, HTTPException, status, Header, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Session
from typing import Optional

from config.database import get_async_db, get_db
from rbac.middleware.dependencies import require_role
from rbac.schema import RBACContext
# Note: Using direct schema returns instead of success_response wrapper to match other routes

from .schemas import (
    DashboardStatisticsResponse,
    ScheduleAnalyticsResponse,
    ViolationTrendsResponse,
    ResidentWorkloadAnalyticsResponse,
    RotationUtilizationResponse,
    FairnessScoreTrendsResponse,
    ViolationSummaryResponse,
    FairnessBreakdownResponse
)
from .service import (
    get_dashboard_statistics,
    get_schedule_analytics,
    get_violation_trends,
    get_resident_workload_analytics,
    get_rotation_utilization,
    get_fairness_score_trends,
    get_violation_summary,
    get_fairness_breakdown
)

router = APIRouter(prefix="/api/v1/analytics", tags=["Analytics"])

# Role requirement for analytics - Most roles can view analytics
require_analytics_role = require_role([
    "CHIEF_RESIDENT", "PROGRAM_DIRECTOR", "TENANT_ADMIN", 
    "PLATFORM_ADMIN", "VIEWER"
])


def get_department_id_from_header(
    x_department_id: Optional[str] = Header(None, alias="X-Department-Id", description="Department ID")
) -> int:
    """
    Extract department_id from X-Department-Id header.
    
    Args:
        x_department_id: Department ID from header
        
    Returns:
        Department ID as integer
        
    Raises:
        HTTPException: If department_id header is missing or invalid
    """
    if not x_department_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Missing X-Department-Id header"
        )
    
    try:
        department_id = int(x_department_id)
        if department_id <= 0:
            raise ValueError("Department ID must be positive")
        return department_id
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid department_id in header: {x_department_id}. Must be a positive integer."
        )


@router.get("/dashboard", response_model=DashboardStatisticsResponse)
async def get_dashboard_statistics_endpoint(
    academic_year: Optional[str] = Query(None, description="Filter by academic year (e.g., 2025-2026)"),
    db: AsyncSession = Depends(get_async_db),
    rbac_context: RBACContext = Depends(require_analytics_role),
    sync_db: Session = Depends(get_db),  # Required for RBAC middleware
    department_id: int = Depends(get_department_id_from_header)
):
    """
    Get overall dashboard statistics for the department.
    
    Returns:
        - Total residents, rotations, blocks
        - Active schedules count
        - Total assignments and violations
        - Average success rate
        - Residents by PGY level
        - Violations by severity
    
    Query Parameters:
        - academic_year: Optional academic year filter (e.g., "2025-2026")
    
    Headers:
        - X-Department-Id: Department ID (required)
    """
    # Get tenant_id from RBAC context
    tenant_id = rbac_context.user.tenant_id
    
    if not tenant_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Missing tenant_id in user context"
        )
    
    # Convert to integers
    tenant_id = int(tenant_id)
    
    try:
        statistics = await get_dashboard_statistics(db, tenant_id, department_id, academic_year)
        return DashboardStatisticsResponse(**statistics)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve dashboard statistics: {str(e)}"
        )


@router.get("/schedules", response_model=ScheduleAnalyticsResponse)
async def get_schedule_analytics_endpoint(
    schedule_run_id: Optional[int] = Query(None, description="Schedule run ID (uses latest published if not provided)"),
    db: AsyncSession = Depends(get_async_db),
    rbac_context: RBACContext = Depends(require_analytics_role),
    sync_db: Session = Depends(get_db),
    department_id: int = Depends(get_department_id_from_header)
):
    """
    Get schedule analytics for the department.
    Returns schedule data for current block + next 6 blocks (7 blocks total).
    Data is formatted cohort-wise and block-wise for UI display.
    
    Returns:
        - Current block information (based on today's date)
        - List of blocks (current + next 6)
        - Cohort-wise resident assignments
        - Schedule statistics
    
    Query Parameters:
        - schedule_run_id: Optional schedule run ID (default: latest published schedule)
    
    Headers:
        - X-Department-Id: Department ID (required)
    """
    # Get tenant_id from RBAC context
    tenant_id = rbac_context.user.tenant_id
    
    if not tenant_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Missing tenant_id in user context"
        )
    
    # Convert to integers
    tenant_id = int(tenant_id)
    
    try:
        analytics = await get_schedule_analytics(db, tenant_id, department_id, schedule_run_id)
        return ScheduleAnalyticsResponse(**analytics)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve schedule analytics: {str(e)}"
        )


@router.get("/violations", response_model=ViolationTrendsResponse)
async def get_violation_trends_endpoint(
    period_type: str = Query("block-wise", description="Type of period: block-wise, monthly, or academic-year"),
    academic_year: Optional[str] = Query(None, description="Filter by academic year (e.g., '2025-2026')"),
    db: AsyncSession = Depends(get_async_db),
    rbac_context: RBACContext = Depends(require_analytics_role),
    sync_db: Session = Depends(get_db),
    department_id: int = Depends(get_department_id_from_header)
):
    """
    Get violation trends for the department.
    
    Returns:
        - Violation trends by period (block-wise, monthly, or academic-year)
        - Total violations
        - Violations by rule code
        - Violations by severity
    
    Query Parameters:
        - period_type: Type of period grouping (default: "block-wise")
        - academic_year: Optional academic year filter
    
    Headers:
        - X-Department-Id: Department ID (required)
    """
    # Get tenant_id from RBAC context
    tenant_id = rbac_context.user.tenant_id
    
    if not tenant_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Missing tenant_id in user context"
        )
    
    # Convert to integers
    tenant_id = int(tenant_id)
    
    # Validate period_type
    valid_periods = ["block-wise", "monthly", "academic-year"]
    if period_type not in valid_periods:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid period_type: {period_type}. Must be one of: {', '.join(valid_periods)}"
        )
    
    try:
        trends = await get_violation_trends(db, tenant_id, department_id, period_type, academic_year)
        return ViolationTrendsResponse(**trends)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve violation trends: {str(e)}"
        )


@router.get("/workload", response_model=ResidentWorkloadAnalyticsResponse)
async def get_resident_workload_analytics_endpoint(
    schedule_run_id: Optional[int] = Query(None, description="Schedule run ID (uses latest published if not provided)"),
    academic_year: Optional[str] = Query(None, description="Filter by academic year (e.g., 2025-2026)"),
    db: AsyncSession = Depends(get_async_db),
    rbac_context: RBACContext = Depends(require_analytics_role),
    sync_db: Session = Depends(get_db),
    department_id: int = Depends(get_department_id_from_header)
):
    """
    Get resident workload analytics for the department.
    
    Returns:
        - Workload data for each resident
        - Average assignments per resident
        - Average workload score
        - Workload statistics by PGY level
        - Residents categorized by workload (High, Medium, Low)
    
    Query Parameters:
        - schedule_run_id: Optional schedule run ID (default: latest published schedule)
        - academic_year: Optional academic year filter (e.g., "2025-2026")
    
    Headers:
        - X-Department-Id: Department ID (required)
    """
    # Get tenant_id from RBAC context
    tenant_id = rbac_context.user.tenant_id
    
    if not tenant_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Missing tenant_id in user context"
        )
    
    # Convert to integers
    tenant_id = int(tenant_id)
    
    try:
        analytics = await get_resident_workload_analytics(db, tenant_id, department_id, schedule_run_id, academic_year)
        return ResidentWorkloadAnalyticsResponse(**analytics)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve resident workload analytics: {str(e)}"
        )


@router.get("/rotation-utilization", response_model=RotationUtilizationResponse)
async def get_rotation_utilization_endpoint(
    schedule_run_id: Optional[int] = Query(None, description="Schedule run ID (uses latest published if not provided)"),
    db: AsyncSession = Depends(get_async_db),
    rbac_context: RBACContext = Depends(require_analytics_role),
    sync_db: Session = Depends(get_db),
    department_id: int = Depends(get_department_id_from_header)
):
    """
    Get rotation utilization analytics for the department.
    
    Returns:
        - Utilization data for each rotation
        - Average utilization percentage
        - Count of under-utilized, over-utilized, and optimally utilized rotations
        - Utilization by category
    
    Query Parameters:
        - schedule_run_id: Optional schedule run ID (default: latest published schedule)
    
    Headers:
        - X-Department-Id: Department ID (required)
    """
    # Get tenant_id from RBAC context
    tenant_id = rbac_context.user.tenant_id
    
    if not tenant_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Missing tenant_id in user context"
        )
    
    # Convert to integers
    tenant_id = int(tenant_id)
    
    try:
        analytics = await get_rotation_utilization(db, tenant_id, department_id, schedule_run_id)
        return RotationUtilizationResponse(**analytics)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve rotation utilization analytics: {str(e)}"
        )


@router.get("/fairness", response_model=FairnessScoreTrendsResponse)
async def get_fairness_score_trends_endpoint(
    period_type: str = Query("academic-year", description="Type of period: academic-year or monthly"),
    db: AsyncSession = Depends(get_async_db),
    rbac_context: RBACContext = Depends(require_analytics_role),
    sync_db: Session = Depends(get_db),
    department_id: int = Depends(get_department_id_from_header)
):
    """
    Get fairness score trends for the department.
    
    Returns:
        - Fairness score trends by period
        - Average fairness score
        - Fairness scores by academic year
        - Score distribution by ranges
    
    Query Parameters:
        - period_type: Type of period grouping (default: "academic-year")
    
    Headers:
        - X-Department-Id: Department ID (required)
    """
    # Get tenant_id from RBAC context
    tenant_id = rbac_context.user.tenant_id
    
    if not tenant_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Missing tenant_id in user context"
        )
    
    # Convert to integers
    tenant_id = int(tenant_id)
    
    # Validate period_type
    valid_periods = ["academic-year", "monthly"]
    if period_type not in valid_periods:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid period_type: {period_type}. Must be one of: {', '.join(valid_periods)}"
        )
    
    try:
        trends = await get_fairness_score_trends(db, tenant_id, department_id, period_type)
        return FairnessScoreTrendsResponse(**trends)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve fairness score trends: {str(e)}"
        )


@router.get("/violation-summary", response_model=ViolationSummaryResponse)
async def get_violation_summary_endpoint(
    schedule_run_id: Optional[int] = Query(None, description="Schedule run ID (uses latest published if not provided)"),
    db: AsyncSession = Depends(get_async_db),
    rbac_context: RBACContext = Depends(require_analytics_role),
    sync_db: Session = Depends(get_db),
    department_id: int = Depends(get_department_id_from_header)
):
    """
    Get violation summary for the department.
    Groups violations by type/category for dashboard display.
    
    Returns:
        - Total violations count
        - Unresolved violations count
        - List of violations grouped by type (e.g., "Consecutive Night Shifts", "Overallocated ICU")
        - Each violation type includes count and severity
    
    Query Parameters:
        - schedule_run_id: Optional schedule run ID (default: latest published schedule)
    
    Headers:
        - X-Department-Id: Department ID (required)
    """
    # Get tenant_id from RBAC context
    tenant_id = rbac_context.user.tenant_id
    
    if not tenant_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Missing tenant_id in user context"
        )
    
    # Convert to integers
    tenant_id = int(tenant_id)
    
    try:
        summary = await get_violation_summary(db, tenant_id, department_id, schedule_run_id)
        return ViolationSummaryResponse(**summary)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve violation summary: {str(e)}"
        )


@router.get("/fairness-breakdown", response_model=FairnessBreakdownResponse)
async def get_fairness_breakdown_endpoint(
    schedule_run_id: Optional[int] = Query(None, description="Schedule run ID (uses latest published, then latest completed if not provided)"),
    db: AsyncSession = Depends(get_async_db),
    rbac_context: RBACContext = Depends(require_analytics_role),
    sync_db: Session = Depends(get_db),
    department_id: int = Depends(get_department_id_from_header)
):
    """
    Get fairness breakdown per resident for a schedule run.
    - Uses latest published schedule if schedule_run_id not provided.
    - If no published schedule, uses latest completed schedule.
    - Returns component scores (0-1) for workload, night, weekend, ICU, elective, vacation, and overall.
    """
    tenant_id = rbac_context.user.tenant_id
    
    if not tenant_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Missing tenant_id in user context"
        )
    
    tenant_id = int(tenant_id)
    
    try:
        breakdown = await get_fairness_breakdown(db, tenant_id, department_id, schedule_run_id)
        return FairnessBreakdownResponse(**breakdown)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve fairness breakdown: {str(e)}"
        )

