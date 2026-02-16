"""
Role hierarchy and permission resolution logic
Loads permissions from mst_roles table (database-driven)
"""
from typing import List, Set, Optional
from sqlalchemy.orm import Session

from models.role import Role
from rbac.constants.permissions import (
    get_role_level,
    is_admin_role,
    can_manage_admins,
    ROLE_CHIEF_RESIDENT,
)


class RoleHierarchy:
    """
    Manages role hierarchy and permission resolution.
    Loads permissions from mst_roles table (database-driven).
    """
    
    def __init__(self, db: Optional[Session] = None):
        """
        Initialize RoleHierarchy.
        
        Args:
            db: Optional database session for loading permissions.
                If None, permissions will be loaded on-demand.
        """
        self.db = db
        self._permission_cache: dict[str, List[str]] = {}
    
    def _load_role_permissions(self, role_code: str, db: Session) -> List[str]:
        """
        Load permissions for a role from database.
        
        Args:
            role_code: Role code
            db: Database session
            
        Returns:
            List of permission strings
        """
        # Check cache first
        if role_code in self._permission_cache:
            return self._permission_cache[role_code]
        
        # Load from database
        role = db.query(Role).filter(
            Role.role_code == role_code,
            Role.is_active == True
        ).first()
        
        if role and role.permissions:
            permissions = role.permissions if isinstance(role.permissions, list) else []
            # Organize permissions by action: read → write → create → delete
            from rbac.constants.permissions import organize_permissions_by_action
            permissions = organize_permissions_by_action(permissions)
            self._permission_cache[role_code] = permissions
            return permissions
        
        # Return empty list if role not found
        return []
    
    @staticmethod
    def get_role_level(role_code: str) -> int:
        """Get hierarchy level of a role"""
        return get_role_level(role_code)
    
    @staticmethod
    def has_higher_or_equal_role(role1: str, role2: str) -> bool:
        """Check if role1 has higher or equal privilege than role2"""
        return get_role_level(role1) >= get_role_level(role2)
    
    @staticmethod
    def is_admin_role(role_code: str) -> bool:
        """Check if role is an admin role"""
        return is_admin_role(role_code)
    
    @staticmethod
    def can_manage_admins(role_code: str) -> bool:
        """Check if role can manage admin users"""
        return can_manage_admins(role_code)
    
    def get_role_permissions(self, role_code: str, db: Optional[Session] = None) -> List[str]:
        """
        Get permissions for a role from database.
        
        Args:
            role_code: Role code
            db: Database session (required if not set in __init__)
            
        Returns:
            List of permission strings
        """
        db_session = db or self.db
        if not db_session:
            raise ValueError("Database session required to load permissions")
        
        return self._load_role_permissions(role_code, db_session)
    
    def has_permission(
        self,
        role_code: str,
        permission: str,
        custom_permissions: Optional[List[str]] = None,
        db: Optional[Session] = None
    ) -> bool:
        """
        Check if role has a specific permission.
        
        IMPORTANT: Permission checks consult custom permissions (from JWT) first,
        then fall back to database-stored role permissions.
        
        Args:
            role_code: User's role code
            permission: Permission to check (e.g., "user:create")
            custom_permissions: Optional list of custom permissions from JWT/database
            db: Database session (required if not set in __init__)
            
        Returns:
            True if role has permission
        """
        # No special-case: tenant-scoped roles (e.g., CHIEF_RESIDENT/RESIDENT)
        # should have their permissions provided via custom_permissions or tenant role lookups.
        
        # Check custom permissions first (from JWT token)
        # Note: Empty list [] is falsy, so we check if it's not None and has items
        if custom_permissions is not None and len(custom_permissions) > 0:
            # Check for exact match
            if permission in custom_permissions:
                return True
            # Check for wildcard permissions (e.g., "user:*" matches "user:create")
            for custom_perm in custom_permissions:
                if custom_perm.endswith(":*"):
                    resource = custom_perm.split(":")[0]
                    if permission.startswith(f"{resource}:"):
                        return True
                if custom_perm == "*" or custom_perm == "all:*":
                    return True
            
            # Check if generic permission can be satisfied by specific permissions
            # Example: "user:create" can be satisfied by "user:create_program_director"
            if ":" in permission:
                resource, action = permission.split(":", 1)
                for custom_perm in custom_permissions:
                    if ":" in custom_perm:
                        perm_resource, perm_action = custom_perm.split(":", 1)
                        # If resource matches and perm_action starts with action, grant permission
                        if perm_resource == resource and perm_action.startswith(action):
                            return True
        
        # Always check database permissions (source of truth)
        # This ensures we have the latest permissions even if JWT is stale
        db_session = db or self.db
        if db_session:
            role_perms = self._load_role_permissions(role_code, db_session)
            
            # Check for exact match
            if permission in role_perms:
                return True
            
            # Check for wildcard in role permissions
            for role_perm in role_perms:
                if role_perm.endswith(":*"):
                    resource = role_perm.split(":")[0]
                    if permission.startswith(f"{resource}:"):
                        return True
                if role_perm == "*" or role_perm == "all:*":
                    return True
            
            # Check if generic permission can be satisfied by specific permissions
            # Example: "user:create" can be satisfied by "user:create_program_director"
            if ":" in permission:
                resource, action = permission.split(":", 1)
                # Check if any role permission starts with the same resource:action pattern
                for role_perm in role_perms:
                    if ":" in role_perm:
                        perm_resource, perm_action = role_perm.split(":", 1)
                        # If resource matches and perm_action starts with action, grant permission
                        # Example: permission="user:create" matches role_perm="user:create_program_director"
                        if perm_resource == resource and perm_action.startswith(action):
                            return True
        
        return False
    
    def can_perform_operation(self, role_code: str, operation: str, db: Optional[Session] = None) -> bool:
        """
        Check if role can perform a specific operation.
        
        This checks if the role has any permission that allows the operation.
        Operations are inferred from permission strings (e.g., "user:create" allows "create" operation).
        
        Args:
            role_code: User's role code
            operation: Operation to check (e.g., "create", "activate", "delete")
            db: Database session (required if not set in __init__)
            
        Returns:
            True if role can perform operation
        """
        # No special-case for CHIEF_RESIDENT here; permissions are resolved from
        # available role permissions (custom_permissions or DB).
        
        db_session = db or self.db
        if not db_session:
            return False
        
        # Get role permissions
        permissions = self._load_role_permissions(role_code, db_session)
        
        # Check if any permission allows the operation
        # For example, "user:create" allows "create" operation on "user" resource
        for perm in permissions:
            if perm == "*" or perm == "all:*":
                return True
            
            # Check if permission matches operation pattern
            # Format: "resource:action" where action may contain operation
            if ":" in perm:
                parts = perm.split(":")
                if len(parts) >= 2:
                    action = parts[1]
                    # Check if action contains the operation or is a wildcard
                    if action == "*" or action == operation or operation in action:
                        return True
        
        return False
    
    def can_manage_user_role(self, manager_role: str, target_user_role: str) -> bool:
        """
        Check if a manager role can manage a target user role.
        
        Rules:
        - PLATFORM_ADMIN can manage everyone
        - TENANT_ADMIN can manage everyone in their tenant (except PLATFORM_ADMIN)
        - PROGRAM_DIRECTOR can manage dept users but not admins
        
        Args:
            manager_role: Role of the user trying to manage
            target_user_role: Role of the user being managed
            
        Returns:
            True if manager can manage target user
        """
        # CHIEF_RESIDENT uses separate RBAC - cannot manage users
        if manager_role == ROLE_CHIEF_RESIDENT:
            return False
        
        manager_level = get_role_level(manager_role)
        target_level = get_role_level(target_user_role)
        
        # PLATFORM_ADMIN can manage everyone
        if manager_role == "PLATFORM_ADMIN":
            return True
        
        # TENANT_ADMIN can manage everyone in their tenant (except PLATFORM_ADMIN)
        if manager_role == "TENANT_ADMIN":
            return target_user_role != "PLATFORM_ADMIN"
        
        # PROGRAM_DIRECTOR can manage lower-level roles (not admins)
        if manager_role == "PROGRAM_DIRECTOR":
            # Cannot manage any admin roles
            if is_admin_role(target_user_role):
                return False
            # Can manage lower-level roles
            return manager_level > target_level
        
        # RESIDENT cannot manage users
        if manager_role == "RESIDENT":
            return False
        
        # Default: cannot manage
        return False
    
    def clear_cache(self):
        """Clear the permission cache"""
        self._permission_cache.clear()


# Singleton instance (will be initialized with db session when needed)
_role_hierarchy: Optional[RoleHierarchy] = None

def get_role_hierarchy(db: Optional[Session] = None) -> RoleHierarchy:
    """
    Get singleton RoleHierarchy instance.
    
    Args:
        db: Optional database session to initialize with
        
    Returns:
        RoleHierarchy instance
    """
    global _role_hierarchy
    if _role_hierarchy is None:
        _role_hierarchy = RoleHierarchy(db)
    elif db and not _role_hierarchy.db:
        # Update db session if provided and not set
        _role_hierarchy.db = db
    return _role_hierarchy
