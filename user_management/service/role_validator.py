"""
Role Validator - Validates role assignments based on hierarchy and permissions
"""
from typing import Optional
from sqlalchemy.orm import Session

from models.role import Role
from models.user import User
from rbac.constants.permissions import (
    ROLE_PLATFORM_ADMIN,
    ROLE_TENANT_ADMIN,
    ROLE_DEPARTMENT_ADMIN,
    ROLE_PROGRAM_DIRECTOR,
    ROLE_RESIDENT,
    ADMIN_ROLES,
    ADMIN_MANAGEMENT_ROLES,
    get_role_level,
    has_higher_or_equal_role,
    is_admin_role,
    can_manage_admins,
)
from user_management.core.exceptions import (
    InvalidRoleError,
    RoleHierarchyError,
)


class RoleValidator:
    """Validates role assignments and hierarchy rules"""
    
    def __init__(self, db: Session):
        self.db = db
    
    def validate_role_assignment(
        self,
        manager_role: str,
        target_role_code: str,
        target_user: Optional[User] = None
    ) -> bool:
        """
        Validate if a manager can assign a role to a user.
        
        Rules:
        - PLATFORM_ADMIN can assign any role
        - TENANT_ADMIN can assign any role except PLATFORM_ADMIN
        - TENANT_ADMIN can assign roles up to PROGRAM_DIRECTOR (same as above)
        - DEPARTMENT_ADMIN (Chief) can assign roles up to RESIDENT
        - PROGRAM_DIRECTOR can assign roles up to RESIDENT
        - Lower roles cannot assign roles
        
        Args:
            manager_role: Role of the user making the assignment
            target_role_code: Role code to be assigned
            target_user: Optional existing user being updated
            
        Returns:
            True if assignment is valid
            
        Raises:
            InvalidRoleError: If role code is invalid
            RoleHierarchyError: If manager cannot assign this role
        """
        # Validate role code exists
        role = self.db.query(Role).filter(Role.role_code == target_role_code).first()
        if not role:
            raise InvalidRoleError(target_role_code, "Role does not exist")
        
        # Note: CHIEF_RESIDENT is treated as its own role in the system
        
        # PLATFORM_ADMIN can assign any role
        if manager_role == ROLE_PLATFORM_ADMIN:
            return True
        
        # TENANT_ADMIN can assign any role except PLATFORM_ADMIN
        if manager_role == ROLE_TENANT_ADMIN:
            if target_role_code == ROLE_PLATFORM_ADMIN:
                raise RoleHierarchyError(
                    manager_role=manager_role,
                    target_role=target_role_code,
                    detail="TENANT_ADMIN cannot assign PLATFORM_ADMIN role. Creating Platform Admin users is not allowed."
                )
            return True
        
        # Note: TENANT_ADMIN already handled above - this section removed as redundant
        
        # DEPARTMENT_ADMIN (Chief) can assign roles up to COORDINATOR
        if manager_role == ROLE_DEPARTMENT_ADMIN:
            allowed_roles = [
                ROLE_RESIDENT,
                "RESIDENT",
                "FACULTY",
                "VIEWER"
            ]
            if target_role_code not in allowed_roles:
                raise RoleHierarchyError(
                    manager_role=manager_role,
                    target_role=target_role_code,
                    detail="DEPARTMENT_ADMIN (Chief) cannot assign this role"
                )
            return True
        
        # PROGRAM_DIRECTOR can assign roles up to COORDINATOR
        if manager_role == ROLE_PROGRAM_DIRECTOR:
            allowed_roles = [
                ROLE_RESIDENT,
                "RESIDENT",
                "FACULTY",
                "VIEWER"
            ]
            if target_role_code not in allowed_roles:
                raise RoleHierarchyError(
                    manager_role=manager_role,
                    target_role=target_role_code,
                    detail="PROGRAM_DIRECTOR cannot assign this role"
                )
            return True
        
        # Other roles cannot assign roles
        raise RoleHierarchyError(
            manager_role=manager_role,
            target_role=target_role_code,
            detail=f"Role '{manager_role}' cannot assign roles"
        )
    
    def validate_user_management(
        self,
        manager_role: str,
        target_user: User
    ) -> bool:
        """
        Validate if a manager can manage a target user.
        
        Rules:
        - PLATFORM_ADMIN can manage anyone
        - TENANT_ADMIN can manage anyone in their tenant except PLATFORM_ADMIN
        - TENANT_ADMIN can manage non-admin users
        - DEPARTMENT_ADMIN can manage non-admin users in their department
        - PROGRAM_DIRECTOR can manage non-admin users in their department
        - Lower roles cannot manage users
        
        Args:
            manager_role: Role of the manager
            target_user: Target user being managed
            
        Returns:
            True if management is allowed
            
        Raises:
            RoleHierarchyError: If manager cannot manage this user
        """
        # Get target user's role
        target_role_code = None
        if target_user.role:
            target_role_code = target_user.role.role_code
        elif target_user.role_id:
            role = self.db.query(Role).filter(Role.id == target_user.role_id).first()
            if role:
                target_role_code = role.role_code
        
        if not target_role_code:
            # User has no role, allow management
            return True
        
        # PLATFORM_ADMIN can manage anyone
        if manager_role == ROLE_PLATFORM_ADMIN:
            return True
        
        # TENANT_ADMIN can manage anyone except PLATFORM_ADMIN
        if manager_role == ROLE_TENANT_ADMIN:
            if target_role_code == ROLE_PLATFORM_ADMIN:
                raise RoleHierarchyError(
                    manager_role=manager_role,
                    target_role=target_role_code,
                    detail="TENANT_ADMIN cannot manage PLATFORM_ADMIN users. Platform Admin accounts are system-level and cannot be managed through regular user management operations."
                )
            return True
        
        # Check if target is an admin role
        if is_admin_role(target_role_code):
            # Only PLATFORM_ADMIN and TENANT_ADMIN can manage admins
            if not can_manage_admins(manager_role):
                raise RoleHierarchyError(
                    manager_role=manager_role,
                    target_role=target_role_code,
                    detail=f"Role '{manager_role}' cannot manage admin users"
                )
        
        # For non-admin users, check hierarchy
        manager_level = get_role_level(manager_role)
        target_level = get_role_level(target_role_code)
        
        # Manager must have higher or equal level
        if manager_level < target_level:
            raise RoleHierarchyError(
                manager_role=manager_role,
                target_role=target_role_code,
                detail=f"Role '{manager_role}' cannot manage users with role '{target_role_code}'"
            )
        
        return True
    
    def can_create_role(self, manager_role: str, target_role_code: str) -> bool:
        """Check if manager can create users with target role"""
        return self.validate_role_assignment(manager_role, target_role_code)
    
    def can_update_role(
        self,
        manager_role: str,
        target_role_code: str,
        target_user: Optional[User] = None
    ) -> bool:
        """Check if manager can update user to target role"""
        if target_user:
            # First check if manager can manage the existing user
            self.validate_user_management(manager_role, target_user)
        
        # Then check if manager can assign the new role
        return self.validate_role_assignment(manager_role, target_role_code, target_user)

