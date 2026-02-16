"""
Service layer for Role Management - business logic
"""
from typing import Optional, List, Dict, Any
from sqlalchemy.orm import Session
from sqlalchemy import and_, or_, func
from datetime import datetime

from models.role import Role
from models.user import User
from role_management.schemas.role_schema import (
    RoleCreate,
    RoleUpdate,
    RoleResponse,
    RoleListResponse,
    RoleFilterParams,
    UserRoleResponse,
    UserRoleListResponse,
)
from core.exceptions import NotFoundError, ConflictError, ValidationError
from rbac.schema import UserContext


class RoleService:
    """
    Service for role management business logic.
    Enforces tenant isolation and RBAC rules.
    """
    
    def __init__(self, db: Session, tenant_id: int):
        """
        Initialize service with tenant context.
        
        Args:
            db: Database session
            tenant_id: Tenant ID for tenant isolation
        """
        self.db = db
        self.tenant_id = tenant_id
    
    def create_role(
        self,
        user_context: UserContext,
        role_data: RoleCreate
    ) -> RoleResponse:
        """
        Create a new role.
        
        Args:
            user_context: User context from JWT
            role_data: Role creation data
            
        Returns:
            Created role
            
        Raises:
            ConflictError: If role_code already exists in tenant
        """
        # Check if role_code already exists (globally unique)
        existing = self.db.query(Role).filter(
            Role.role_code == role_data.role_code
        ).first()
        
        if existing:
            raise ConflictError(f"Role with code '{role_data.role_code}' already exists")
        
        # Create role (platform-level, no tenant scoping)
        role = Role(
            role_code=role_data.role_code,
            role_name=role_data.role_name,
            description=role_data.description,
            role_level=role_data.role_level,
            permissions=role_data.permissions,
            is_system_role=role_data.is_system_role,
            is_active=True
        )
        
        self.db.add(role)
        self.db.commit()
        self.db.refresh(role)
        
        return RoleResponse.model_validate(role)
    
    def update_role(
        self,
        user_context: UserContext,
        role_id: int,
        role_data: RoleUpdate
    ) -> RoleResponse:
        """
        Update an existing role.
        
        Args:
            user_context: User context from JWT
            role_id: Role ID to update
            role_data: Role update data
            
        Returns:
            Updated role
            
        Raises:
            NotFoundError: If role not found
            ValidationError: If trying to update system role
        """
        # Get role (tenant-scoped)
        role = self.db.query(Role).filter(
            and_(
                Role.id == role_id,
                Role.tenant_id == self.tenant_id
            )
        ).first()
        
        if not role:
            raise NotFoundError(f"Role with ID {role_id} not found")
        
        # Prevent updating system roles (except by PLATFORM_ADMIN)
        if role.is_system_role and user_context.role != "PLATFORM_ADMIN":
            raise ValidationError("Cannot update system roles")
        
        # Update fields
        if role_data.role_name is not None:
            role.role_name = role_data.role_name
        if role_data.description is not None:
            role.description = role_data.description
        if role_data.role_level is not None:
            role.role_level = role_data.role_level
        if role_data.permissions is not None:
            role.permissions = role_data.permissions
        if role_data.is_system_role is not None:
            # Only PLATFORM_ADMIN can change is_system_role
            if user_context.role == "PLATFORM_ADMIN":
                role.is_system_role = role_data.is_system_role
            else:
                raise ValidationError("Only PLATFORM_ADMIN can modify is_system_role")
        
        role.updated_at = datetime.utcnow()
        
        self.db.commit()
        self.db.refresh(role)
        
        return RoleResponse.model_validate(role)
    
    def get_role(
        self,
        user_context: UserContext,
        role_id: int
    ) -> RoleResponse:
        """
        Get role by ID.
        
        Args:
            user_context: User context from JWT
            role_id: Role ID
            
        Returns:
            Role details
            
        Raises:
            NotFoundError: If role not found
        """
        role = self.db.query(Role).filter(
            and_(
                Role.id == role_id,
                Role.tenant_id == self.tenant_id
            )
        ).first()
        
        if not role:
            raise NotFoundError(f"Role with ID {role_id} not found")
        
        return RoleResponse.model_validate(role)
    
    def list_roles(
        self,
        user_context: UserContext,
        page: int = 1,
        page_size: int = 10,
        filters: Optional[RoleFilterParams] = None
    ) -> RoleListResponse:
        """
        List all roles (tenant-scoped) with pagination and filtering.
        
        Args:
            user_context: User context from JWT
            page: Page number (1-indexed)
            page_size: Items per page
            filters: Optional filter parameters
            
        Returns:
            Paginated list of roles
        """
        # Base query (platform-level roles) - exclude inactive roles by default
        query = self.db.query(Role).filter(
            Role.is_active == True  # Only return active roles
        )
        
        # Exclude roles that should not be assignable through user creation:
        # - PLATFORM_ADMIN: Only system can create platform administrators
        # - RESIDENT: Residents are added through resident management, not user management
        query = query.filter(
            ~Role.role_code.in_(['PLATFORM_ADMIN', 'RESIDENT'])
        )
        
        # Apply filters
        if filters:
            if filters.status:
                # Allow override of status filter if explicitly provided
                if filters.status.upper() == "ACTIVE":
                    query = query.filter(Role.is_active == True)
                elif filters.status.upper() == "INACTIVE":
                    query = query.filter(Role.is_active == False)
            
            if filters.role_level:
                query = query.filter(Role.role_level == filters.role_level.upper())
            
            if filters.is_system_role is not None:
                query = query.filter(Role.is_system_role == filters.is_system_role)
            
            if filters.search:
                search_term = f"%{filters.search}%"
                query = query.filter(
                    or_(
                        Role.role_code.ilike(search_term),
                        Role.role_name.ilike(search_term)
                    )
                )
        
        # Get total count
        total = query.count()
        
        # Apply pagination
        offset = (page - 1) * page_size
        roles = query.order_by(Role.created_at.desc()).offset(offset).limit(page_size).all()
        
        # Calculate total pages
        total_pages = (total + page_size - 1) // page_size if total > 0 else 0
        
        return RoleListResponse(
            items=[RoleResponse.model_validate(role) for role in roles],
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages
        )
    
    def deactivate_role(
        self,
        user_context: UserContext,
        role_id: int
    ) -> RoleResponse:
        """
        Deactivate a role (soft delete).
        
        Args:
            user_context: User context from JWT
            role_id: Role ID to deactivate
            
        Returns:
            Deactivated role
            
        Raises:
            NotFoundError: If role not found
            ValidationError: If role is assigned to any user
            ValidationError: If trying to deactivate system role
        """
        # Get role (platform-level, globally unique by ID)
        role = self.db.query(Role).filter(
            Role.id == role_id
        ).first()
        
        if not role:
            raise NotFoundError(f"Role with ID {role_id} not found")
        
        # Prevent deactivating system roles (except by PLATFORM_ADMIN)
        if role.is_system_role and user_context.role != "PLATFORM_ADMIN":
            raise ValidationError("Cannot deactivate system roles")
        
        # Check if role is assigned to any user
        users_with_role = self.db.query(User).filter(
            and_(
                User.role_id == role_id,
                User.tenant_id == self.tenant_id,
                User.status == "ACTIVE"
            )
        ).count()
        
        if users_with_role > 0:
            raise ValidationError(
                f"Cannot deactivate role: {users_with_role} active user(s) are assigned this role"
            )
        
        # Deactivate role
        role.is_active = False
        role.updated_at = datetime.utcnow()
        
        self.db.commit()
        self.db.refresh(role)
        
        return RoleResponse.model_validate(role)
    
    def assign_role_to_user(
        self,
        user_context: UserContext,
        user_id: int,
        role_id: int
    ) -> UserRoleResponse:
        """
        Assign a role to a user.
        
        Args:
            user_context: User context from JWT
            user_id: User ID
            role_id: Role ID to assign
            
        Returns:
            User role assignment details
            
        Raises:
            NotFoundError: If user or role not found
            ValidationError: If role is not active
            ValidationError: If user is in different tenant
        """
        # Verify user exists and is in same tenant
        user = self.db.query(User).filter(
            and_(
                User.id == user_id,
                User.tenant_id == self.tenant_id
            )
        ).first()
        
        if not user:
            raise NotFoundError(f"User with ID {user_id} not found")
        
        # Verify role exists and is active
        role = self.db.query(Role).filter(
            and_(
                Role.id == role_id,
                Role.tenant_id == self.tenant_id,
                Role.is_active == True
            )
        ).first()
        
        if not role:
            raise NotFoundError(f"Active role with ID {role_id} not found")
        
        # Assign role to user
        user.role_id = role_id
        user.updated_at = datetime.utcnow()
        
        self.db.commit()
        self.db.refresh(user)
        
        return UserRoleResponse(
            user_id=user_id,
            role_id=role_id,
            role_code=role.role_code,
            role_name=role.role_name,
            assigned_at=datetime.utcnow()
        )
    
    def remove_role_from_user(
        self,
        user_context: UserContext,
        user_id: int,
        role_id: int
    ) -> Dict[str, Any]:
        """
        Remove a role from a user.
        
        Args:
            user_context: User context from JWT
            user_id: User ID
            role_id: Role ID to remove
            
        Returns:
            Success message
            
        Raises:
            NotFoundError: If user not found
            ValidationError: If user doesn't have this role
        """
        # Verify user exists and is in same tenant
        user = self.db.query(User).filter(
            and_(
                User.id == user_id,
                User.tenant_id == self.tenant_id
            )
        ).first()
        
        if not user:
            raise NotFoundError(f"User with ID {user_id} not found")
        
        # Verify user has this role
        if user.role_id != role_id:
            raise ValidationError(f"User {user_id} does not have role {role_id}")
        
        # Remove role (set to None)
        user.role_id = None
        user.updated_at = datetime.utcnow()
        
        self.db.commit()
        
        return {
            "message": f"Role {role_id} removed from user {user_id}",
            "user_id": user_id,
            "role_id": role_id
        }
    
    def get_user_roles(
        self,
        user_context: UserContext,
        user_id: int
    ) -> UserRoleListResponse:
        """
        Get all roles assigned to a user.
        
        Currently returns the primary role (from User.role_id).
        Can be extended to support multiple roles via UserAccessControl.
        
        Args:
            user_context: User context from JWT
            user_id: User ID
            
        Returns:
            List of user roles
            
        Raises:
            NotFoundError: If user not found
        """
        # Verify user exists and is in same tenant
        user = self.db.query(User).filter(
            and_(
                User.id == user_id,
                User.tenant_id == self.tenant_id
            )
        ).first()
        
        if not user:
            raise NotFoundError(f"User with ID {user_id} not found")
        
        roles = []
        
        # Get primary role from User.role_id
        if user.role_id:
            role = self.db.query(Role).filter(Role.id == user.role_id).first()
            if role:
                roles.append(
                    UserRoleResponse(
                        user_id=user_id,
                        role_id=role.id,
                        role_code=role.role_code,
                        role_name=role.role_name,
                        assigned_at=user.updated_at or user.created_at
                    )
                )
        
        return UserRoleListResponse(
            user_id=user_id,
            roles=roles
        )

