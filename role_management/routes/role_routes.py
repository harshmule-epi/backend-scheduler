"""
FastAPI routes for Role Management
"""
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query, Path, Request
from sqlalchemy.orm import Session

from config.database import get_db
from rbac.middleware.dependencies import (
    require_permission,
    get_rbac_context,
)
from rbac.schema import RBACContext
from rbac.constants.permissions import (
    PERMISSION_ROLE_CREATE,
    PERMISSION_ROLE_UPDATE,
    PERMISSION_ROLE_VIEW,
    PERMISSION_ROLE_DELETE,
    PERMISSION_ROLE_ASSIGN,
)
from role_management.services.role_service import RoleService
from role_management.schemas.role_schema import (
    RoleCreate,
    RoleUpdate,
    RoleResponse,
    RoleListResponse,
    RoleFilterParams,
    UserRoleAssignRequest,
    UserRoleResponse,
    UserRoleListResponse,
)
from utils.response import success_response, SuccessResponse
from core.exceptions import NotFoundError, ConflictError, ValidationError
from utils.audit_logger import log_audit_event
from audit_service.schemas import ActionType, ActionCategory, ResourceType, Severity


router = APIRouter(prefix="/api/v1/roles", tags=["Role Management"])


def get_role_service(
    rbac_context: RBACContext = Depends(get_rbac_context),
    db: Session = Depends(get_db)
) -> RoleService:
    """
    Factory function to create role service with tenant context.
    
    Args:
        rbac_context: RBAC context from JWT
        db: Database session
        
    Returns:
        RoleService instance
    """
    tenant_id = rbac_context.user.tenant_id
    return RoleService(db, tenant_id)


# ============================================================================
# ROLE MANAGEMENT ENDPOINTS
# ============================================================================

@router.post(
    "",
    response_model=SuccessResponse[RoleResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Create role",
    description="Create a new role. Requires role:create permission."
)
async def create_role(
    role_data: RoleCreate,
    request: Request,
    rbac_context: RBACContext = Depends(require_permission(PERMISSION_ROLE_CREATE, "role")),
    service: RoleService = Depends(get_role_service),
    db: Session = Depends(get_db)
):
    """
    Create a new role.
    Role name must be unique inside the tenant.
    """
    try:
        role = service.create_role(
            user_context=rbac_context.user,
            role_data=role_data
        )
        
        # Audit logging
        log_audit_event(
            db=db,
            user_context=rbac_context.user,
            resource_type=ResourceType.ROLE,
            resource_id=role.id,
            action_type=ActionType.CREATE,
            action_category=ActionCategory.USER_MANAGEMENT,
            new_value=role.model_dump(),
            description=f"Created role: {role.role_code}",
            request=request,
            severity=Severity.INFO
        )
        
        return success_response(
            message="Role created successfully",
            data=role,
            tenant_id=rbac_context.user.tenant_id
        )
    except ConflictError as e:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(e)
        )
    except ValidationError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to create role: {str(e)}"
        )


@router.put(
    "/{role_id}",
    response_model=SuccessResponse[RoleResponse],
    status_code=status.HTTP_200_OK,
    summary="Update role",
    description="Update an existing role. Requires role:update permission."
)
async def update_role(
    role_id: int = Path(..., description="Role ID"),
    role_data: RoleUpdate = ...,
    request: Request = None,
    rbac_context: RBACContext = Depends(require_permission(PERMISSION_ROLE_UPDATE, "role")),
    service: RoleService = Depends(get_role_service),
    db: Session = Depends(get_db)
):
    """
    Update an existing role.
    """
    try:
        # Get old value for audit
        old_role = service.get_role(rbac_context.user, role_id)
        old_value = old_role.model_dump()
        
        role = service.update_role(
            user_context=rbac_context.user,
            role_id=role_id,
            role_data=role_data
        )
        
        # Audit logging
        log_audit_event(
            db=db,
            user_context=rbac_context.user,
            resource_type=ResourceType.ROLE,
            resource_id=role_id,
            action_type=ActionType.UPDATE,
            action_category=ActionCategory.USER_MANAGEMENT,
            old_value=old_value,
            new_value=role.model_dump(),
            description=f"Updated role: {role.role_code}",
            request=request,
            severity=Severity.INFO
        )
        
        return success_response(
            message="Role updated successfully",
            data=role,
            tenant_id=rbac_context.user.tenant_id
        )
    except NotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e)
        )
    except ValidationError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to update role: {str(e)}"
        )


