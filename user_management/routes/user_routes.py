"""
User Management Routes - FastAPI endpoints for user CRUD operations
"""
from typing import Optional, List
from fastapi import APIRouter, Depends, HTTPException, status, Query, Path, Request
import logging
import traceback
from sqlalchemy.orm import Session
from sqlalchemy.ext.asyncio import AsyncSession

from config.database import get_db, get_async_db
from rbac.middleware.dependencies import (
    extract_user_context_from_jwt,
    require_permission,
    require_operation,
)
from rbac.schema import UserContext, RBACContext
from rbac.constants.permissions import (
    PERMISSION_USER_CREATE,
    PERMISSION_USER_UPDATE,
    PERMISSION_USER_VIEW,
    PERMISSION_USER_ACTIVATE,
    PERMISSION_USER_DEACTIVATE,
    PERMISSION_USER_SOFT_DELETE,
    PERMISSION_USER_CREATE_CHIEF_RESIDENT,
    PERMISSION_RESIDENT_CREATE,
    PERMISSION_USER_PROFILE_VIEW
)
from user_management.service.user_service import UserService
from user_management.schema.user_request import (
    InitialAdminRegisterRequest,
    UserCreateRequest,
    UserUpdateRequest,
    UserPatchRequest,
    UserListQueryParams,
    GrantAccessRequest,
    RevokeAccessRequest,
    UserProfileUpdateRequest,
    UserPreferencesRequest,
    UserSettingsRequest,
    ChiefResidentRegisterRequest,
    RegistrationRequest,
)
from user_management.schema.user_response import (
    UserResponse,
    UserListResponse,
    UserStatusResponse,
    UserAccessControlResponse,
    UserAccessControlListResponse,
    PermissionCheckResponse,
    UserProfileResponse,
)
from user_management.core.exceptions import (
    UserNotFoundError,
    UserAlreadyExistsError,
    InvalidRoleError,
    RoleHierarchyError,
    UserStatusError,
)
from utils.response import success_response, SuccessResponse

# Create router
router = APIRouter(prefix="/api/v1/users", tags=["User Management"])


def get_user_service(db: Session = Depends(get_db)) -> UserService:
    """Dependency to get user service"""
    return UserService(db)


# ============================================================================
# PUBLIC ENDPOINT (No authentication required)
# ============================================================================

@router.post(
    "/register-initial-users",
    response_model=SuccessResponse[UserResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Register Admin User",
    description="Register an admin user for a tenant. This is a public endpoint (no authentication required). Multiple admins can be registered per tenant."
)
async def register_initial_admin(
    request: UserCreateRequest,
    service: UserService = Depends(get_user_service)
):
    # Deprecated: Use unified `/register` endpoint instead.
    raise HTTPException(
        status_code=status.HTTP_410_GONE,
        detail="/register-initial-users is deprecated. Use /api/v1/users/register for all public registrations."
    )


@router.post(
    "/register",
    response_model=SuccessResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Unified Registration",
    description="Unified public registration endpoint for Tenant Admins and Chief Residents."
)
async def register(
    request_data: RegistrationRequest,
    http_request: Request,
    service: UserService = Depends(get_user_service)
):
    """Unified registration entry point. Uses `UserService.register_public_user` to
    create a core user and tenant-specific entries (and resident record when needed)."""
    try:
        user = service.register_public_user(
            tenant_id=request_data.tenant_id,
            username=request_data.username,
            email=request_data.email,
            password=request_data.password,
            first_name=request_data.first_name,
            last_name=request_data.last_name,
            phone=request_data.phone,
            avatar=request_data.avatar,
            role_code=request_data.role_code,
            department_ids=request_data.department_ids,
            pgy_level=getattr(request_data, 'pgy_level', None),
            cohort=getattr(request_data, 'cohort', None),
            track=getattr(request_data, 'track', None),
        )

        # Get department IDs from the request (already provided in registration)
        user_department_ids = request_data.department_ids

        user_response = UserResponse(
            id=user.id,
            tenant_id=user.tenant_id,
            username=user.username,
            email=user.email,
            first_name=user.first_name,
            last_name=user.last_name,
            phone=user.phone,
            avatar=user.avatar,
            role_id=user.role_id,
            role_code=user.role.role_code if user.role else None,
            role_name=user.role.role_name if user.role else None,
            status=user.status,
            department_ids=user_department_ids,
            auth_provider=user.auth_provider,
            email_verified=user.email_verified,
            two_factor_enabled=user.two_factor_enabled,
            last_login=user.last_login,
            created_at=user.created_at,
            updated_at=user.updated_at,
            created_by=user.created_by,
            updated_by=user.updated_by
        )

        return success_response(
            message="User registered successfully",
            data=user_response,
            tenant_id=user.tenant_id,
            department_ids=user_department_ids
        )
    except UserAlreadyExistsError as e:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(e.detail)
        )
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        logger = logging.getLogger(__name__)
        tb = traceback.format_exc()
        logger.error(f"Unified registration failed: {repr(e)}\n{tb}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to register user: {repr(e)}"
        )


