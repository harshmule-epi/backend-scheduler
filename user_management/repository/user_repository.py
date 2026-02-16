"""
User Repository - Database operations for user management
"""
from typing import Optional, List, Dict, Any
from sqlalchemy.orm import Session
from sqlalchemy import or_, and_, func
from sqlalchemy.orm import joinedload

from models.user import User
from models.role import Role
from models.tenant import Tenant
from models.user_access_control import UserAccessControl


class UserRepository:
    """Repository for user database operations"""
    
    def __init__(self, db: Session):
        self.db = db
    
    def get_by_id(self, user_id: int, tenant_id: Optional[int] = None) -> Optional[User]:
        """Get user by ID with optional tenant filter, excluding soft-deleted users"""
        query = self.db.query(User).options(
            joinedload(User.role),
            joinedload(User.tenant)
        ).filter(
            User.id == user_id,
            User.status != "DELETED"  # Exclude soft-deleted users
        )
        
        if tenant_id:
            query = query.filter(User.tenant_id == tenant_id)
        
        return query.first()
    
    def get_by_email(self, email: str, tenant_id: Optional[int] = None) -> Optional[User]:
        """Get user by email with optional tenant filter"""
        query = self.db.query(User).filter(User.email == email)
        
        if tenant_id:
            query = query.filter(User.tenant_id == tenant_id)
        
        return query.first()
    
    def get_by_username(self, username: str, tenant_id: Optional[int] = None) -> Optional[User]:
        """Get user by username with optional tenant filter"""
        query = self.db.query(User).filter(User.username == username)
        
        if tenant_id:
            query = query.filter(User.tenant_id == tenant_id)
        
        return query.first()
    
    def check_admin_exists(self, tenant_id: int) -> bool:
        """Check if tenant has any admin user (TENANT_ADMIN)"""
        admin_roles = self.db.query(Role).filter(
            Role.role_code.in_(["TENANT_ADMIN", "PLATFORM_ADMIN"])
        ).all()
        
        if not admin_roles:
            return False
        
        admin_role_ids = [role.id for role in admin_roles]
        
        admin_user = self.db.query(User).filter(
            and_(
                User.tenant_id == tenant_id,
                User.role_id.in_(admin_role_ids),
                User.status != "DELETED"
            )
        ).first()
        
        return admin_user is not None
    
    def get_role_by_code(self, role_code: str) -> Optional[Role]:
        """Get role by role code"""
        return self.db.query(Role).filter(Role.role_code == role_code).first()
    
    def create(self, user_data: Dict[str, Any]) -> User:
        """Create a new user"""
        user = User(**user_data)
        self.db.add(user)
        self.db.flush()  # Flush to get the ID
        return user
    
    def update(self, user: User, update_data: Dict[str, Any]) -> User:
        """Update user fields"""
        for key, value in update_data.items():
            if value is not None:
                setattr(user, key, value)
        
        self.db.flush()
        return user
    
    def delete(self, user: User) -> None:
        """Soft delete user (set status to DELETED)"""
        user.status = "DELETED"
        self.db.flush()
    
    def list_users(
        self,
        tenant_id: Optional[int] = None,
        department_ids: Optional[List[int]] = None,
        status: Optional[str] = None,
        role_code: Optional[str] = None,
        search: Optional[str] = None,
        page: int = 1,
        page_size: int = 10
    ) -> tuple[List[User], int]:
        """
        List users with filters and pagination
        
        Returns:
            Tuple of (users list, total count)
        """
        # Base query
        query = self.db.query(User).options(
            joinedload(User.role),
            joinedload(User.tenant)
        )
        
        # Apply filters
        if tenant_id:
            query = query.filter(User.tenant_id == tenant_id)
        
        if status:
            query = query.filter(User.status == status)
        else:
            # Exclude deleted by default
            query = query.filter(User.status != "DELETED")
        
        if role_code:
            role = self.get_role_by_code(role_code)
            if role:
                query = query.filter(User.role_id == role.id)
        
        # Department filter - need to join with UserAccessControl
        if department_ids:
            # Handle both single ID and list of IDs
            if not isinstance(department_ids, list):
                department_ids = [department_ids]
            
            # Show users that either:
            # 1. Have UserAccessControl with matching department_id(s), OR
            # 2. Don't have any UserAccessControl records (unrestricted access)
            from sqlalchemy import exists
            has_department_access = exists().where(
                and_(
                    UserAccessControl.user_id == User.id,
                    UserAccessControl.department_id.in_(department_ids),
                    UserAccessControl.status == "ACTIVE",
                    UserAccessControl.is_primary == True
                )
            )
            has_no_access_control = ~exists().where(
                UserAccessControl.user_id == User.id
            )
            query = query.filter(or_(has_department_access, has_no_access_control))
        
        # Search filter
        if search:
            search_pattern = f"%{search}%"
            query = query.filter(
                or_(
                    User.username.ilike(search_pattern),
                    User.email.ilike(search_pattern),
                    User.first_name.ilike(search_pattern),
                    User.last_name.ilike(search_pattern)
                )
            )

        # Exclude users with role code RESIDENT from listings
        # Keep users without a role (role_id is null)
        query = query.filter(~User.role.has(Role.role_code == 'RESIDENT'))
        
        # Get total count before pagination
        total = query.count()
        
        # Apply pagination and ordering - sort by created_at DESC (latest first)
        offset = (page - 1) * page_size
        users = query.order_by(User.created_at.desc()).offset(offset).limit(page_size).all()
        
        return users, total
    
    def get_user_department(self, user_id: int) -> Optional[int]:
        """Get user's primary department ID from UserAccessControl"""
        access = self.db.query(UserAccessControl).filter(
            and_(
                UserAccessControl.user_id == user_id,
                UserAccessControl.status == "ACTIVE",
                UserAccessControl.is_primary == True
            )
        ).first()
        
        return access.department_id if access else None

    def get_user_departments(self, user_id: int, tenant_id: Optional[int] = None) -> List[int]:
        """Get all department IDs associated with a user from tenant_users table.
        
        Fetches departments from the tenant-specific tenant_users table for the specified tenant,
        instead of relying on UserAccessControl.
        
        Args:
            user_id: Core user ID to query (from core.mst_users.id)
            tenant_id: Tenant ID (required to query the correct tenant schema)
            
        Returns:
            List of unique department IDs (may be empty if tenant_id is not provided or user not found)
        """
        # If tenant_id is not provided, try to get it from UserAccessControl as fallback
        if tenant_id is None:
            # Fallback: Try to get tenant_id from UserAccessControl
            access_record = self.db.query(UserAccessControl).filter(
                and_(
                    UserAccessControl.user_id == user_id,
                    UserAccessControl.status == "ACTIVE"
                )
            ).first()
            
            if access_record:
                tenant_id = access_record.tenant_id
            else:
                # No tenant information available
                return []
        
        # Query tenant_users table from the tenant schema
        from tenant_management.repository.tenant_user_repository import TenantUserRepository
        
        try:
            tenant_repo = TenantUserRepository(self.db, tenant_id)
            
            # Get the tenant user first using core_user_id, then fetch departments
            tenant_user = tenant_repo.get_by_core_user_id(user_id)
            
            if tenant_user and tenant_user.department_ids:
                return list(tenant_user.department_ids)
            else:
                return []
        except Exception:
            # If tenant_users lookup fails, fall back to empty list
            return []
    
    def set_user_department(
        self,
        user_id: int,
        tenant_id: int,
        department_id: Optional[int],
        granted_by: Optional[int] = None
    ) -> UserAccessControl:
        """Set or update user's primary department access"""
        # Deactivate existing primary access
        existing = self.db.query(UserAccessControl).filter(
            and_(
                UserAccessControl.user_id == user_id,
                UserAccessControl.is_primary == True
            )
        ).all()
        
        for access in existing:
            access.is_primary = False
            access.status = "REVOKED"
        
        # Create new primary access if department_id provided
        if department_id:
            access = UserAccessControl(
                user_id=user_id,
                tenant_id=tenant_id,
                department_id=department_id,
                access_level="DEPARTMENT",
                is_primary=True,
                status="ACTIVE",
                granted_by=granted_by
            )
            self.db.add(access)
            self.db.flush()
            return access
        
        return None
    
    def get_tenant(self, tenant_id: int) -> Optional[Tenant]:
        """Get tenant by ID"""
        return self.db.query(Tenant).filter(Tenant.id == tenant_id).first()