@router.get(
    "/{role_id}",
    response_model=SuccessResponse[RoleResponse],
    status_code=status.HTTP_200_OK,
    summary="Get role",
    description="Get role details by ID. Requires role:view permission."
)
async def get_role(
    role_id: int = Path(..., description="Role ID"),
    rbac_context: RBACContext = Depends(require_permission(PERMISSION_ROLE_VIEW, "role")),
    service: RoleService = Depends(get_role_service)
):
    """
    Get role by ID.
    """
    try:
        role = service.get_role(
            user_context=rbac_context.user,
            role_id=role_id
        )
        
        return success_response(
            message="Role retrieved successfully",
            data=role,
            tenant_id=rbac_context.user.tenant_id
        )
    except NotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e)
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get role: {str(e)}"
        )


@router.get(
    "",
    response_model=SuccessResponse[RoleListResponse],
    status_code=status.HTTP_200_OK,
    summary="List roles",
    description="List all roles (tenant-scoped) with pagination and filtering. Requires role:view permission."
)
async def list_roles(
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(10, ge=1, le=100, description="Items per page"),
    status_filter: Optional[str] = Query(None, alias="status", description="Filter by status (ACTIVE/INACTIVE)"),
    role_level: Optional[str] = Query(None, description="Filter by role level"),
    is_system_role: Optional[bool] = Query(None, description="Filter by system role flag"),
    search: Optional[str] = Query(None, description="Search term (role_code or role_name)"),
    rbac_context: RBACContext = Depends(require_permission(PERMISSION_ROLE_VIEW, "role")),
    service: RoleService = Depends(get_role_service)
):
    """
    List all roles with pagination and filtering.
    """
    try:
        filters = RoleFilterParams(
            status=status_filter,
            role_level=role_level,
            is_system_role=is_system_role,
            search=search
        )
        
        result = service.list_roles(
            user_context=rbac_context.user,
            page=page,
            page_size=page_size,
            filters=filters
        )
        
        return success_response(
            message=f"Retrieved {len(result.items)} role(s)",
            data=result,
            tenant_id=rbac_context.user.tenant_id
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to list roles: {str(e)}"
        )


@router.delete(
    "/{role_id}",
    response_model=SuccessResponse[RoleResponse],
    status_code=status.HTTP_200_OK,
    summary="Deactivate role",
    description="Deactivate a role (soft delete). Cannot deactivate if assigned to any user. Requires role:delete permission."
)
async def deactivate_role(
    role_id: int = Path(..., description="Role ID"),
    request: Request = None,
    rbac_context: RBACContext = Depends(require_permission(PERMISSION_ROLE_DELETE, "role")),
    service: RoleService = Depends(get_role_service),
    db: Session = Depends(get_db)
):
    """
    Deactivate a role (soft delete).
    Role cannot be deactivated if assigned to any user.
    """
    try:
        # Get old value for audit
        old_role = service.get_role(rbac_context.user, role_id)
        old_value = old_role.model_dump()
        
        role = service.deactivate_role(
            user_context=rbac_context.user,
            role_id=role_id
        )
        
        # Audit logging
        log_audit_event(
            db=db,
            user_context=rbac_context.user,
            resource_type=ResourceType.ROLE,
            resource_id=role_id,
            action_type=ActionType.DELETE,
            action_category=ActionCategory.USER_MANAGEMENT,
            old_value=old_value,
            new_value=role.model_dump(),
            description=f"Deactivated role: {role.role_code}",
            request=request,
            severity=Severity.INFO
        )
        
        return success_response(
            message="Role deactivated successfully",
            data=role,
            tenant_id=rbac_context.user.tenant_id
        )
    except NotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e)
        )
    except ValidationError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to deactivate role: {str(e)}"
        )