# ============================================================================
# AUTHENTICATED ENDPOINTS (JWT + RBAC required)
# ============================================================================

@router.post(
    "",
    response_model=SuccessResponse[UserResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Create User",
    description="Create a new user (except initial admin). Requires JWT and user:create permission."
)
async def create_user(
    request: UserCreateRequest,
    http_request: Request,
    rbac_context: RBACContext = Depends(require_permission(PERMISSION_USER_CREATE, "user")),
    service: UserService = Depends(get_user_service)
):
    """Create a new user with RBAC validation"""
    try:
        user = service.create_user(
            user_context=rbac_context.user,
            username=request.username,
            email=request.email,
            password=request.password,
            first_name=request.first_name,
            last_name=request.last_name,
            phone=request.phone,
            avatar=request.avatar,
            role_code=request.role_code,
            department_ids=request.department_ids,
            tenant_id=request.tenant_id,
            pgy_level=request.pgy_level,
            cohort=request.cohort,
            track=request.track
        )

        # Get department IDs from the request (already provided in creation)
        dept_ids = request.department_ids

        user_response = UserResponse(
            id=user.id,
            tenant_id=user.tenant_id,
            username=user.username,
            email=user.email,
            first_name=user.first_name,
            last_name=user.last_name,
                phone=user.phone,
                avatar=user.avatar,
                role_id=user.role_id,
            role_code=user.role.role_code if user.role else None,
            role_name=user.role.role_name if user.role else None,
            status=user.status,
            department_ids=dept_ids,
            auth_provider=user.auth_provider,
            email_verified=user.email_verified,
            two_factor_enabled=user.two_factor_enabled,
            last_login=user.last_login,
            created_at=user.created_at,
            updated_at=user.updated_at,
            created_by=user.created_by,
            updated_by=user.updated_by
        )
        
        return success_response(
            message="User created successfully",
            data=user_response,
            tenant_id=rbac_context.user.tenant_id,
            department_ids=rbac_context.user.department_ids
        )
    except UserAlreadyExistsError as e:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(e.detail)
        )
    except (InvalidRoleError, RoleHierarchyError) as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e.detail)
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to create user: {str(e)}"
        )


@router.get(
    "",
    response_model=SuccessResponse[UserListResponse],
    summary="List Users",
    description="List users with pagination and filters. Requires JWT and user:view permission."
)
async def list_users(
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(10, ge=1, le=100, description="Items per page"),
    user_status: Optional[str] = Query(None, description="Filter by status"),
    role_code: Optional[str] = Query(None, description="Filter by role code"),
    department_ids: Optional[List[int]] = Query(None, description="Filter by department IDs (list)"),
    search: Optional[str] = Query(None, description="Search term"),
    tenant_id: Optional[int] = Query(None, description="Filter by tenant ID"),
    rbac_context: RBACContext = Depends(require_permission(PERMISSION_USER_VIEW, "user")),
    service: UserService = Depends(get_user_service)
):
    """List users with RBAC filtering"""
    try:
        users, total = service.list_users(
            user_context=rbac_context.user,
            page=page,
            page_size=page_size,
            status=user_status,
            role_code=role_code,
            department_ids=department_ids,
            search=search,
            tenant_id=tenant_id
        )
        
        # Convert to response models
        user_responses = []
        for user in users:
            dept_ids = service.repository.get_user_departments(user.id, user.tenant_id)
            user_responses.append(UserResponse(
                id=user.id,
                tenant_id=user.tenant_id,
                username=user.username,
                email=user.email,
                first_name=user.first_name,
                last_name=user.last_name,
                phone=user.phone,
                avatar=user.avatar,
                role_id=user.role_id,
                role_code=user.role.role_code if user.role else None,
                role_name=user.role.role_name if user.role else None,
                status=user.status,
                department_ids=list(dept_ids),
                auth_provider=user.auth_provider,
                email_verified=user.email_verified,
                two_factor_enabled=user.two_factor_enabled,
                last_login=user.last_login,
                created_at=user.created_at,
                updated_at=user.updated_at,
                created_by=user.created_by,
                updated_by=user.updated_by
            ))
        
        total_pages = (total + page_size - 1) // page_size if total > 0 else 0
        
        list_response = UserListResponse(
            items=user_responses,
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages
        )
        
        return success_response(
            message="Users retrieved successfully",
            data=list_response,
            tenant_id=rbac_context.user.tenant_id,
            department_ids=rbac_context.user.department_ids
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to list users: {str(e)}"
        )


