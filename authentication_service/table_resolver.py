"""
Table Resolution Utility
Maps login_type to business tables and resolves user profiles
"""
from typing import Dict, Any, Optional, Tuple
from sqlalchemy.orm import Session
from sqlalchemy import text, Table, Column, Integer, String, Boolean, DateTime
from config.database import Base
from models.user import User
from models.role import Role
from models.tenant import Tenant
from models.auth_identity import LoginType


class TableResolver:
    """
    Resolves business tables based on login_type and fetches user profiles.
    """
    
    def __init__(self, db: Session):
        self.db = db
    
    def _get_tenant_schema_name(self, tenant_id: int) -> str:
        """Get tenant schema name from tenant ID"""
        return f"tenant_{tenant_id}"
    
    def get_profile_data(
        self,
        login_type: LoginType,
        reference_id: int,
        tenant_id: int
    ) -> Dict[str, Any]:
        """
        Fetch profile data from the appropriate business table based on login_type.
        
        Args:
            login_type: Login type (ADMIN, CHIEF_RESIDENT, RESIDENT)
            reference_id: Reference ID pointing to the business table
            tenant_id: Tenant ID
            
        Returns:
            Dictionary containing profile data with keys:
            - id, email, username, first_name, last_name
            - role_code, role_id (for ADMIN)
            - department_id (for CHIEF_RESIDENT and RESIDENT)
            - Additional fields specific to each type
        """
        if login_type == LoginType.ADMIN:
            return self._get_admin_profile(reference_id, tenant_id)
        elif login_type == LoginType.CHIEF_RESIDENT:
            return self._get_chief_resident_profile(reference_id, tenant_id)
        elif login_type == LoginType.RESIDENT:
            return self._get_resident_profile(reference_id, tenant_id)
        else:
            raise ValueError(f"Invalid login_type: {login_type}")
    
    def _get_admin_profile(self, user_id: int, tenant_id: int) -> Dict[str, Any]:
        """Fetch admin profile from mst_users table"""
        user = self.db.query(User).filter(
            User.id == user_id,
            User.tenant_id == tenant_id
        ).first()
        
        if not user:
            raise ValueError(f"Admin user not found: user_id={user_id}, tenant_id={tenant_id}")
        
        if user.status != "ACTIVE":
            raise ValueError("Admin account is not active")
        
        # Get role information
        role = None
        role_code = None
        role_id = None
        permissions = []
        
        if user.role_id:
            role = self.db.query(Role).filter(Role.id == user.role_id).first()
            if role:
                role_code = role.role_code
                role_id = role.id
                permissions = role.permissions if isinstance(role.permissions, list) else []
        
        return {
            "id": user.id,
            "email": user.email,
            "username": user.username,
            "first_name": user.first_name,
            "last_name": user.last_name,
            "role_code": role_code,
            "role_id": role_id,
            "permissions": permissions,
            "department_id": None,
            "department_name": None,
            "status": user.status,
            "phone": user.phone,
            "avatar": user.avatar
        }
    
    def _get_chief_resident_profile(self, chief_resident_id: int, tenant_id: int) -> Dict[str, Any]:
        """Fetch chief resident profile from mst_chief_resident table"""
        schema_name = self._get_tenant_schema_name(tenant_id)
        self.db.execute(text(f"SET search_path TO {schema_name}, core, public"))
        
        chief_resident_table = Table(
            'mst_chief_resident',
            Base.metadata,
            Column('id', Integer),
            Column('tenant_id', Integer),
            Column('dept_id', Integer),
            Column('username', String),
            Column('email', String),
            Column('first_name', String),
            Column('last_name', String),
            Column('status', String),
            Column('is_active', Boolean),
            Column('phone', String),
            schema=schema_name,
            extend_existing=True
        )
        
        result = self.db.execute(
            chief_resident_table.select().where(
                chief_resident_table.c.id == chief_resident_id,
                chief_resident_table.c.tenant_id == tenant_id,
                chief_resident_table.c.is_active == True
            )
        ).first()
        
        if not result:
            raise ValueError(f"Chief resident not found: id={chief_resident_id}, tenant_id={tenant_id}")
        
        if result.status != "ACTIVE":
            raise ValueError("Chief resident account is not active")
        
        return {
            "id": result.id,
            "email": result.email,
            "username": result.username,
            "first_name": result.first_name,
            "last_name": result.last_name,
            "role_code": "CHIEF_RESIDENT",
            "role_id": None,
            "permissions": [],  # Will be populated by RBAC
            "department_id": result.dept_id,
            "department_name": None,  # Could query department table if needed
            "status": result.status,
            "phone": result.phone
        }
    
    def _get_resident_profile(self, resident_id: int, tenant_id: int) -> Dict[str, Any]:
        """Fetch resident profile from residents table"""
        schema_name = self._get_tenant_schema_name(tenant_id)
        self.db.execute(text(f"SET search_path TO {schema_name}, core, public"))
        
        # Check which columns exist in residents table
        column_check = self.db.execute(
            text(f"""
                SELECT column_name 
                FROM information_schema.columns 
                WHERE table_schema = '{schema_name}' 
                  AND table_name = 'residents'
            """)
        )
        existing_columns = {row[0] for row in column_check.fetchall()}
        
        # Build SELECT query based on existing columns
        select_cols = "id, tenant_id, department_id, first_name, last_name, email, pgy_level, cohort, track, status, preferences"
        
        # Query residents table using raw SQL
        result = self.db.execute(
            text(f"""
                SELECT {select_cols}
                FROM {schema_name}.residents
                WHERE id = :resident_id 
                  AND tenant_id = :tenant_id 
                  AND status = 'Active'
                LIMIT 1
            """),
            {"resident_id": resident_id, "tenant_id": tenant_id}
        ).first()
        
        if not result:
            raise ValueError(f"Resident not found: id={resident_id}, tenant_id={tenant_id}")
        
        # Parse result into a dict
        from types import SimpleNamespace
        col_names = select_cols.split(", ")
        resident_dict = {}
        for i, col in enumerate(col_names):
            resident_dict[col] = result[i]
        
        resident = SimpleNamespace(**resident_dict)
        
        return {
            "id": resident.id,
            "email": resident.email,
            "username": resident.email,  # Use email as username
            "first_name": resident.first_name,
            "last_name": resident.last_name,
            "role_code": "RESIDENT",
            "role_id": None,
            "permissions": [],  # Will be populated by RBAC
            "department_id": resident.department_id,
            "department_name": None,
            "status": resident.status,
            "pgy_level": getattr(resident, 'pgy_level', None),
            "cohort": getattr(resident, 'cohort', None),
            "track": getattr(resident, 'track', None)
        }
    
    def get_permissions(
        self,
        login_type: LoginType,
        role_code: Optional[str],
        user_id: int,
        tenant_id: int
    ) -> list:
        """
        Get permissions based on login_type and role.
        
        Args:
            login_type: Login type
            role_code: Role code (for ADMIN and RESIDENT)
            user_id: User ID
            tenant_id: Tenant ID
            
        Returns:
            List of permission strings
        """
        from rbac.core.tenant_rbac import TenantRBAC
        from rbac.core.role_hierarchy import RoleHierarchy
        from rbac.constants.permissions import organize_permissions_by_action

        tenant_rbac = TenantRBAC(self.db)

        if login_type == LoginType.ADMIN:
            # For admin, fetch TENANT_ADMIN permissions
            role = self.db.query(Role).filter(
                Role.role_code == role_code,
                Role.is_active == True
            ).first()
            if role and role.permissions:
                perms = role.permissions if isinstance(role.permissions, list) else []
                return organize_permissions_by_action(perms)
            return []
        
        elif login_type == LoginType.CHIEF_RESIDENT:
            # For chief_resident, fetch permissions from tenant-scoped roles table
            perms = tenant_rbac.get_permissions("CHIEF_RESIDENT", tenant_id)
            return organize_permissions_by_action(perms) if perms else []
        
        elif login_type == LoginType.RESIDENT:
            # For resident, prefer tenant-scoped role permissions (tenant roles table may contain tenant-specific overrides)
            if role_code:
                perms = tenant_rbac.get_permissions(role_code, tenant_id)
                if perms:
                    return organize_permissions_by_action(perms)

            # Fallback: check core Role then role hierarchy
            if role_code:
                role = self.db.query(Role).filter(
                    Role.role_code == role_code,
                    Role.is_active == True
                ).first()
                if role and role.permissions:
                    perms = role.permissions if isinstance(role.permissions, list) else []
                    return organize_permissions_by_action(perms)

            role_hierarchy = RoleHierarchy(self.db)
            return role_hierarchy.get_role_permissions(role_code or "RESIDENT", self.db)
        
        return []

