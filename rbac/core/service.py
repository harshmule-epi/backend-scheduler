"""
Core RBAC service with tenant/department access checks
"""
from typing import Optional
import logging
from sqlalchemy.orm import Session

from models.user import User
from models.role import Role
from rbac.schema import UserContext, RBACContext
from rbac.core.role_hierarchy import RoleHierarchy, get_role_hierarchy
from rbac.exceptions.rbac_exceptions import (
    PermissionDeniedError,
    RoleNotAllowedError,
    TenantAccessDeniedError,
    DepartmentAccessDeniedError,
    OperationNotAllowedError,
)
from rbac.constants.permissions import (
    OPERATION_CREATE,
    OPERATION_UPDATE,
    OPERATION_DELETE,
    OPERATION_ACTIVATE,
    OPERATION_DEACTIVATE,
    OPERATION_SOFT_DELETE,
)

logger = logging.getLogger(__name__)


class RBACService:
    """
    Core RBAC service that performs authorization checks
    """
    
    def __init__(self, db: Session):
        self.db = db
        self.role_hierarchy = get_role_hierarchy(db)
    
    def check_role_allowed(
        self,
        user_role: str,
        allowed_roles: list,
        context: Optional[RBACContext] = None
    ) -> bool:
        """
        Check if user's role is allowed for the operation.
        
        For RESIDENT role: If role check fails, allow if user has required permissions
        (since RESIDENT users can have permissions that grant access).
        
        Args:
            user_role: User's role code
            allowed_roles: List of allowed role codes
            context: Optional RBAC context
            
        Returns:
            True if role is allowed
            
        Raises:
            RoleNotAllowedError: If role is not allowed
        """
        if user_role in allowed_roles:
            return True
        
        # Check if user has a higher role that implies permission
        for allowed_role in allowed_roles:
            if self.role_hierarchy.has_higher_or_equal_role(user_role, allowed_role):
                return True
        
        # Special case: RESIDENT role - allow if they have required permissions
        # This allows RESIDENT users to access endpoints if they have the necessary permissions
        # even if their role is not explicitly in the allowed_roles list
        # This is important because RESIDENT users can have permissions that grant them access
        # to endpoints that are typically restricted to TENANT_ADMIN or PROGRAM_DIRECTOR
        if user_role == "RESIDENT" and context and context.user:
            # If there's a required permission, check if user has it
            # The permission check will happen later in the authorize() method
            # For now, we allow RESIDENT to pass the role check if they have permissions
            # The actual permission validation will happen in step 2 of authorize()
            if context.user.permissions and len(context.user.permissions) > 0:
                # RESIDENT has permissions - allow them to proceed to permission check
                # The permission check will validate if they have the specific required permission
                return True
        
        raise RoleNotAllowedError(
            role=user_role,
            allowed_roles=allowed_roles,
            detail=f"Role '{user_role}' is not allowed. Required roles: {', '.join(allowed_roles)}"
        )
        
    def check_tenant_access(
        self,
        user_tenant_id: int,
        requested_tenant_id: Optional[int],
        user_role: str,
        context: Optional[RBACContext] = None
    ) -> bool:
        """
        Check if user can access the requested tenant.
        
        Rules:
        - PLATFORM_ADMIN can access any tenant
        - Other roles can only access their own tenant
        
        Args:
            user_tenant_id: User's tenant ID
            requested_tenant_id: Requested tenant ID (None means user's own tenant)
            user_role: User's role code
            context: Optional RBAC context
            
        Returns:
            True if access is allowed
            
        Raises:
            TenantAccessDeniedError: If access is denied
        """
        # If no tenant specified, assume user's own tenant
        if requested_tenant_id is None:
            return True
        
        # PLATFORM_ADMIN can access any tenant
        if user_role == "PLATFORM_ADMIN":
            return True
        
        # Other roles can only access their own tenant
        if user_tenant_id != requested_tenant_id:
            raise TenantAccessDeniedError(
                user_tenant_id=user_tenant_id,
                requested_tenant_id=requested_tenant_id,
                detail=f"Access denied: Cannot access tenant {requested_tenant_id}. Your tenant: {user_tenant_id}"
            )
        
        return True
    
    def check_department_access(
        self,
        user_dept_id: Optional[int],
        requested_dept_id: Optional[int],
        user_role: str,
        context: Optional[RBACContext] = None
    ) -> bool:
        """
        Check if user can access the requested department.
        
        Rules (only supported roles):
        - PLATFORM_ADMIN, TENANT_ADMIN can access any department
        - PROGRAM_DIRECTOR can access their own department
        - CHIEF_RESIDENT is handled in separate RBAC and should not reach here
        
        Args:
            user_dept_id: User's department ID
            requested_dept_id: Requested department ID (None means no department restriction)
            user_role: User's role code
            context: Optional RBAC context
            
        Returns:
            True if access is allowed
            
        Raises:
            DepartmentAccessDeniedError: If access is denied
        """
        # If no department specified, allow access
        if requested_dept_id is None:
            return True
        
        # PLATFORM_ADMIN and TENANT_ADMIN can access any department
        if user_role in ["PLATFORM_ADMIN", "TENANT_ADMIN"]:
            return True
        
        # PROGRAM_DIRECTOR can access their own department
        if user_role == "PROGRAM_DIRECTOR":
            if user_dept_id != requested_dept_id:
                raise DepartmentAccessDeniedError(
                    user_dept_id=user_dept_id,
                    requested_dept_id=requested_dept_id,
                    detail=f"Access denied: Cannot access department {requested_dept_id}. Your department: {user_dept_id}"
                )
            return True
        
        # For other roles, check if they have the same department
        if user_dept_id and user_dept_id == requested_dept_id:
            return True
        
        # Default: deny if department doesn't match
        raise DepartmentAccessDeniedError(
            user_dept_id=user_dept_id,
            requested_dept_id=requested_dept_id,
            detail=f"Access denied: Cannot access department {requested_dept_id}"
        )
    
    def check_operation_permission(
        self,
        user_role: str,
        operation: str,
        target_user: Optional[User] = None,
        context: Optional[RBACContext] = None
    ) -> bool:
        """
        Check if user can perform the operation.
        
        Args:
            user_role: User's role code
            operation: Operation to perform (create, update, delete, activate, deactivate, soft_delete)
            target_user: Optional target user (for user management operations)
            context: Optional RBAC context
            
        Returns:
            True if operation is allowed
            
        Raises:
            OperationNotAllowedError: If operation is not allowed
        """
        # Check if role can perform the operation
        
        if not self.role_hierarchy.can_perform_operation(user_role, operation, db=self.db):
            raise OperationNotAllowedError(
                operation=operation,
                detail=f"Role '{user_role}' cannot perform operation '{operation}'"
            )
        
        # For user management operations, check if manager can manage target user
        if target_user and operation in [OPERATION_UPDATE, OPERATION_ACTIVATE, OPERATION_DEACTIVATE, OPERATION_DELETE, OPERATION_SOFT_DELETE]:
            # Get target user's role
            target_role = None
            if target_user.role:
                target_role = target_user.role.role_code
            elif target_user.role_id:
                role = self.db.query(Role).filter(Role.id == target_user.role_id).first()
                if role:
                    target_role = role.role_code
            
            if target_role:
                # Check if manager can manage this user's role
                if not self.role_hierarchy.can_manage_user_role(user_role, target_role):
                    raise OperationNotAllowedError(
                        operation=operation,
                        detail=f"Role '{user_role}' cannot manage users with role '{target_role}'"
                    )
        
        return True
    
    def check_user_management_permission(
        self,
        user_context: UserContext,
        target_user_id: Optional[int] = None,
        operation: Optional[str] = None,
        context: Optional[RBACContext] = None
    ) -> bool:
        """
        Comprehensive check for user management operations.
        
        This combines:
        - Role permission check
        - Tenant access check
        - Department access check
        - Operation permission check
        - User role management check
        
        Args:
            user_context: User context from JWT
            target_user_id: Optional target user ID
            operation: Operation to perform
            context: Optional RBAC context
            
        Returns:
            True if all checks pass
            
        Raises:
            Various RBAC exceptions if checks fail
        """
        logger.info(f"[RBAC_USER_MGMT] Starting user management check: manager_id={user_context.user_id}, target_user_id={target_user_id}, operation={operation}")
        
        # Get target user if provided
        target_user = None
        if target_user_id:
            target_user = self.db.query(User).filter(User.id == target_user_id).first()
            if not target_user:
                logger.error(f"[RBAC_USER_MGMT] Target user not found: target_user_id={target_user_id}")
                raise PermissionDeniedError(
                    permission=f"user:{operation}",
                    detail=f"Target user {target_user_id} not found"
                )
            logger.debug(f"[RBAC_USER_MGMT] Target user found: id={target_user.id}, role={target_user.role.role_code if target_user.role else 'None'}")
        
        # Check tenant access
        if target_user:
            logger.debug(f"[RBAC_USER_MGMT] Checking tenant access: manager_tenant={user_context.tenant_id}, target_tenant={target_user.tenant_id}")
            self.check_tenant_access(
                user_tenant_id=user_context.tenant_id,
                requested_tenant_id=target_user.tenant_id,
                user_role=user_context.role
            )
            logger.info(f"[RBAC_USER_MGMT] Tenant access check passed")
        
        # Check department access (if both users have departments)
        # EXCEPTION: Skip department check if user is updating themselves (self-update)
        is_self_update = target_user and user_context.user_id == target_user.id
        logger.info(f"[RBAC_USER_MGMT] Self-update check: is_self_update={is_self_update}")
        
        if target_user and user_context.department_id and user_context.user_id != target_user.id:
            logger.debug(f"[RBAC_USER_MGMT] Checking department access (not a self-update)")
            # Get target user's department from UserAccessControl
            from models.user_access_control import UserAccessControl
            target_access = self.db.query(UserAccessControl).filter(
                UserAccessControl.user_id == target_user.id,
                UserAccessControl.status == "ACTIVE",
                UserAccessControl.is_primary == True
            ).first()
            
            target_dept_id = target_access.department_id if target_access else None
            if target_dept_id:
                logger.debug(f"[RBAC_USER_MGMT] Target user department: {target_dept_id}, manager department: {user_context.department_id}")
                self.check_department_access(
                    user_dept_id=user_context.department_id,
                    requested_dept_id=target_dept_id,
                    user_role=user_context.role
                )
                logger.info(f"[RBAC_USER_MGMT] Department access check passed")
        elif is_self_update:
            logger.info(f"[RBAC_USER_MGMT] Skipping department access check (self-update)")
        
        # Check operation permission
        if operation:
            self.check_operation_permission(
                user_role=user_context.role,
                operation=operation,
                target_user=target_user
            )
        
        return True
    
    def authorize(
        self,
        context: RBACContext,
        required_permission: Optional[str] = None,
        required_roles: Optional[list] = None,
        required_operation: Optional[str] = None
    ) -> bool:
        """
        Comprehensive authorization check.
        
        This is the main entry point for RBAC authorization.
        It performs all checks in sequence:
        1. Role check (if required_roles specified)
        2. Permission check (if required_permission specified)
        3. Tenant access check
        4. Department access check
        5. Operation check (if required_operation specified)
        
        Args:
            context: RBAC context
            required_permission: Optional required permission (e.g., "user:create")
            required_roles: Optional list of allowed roles
            required_operation: Optional required operation (e.g., "create", "activate")
            
        Returns:
            True if all checks pass
            
        Raises:
            Various RBAC exceptions if checks fail
        """
        user = context.user
        
        logger.info(f"[RBAC_AUTHORIZE] Starting authorization: user_id={user.user_id}, role={user.role}, permission={required_permission}, operation={required_operation}")
        logger.debug(f"[RBAC_AUTHORIZE] Context: requested_user_id={context.requested_user_id}, requested_dept_id={context.requested_department_id}, requested_tenant_id={context.requested_tenant_id}")
        
        # 1. Check role (if required)
        if required_roles:
            logger.debug(f"[RBAC_AUTHORIZE] Checking role: user_role={user.role}, allowed_roles={required_roles}")
            self.check_role_allowed(
                user_role=user.role,
                allowed_roles=required_roles,
                context=context
            )
            logger.info(f"[RBAC_AUTHORIZE] Role check passed")
        
        # 2. Check permission (if required)
        if required_permission:
            logger.debug(f"[RBAC_AUTHORIZE] Checking permission: user_role={user.role}, permission={required_permission}")
            if not self.role_hierarchy.has_permission(
                role_code=user.role,
                permission=required_permission,
                custom_permissions=user.permissions,
                db=self.db
            ):
                logger.warning(f"[RBAC_AUTHORIZE] Permission denied: user_role={user.role}, permission={required_permission}")
                raise PermissionDeniedError(
                    permission=required_permission,
                    detail=f"User does not have permission: {required_permission}"
                )
            logger.info(f"[RBAC_AUTHORIZE] Permission check passed: {required_permission}")
        
        # 3. Check tenant access
        logger.debug(f"[RBAC_AUTHORIZE] Checking tenant access: user_tenant={user.tenant_id}, requested_tenant={context.requested_tenant_id}")
        self.check_tenant_access(
            user_tenant_id=user.tenant_id,
            requested_tenant_id=context.requested_tenant_id,
            user_role=user.role,
            context=context
        )
        logger.info(f"[RBAC_AUTHORIZE] Tenant access check passed")
        
        # 4. Check department access (if department_id is specified)
        # EXCEPTION: Skip department check if:
        # - User is updating themselves (requested_user_id == user.user_id)
        # - OR the requested department belongs to the user (in their department_ids from JWT)
        if context.requested_department_id is not None:
            logger.debug(f"[RBAC_AUTHORIZE] Checking department access: requested_dept={context.requested_department_id}")
            
            # Check if this is a self-update (user updating their own profile)
            is_self_update = (context.requested_user_id and 
                            context.requested_user_id == user.user_id)
            
            # Check if the requested department is one of the user's departments
            is_user_department = (user.department_ids and 
                                 context.requested_department_id in user.department_ids)
            
            logger.info(f"[RBAC_AUTHORIZE] Department check: is_self_update={is_self_update}, is_user_department={is_user_department}, user_depts={user.department_ids}")
            
            if not is_self_update and not is_user_department:
                logger.debug(f"[RBAC_AUTHORIZE] Performing strict department access check")
                self.check_department_access(
                    user_dept_id=user.department_ids,
                    requested_dept_id=context.requested_department_id,
                    user_role=user.role,
                    context=context
                )
            else:
                logger.info(f"[RBAC_AUTHORIZE] Skipping department access check (self-update or user's department)")
        
        # 5. Check operation (if required and target user specified)
        if required_operation and context.requested_user_id:
            logger.debug(f"[RBAC_AUTHORIZE] Checking operation: user_role={user.role}, operation={required_operation}, target_user_id={context.requested_user_id}")
            target_user = self.db.query(User).filter(User.id == context.requested_user_id).first()
            if target_user:
                self.check_operation_permission(
                    user_role=user.role,
                    operation=required_operation,
                    target_user=target_user,
                    context=context
                )
                logger.info(f"[RBAC_AUTHORIZE] Operation check passed: {required_operation}")
        
        logger.info(f"[RBAC_AUTHORIZE] Authorization successful: user_id={user.user_id}")
        return True