@router.get(
    "/{user_id}",
    response_model=SuccessResponse[UserResponse],
    summary="Get User",
    description="Get user details by ID. Requires JWT and user:view permission."
)
async def get_user(
    user_id: int,
    rbac_context: RBACContext = Depends(require_permission(PERMISSION_USER_VIEW, "user")),
    service: UserService = Depends(get_user_service)
):
    """Get user by ID with RBAC validation"""
    try:
        # Update context with user_id from path
        rbac_context.requested_user_id = user_id
        
        # Re-validate with updated context
        from rbac.core.service import RBACService
        rbac_service = RBACService(service.db)
        rbac_service.check_operation_permission(
            user_role=rbac_context.user.role,
            operation="view",
            target_user=service.repository.get_by_id(user_id),
            context=rbac_context
        )
        
        user = service.get_user(
            user_context=rbac_context.user,
            user_id=user_id
        )
        
        dept_ids = service.repository.get_user_departments(user.id, user.tenant_id)
        
        user_response = UserResponse(
            id=user.id,
            tenant_id=user.tenant_id,
            username=user.username,
            email=user.email,
            first_name=user.first_name,
            last_name=user.last_name,
            phone=user.phone,
            avatar=user.avatar,
            role_id=user.role_id,
            role_code=user.role.role_code if user.role else None,
            role_name=user.role.role_name if user.role else None,
            status=user.status,
            department_ids=list(dept_ids) if dept_ids else [],
            auth_provider=user.auth_provider,
            email_verified=user.email_verified,
            two_factor_enabled=user.two_factor_enabled,
            last_login=user.last_login,
            created_at=user.created_at,
            updated_at=user.updated_at,
            created_by=user.created_by,
            updated_by=user.updated_by
        )
        
        return success_response(
            message="User retrieved successfully",
            data=user_response,
            tenant_id=rbac_context.user.tenant_id,
            department_ids=rbac_context.user.department_ids
        )
    except UserNotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e.detail)
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get user: {str(e)}"
        )


@router.put(
    "/{user_id}",
    response_model=SuccessResponse[UserResponse],
    summary="Update User (Full)",
    description="Full update of user. Requires JWT and user:update permission."
)
async def update_user(
    user_id: int,
    request: UserUpdateRequest = ...,
    rbac_context: RBACContext = Depends(require_permission(PERMISSION_USER_UPDATE, "user")),
    service: UserService = Depends(get_user_service)
):
    """Update user (full update) with RBAC validation"""
    logger = logging.getLogger(__name__)
    
    try:
        logger.info(f"[UPDATE_USER] Starting user update: user_id={user_id}, requester_id={rbac_context.user.user_id}, requester_role={rbac_context.user.role}")
        logger.debug(f"[UPDATE_USER] Requester context: tenant_id={rbac_context.user.tenant_id}, department_ids={rbac_context.user.department_ids}")
        
        # Update context with user_id from path
        rbac_context.requested_user_id = user_id
        logger.debug(f"[UPDATE_USER] Set requested_user_id={user_id} in context")
        
        # Re-validate with updated context
        from rbac.core.service import RBACService
        rbac_service = RBACService(service.db)
        target_user = service.repository.get_by_id(user_id)
        
        if not target_user:
            logger.warning(f"[UPDATE_USER] Target user not found: user_id={user_id}")
        else:
            logger.debug(f"[UPDATE_USER] Target user found: id={target_user.id}, role={target_user.role.role_code if target_user.role else 'None'}, tenant={target_user.tenant_id}")
            logger.debug(f"[UPDATE_USER] Checking operation permission: requester_role={rbac_context.user.role}, operation=update")
            
            # Log self-update check
            is_self_update = rbac_context.user.user_id == target_user.id
            logger.info(f"[UPDATE_USER] Self-update check: is_self_update={is_self_update}")
            
            rbac_service.check_operation_permission(
                user_role=rbac_context.user.role,
                operation="update",
                target_user=target_user,
                context=rbac_context
            )
            logger.info(f"[UPDATE_USER] Operation permission check passed")
        
        # Convert request to dict, excluding None values
        update_data = request.model_dump(exclude_unset=True, exclude_none=True)
        logger.debug(f"[UPDATE_USER] Update data fields: {list(update_data.keys())}")
        logger.debug(f"[UPDATE_USER] Update data: {update_data}")
        
        user = service.update_user(
            user_context=rbac_context.user,
            user_id=user_id,
            update_data=update_data
        )
        logger.info(f"[UPDATE_USER] User updated successfully: user_id={user.id}, email={user.email}")
        
        dept_id = service.repository.get_user_departments(user.id, user.tenant_id)
        logger.debug(f"[UPDATE_USER] Retrieved user departments: {dept_id}")
        
        user_response = UserResponse(
            id=user.id,
            tenant_id=user.tenant_id,
            username=user.username,
            email=user.email,
            first_name=user.first_name,
            last_name=user.last_name,
                phone=user.phone,
                avatar=user.avatar,
                role_id=user.role_id,
            role_code=user.role.role_code if user.role else None,
            role_name=user.role.role_name if user.role else None,
            status=user.status,
            department_ids=dept_id,
            auth_provider=user.auth_provider,
            email_verified=user.email_verified,
            two_factor_enabled=user.two_factor_enabled,
            last_login=user.last_login,
            created_at=user.created_at,
            updated_at=user.updated_at,
            created_by=user.created_by,
            updated_by=user.updated_by
        )
        
        return success_response(
            message="User updated successfully",
            data=user_response,
            tenant_id=rbac_context.user.tenant_id,
            department_ids=rbac_context.user.department_ids
        )
    except UserNotFoundError as e:
        logger.error(f"[UPDATE_USER] User not found: user_id={user_id}, error={str(e.detail)}")
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e.detail)
        )
    except (UserAlreadyExistsError, InvalidRoleError, RoleHierarchyError) as e:
        logger.error(f"[UPDATE_USER] Validation error: user_id={user_id}, error_type={type(e).__name__}, error={str(e.detail)}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e.detail)
        )
    except Exception as e:
        logger.error(f"[UPDATE_USER] Failed to update user: user_id={user_id}, error={str(e)}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to update user: {str(e)}"
        )


