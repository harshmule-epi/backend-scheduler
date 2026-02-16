"""
Tenant User Repository - Database operations for tenant-scoped users
"""
from typing import Optional, List, Dict, Any
from sqlalchemy.orm import Session
from sqlalchemy import and_, text, func
from sqlalchemy.orm.attributes import flag_modified
from models.tenant_users import TenantUser
import logging

logger = logging.getLogger(__name__)


class TenantUserRepository:
    """Repository for tenant user database operations"""
    
    def __init__(self, db: Session, tenant_id: int):
        self.db = db
        self.tenant_id = tenant_id
        self.schema_name = f"tenant_{tenant_id}"
    
    def get_by_id(self, user_id: int) -> Optional[TenantUser]:
        """Get tenant user by ID"""
        self.db.execute(text(f"SET search_path TO {self.schema_name}, core, public"))
        return self.db.query(TenantUser).filter(
            and_(
                TenantUser.id == user_id,
                TenantUser.tenant_id == self.tenant_id,
                TenantUser.is_deleted == False
            )
        ).first()
    
    def get_by_email(self, email: str) -> Optional[TenantUser]:
        """Get tenant user by email (case-insensitive, trimmed)"""
        try:
            self.db.execute(text(f"SET search_path TO {self.schema_name}, core, public"))
        except Exception:
            pass

        email_key = (email or "").strip().lower()
        logger.info(f"TenantUserRepository.get_by_email: schema={self.schema_name}, email={email_key}")
        user = self.db.query(TenantUser).filter(
            and_(
                func.lower(func.trim(TenantUser.email)) == email_key,
                TenantUser.tenant_id == self.tenant_id,
                TenantUser.is_deleted == False
            )
        ).first()
        logger.info(f"TenantUserRepository.get_by_email: found={bool(user)} id={getattr(user,'id',None)}")
        return user
    
    def get_by_username(self, username: str) -> Optional[TenantUser]:
        """Get tenant user by username (case-insensitive, trimmed)"""
        try:
            self.db.execute(text(f"SET search_path TO {self.schema_name}, core, public"))
        except Exception:
            pass

        username_key = (username or "").strip().lower()
        logger.info(f"TenantUserRepository.get_by_username: schema={self.schema_name}, username={username_key}")
        user = self.db.query(TenantUser).filter(
            and_(
                func.lower(func.trim(TenantUser.username)) == username_key,
                TenantUser.tenant_id == self.tenant_id,
                TenantUser.is_deleted == False
            )
        ).first()
        logger.info(f"TenantUserRepository.get_by_username: found={bool(user)} id={getattr(user,'id',None)}")
        return user
    
    def get_departments(self, core_user_id: int) -> Optional[List[int]]:
        """
        Get all department IDs for a user using core_user_id.
        
        Args:
            core_user_id: Core user ID (from core.mst_users.id)
            
        Returns:
            List of department IDs, or empty list if user not found
        """
        user = self.get_by_core_user_id(core_user_id)
        if not user:
            return []
        
        # Return department_ids from JSON array
        dept_ids = user.department_ids or []
        logger.info(f"TenantUserRepository.get_departments: core_user_id={core_user_id}, dept_ids={dept_ids}")
        return list(dict.fromkeys(dept_ids))  # Deduplicate while preserving order

    def get_by_core_user_id(self, core_user_id: int) -> Optional[TenantUser]:
        """Get tenant user by core user id mapping (core_user_id)"""
        try:
            self.db.execute(text(f"SET search_path TO {self.schema_name}, core, public"))
        except Exception:
            pass

        logger.info(f"TenantUserRepository.get_by_core_user_id: schema={self.schema_name}, core_user_id={core_user_id}")
        try:
            # Use raw SQL to handle cases where the ORM model lacks the core_user_id column
            row = self.db.execute(
                text(f"SELECT id FROM {self.schema_name}.tenant_users WHERE core_user_id = :core_user_id AND tenant_id = :tenant_id AND (is_deleted IS NULL OR is_deleted = false) LIMIT 1"),
                {"core_user_id": core_user_id, "tenant_id": self.tenant_id}
            ).first()
            if not row:
                logger.info(f"TenantUserRepository.get_by_core_user_id: found=False")
                return None

            tenant_user_id = row[0]
            user = self.get_by_id(tenant_user_id)
            logger.info(f"TenantUserRepository.get_by_core_user_id: found=True id={tenant_user_id}")
            return user
        except Exception as e:
            logger.exception(f"Error in get_by_core_user_id: {str(e)}")
            return None
    
    def get_primary_department(self, user_id: int) -> Optional[int]:
        """
        Get the primary department ID for a tenant user.
        
        Returns:
            Primary department ID, or None if not set
        """
        user = self.get_by_id(user_id)
        if not user:
            return None
        
        return user.primary_department_id
    
    def add_department(self, user_id: int, department_id: int, set_primary: bool = False) -> bool:
        """
        Add a department to a user's department list.
        
        Args:
            user_id: User ID
            department_id: Department ID to add
            set_primary: If True, set this as the primary department
            
        Returns:
            True if successful, False if user not found
        """
        user = self.get_by_id(user_id)
        if not user:
            return False
        
        # Add to department_ids if not already present
        dept_ids = list(user.department_ids or [])
        if department_id not in dept_ids:
            dept_ids.append(department_id)
            user.department_ids = dept_ids
        
        # Set as primary if requested
        if set_primary:
            user.primary_department_id = department_id
        
        self.db.commit()
        return True
    
    def remove_department(self, user_id: int, department_id: int) -> bool:
        """
        Remove a department from a user's department list.
        
        Args:
            user_id: User ID
            department_id: Department ID to remove
            
        Returns:
            True if successful, False if user not found
        """
        user = self.get_by_id(user_id)
        if not user:
            return False
        
        # Remove from department_ids
        dept_ids = list(user.department_ids or [])
        if department_id in dept_ids:
            dept_ids.remove(department_id)
            user.department_ids = dept_ids
            
            # If this was the primary, clear it
            if user.primary_department_id == department_id:
                user.primary_department_id = dept_ids[0] if dept_ids else None
        
        self.db.commit()
        return True
    
    def set_departments(self, user_id: int, department_ids: List[int], primary_dept_id: Optional[int] = None) -> bool:
        """
        Replace a user's entire department list.
        
        Args:
            user_id: User ID
            department_ids: New list of department IDs
            primary_dept_id: Primary department ID (defaults to first in list)
            
        Returns:
            True if successful, False if user not found
        """
        user = self.get_by_id(user_id)
        if not user:
            return False
        
        # Deduplicate and store
        dept_ids = list(dict.fromkeys(department_ids or []))
        user.department_ids = dept_ids
        
        # Set primary department
        if primary_dept_id and primary_dept_id in dept_ids:
            user.primary_department_id = primary_dept_id
        else:
            user.primary_department_id = dept_ids[0] if dept_ids else None
        
        self.db.commit()
        return True
    
    def update_departments(self, core_user_id: int, department_ids: List[int], primary_dept_id: Optional[int] = None) -> bool:
        """
        Update a user's department list using core_user_id.
        
        Args:
            core_user_id: Core user ID (from core.mst_users.id)
            department_ids: New list of department IDs
            primary_dept_id: Primary department ID (defaults to first in list)
            
        Returns:
            True if successful, False if user not found
        """
        user = self.get_by_core_user_id(core_user_id)
        if not user:
            logger.error(f"TenantUserRepository.update_departments: User not found for core_user_id={core_user_id}")
            return False
        
        # Deduplicate department IDs
        dept_ids = list(dict.fromkeys(department_ids or []))
        
        # Set primary department
        if primary_dept_id and primary_dept_id in dept_ids:
            user.primary_department_id = primary_dept_id
        else:
            user.primary_department_id = dept_ids[0] if dept_ids else None
        
        # Assign list directly - ARRAY type handles native Python lists
        user.department_ids = dept_ids
        flag_modified(user, 'department_ids')
        
        self.db.flush()
        logger.info(f"TenantUserRepository.update_departments: core_user_id={core_user_id}, dept_ids={dept_ids}, primary={user.primary_department_id}")
        return True
    
    def create(self, user_data: Dict[str, Any]) -> TenantUser:
        """Create a new tenant user with department support"""
        self.db.execute(text(f"SET search_path TO {self.schema_name}, core, public"))
        
        dept_ids = user_data.get("department_ids") or []
        primary_dept = user_data.get("primary_department_id")
        if not primary_dept and dept_ids:
            primary_dept = dept_ids[0]
        
        user = TenantUser(
            tenant_id=self.tenant_id,
            username=user_data.get("username"),
            email=user_data.get("email"),
            password_hash=user_data.get("password_hash"),
            first_name=user_data.get("first_name"),
            last_name=user_data.get("last_name"),
            phone=user_data.get("phone"),
            auth_provider=user_data.get("auth_provider", "LOCAL"),
            department_ids=dept_ids,
            primary_department_id=primary_dept,
            status="ACTIVE",
            is_active=True,
        )
        
        self.db.add(user)
        self.db.commit()
        self.db.refresh(user)
        return user
