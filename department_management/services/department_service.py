"""
Service layer for Department Management - business logic
"""
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession
from datetime import datetime
from fastapi import Request

from department_management.repositories.department_repository import DepartmentRepository
from department_management.schemas.department import (
    DepartmentCreate,
    DepartmentUpdate,
    DepartmentConfigUpdate,
    DepartmentFilterParams,
    PaginationParams,
    DepartmentListResponse,
    DepartmentResponse,
    DepartmentConfigResponse,
    DepartmentStatistics,
)
from department_management.utils.audit import log_department_audit
from core.exceptions import NotFoundError, ConflictError, ValidationError


class DepartmentService:
    """
    Service for department business logic.
    Uses schema-per-tenant architecture: tenant_1.departments, tenant_2.departments, etc.
    Schema isolation ensures complete tenant data separation.
    """
    
    def __init__(self, db: AsyncSession, tenant_id: int):
        """
        Initialize service with tenant context.
        
        Args:
            db: Async database session
            tenant_id: Tenant ID for schema resolution
        """
        self.db = db
        self.tenant_id = tenant_id
        self.repository = DepartmentRepository(db, tenant_id)
    
    async def create_department(
        self,
        department_data: DepartmentCreate,
        user_id: int,
        request: Optional[Request] = None
    ) -> DepartmentResponse:
        """
        Create a new department in tenant schema.
        
        Args:
            department_data: Department creation data
            user_id: User ID (Integer creating the department)
            
        Returns:
            Created department response
            
        Raises:
            ConflictError: If department code already exists
        """
        # Check if code already exists in tenant schema
        existing = await self.repository.get_by_code(department_data.code)
        if existing:
            raise ConflictError(f"Department with code '{department_data.code}' already exists")
        
        # Prepare department data
        dept_dict = {
            "tenant_id": self.tenant_id,  # Keep for reference
            "name": department_data.name,
            "code": department_data.code,
            "specialty": department_data.specialty,
            "configuration": department_data.configuration.model_dump(),
            "status": "ACTIVE",
            "created_by": user_id
        }
        
        # Create department in tenant schema
        department = await self.repository.create(dept_dict)
        
        # Log audit event
        # Note: user_context is optional - if not provided, audit service will use user_id and tenant_id
        await log_department_audit(
            self.db,
            action_type="CREATE",
            user_id=user_id,
            tenant_id=self.tenant_id,
            department_id=department.id,
            description=f"Department '{department.name}' (code: {department.code}) created",
            new_values=dept_dict,
            metadata={"code": department.code},
            user_context=None,  # Pass None instead of creating invalid UserContext
            request=request
        )
        
        return DepartmentResponse.model_validate(department)
    
    async def get_department(
        self,
        department_id: int
    ) -> DepartmentResponse:
        """
        Get department by ID from tenant schema.
        Schema isolation ensures only this tenant's departments are accessible.
        
        Args:
            department_id: Department ID (Integer)
            
        Returns:
            Department response
            
        Raises:
            NotFoundError: If department not found
        """
        department = await self.repository.get_by_id(department_id)
        if not department:
            raise NotFoundError(f"Department with ID {department_id} not found")
        
        return DepartmentResponse.model_validate(department)
    
    async def list_departments(
        self,
        filters: Optional[DepartmentFilterParams] = None,
        pagination: Optional[PaginationParams] = None
    ) -> DepartmentListResponse:
        """
        List departments with filtering and pagination from tenant schema.
        Schema isolation ensures only this tenant's departments are accessible.
        
        Args:
            filters: Optional filter parameters
            pagination: Optional pagination parameters
            
        Returns:
            Paginated department list response
        """
        # Default pagination
        if not pagination:
            pagination = PaginationParams(page=1, page_size=10)
        
        # Get departments from tenant schema
        departments, total = await self.repository.list(filters, pagination)
        
        # Calculate total pages
        total_pages = (total + pagination.page_size - 1) // pagination.page_size
        
        # Convert to response models
        items = [DepartmentResponse.model_validate(dept) for dept in departments]
        
        return DepartmentListResponse(
            items=items,
            total=total,
            page=pagination.page,
            page_size=pagination.page_size,
            total_pages=total_pages
        )
    
    async def update_department(
        self,
        department_id: int,
        update_data: DepartmentUpdate,
        user_id: int,
        request: Optional[Request] = None
    ) -> DepartmentResponse:
        """
        Update department in tenant schema.
        Schema isolation ensures only this tenant's departments are accessible.
        
        Args:
            department_id: Department ID (Integer)
            update_data: Update data
            user_id: User ID (Integer)
            
        Returns:
            Updated department response
            
        Raises:
            NotFoundError: If department not found
            ConflictError: If code already exists
        """
        # Get existing department from tenant schema
        department = await self.repository.get_by_id(department_id)
        if not department:
            raise NotFoundError(f"Department with ID {department_id} not found")
        
        # Store old values for audit
        old_values = {
            "name": department.name,
            "code": department.code,
            "specialty": department.specialty,
            "status": department.status
        }
        
        # Prepare update data
        update_dict = {}
        if update_data.name is not None:
            update_dict["name"] = update_data.name
        if update_data.code is not None:
            # Check if new code conflicts in tenant schema
            if update_data.code != department.code:
                existing = await self.repository.get_by_code(update_data.code)
                if existing and existing.id != department_id:
                    raise ConflictError(f"Department with code '{update_data.code}' already exists")
            update_dict["code"] = update_data.code
        if update_data.specialty is not None:
            update_dict["specialty"] = update_data.specialty
        if update_data.status is not None:
            update_dict["status"] = update_data.status
        
        # Update department in tenant schema
        updated_department = await self.repository.update(department, update_dict)
        
        # Log audit event
        new_values = {k: v for k, v in update_dict.items()}
        # Note: user_context is optional - if not provided, audit service will use user_id and tenant_id
        await log_department_audit(
            self.db,
            action_type="UPDATE",
            user_id=user_id,
            tenant_id=self.tenant_id,
            department_id=department_id,
            description=f"Department '{updated_department.name}' updated",
            old_values=old_values,
            new_values=new_values,
            user_context=None,  # Pass None instead of creating invalid UserContext
            request=request
        )
        
        return DepartmentResponse.model_validate(updated_department)
    
    async def soft_delete_department(
        self,
        department_id: int,
        user_id: int,
        request: Optional[Request] = None
    ) -> None:
        """
        Soft delete department (set status to INACTIVE) in tenant schema.
        Schema isolation ensures only this tenant's departments are accessible.
        
        Args:
            department_id: Department ID (Integer)
            user_id: User ID (Integer)
            
        Returns:
            None
            
        Raises:
            NotFoundError: If department not found
            ConflictError: If residents or rotations exist
        """
        # Get department from tenant schema
        department = await self.repository.get_by_id(department_id)
        if not department:
            raise NotFoundError(f"Department with ID {department_id} not found")
        
        # Check if department can be deleted
        has_residents = await self.repository.check_residents_exist(department_id)
        has_rotations = await self.repository.check_rotations_exist(department_id)
        
        if has_residents or has_rotations:
            reasons = []
            if has_residents:
                reasons.append("residents")
            if has_rotations:
                reasons.append("rotations")
            raise ConflictError(
                f"Cannot delete department: {', '.join(reasons)} exist under this department"
            )
        
        # Soft delete (set status to INACTIVE)
        update_dict = {"status": "INACTIVE"}
        await self.repository.update(department, update_dict)
        
        # Log audit event
        # Note: user_context is optional - if not provided, audit service will use user_id and tenant_id
        await log_department_audit(
            self.db,
            action_type="DELETE",
            user_id=user_id,
            tenant_id=self.tenant_id,
            department_id=department_id,
            description=f"Department '{department.name}' (code: {department.code}) soft deleted",
            old_values={"status": department.status},
            new_values={"status": "INACTIVE"},
            user_context=None,  # Pass None instead of creating invalid UserContext
            request=request
        )
    
    async def get_config(
        self,
        department_id: int
    ) -> DepartmentConfigResponse:
        """
        Get department configuration from tenant schema.
        Schema isolation ensures only this tenant's departments are accessible.
        
        Args:
            department_id: Department ID (Integer)
            
        Returns:
            Department configuration response
            
        Raises:
            NotFoundError: If department not found
        """
        department = await self.repository.get_by_id(department_id)
        if not department:
            raise NotFoundError(f"Department with ID {department_id} not found")
        
        return DepartmentConfigResponse(
            id=department.id,
            configuration=department.configuration
        )
    
    async def update_config(
        self,
        department_id: int,
        config_data: DepartmentConfigUpdate,
        user_id: int,
        request: Optional[Request] = None
    ) -> DepartmentConfigResponse:
        """
        Update department configuration in tenant schema.
        Schema isolation ensures only this tenant's departments are accessible.
        
        Args:
            department_id: Department ID (Integer)
            config_data: Configuration update data
            user_id: User ID (Integer)
            
        Returns:
            Updated department configuration response
            
        Raises:
            NotFoundError: If department not found
        """
        # Get department from tenant schema
        department = await self.repository.get_by_id(department_id)
        if not department:
            raise NotFoundError(f"Department with ID {department_id} not found")
        
        # Store old configuration for audit
        old_config = department.configuration.copy() if department.configuration else {}
        
        # Update configuration
        update_dict = {"configuration": config_data.configuration.model_dump()}
        updated_department = await self.repository.update(department, update_dict)
        
        # Log audit event
        await log_department_audit(
            self.db,
            action_type="DEPARTMENT_CONFIG_UPDATED",
            user_id=user_id,
            tenant_id=self.tenant_id,
            department_id=department_id,
            description=f"Department '{department.name}' configuration updated",
            old_values={"configuration": old_config},
            new_values={"configuration": update_dict["configuration"]},
            request=request
        )
        
        return DepartmentConfigResponse(
            id=updated_department.id,
            configuration=updated_department.configuration
        )
    
    async def get_statistics(
        self,
        department_id: int
    ) -> DepartmentStatistics:
        """
        Get department statistics from tenant schema.
        Schema isolation ensures only this tenant's departments are accessible.
        
        Args:
            department_id: Department ID (Integer)
            
        Returns:
            Department statistics response
            
        Raises:
            NotFoundError: If department not found
        """
        # Verify department exists in tenant schema
        department = await self.repository.get_by_id(department_id)
        if not department:
            raise NotFoundError(f"Department with ID {department_id} not found")
        
        # Get statistics from tenant schema
        stats = await self.repository.get_statistics(department_id)
        
        return DepartmentStatistics(
            department_id=department_id,
            **stats
        )
    
    async def get_user_departments(
        self,
        core_user_id: int,
        tenant_id: int
    ):
        """
        Fetch departments assigned to the logged-in user based on JWT.
        
        Algorithm:
        1. Extract user identifier (user_id / username / email) from JWT
        2. Validate and locate user in core_mst_users table
        3. Query tenant-specific tenant_users table using core user ID and tenant ID
        4. Retrieve department ID(s) assigned to user
        5. Fetch department names from tenant-specific departments table
        6. Return department ID(s) and name(s) in API response
        
        Args:
            core_user_id: Core user ID from JWT token
            tenant_id: Tenant ID from JWT token
            
        Returns:
            UserDepartmentsResponse with user and departments info
            
        Raises:
            NotFoundError: If user not found or has no departments
        """
        from department_management.schemas.department import (
            UserDepartmentsResponse,
            UserDepartmentItem
        )
        
        # Fetch user and departments from repository
        user_dict, departments_list = await self.repository.get_user_departments(
            core_user_id=core_user_id,
            tenant_id=tenant_id
        )
        
        if not user_dict:
            raise NotFoundError(
                f"User with ID {core_user_id} not found or does not belong to tenant {tenant_id}"
            )
        
        # Convert department dicts to UserDepartmentItem objects
        department_items = [
            UserDepartmentItem(
                department_id=dept["id"],
                name=dept["name"],
                code=dept["code"],
                specialty=dept["specialty"],
                is_primary=dept["is_primary"]
            )
            for dept in departments_list
        ]
        
        return UserDepartmentsResponse(
            user_id=user_dict["id"],
            username=user_dict["username"],
            email=user_dict["email"],
            tenant_id=user_dict["tenant_id"],
            departments=department_items,
            total_departments=len(department_items)
        )