@router.patch(
    "/{user_id}",
    response_model=SuccessResponse[UserResponse],
    summary="Update User (Partial)",
    description="Partial update of user. Requires JWT and user:update permission."
)
async def patch_user(
    user_id: int,
    request: UserPatchRequest = ...,
    rbac_context: RBACContext = Depends(require_permission(PERMISSION_USER_UPDATE, "user")),
    service: UserService = Depends(get_user_service)
):
    """Update user (partial update) with RBAC validation"""
    try:
        # Update context with user_id from path
        rbac_context.requested_user_id = user_id
        
        # Re-validate with updated context
        from rbac.core.service import RBACService
        rbac_service = RBACService(service.db)
        target_user = service.repository.get_by_id(user_id)
        if target_user:
            rbac_service.check_operation_permission(
                user_role=rbac_context.user.role,
                operation="update",
                target_user=target_user,
                context=rbac_context
            )
        
        # Convert request to dict, excluding None values
        patch_data = request.model_dump(exclude_unset=True, exclude_none=True)
        
        user = service.patch_user(
            user_context=rbac_context.user,
            user_id=user_id,
            patch_data=patch_data
        )
        
        dept_id = service.repository.get_user_department(user.id)
        
        user_response = UserResponse(
            id=user.id,
            tenant_id=user.tenant_id,
            username=user.username,
            email=user.email,
            first_name=user.first_name,
            last_name=user.last_name,
                phone=user.phone,
                avatar=user.avatar,
                role_id=user.role_id,
            role_code=user.role.role_code if user.role else None,
            role_name=user.role.role_name if user.role else None,
            status=user.status,
            department_id=dept_id,
            auth_provider=user.auth_provider,
            email_verified=user.email_verified,
            two_factor_enabled=user.two_factor_enabled,
            last_login=user.last_login,
            created_at=user.created_at,
            updated_at=user.updated_at,
            created_by=user.created_by,
            updated_by=user.updated_by
        )
        
        return success_response(
            message="User updated successfully",
            data=user_response,
            tenant_id=rbac_context.user.tenant_id,
            department_id=rbac_context.user.department_id
        )
    except UserNotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e.detail)
        )
    except (UserAlreadyExistsError, InvalidRoleError, RoleHierarchyError) as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e.detail)
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to update user: {str(e)}"
        )


@router.patch(
    "/{user_id}/activate",
    response_model=SuccessResponse[UserStatusResponse],
    summary="Activate User",
    description="Activate a user. Requires JWT and user:activate permission."
)
async def activate_user(
    user_id: int,
    rbac_context: RBACContext = Depends(require_permission(PERMISSION_USER_ACTIVATE, "user")),
    service: UserService = Depends(get_user_service)
):
    """Activate user with RBAC validation"""
    try:
        # Update context with user_id from path
        rbac_context.requested_user_id = user_id
        
        # Re-validate with updated context
        from rbac.core.service import RBACService
        rbac_service = RBACService(service.db)
        target_user = service.repository.get_by_id(user_id)
        if target_user:
            rbac_service.check_operation_permission(
                user_role=rbac_context.user.role,
                operation="activate",
                target_user=target_user,
                context=rbac_context
            )
        
        user = service.activate_user(
            user_context=rbac_context.user,
            user_id=user_id
        )
        
        status_response = UserStatusResponse(
            id=user.id,
            status=user.status,
            message="User activated successfully"
        )
        
        return success_response(
            message="User activated successfully",
            data=status_response,
            tenant_id=rbac_context.user.tenant_id,
            department_ids=rbac_context.user.department_ids
        )
    except UserNotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e.detail)
        )
    except UserStatusError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e.detail)
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to activate user: {str(e)}"
        )


