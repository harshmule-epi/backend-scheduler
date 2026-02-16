"""
FastAPI routes for Help Service
"""

from fastapi import APIRouter, HTTPException, status, Query, Path
from typing import Optional

from .service import HelpService
from .schemas import (
    ModuleHelpResponse,
    SubsectionHelpResponse,
    ModuleListResponse,
    HelpSearchRequest,
    HelpSearchResponse
)
from utils.response import success_response, SuccessResponse


router = APIRouter(prefix="/api/v1/help", tags=["Help"])


def get_help_service() -> HelpService:
    """Factory function to create help service"""
    return HelpService()


@router.get(
    "/modules",
    response_model=SuccessResponse[ModuleListResponse],
    status_code=status.HTTP_200_OK,
    summary="List all available modules with full details",
    description="Get a list of all modules with complete detailed help content. This endpoint returns the same data structure as the individual module endpoint for all modules in one call, avoiding multiple API requests."
)
async def list_modules():
    """
    Get list of all available help modules with complete detailed data.
    
    Returns the same data structure as GET /modules/{module_name} for each module, including:
    - Module name and overview
    - Key concepts
    - Features
    - All subsections with their complete data
    
    This allows frontend to fetch all module information in a single API call,
    getting the exact same data structure as calling individual module endpoints,
    eliminating the need for multiple API requests.
    """
    try:
        service = get_help_service()
        modules_with_details = service.get_all_modules_with_details()
        
        return success_response(
            message=f"Retrieved {len(modules_with_details)} module(s) with complete details",
            data={
                "modules": modules_with_details,
                "count": len(modules_with_details)
            }
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve modules: {str(e)}"
        )


@router.get(
    "/modules/{module_name}",
    response_model=SuccessResponse[ModuleHelpResponse],
    status_code=status.HTTP_200_OK,
    summary="Get module help",
    description="Get detailed help content for a specific module."
)
async def get_module_help(
    module_name: str = Path(..., description="Module name (e.g., 'role', 'resident', 'schedule')")
):
    """
    Get help content for a specific module.
    
    Examples:
    - /api/v1/help/modules/role
    - /api/v1/help/modules/resident
    - /api/v1/help/modules/schedule
    """
    try:
        service = get_help_service()
        help_content = service.get_module_help(module_name)
        
        if not help_content or help_content.get("overview", "").startswith("Help content"):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Help content not found for module: {module_name}"
            )
        
        return success_response(
            message=f"Retrieved help content for {module_name}",
            data=help_content
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve help content: {str(e)}"
        )


@router.get(
    "/modules/{module_name}/subsections/{subsection}",
    response_model=SuccessResponse[SubsectionHelpResponse],
    status_code=status.HTTP_200_OK,
    summary="Get subsection help",
    description="Get help content for a specific subsection within a module."
)
async def get_subsection_help(
    module_name: str = Path(..., description="Module name"),
    subsection: str = Path(..., description="Subsection name (e.g., 'role_levels', 'pgy_levels')")
):
    """
    Get help content for a specific subsection.
    
    Examples:
    - /api/v1/help/modules/role/subsections/role_levels
    - /api/v1/help/modules/resident/subsections/pgy_levels
    """
    try:
        service = get_help_service()
        help_content = service.get_subsection_help(module_name, subsection)
        
        if not help_content or help_content.get("content", "").startswith("Help content"):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Help content not found for subsection {subsection} in module {module_name}"
            )
        
        return success_response(
            message=f"Retrieved help content for {subsection} in {module_name}",
            data=help_content
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve subsection help: {str(e)}"
        )


@router.get(
    "/search",
    response_model=SuccessResponse[HelpSearchResponse],
    status_code=status.HTTP_200_OK,
    summary="Search help content",
    description="Search help content across all modules or within a specific module."
)
async def search_help(
    query: str = Query(..., description="Search query"),
    module: Optional[str] = Query(None, description="Optional module name to limit search")
):
    """
    Search help content.
    
    Examples:
    - /api/v1/help/search?query=role
    - /api/v1/help/search?query=schedule&module=schedule
    """
    try:
        service = get_help_service()
        results = service.search_help(query, module)
        
        return success_response(
            message=f"Found {len(results)} result(s) for query: {query}",
            data={
                "results": results,
                "count": len(results),
                "query": query
            }
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to search help content: {str(e)}"
        )


@router.post(
    "/search",
    response_model=SuccessResponse[HelpSearchResponse],
    status_code=status.HTTP_200_OK,
    summary="Search help content (POST)",
    description="Search help content using POST method with request body."
)
async def search_help_post(
    request: HelpSearchRequest
):
    """
    Search help content using POST method.
    """
    try:
        service = get_help_service()
        results = service.search_help(request.query, request.module)
        
        return success_response(
            message=f"Found {len(results)} result(s) for query: {request.query}",
            data={
                "results": results,
                "count": len(results),
                "query": request.query
            }
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to search help content: {str(e)}"
        )