# ============================================================================
# USER ROLE ASSIGNMENT ENDPOINTS
# ============================================================================

@router.post(
    "/users/{user_id}/roles",
    response_model=SuccessResponse[UserRoleResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Assign role to user",
    description="Assign a role to a user. Requires role:assign permission."
)
async def assign_role_to_user(
    user_id: int = Path(..., description="User ID"),
    request_data: UserRoleAssignRequest = ...,
    request: Request = None,
    rbac_context: RBACContext = Depends(require_permission(PERMISSION_ROLE_ASSIGN, "role")),
    service: RoleService = Depends(get_role_service),
    db: Session = Depends(get_db)
):
    """
    Assign a role to a user.
    """
    try:
        # Update context with user_id from path
        rbac_context.requested_user_id = user_id
        
        user_role = service.assign_role_to_user(
            user_context=rbac_context.user,
            user_id=user_id,
            role_id=request_data.role_id
        )
        
        # Audit logging
        log_audit_event(
            db=db,
            user_context=rbac_context.user,
            resource_type=ResourceType.USER,
            resource_id=user_id,
            action_type=ActionType.UPDATE,
            action_category=ActionCategory.USER_MANAGEMENT,
            new_value={"role_id": request_data.role_id, "role_code": user_role.role_code},
            description=f"Assigned role {user_role.role_code} to user {user_id}",
            request=request,
            severity=Severity.INFO
        )
        
        return success_response(
            message=f"Role {user_role.role_code} assigned to user successfully",
            data=user_role,
            tenant_id=rbac_context.user.tenant_id
        )
    except NotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e)
        )
    except ValidationError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to assign role: {str(e)}"
        )


@router.get(
    "/users/{user_id}/roles",
    response_model=SuccessResponse[UserRoleListResponse],
    status_code=status.HTTP_200_OK,
    summary="Get user roles",
    description="Get all roles assigned to a user. Requires role:view permission."
)
async def get_user_roles(
    user_id: int = Path(..., description="User ID"),
    rbac_context: RBACContext = Depends(require_permission(PERMISSION_ROLE_VIEW, "role")),
    service: RoleService = Depends(get_role_service)
):
    """
    Get all roles assigned to a user.
    """
    try:
        # Update context with user_id from path
        rbac_context.requested_user_id = user_id
        
        result = service.get_user_roles(
            user_context=rbac_context.user,
            user_id=user_id
        )
        
        return success_response(
            message=f"Retrieved {len(result.roles)} role(s) for user",
            data=result,
            tenant_id=rbac_context.user.tenant_id
        )
    except NotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e)
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get user roles: {str(e)}"
        )


@router.delete(
    "/users/{user_id}/roles/{role_id}",
    response_model=SuccessResponse[dict],
    status_code=status.HTTP_200_OK,
    summary="Remove role from user",
    description="Remove a role from a user. Requires role:assign permission."
)
async def remove_role_from_user(
    user_id: int = Path(..., description="User ID"),
    role_id: int = Path(..., description="Role ID"),
    request: Request = None,
    rbac_context: RBACContext = Depends(require_permission(PERMISSION_ROLE_ASSIGN, "role")),
    service: RoleService = Depends(get_role_service),
    db: Session = Depends(get_db)
):
    """
    Remove a role from a user.
    """
    try:
        # Update context with user_id from path
        rbac_context.requested_user_id = user_id
        
        result = service.remove_role_from_user(
            user_context=rbac_context.user,
            user_id=user_id,
            role_id=role_id
        )
        
        # Audit logging
        log_audit_event(
            db=db,
            user_context=rbac_context.user,
            resource_type=ResourceType.USER,
            resource_id=user_id,
            action_type=ActionType.UPDATE,
            action_category=ActionCategory.USER_MANAGEMENT,
            old_value={"role_id": role_id},
            description=f"Removed role {role_id} from user {user_id}",
            request=request,
            severity=Severity.INFO
        )
        
        return success_response(
            message="Role removed from user successfully",
            data=result,
            tenant_id=rbac_context.user.tenant_id
        )
    except NotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e)
        )
    except ValidationError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to remove role: {str(e)}"
        )