@router.patch(
    "/{user_id}/deactivate",
    response_model=SuccessResponse[UserStatusResponse],
    summary="Deactivate User",
    description="Deactivate a user. Requires JWT and user:deactivate permission."
)
async def deactivate_user(
    user_id: int,
    rbac_context: RBACContext = Depends(require_permission(PERMISSION_USER_DEACTIVATE, "user")),
    service: UserService = Depends(get_user_service)
):
    """Deactivate user with RBAC validation"""
    try:
        # Update context with user_id from path
        rbac_context.requested_user_id = user_id
        
        # Re-validate with updated context
        from rbac.core.service import RBACService
        rbac_service = RBACService(service.db)
        target_user = service.repository.get_by_id(user_id)
        if target_user:
            rbac_service.check_operation_permission(
                user_role=rbac_context.user.role,
                operation="deactivate",
                target_user=target_user,
                context=rbac_context
            )
        
        user = service.deactivate_user(
            user_context=rbac_context.user,
            user_id=user_id
        )
        
        status_response = UserStatusResponse(
            id=user.id,
            status=user.status,
            message="User deactivated successfully"
        )
        
        return success_response(
            message="User deactivated successfully",
            data=status_response,
            tenant_id=rbac_context.user.tenant_id,
            department_ids=rbac_context.user.department_ids
        )
    except UserNotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e.detail)
        )
    except UserStatusError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e.detail)
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to deactivate user: {str(e)}"
        )


@router.delete(
    "/{user_id}",
    response_model=SuccessResponse[dict],
    summary="Delete User (Soft Delete)",
    description="Soft delete a user (set status to DELETED). Requires JWT and user:soft_delete permission."
)
async def delete_user(
    user_id: int,
    rbac_context: RBACContext = Depends(require_permission(PERMISSION_USER_SOFT_DELETE, "user")),
    service: UserService = Depends(get_user_service)
):
    """Soft delete user with RBAC validation"""
    try:
        # Update context with user_id from path
        rbac_context.requested_user_id = user_id
        
        # Re-validate with updated context
        from rbac.core.service import RBACService
        rbac_service = RBACService(service.db)
        target_user = service.repository.get_by_id(user_id)
        if target_user:
            rbac_service.check_operation_permission(
                user_role=rbac_context.user.role,
                operation="soft_delete",
                target_user=target_user,
                context=rbac_context
            )
        
        service.delete_user(
            user_context=rbac_context.user,
            user_id=user_id
        )
        
        return success_response(
            message="User deleted successfully",
            data={"user_id": user_id, "status": "DELETED"},
            tenant_id=rbac_context.user.tenant_id,
            department_ids=rbac_context.user.department_ids
        )
    except UserNotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e.detail)
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to delete user: {str(e)}"
        )


# ============================================================================
# USER ACCESS CONTROL ENDPOINTS
# ============================================================================

@router.post(
    "/{user_id}/access/grant",
    response_model=SuccessResponse[UserAccessControlResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Grant User Access",
    description="Grant access to a user at specified level. Requires JWT and user:manage permission."
)
async def grant_user_access(
    user_id: int,
    request: GrantAccessRequest,
    rbac_context: RBACContext = Depends(require_permission(PERMISSION_USER_VIEW, "user")),
    service: UserService = Depends(get_user_service)
):
    """Grant access to a user"""
    try:
        # Update context with user_id from path
        rbac_context.requested_user_id = user_id
        
        # Use user_id from path (request.user_id should match or be ignored)
        access_control = service.grant_access(
            user_context=rbac_context.user,
            user_id=user_id,  # Use path parameter
            access_level=request.access_level,
            tenant_id=request.tenant_id,
            hospital_id=request.hospital_id,
            department_id=request.department_id,
            program_id=request.program_id,
            permissions=request.permissions,
            is_primary=request.is_primary,
            expires_at=request.expires_at
        )
        
        access_response = UserAccessControlResponse(
            id=access_control.id,
            user_id=access_control.user_id,
            tenant_id=access_control.tenant_id,
            hospital_id=access_control.hospital_id,
            department_id=access_control.department_id,
            program_id=access_control.program_id,
            access_level=access_control.access_level,
            permissions=access_control.permissions or [],
            is_primary=access_control.is_primary,
            status=access_control.status,
            granted_by=access_control.granted_by,
            granted_at=access_control.granted_at,
            expires_at=access_control.expires_at,
            created_at=access_control.created_at,
            updated_at=access_control.updated_at
        )
        
        return success_response(
            message="Access granted successfully",
            data=access_response,
            tenant_id=rbac_context.user.tenant_id,
            department_id=rbac_context.user.department_id
        )
    except UserNotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e.detail)
        )
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to grant access: {str(e)}"
        )


