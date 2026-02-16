"""
Repository layer for Department Management - async database access
Uses tenant-specific schemas (tenant_1.departments, tenant_2.departments, etc.)
"""
from typing import Optional, List
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_, or_, text
from sqlalchemy.orm import selectinload

from models.department import Department
from models.user import User
from department_management.schemas.department import DepartmentFilterParams, PaginationParams
from department_management.utils.schema import get_tenant_schema_name


class DepartmentRepository:
    """
    Repository for department database operations.
    All queries operate within tenant-specific schemas.
    Schema isolation ensures no cross-tenant data access.
    """
    
    def __init__(self, db: AsyncSession, tenant_id: int):
        """
        Initialize repository with tenant context.
        
        Args:
            db: Async database session
            tenant_id: Tenant ID for schema resolution
        """
        self.db = db
        self.tenant_id = tenant_id
        self.schema_name = get_tenant_schema_name(tenant_id)
    
    async def create(self, department_data: dict) -> Department:
        """
        Create a new department in tenant schema.
        
        Args:
            department_data: Dictionary with department fields
            
        Returns:
            Created Department instance
        """
        # Set schema context for this operation (include core for FK references)
        await self.db.execute(text(f"SET search_path TO {self.schema_name}, core, public"))
        
        # Create department (schema is set via search_path)
        department = Department(**department_data)
        self.db.add(department)
        await self.db.flush()  # Flush to get the ID
        
        # Re-set schema context before refresh to ensure correct schema resolution
        # Refresh queries the database, so we need to ensure schema context is correct
        await self.db.execute(text(f"SET search_path TO {self.schema_name}, core, public"))
        await self.db.refresh(department)
        
        await self.db.commit()
        return department
    
    async def get_by_id(self, department_id: int) -> Optional[Department]:
        """
        Get department by ID from tenant schema.
        Schema isolation ensures only this tenant's departments are accessible.
        
        Args:
            department_id: Department ID (Integer)
            
        Returns:
            Department instance or None
        """
        # Set schema context (include core for FK references)
        await self.db.execute(text(f"SET search_path TO {self.schema_name}, core, public"))
        
        # Query with explicit tenant_id filter and status filter (only ACTIVE)
        # Even though schema isolation should handle it, this prevents any edge cases
        stmt = select(Department).where(
            and_(
                Department.id == department_id,
                Department.tenant_id == self.tenant_id,
                Department.status == 'ACTIVE'  # Only return active departments
            )
        )
        result = await self.db.execute(stmt)
        return result.scalars().first()  # Use first() instead of scalar_one_or_none()
    
    async def get_by_code(self, code: str) -> Optional[Department]:
        """
        Get department by code from tenant schema.
        Schema isolation ensures only this tenant's departments are accessible.
        
        Args:
            code: Department code
            
        Returns:
            Department instance or None
        """
        # Set schema context (include core for FK references)
        await self.db.execute(text(f"SET search_path TO {self.schema_name}, core, public"))
        
        # Query with explicit tenant_id filter for extra safety
        # Even though schema isolation should handle it, this prevents any edge cases
        stmt = select(Department).where(
            and_(
                Department.code == code,
                Department.tenant_id == self.tenant_id
            )
        )
        result = await self.db.execute(stmt)
        return result.scalars().first()  # Use first() instead of scalar_one_or_none()
    
    async def update(self, department: Department, update_data: dict) -> Department:
        """
        Update department fields in tenant schema.
        
        Args:
            department: Department instance to update
            update_data: Dictionary with fields to update
            
        Returns:
            Updated Department instance
            
        Raises:
            ValueError: If tenant_id is in update_data (immutable)
        """
        # Set schema context (include core for FK references)
        await self.db.execute(text(f"SET search_path TO {self.schema_name}, core, public"))
        
        # Prevent tenant_id changes (immutable field)
        if 'tenant_id' in update_data:
            raise ValueError("tenant_id cannot be changed - it is immutable")
        
        for key, value in update_data.items():
            if value is not None:
                setattr(department, key, value)
        
        await self.db.flush()  # Flush to ensure changes are in the database
        
        # Refresh before commit to get updated fields (including updated_at timestamp)
        await self.db.refresh(department)
        
        await self.db.commit()
        return department
    
    async def list(
        self,
        filters: Optional[DepartmentFilterParams] = None,
        pagination: Optional[PaginationParams] = None
    ) -> tuple[List[Department], int]:
        """
        List departments with filtering and pagination from tenant schema.
        Schema isolation ensures only this tenant's departments are accessible.
        
        Args:
            filters: Optional filter parameters
            pagination: Optional pagination parameters
            
        Returns:
            Tuple of (list of departments, total count)
        """
        # Set schema context (include core for FK references)
        await self.db.execute(text(f"SET search_path TO {self.schema_name}, core, public"))
        
        # Base query - exclude inactive/deleted departments (only ACTIVE by default)
        stmt = select(Department).where(Department.status == 'ACTIVE')
        count_stmt = select(func.count()).select_from(Department).where(Department.status == 'ACTIVE')
        
        # Apply filters
        if filters:
            if filters.status:
                # Allow override of status filter if explicitly provided
                stmt = stmt.where(Department.status == filters.status)
                count_stmt = count_stmt.where(Department.status == filters.status)
            
            if filters.specialty:
                stmt = stmt.where(Department.specialty.ilike(f"%{filters.specialty}%"))
                count_stmt = count_stmt.where(Department.specialty.ilike(f"%{filters.specialty}%"))
            
            if filters.search:
                search_filter = or_(
                    Department.name.ilike(f"%{filters.search}%"),
                    Department.code.ilike(f"%{filters.search}%")
                )
                stmt = stmt.where(search_filter)
                count_stmt = count_stmt.where(search_filter)
        
        # Get total count
        count_result = await self.db.execute(count_stmt)
        total = count_result.scalar()
        
        # Apply pagination
        if pagination:
            offset = (pagination.page - 1) * pagination.page_size
            stmt = stmt.offset(offset).limit(pagination.page_size)
        
        # Order by created_at DESC (latest first)
        stmt = stmt.order_by(Department.created_at.desc())
        
        # Execute query
        result = await self.db.execute(stmt)
        departments = result.scalars().all()
        
        return list(departments), total
    
    async def check_residents_exist(self, department_id: int) -> bool:
        """
        Check if any residents exist for this department.
        
        Args:
            department_id: Department ID (Integer)
            
        Returns:
            True if residents exist, False otherwise
        """
        # Note: This assumes a residents table exists with department_id foreign key
        # Adjust table/model name based on your actual schema
        try:
            from models.resident import Resident
            stmt = select(func.count()).select_from(Resident).where(
                Resident.department_id == department_id
            )
            result = await self.db.execute(stmt)
            count = result.scalar()
            return count > 0
        except Exception:
            # If residents table doesn't exist or model not found, return False
            return False
    
    async def check_rotations_exist(self, department_id: int) -> bool:
        """
        Check if any rotations exist for this department.
        
        Args:
            department_id: Department ID (Integer)
            
        Returns:
            True if rotations exist, False otherwise
        """
        # Note: This assumes a rotations table exists with department_id foreign key
        # Adjust table/model name based on your actual schema
        try:
            from models.rotation import Rotation
            stmt = select(func.count()).select_from(Rotation).where(
                Rotation.department_id == department_id
            )
            result = await self.db.execute(stmt)
            count = result.scalar()
            return count > 0
        except Exception:
            # If rotations table doesn't exist or model not found, return False
            return False
    
    async def verify_program_director(
        self,
        program_director_id: int,
        tenant_id: int
    ) -> Optional[User]:
        """
        Verify program director exists and is active in the same tenant.
        
        Args:
            program_director_id: User ID (Integer)
            tenant_id: Tenant ID (Integer)
            
        Returns:
            User instance if valid, None otherwise
        """
        # Set schema context to ensure we query core.mst_users correctly
        # User table is in core schema, so we need to ensure core is in search_path
        await self.db.execute(text("SET search_path TO core, public"))
        
        # Query User table - explicitly use core schema via model definition
        # Use first() instead of scalar_one_or_none() to avoid "multiple rows" error
        # The User model has schema="core" in __table_args__, so it should query core.mst_users
        stmt = select(User).where(
            and_(
                User.id == program_director_id,
                User.tenant_id == tenant_id,
                User.status == "ACTIVE"
            )
        )
        result = await self.db.execute(stmt)
        user = result.scalars().first()  # Use first() instead of scalar_one_or_none()
        
        # Restore tenant schema context for subsequent operations
        await self.db.execute(text(f"SET search_path TO {self.schema_name}, core, public"))
        
        return user
    
    async def get_statistics(self, department_id: int) -> dict:
        """
        Get department statistics from tenant schema.
        Schema isolation ensures only this tenant's departments are accessible.
        
        Args:
            department_id: Department ID (Integer)
            
        Returns:
            Dictionary with statistics
        """
        # Set schema context (include core for FK references)
        await self.db.execute(text(f"SET search_path TO {self.schema_name}, core, public"))
        
        stats = {
            "total_residents": 0,
            "active_residents": 0,
            "total_rotations": 0,
            "active_rotations": 0,
            "program_director_name": None
        }
        
        # Get department (schema isolation via search_path)
        stmt = select(Department).where(
            and_(
                Department.id == department_id,
                Department.tenant_id == self.tenant_id
            )
        )
        result = await self.db.execute(stmt)
        department = result.scalars().first()  # Use first() instead of scalar_one_or_none()
        
        if not department:
            return stats
        
        # Get program director name if exists
        if department.program_director_id:
            # Set schema context to core for User query
            await self.db.execute(text("SET search_path TO core, public"))
            user_stmt = select(User).where(User.id == department.program_director_id)
            user_result = await self.db.execute(user_stmt)
            user = user_result.scalars().first()  # Use first() instead of scalar_one_or_none()
            # Restore tenant schema context
            await self.db.execute(text(f"SET search_path TO {self.schema_name}, core, public"))
            if user:
                stats["program_director_name"] = f"{user.first_name} {user.last_name}"
        
        # Get resident counts (if residents table exists)
        try:
            from models.resident import Resident
            resident_count_stmt = select(func.count()).select_from(Resident).where(
                Resident.department_id == department_id
            )
            resident_result = await self.db.execute(resident_count_stmt)
            stats["total_residents"] = resident_result.scalar() or 0
            
            active_resident_stmt = select(func.count()).select_from(Resident).where(
                and_(
                    Resident.department_id == department_id,
                    Resident.status == "ACTIVE"
                )
            )
            active_resident_result = await self.db.execute(active_resident_stmt)
            stats["active_residents"] = active_resident_result.scalar() or 0
        except Exception:
            pass
        
        # Get rotation counts (if rotations table exists)
        try:
            from models.rotation import Rotation
            rotation_count_stmt = select(func.count()).select_from(Rotation).where(
                Rotation.department_id == department_id
            )
            rotation_result = await self.db.execute(rotation_count_stmt)
            stats["total_rotations"] = rotation_result.scalar() or 0
            
            active_rotation_stmt = select(func.count()).select_from(Rotation).where(
                and_(
                    Rotation.department_id == department_id,
                    Rotation.status == "ACTIVE"
                )
            )
            active_rotation_result = await self.db.execute(active_rotation_stmt)
            stats["active_rotations"] = active_rotation_result.scalar() or 0
        except Exception:
            pass
        
        return stats
    
    async def get_user_departments(
        self,
        core_user_id: int,
        tenant_id: int
    ) -> tuple[Optional[dict], list]:
        """
        Retrieve departments assigned to a user based on JWT credentials.
        
        Algorithm:
        1. Extract user identifier from JWT
        2. Query core.mst_users to get user details
        3. Query tenant-specific tenant_users table to get assigned department IDs
        4. Fetch department details from tenant-specific departments table
        5. Return department IDs and names
        
        Args:
            core_user_id: Core user ID from JWT
            tenant_id: Tenant ID from JWT
            
        Returns:
            Tuple of (user_dict, departments_list) where:
            - user_dict: Dictionary with user details {id, username, email, tenant_id}
            - departments_list: List of dicts with {id, name, code, specialty, is_primary}
            
        Returns:
            Tuple of (None, []) if user or no departments found
        """
        # Set schema context for core queries
        await self.db.execute(text("SET search_path TO core, public"))
        
        # Step 1: Validate and locate user in core_mst_users table
        user_stmt = select(User).where(
            User.id == core_user_id
        )
        user_result = await self.db.execute(user_stmt)
        user = user_result.scalars().first()
        
        if not user:
            # User not found in core.mst_users
            return None, []
        
        # Verify user's tenant matches the JWT tenant
        if user.tenant_id != tenant_id:
            # User doesn't belong to this tenant
            return None, []
        
        # Step 2: Query tenant-specific tenant_users table
        # Set schema context to tenant schema
        schema_name = f"tenant_{tenant_id}"
        await self.db.execute(text(f"SET search_path TO {schema_name}, core, public"))
        
        # Query tenant_users table to get department IDs
        tenant_user_result = await self.db.execute(
            text(f"""
                SELECT id, core_user_id, department_ids, primary_department_id
                FROM {schema_name}.tenant_users
                WHERE core_user_id = :core_user_id AND tenant_id = :tenant_id
            """),
            {"core_user_id": core_user_id, "tenant_id": tenant_id}
        )
        tenant_user = tenant_user_result.first()
        
        if not tenant_user:
            # User not found in tenant-specific tenant_users table
            return None, []
        
        # Extract department IDs from JSON array
        department_ids = tenant_user.department_ids or []
        primary_department_id = tenant_user.primary_department_id
        
        if not department_ids:
            # User has no assigned departments
            user_dict = {
                "id": user.id,
                "username": user.username,
                "email": user.email,
                "tenant_id": tenant_id
            }
            return user_dict, []
        
        # Step 3: Fetch department details from tenant-specific departments table
        departments_list = []
        
        for dept_id in department_ids:
            dept_result = await self.db.execute(
                text(f"""
                    SELECT id, name, code, specialty
                    FROM {schema_name}.departments
                    WHERE id = :dept_id AND tenant_id = :tenant_id AND status = 'ACTIVE'
                """),
                {"dept_id": dept_id, "tenant_id": tenant_id}
            )
            dept = dept_result.first()
            
            if dept:
                departments_list.append({
                    "id": dept.id,
                    "name": dept.name,
                    "code": dept.code,
                    "specialty": dept.specialty,
                    "is_primary": dept.id == primary_department_id
                })
        
        # Prepare user response dict
        user_dict = {
            "id": user.id,
            "username": user.username,
            "email": user.email,
            "tenant_id": tenant_id
        }
        
        return user_dict, departments_list