@router.post(
    "/{user_id}/access/revoke",
    response_model=SuccessResponse[dict],
    summary="Revoke User Access",
    description="Revoke access from a user. Requires JWT and user:manage permission."
)
async def revoke_user_access(
    user_id: int,
    request: RevokeAccessRequest,
    rbac_context: RBACContext = Depends(require_permission(PERMISSION_USER_VIEW, "user")),
    service: UserService = Depends(get_user_service)
):
    """Revoke access from a user"""
    try:
        rbac_context.requested_user_id = user_id
        
        count = service.revoke_access(
            user_context=rbac_context.user,
            access_id=request.access_id,
            user_id=request.user_id or user_id,
            access_level=request.access_level
        )
        
        return success_response(
            message=f"Access revoked successfully ({count} access control(s) revoked)",
            data={"revoked_count": count, "reason": request.reason},
            tenant_id=rbac_context.user.tenant_id,
            department_id=rbac_context.user.department_id
        )
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to revoke access: {str(e)}"
        )


@router.get(
    "/{user_id}/access",
    response_model=SuccessResponse[UserAccessControlListResponse],
    summary="Get User Access Controls",
    description="Get all access controls for a user. Requires JWT and user:view permission."
)
async def get_user_access_controls(
    user_id: int,
    rbac_context: RBACContext = Depends(require_permission(PERMISSION_USER_VIEW, "user")),
    service: UserService = Depends(get_user_service)
):
    """Get all access controls for a user"""
    try:
        rbac_context.requested_user_id = user_id
        
        access_controls = service.get_user_access_controls(
            user_context=rbac_context.user,
            user_id=user_id
        )
        
        access_responses = [
            UserAccessControlResponse(
                id=ac.id,
                user_id=ac.user_id,
                tenant_id=ac.tenant_id,
                hospital_id=ac.hospital_id,
                department_id=ac.department_id,
                program_id=ac.program_id,
                access_level=ac.access_level,
                permissions=ac.permissions or [],
                is_primary=ac.is_primary,
                status=ac.status,
                granted_by=ac.granted_by,
                granted_at=ac.granted_at,
                expires_at=ac.expires_at,
                created_at=ac.created_at,
                updated_at=ac.updated_at
            )
            for ac in access_controls
        ]
        
        list_response = UserAccessControlListResponse(
            items=access_responses,
            total=len(access_responses)
        )
        
        return success_response(
            message="Access controls retrieved successfully",
            data=list_response,
            tenant_id=rbac_context.user.tenant_id,
            department_id=rbac_context.user.department_id
        )
    except UserNotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e.detail)
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get access controls: {str(e)}"
        )


@router.get(
    "/{user_id}/permissions/check",
    response_model=SuccessResponse[PermissionCheckResponse],
    summary="Check User Permission",
    description="Check if a user has a specific permission. Requires JWT and user:view permission."
)
async def check_user_permission(
    user_id: int,
    permission: str = Query(..., description="Permission to check (e.g., 'schedule:edit')"),
    rbac_context: RBACContext = Depends(require_permission(PERMISSION_USER_VIEW, "user")),
    service: UserService = Depends(get_user_service)
):
    """Check if user has a specific permission"""
    try:
        rbac_context.requested_user_id = user_id
        
        result = service.check_permission(
            user_context=rbac_context.user,
            user_id=user_id,
            permission=permission
        )
        
        perm_response = PermissionCheckResponse(
            user_id=user_id,
            has_permission=result["has_permission"],
            permission=permission,
            access_level=result.get("access_level"),
            message=result["message"]
        )
        
        return success_response(
            message="Permission check completed",
            data=perm_response,
            tenant_id=rbac_context.user.tenant_id,
            department_id=rbac_context.user.department_id
        )
    except UserNotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e.detail)
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to check permission: {str(e)}"
        )


# ============================================================================
# USER PROFILE MANAGEMENT ENDPOINTS
# ============================================================================

@router.get(
    "/{user_id}/profile",
    response_model=SuccessResponse[UserProfileResponse],
    summary="Get User Profile",
    description="Get user profile with preferences and settings. Requires JWT and user:view permission."
)
async def get_user_profile(
    user_id: int,
    rbac_context: RBACContext = Depends(require_permission(PERMISSION_USER_PROFILE_VIEW, "user")),
    service: UserService = Depends(get_user_service)
):
    """Get user profile"""
    try:
        rbac_context.requested_user_id = user_id
        
        user = service.get_profile(
            user_context=rbac_context.user,
            user_id=user_id
        )
        
        # Extract preferences and settings from metadata if available
        preferences = None
        settings = None
        if hasattr(user, 'preferences'):
            preferences = user.preferences
        elif hasattr(user, 'metadata') and user.metadata:
            preferences = user.metadata.get('preferences')
            settings = {k: v for k, v in user.metadata.items() if k != 'preferences'}
        
        profile_response = UserProfileResponse(
            id=user.id,
            username=user.username,
            email=user.email,
            first_name=user.first_name,
            last_name=user.last_name,
            phone=user.phone,
            avatar=user.avatar,
            role_code=user.role.role_code if user.role else None,
            role_name=user.role.role_name if user.role else None,
            status=user.status,
            email_verified=user.email_verified,
            two_factor_enabled=user.two_factor_enabled,
            last_login=user.last_login,
            preferences=preferences,
            settings=settings,
            created_at=user.created_at,
            updated_at=user.updated_at
        )
        
        return success_response(
            message="Profile retrieved successfully",
            data=profile_response,
            tenant_id=rbac_context.user.tenant_id,
            department_ids=rbac_context.user.department_ids
        )
    except UserNotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e.detail)
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get profile: {str(e)}"
        )


@router.patch(
    "/{user_id}/profile",
    response_model=SuccessResponse[UserProfileResponse],
    summary="Update User Profile",
    description="Update user profile information. Users can update their own profile, admins can update any profile. Requires JWT and user:update permission."
)
async def update_user_profile(
    user_id: int,
    request: UserProfileUpdateRequest,
    rbac_context: RBACContext = Depends(require_permission(PERMISSION_USER_UPDATE, "user")),
    service: UserService = Depends(get_user_service)
):
    """Update user profile"""
    try:
        rbac_context.requested_user_id = user_id
        
        user = service.update_profile(
            user_context=rbac_context.user,
            user_id=user_id,
            first_name=request.first_name,
            last_name=request.last_name,
            phone=request.phone,
            email=request.email,
            avatar=request.avatar
        )
        
        # Extract preferences and settings
        preferences = None
        settings = None
        if hasattr(user, 'preferences'):
            preferences = user.preferences
        elif hasattr(user, 'metadata') and user.metadata:
            preferences = user.metadata.get('preferences')
            settings = {k: v for k, v in user.metadata.items() if k != 'preferences'}
        
        profile_response = UserProfileResponse(
            id=user.id,
            username=user.username,
            email=user.email,
            first_name=user.first_name,
            last_name=user.last_name,
            phone=user.phone,
            role_code=user.role.role_code if user.role else None,
            role_name=user.role.role_name if user.role else None,
            status=user.status,
            email_verified=user.email_verified,
            two_factor_enabled=user.two_factor_enabled,
            last_login=user.last_login,
            preferences=preferences,
            settings=settings,
            avatar=user.avatar,
            created_at=user.created_at,
            updated_at=user.updated_at
        )
        
        return success_response(
            message="Profile updated successfully",
            data=profile_response,
            tenant_id=rbac_context.user.tenant_id,
            department_ids=rbac_context.user.department_ids
        )
    except UserNotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e.detail)
        )
    except UserAlreadyExistsError as e:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(e.detail)
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to update profile: {str(e)}"
        )


@router.patch(
    "/{user_id}/preferences",
    response_model=SuccessResponse[UserProfileResponse],
    summary="Update User Preferences",
    description="Update user preferences. Users can only update their own preferences. Requires JWT."
)
async def update_user_preferences(
    user_id: int,
    request: UserPreferencesRequest,
    rbac_context: RBACContext = Depends(extract_user_context_from_jwt),
    service: UserService = Depends(get_user_service)
):
    """Update user preferences"""
    try:
        # Users can only update their own preferences
        if user_id != rbac_context.user.user_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Users can only update their own preferences"
            )
        
        user = service.update_preferences(
            user_context=rbac_context.user,
            user_id=user_id,
            preferences=request.preferences
        )
        
        preferences = None
        settings = None
        if hasattr(user, 'preferences'):
            preferences = user.preferences
        elif hasattr(user, 'metadata') and user.metadata:
            preferences = user.metadata.get('preferences')
            settings = {k: v for k, v in user.metadata.items() if k != 'preferences'}
        
        profile_response = UserProfileResponse(
            id=user.id,
            username=user.username,
            email=user.email,
            first_name=user.first_name,
            last_name=user.last_name,
            phone=user.phone,
            avatar=user.avatar,
            role_code=user.role.role_code if user.role else None,
            role_name=user.role.role_name if user.role else None,
            status=user.status,
            email_verified=user.email_verified,
            two_factor_enabled=user.two_factor_enabled,
            last_login=user.last_login,
            preferences=preferences,
            settings=settings,
            created_at=user.created_at,
            updated_at=user.updated_at
        )
        
        return success_response(
            message="Preferences updated successfully",
            data=profile_response,
            tenant_id=rbac_context.user.tenant_id,
            department_id=rbac_context.user.department_id
        )
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to update preferences: {str(e)}"
        )


@router.patch(
    "/{user_id}/settings",
    response_model=SuccessResponse[UserProfileResponse],
    summary="Update User Settings",
    description="Update user settings. Users can only update their own settings. Requires JWT."
)
async def update_user_settings(
    user_id: int,
    request: UserSettingsRequest,
    rbac_context: RBACContext = Depends(extract_user_context_from_jwt),
    service: UserService = Depends(get_user_service)
):
    """Update user settings"""
    try:
        # Users can only update their own settings
        if user_id != rbac_context.user.user_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Users can only update their own settings"
            )
        
        user = service.update_settings(
            user_context=rbac_context.user,
            user_id=user_id,
            settings=request.settings
        )
        
        preferences = None
        settings = None
        if hasattr(user, 'preferences'):
            preferences = user.preferences
        elif hasattr(user, 'metadata') and user.metadata:
            preferences = user.metadata.get('preferences')
            settings = {k: v for k, v in user.metadata.items() if k != 'preferences'}
        
        profile_response = UserProfileResponse(
            id=user.id,
            username=user.username,
            email=user.email,
            first_name=user.first_name,
            last_name=user.last_name,
            phone=user.phone,
            avatar=user.avatar,
            role_code=user.role.role_code if user.role else None,
            role_name=user.role.role_name if user.role else None,
            status=user.status,
            email_verified=user.email_verified,
            two_factor_enabled=user.two_factor_enabled,
            last_login=user.last_login,
            preferences=preferences,
            settings=settings,
            created_at=user.created_at,
            updated_at=user.updated_at
        )
        
        return success_response(
            message="Settings updated successfully",
            data=profile_response,
            tenant_id=rbac_context.user.tenant_id,
            department_id=rbac_context.user.department_id
        )
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to update settings: {str(e)}"
        )


# ============================================================================
# CHIEF RESIDENT REGISTRATION ENDPOINT
# ============================================================================

@router.post(
    "/register-chief-resident",
    response_model=SuccessResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register Chief Resident",
    description="Register a new chief resident. Public endpoint (no authentication required)."
)
async def register_chief_resident(
    request_data: ChiefResidentRegisterRequest,
    http_request: Request,
    service: UserService = Depends(get_user_service)
):
    """
    Register a new chief resident in tenant schema (public endpoint, no authentication required).
    
    Chief residents are stored in mst_chief_resident table with their own
    authentication credentials, independent of mst_users.
    """
    try:
        chief_resident = service.register_chief_resident(
            tenant_id=request_data.tenant_id,
            username=request_data.username,
            email=request_data.email,
            password=request_data.password,
            first_name=request_data.first_name,
            last_name=request_data.last_name,
            department_id=request_data.department_id,
            assigned_from=request_data.assigned_from,
            assigned_to=request_data.assigned_to,
            phone=request_data.phone,
            remarks=request_data.remarks,
            request=http_request,
            user_context=None  # Public endpoint, no user context
        )
        
        # Build response
        chief_resident_response = {
            "id": chief_resident.id,
            "tenant_id": chief_resident.tenant_id,
            "department_id": chief_resident.dept_id,
            "username": chief_resident.username,
            "email": chief_resident.email,
            "first_name": chief_resident.first_name,
            "last_name": chief_resident.last_name,
            "phone": chief_resident.phone,
            "status": chief_resident.status,
            "is_active": chief_resident.is_active,
            "assigned_from": chief_resident.assigned_from,
            "assigned_to": chief_resident.assigned_to,
            "remarks": chief_resident.remarks,
            "email_verified": chief_resident.email_verified,
            "two_factor_enabled": chief_resident.two_factor_enabled,
            "created_at": chief_resident.created_at,
            "updated_at": chief_resident.updated_at
        }
        
        return success_response(
            message="Chief resident registered successfully",
            data=chief_resident_response,
            tenant_id=request_data.tenant_id,
            department_id=request_data.department_id
        )
    except UserAlreadyExistsError as e:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(e.detail)
        )
    except HTTPException as e:
        # Re-raise HTTPException as-is (for department not found, etc.)
        raise e
    except UserNotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e.detail)
        )
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to register chief resident: {str(e)}"
        )


