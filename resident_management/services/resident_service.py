"""
Service layer for Resident Management - business logic
"""
from typing import Optional, List, Dict, Any
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_, or_, text
from sqlalchemy.orm import Session
from datetime import datetime
import io
import csv
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter

from models.resident import Resident
from models.department import Department
from resident_management.schemas.resident_schema import (
    ResidentCreate,
    ResidentUpdate,
    ResidentResponse,
    ResidentListResponse,
    ResidentFilterParams,
    BulkImportResponse,
    BulkImportItem,
)
from department_management.utils.schema import get_tenant_schema_name
from core.exceptions import NotFoundError, ConflictError, ValidationError


class ResidentService:
    """
    Service for resident business logic.
    Uses schema-per-tenant architecture: tenant_1.residents, tenant_2.residents, etc.
    Schema isolation ensures complete tenant data separation.
    """
    
    def __init__(self, db: AsyncSession, tenant_id: int, department_id: int):
        """
        Initialize service with tenant and department context.
        
        Args:
            db: Async database session
            tenant_id: Tenant ID for schema resolution
            department_id: Department ID (enforced from JWT)
        """
        self.db = db
        self.tenant_id = tenant_id
        self.department_id = department_id
        self.schema_name = get_tenant_schema_name(tenant_id)
    
    async def _set_schema_context(self):
        """Set PostgreSQL search_path to tenant schema"""
        await self.db.execute(text(f"SET search_path TO {self.schema_name}, core, public"))
    
    async def _get_department_config(self) -> Optional[Dict[str, Any]]:
        """Get department configuration for validation"""
        await self._set_schema_context()
        stmt = select(Department).where(
            and_(
                Department.id == self.department_id,
                Department.tenant_id == self.tenant_id
            )
        )
        result = await self.db.execute(stmt)
        department = result.scalar_one_or_none()
        if not department:
            raise NotFoundError(f"Department with ID {self.department_id} not found")
        return department.configuration or {}
    
    def _validate_pgy_level(self, pgy_level: int, config: Dict[str, Any]):
        """Validate PGY level against department configuration"""
        allowed_pgy_levels = config.get("pgy_levels", [])
        if allowed_pgy_levels and pgy_level not in allowed_pgy_levels:
            raise ValidationError(
                f"PGY level {pgy_level} is not allowed. Allowed levels: {allowed_pgy_levels}"
            )
    
    def _validate_cohort(self, cohort: Optional[str], config: Dict[str, Any]):
        """Validate cohort against department configuration"""
        if cohort is None:
            return
        allowed_cohorts = config.get("cohorts", [])
        if allowed_cohorts and cohort.upper() not in allowed_cohorts:
            raise ValidationError(
                f"Cohort {cohort} is not allowed. Allowed cohorts: {allowed_cohorts}"
            )
    
    def _validate_track(self, track: Optional[str], config: Dict[str, Any]):
        """Validate track against department configuration (optional - only if tracks are defined)"""
        if track is None:
            return
        # Track validation is optional - only validate if tracks are defined in config
        allowed_tracks = config.get("tracks")
        if allowed_tracks is not None and isinstance(allowed_tracks, list) and len(allowed_tracks) > 0:
            if track not in allowed_tracks:
                raise ValidationError(
                    f"Track {track} is not allowed. Allowed tracks: {allowed_tracks}"
                )
    
    async def _check_email_unique(self, email: str, exclude_id: Optional[int] = None) -> bool:
        """Check if email is unique per tenant+department"""
        await self._set_schema_context()
        # Use raw SQL to avoid selecting columns that may not exist yet (password_hash, etc.)
        query = f"""
            SELECT id 
            FROM residents
            WHERE email = :email 
              AND tenant_id = :tenant_id 
              AND department_id = :department_id
        """
        params = {
            "email": email,
            "tenant_id": self.tenant_id,
            "department_id": self.department_id
        }
        if exclude_id:
            query += " AND id != :exclude_id"
            params["exclude_id"] = exclude_id
        
        result = await self.db.execute(text(query), params)
        existing = result.first()
        return existing is None
    
    async def create_resident(
        self,
        resident_data: ResidentCreate,
        user_id: int
    ) -> ResidentResponse:
        """
        Create a new resident in tenant schema (residents table only).
        
        IMPORTANT: Residents are created independently in the tenant-specific residents table.
        They are NOT linked to mst_users and have NO user_id reference.
        This is a completely separate entity from the user management system.
        
        Args:
            resident_data: Resident creation data
            user_id: User ID of the admin creating the resident (for audit purposes only)
            
        Returns:
            Created resident response (from residents table, NOT mst_users)
            
        Raises:
            ConflictError: If email already exists
            ValidationError: If pgy_level, cohort, or track is invalid
        """
        await self._set_schema_context()
        
        # Get department configuration for validation
        config = await self._get_department_config()
        
        # Validate against department rules
        self._validate_pgy_level(resident_data.pgy_level, config)
        if resident_data.cohort:
            self._validate_cohort(resident_data.cohort, config)
        if resident_data.track:
            self._validate_track(resident_data.track, config)
        
        # Check email uniqueness per tenant+department
        if not await self._check_email_unique(resident_data.email):
            raise ConflictError(
                f"Resident with email '{resident_data.email}' already exists in this department"
            )
        
        # Decrypt and hash password if provided
        password_hash = None
        if resident_data.password:
            from user_management.utils.security import hash_password
            # Decrypt RSA-encrypted password
            # The frontend encrypts passwords using RSA public key (JSEncrypt, PKCS#1 v1.5)
            # We decrypt here before passing to bcrypt hashing
            try:
                from utils.rsa_crypto import decrypt_password, RSACryptoError
                plain_password = decrypt_password(resident_data.password)
            except RSACryptoError:
                # Generic error for security - don't expose crypto errors
                from authentication_service.exceptions import ValidationError
                raise ValidationError("Invalid password format")
            except Exception:
                # Catch any unexpected errors during decryption
                from authentication_service.exceptions import ValidationError
                raise ValidationError("Invalid password format")
            
            password_hash = hash_password(plain_password)
        
        # Convert preferences to JSON string for PostgreSQL
        import json
        preferences_json = json.dumps(resident_data.preferences or {})
        
        # Check which columns exist in the residents table
        schema_name = self.schema_name
        column_check = await self.db.execute(
            text(f"""
                SELECT column_name 
                FROM information_schema.columns 
                WHERE table_schema = '{schema_name}' 
                  AND table_name = 'residents'
                ORDER BY column_name
            """)
        )
        existing_columns = {row[0] for row in column_check.fetchall()}
        
        has_password_column = 'password_hash' in existing_columns
        has_auth_columns = 'failed_login_attempts' in existing_columns
        
        # Build INSERT query based on existing columns
        if has_password_column and has_auth_columns:
            # All new columns exist - use full INSERT
            result = await self.db.execute(
                text(f"""
                    INSERT INTO {schema_name}.residents 
                    (tenant_id, department_id, first_name, last_name, email, password_hash, 
                     pgy_level, cohort, track, academic_year, status, preferences, failed_login_attempts,
                     created_at, updated_at)
                    VALUES 
                    (:tenant_id, :department_id, :first_name, :last_name, :email, :password_hash,
                     :pgy_level, :cohort, :track, :academic_year, 'Active', CAST(:preferences_json AS jsonb), 0,
                     CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
                    RETURNING id, tenant_id, department_id, first_name, last_name, email, 
                              password_hash, pgy_level, cohort, track, academic_year, status, preferences,
                              failed_login_attempts, created_at, updated_at
                """),
                {
                    "tenant_id": self.tenant_id,
                    "department_id": self.department_id,
                    "first_name": resident_data.first_name,
                    "last_name": resident_data.last_name,
                    "email": resident_data.email,
                    "password_hash": password_hash,
                    "pgy_level": resident_data.pgy_level,
                    "cohort": resident_data.cohort.upper() if resident_data.cohort else None,
                    "track": resident_data.track,
                    "academic_year": resident_data.academic_year,
                    "preferences_json": preferences_json
                }
            )
            row = result.first()
            resident_dict = {
                "id": row[0],
                "tenant_id": row[1],
                "department_id": row[2],
                "first_name": row[3],
                "last_name": row[4],
                "email": row[5],
                "pgy_level": row[7],
                "cohort": row[8],
                "track": row[9],
                "academic_year": row[10],
                "status": row[11],
                "preferences": row[12],
                "created_at": row[14],
                "updated_at": row[15]
            }
        elif has_password_column:
            # Only password_hash exists, not auth columns
            result = await self.db.execute(
                text(f"""
                    INSERT INTO {schema_name}.residents 
                    (tenant_id, department_id, first_name, last_name, email, password_hash, 
                     pgy_level, cohort, track, academic_year, status, preferences,
                     created_at, updated_at)
                    VALUES 
                    (:tenant_id, :department_id, :first_name, :last_name, :email, :password_hash,
                     :pgy_level, :cohort, :track, :academic_year, 'Active', CAST(:preferences_json AS jsonb),
                     CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
                    RETURNING id, tenant_id, department_id, first_name, last_name, email, 
                              password_hash, pgy_level, cohort, track, academic_year, status, preferences,
                              created_at, updated_at
                """),
                {
                    "tenant_id": self.tenant_id,
                    "department_id": self.department_id,
                    "first_name": resident_data.first_name,
                    "last_name": resident_data.last_name,
                    "email": resident_data.email,
                    "password_hash": password_hash,
                    "pgy_level": resident_data.pgy_level,
                    "cohort": resident_data.cohort.upper() if resident_data.cohort else None,
                    "track": resident_data.track,
                    "academic_year": resident_data.academic_year,
                    "preferences_json": preferences_json
                }
            )
            row = result.first()
            resident_dict = {
                "id": row[0],
                "tenant_id": row[1],
                "department_id": row[2],
                "first_name": row[3],
                "last_name": row[4],
                "email": row[5],
                "pgy_level": row[7],
                "cohort": row[8],
                "track": row[9],
                "academic_year": row[10],
                "status": row[11],
                "preferences": row[12],
                "created_at": row[13],
                "updated_at": row[14]
            }
        else:
            # New columns don't exist yet - use basic INSERT without password_hash
            # Note: Password won't be stored until migration is run
            # Convert preferences dict to JSON string for PostgreSQL
            import json
            preferences_json = json.dumps(resident_data.preferences or {})
            
            result = await self.db.execute(
                text(f"""
                    INSERT INTO {schema_name}.residents 
                    (tenant_id, department_id, first_name, last_name, email, 
                     pgy_level, cohort, track, academic_year, status, preferences,
                     created_at, updated_at)
                    VALUES 
                    (:tenant_id, :department_id, :first_name, :last_name, :email,
                     :pgy_level, :cohort, :track, :academic_year, 'Active', CAST(:preferences_json AS jsonb),
                     CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
                    RETURNING id, tenant_id, department_id, first_name, last_name, email, 
                              pgy_level, cohort, track, academic_year, status, preferences,
                              created_at, updated_at
                """),
                {
                    "tenant_id": self.tenant_id,
                    "department_id": self.department_id,
                    "first_name": resident_data.first_name,
                    "last_name": resident_data.last_name,
                    "email": resident_data.email,
                    "pgy_level": resident_data.pgy_level,
                    "cohort": resident_data.cohort.upper() if resident_data.cohort else None,
                    "track": resident_data.track,
                    "academic_year": resident_data.academic_year,
                    "preferences_json": preferences_json
                }
            )
            row = result.first()
            resident_dict = {
                "id": row[0],
                "tenant_id": row[1],
                "department_id": row[2],
                "first_name": row[3],
                "last_name": row[4],
                "email": row[5],
                "pgy_level": row[6],
                "cohort": row[7],
                "track": row[8],
                "academic_year": row[9],
                "status": row[10],
                "preferences": row[11],
                "created_at": row[12],
                "updated_at": row[13]
            }
        
        await self.db.commit()
        
        return ResidentResponse(**resident_dict)
    
    async def get_resident(
        self,
        resident_id: int,
        require_department_match: bool = True
    ) -> ResidentResponse:
        """
        Get resident by ID from tenant schema (only active residents).
        
        Args:
            resident_id: Resident ID
            require_department_match: If True, only return resident if department_id matches.
                                     If False, find resident regardless of department (for cross-department access).
            
        Returns:
            Resident response
            
        Raises:
            NotFoundError: If resident not found
        """
        await self._set_schema_context()
        
        # Build query conditions
        conditions = [
            Resident.id == resident_id,
            Resident.tenant_id == self.tenant_id,
            Resident.status != 'Inactive'  # Exclude soft-deleted residents
        ]
        
        # Only filter by department_id if required
        if require_department_match:
            conditions.append(Resident.department_id == self.department_id)
        
        stmt = select(Resident).where(and_(*conditions))
        result = await self.db.execute(stmt)
        resident = result.scalar_one_or_none()
        
        if not resident:
            raise NotFoundError(f"Resident with ID {resident_id} not found")
        
        return ResidentResponse.model_validate(resident)
    
    async def list_residents(
        self,
        filters: Optional[ResidentFilterParams] = None,
        page: int = 1,
        page_size: int = 50
    ) -> ResidentListResponse:
        """
        List residents with filtering and pagination from tenant schema.
        
        Args:
            filters: Optional filter parameters
            page: Page number (1-indexed)
            page_size: Items per page
            
        Returns:
            Paginated resident list response
        """
        await self._set_schema_context()
        
        # Build base query - exclude inactive/deleted residents
        stmt = select(Resident).where(
            and_(
                Resident.tenant_id == self.tenant_id,
                Resident.department_id == self.department_id,
                Resident.status == 'Active'  # Only return active residents
            )
        )
        
        # Apply filters
        if filters:
            if filters.cohort:
                stmt = stmt.where(Resident.cohort == filters.cohort.upper())
            if filters.pgy_level:
                stmt = stmt.where(Resident.pgy_level == filters.pgy_level)
            if filters.status:
                stmt = stmt.where(Resident.status == filters.status)
            if filters.track:
                stmt = stmt.where(Resident.track == filters.track)
            if filters.academic_year:
                stmt = stmt.where(Resident.academic_year == filters.academic_year)
            if filters.search:
                search_term = f"%{filters.search}%"
                stmt = stmt.where(
                    or_(
                        Resident.first_name.ilike(search_term),
                        Resident.last_name.ilike(search_term),
                        Resident.email.ilike(search_term)
                    )
                )
        
        # Get total count
        count_stmt = select(func.count()).select_from(stmt.subquery())
        total_result = await self.db.execute(count_stmt)
        total = total_result.scalar() or 0
        
        # Apply pagination and ordering - sort by created_at DESC (latest first)
        stmt = stmt.order_by(Resident.created_at.desc())
        stmt = stmt.offset((page - 1) * page_size).limit(page_size)
        
        # Execute query
        result = await self.db.execute(stmt)
        residents = result.scalars().all()
        
        # Calculate total pages
        total_pages = (total + page_size - 1) // page_size
        
        # Convert to response models
        items = [ResidentResponse.model_validate(resident) for resident in residents]
        
        return ResidentListResponse(
            items=items,
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages
        )
    
    async def update_resident(
        self,
        resident_id: int,
        update_data: ResidentUpdate,
        user_id: int
    ) -> ResidentResponse:
        """
        Update resident in tenant schema.
        
        Args:
            resident_id: Resident ID
            update_data: Update data
            user_id: User ID
            
        Returns:
            Updated resident response
            
        Raises:
            NotFoundError: If resident not found
            ConflictError: If email already exists
            ValidationError: If pgy_level, cohort, or track is invalid
        """
        await self._set_schema_context()
        
        # Get existing resident - first try with department_id match, then without if not found
        stmt = select(Resident).where(
            and_(
                Resident.id == resident_id,
                Resident.tenant_id == self.tenant_id,
                Resident.department_id == self.department_id
            )
        )
        result = await self.db.execute(stmt)
        resident = result.scalar_one_or_none()
        
        # If not found with department filter, try without (for cross-department access)
        # This allows updating residents in different departments if service was created with wrong dept
        if not resident:
            stmt = select(Resident).where(
                and_(
                    Resident.id == resident_id,
                    Resident.tenant_id == self.tenant_id
                )
            )
            result = await self.db.execute(stmt)
            resident = result.scalar_one_or_none()
        
        if not resident:
            raise NotFoundError(f"Resident with ID {resident_id} not found")
        
        # If resident is in a different department, use their department_id for validation
        resident_dept_id = resident.department_id if resident.department_id else self.department_id
        
        # Get department configuration for validation
        config = await self._get_department_config()
        
        # Validate updated fields against department rules
        if update_data.pgy_level is not None:
            self._validate_pgy_level(update_data.pgy_level, config)
        if update_data.cohort is not None:
            self._validate_cohort(update_data.cohort, config)
        if update_data.track is not None:
            self._validate_track(update_data.track, config)
        
        # Check email uniqueness if email is being updated
        if update_data.email and update_data.email != resident.email:
            if not await self._check_email_unique(update_data.email, exclude_id=resident_id):
                raise ConflictError(
                    f"Resident with email '{update_data.email}' already exists in this department"
                )
        
        # Update fields
        update_dict = update_data.model_dump(exclude_unset=True)
        if "cohort" in update_dict and update_dict["cohort"]:
            update_dict["cohort"] = update_dict["cohort"].upper()
        
        for key, value in update_dict.items():
            setattr(resident, key, value)
        
        await self.db.commit()
        await self.db.refresh(resident)
        
        return ResidentResponse.model_validate(resident)
    
    async def soft_delete_resident(
        self,
        resident_id: int,
        user_id: int
    ) -> None:
        """
        Soft delete resident (set status to Inactive) in tenant schema.
        
        Args:
            resident_id: Resident ID
            user_id: User ID
            
        Returns:
            None
            
        Raises:
            NotFoundError: If resident not found
        """
        await self._set_schema_context()
        
        # Get resident
        stmt = select(Resident).where(
            and_(
                Resident.id == resident_id,
                Resident.tenant_id == self.tenant_id,
                Resident.department_id == self.department_id
            )
        )
        result = await self.db.execute(stmt)
        resident = result.scalar_one_or_none()
        
        if not resident:
            raise NotFoundError(f"Resident with ID {resident_id} not found")
        
        # Soft delete (set status to Inactive)
        resident.status = "Inactive"
        await self.db.commit()
    
    async def bulk_import_residents(
        self,
        residents_data: List[Dict[str, Any]],
        user_id: int
    ) -> BulkImportResponse:
        """
        Bulk import residents from Excel data.
        
        Args:
            residents_data: List of resident data dictionaries from Excel
            user_id: User ID performing the import
            
        Returns:
            Bulk import response with success/failure details
        """
        from models.user import User
        from models.role import Role
        from sqlalchemy import bindparam
        from sqlalchemy.dialects.postgresql import JSONB
        import logging
        logger = logging.getLogger(__name__)
        
        await self._set_schema_context()
        
        # Get department configuration for validation
        config = await self._get_department_config()
        
        # Get RESIDENT role from core schema
        resident_role_result = await self.db.execute(
            select(Role).where(
                Role.role_code == "RESIDENT"
            )
        )
        resident_role = resident_role_result.scalar_one_or_none()
        
        if not resident_role:
            resident_role_result = await self.db.execute(
                select(Role).where(
                    Role.role_name.ilike("%resident%")
                )
            )
            resident_role = resident_role_result.scalar_one_or_none()
        
        if not resident_role:
            logger.error(f"RESIDENT role not found for tenant {self.tenant_id}")
            raise ValueError("RESIDENT role not configured for this tenant")
        
        resident_role_id = resident_role.id
        
        # Get tenant-specific RESIDENT role
        tenant_role_id = None
        try:
            tenant_role_result = await self.db.execute(
                text(f"SELECT id FROM tenant_{self.tenant_id}.roles WHERE core_role_id = :core_role_id AND is_active = true LIMIT 1"),
                {"core_role_id": resident_role_id}
            )
            row = tenant_role_result.first()
            if row:
                tenant_role_id = row[0]
        except Exception:
            tenant_role_id = None

        if not tenant_role_id:
            try:
                tenant_role_result = await self.db.execute(
                    text(f"SELECT id FROM tenant_{self.tenant_id}.roles WHERE role_code = :role_code AND is_active = true LIMIT 1"),
                    {"role_code": "RESIDENT"}
                )
                row = tenant_role_result.first()
                if row:
                    tenant_role_id = row[0]
            except Exception:
                tenant_role_id = None

        if not tenant_role_id:
            logger.error(f"Tenant-specific RESIDENT role not found for tenant {self.tenant_id}")
            raise ValueError("Tenant-specific RESIDENT role not configured")
        
        results = []
        successful = 0
        failed = 0
        
        for row_num, row_data in enumerate(residents_data, start=2):  # Start at 2 (row 1 is header)
            try:
                # Parse row data
                email = row_data.get("email", "").strip()
                if not email:
                    results.append(BulkImportItem(
                        row_number=row_num,
                        email="",
                        success=False,
                        error="Email is required"
                    ))
                    failed += 1
                    continue
                
                # Check email uniqueness in core.mst_users
                existing_user_result = await self.db.execute(
                    select(User).where(User.email == email)
                )
                if existing_user_result.scalar_one_or_none():
                    results.append(BulkImportItem(
                        row_number=row_num,
                        email=email,
                        success=False,
                        error=f"Email '{email}' already exists"
                    ))
                    failed += 1
                    continue
                
                # Create resident data
                pgy_level = int(row_data.get("pgy_level", 0))
                cohort = row_data.get("cohort", "").strip().upper() if row_data.get("cohort") else None
                track = row_data.get("track", "").strip() if row_data.get("track") else None
                
                # Validate against department rules
                try:
                    self._validate_pgy_level(pgy_level, config)
                    if cohort:
                        self._validate_cohort(cohort, config)
                    if track:
                        self._validate_track(track, config)
                except ValidationError as e:
                    results.append(BulkImportItem(
                        row_number=row_num,
                        email=email,
                        success=False,
                        error=str(e)
                    ))
                    failed += 1
                    continue
                
                # Validate first_name and last_name
                first_name = row_data.get("first_name", "").strip()
                last_name = row_data.get("last_name", "").strip()
                
                if not first_name or not last_name:
                    results.append(BulkImportItem(
                        row_number=row_num,
                        email=email,
                        success=False,
                        error="First name and last name are required"
                    ))
                    failed += 1
                    continue
                
                # Generate username from email
                base_username = email.split('@')[0]
                username = base_username
                counter = 1
                
                while True:
                    existing_username_result = await self.db.execute(
                        select(User).where(User.username == username)
                    )
                    if not existing_username_result.scalar_one_or_none():
                        break
                    username = f"{base_username}{counter}"
                    counter += 1
                
                # STEP 1: Create entry in core.mst_users
                mst_user = User(
                    tenant_id=self.tenant_id,
                    role_id=resident_role_id,
                    username=username,
                    email=email,
                    password_hash=None,
                    first_name=first_name,
                    last_name=last_name,
                    phone=None,
                    avatar=None,
                    auth_provider="LOCAL",
                    cognito_user_id=None,
                    status="ACTIVE",
                    email_verified=False,
                    two_factor_enabled=False,
                    preferences={},
                    meta_data={"user_type": "resident"},
                    created_by=user_id
                )
                
                self.db.add(mst_user)
                await self.db.flush()
                
                core_user_id = mst_user.id
                logger.info(f"Created mst_user with ID {core_user_id} for resident {email}")
                
                # STEP 2: Create entry in tenant-specific tenant_users table
                tenant_user_insert_sql = text(f"""
                    INSERT INTO tenant_{self.tenant_id}.tenant_users (
                        tenant_id, core_user_id, user_id, role_id, 
                        department_ids, primary_department_id, 
                        pgy_level, cohort, track, 
                        status, is_active, is_deleted, 
                        created_by, updated_by, created_at, updated_at
                    ) VALUES (
                        :tenant_id, :core_user_id, :user_id, :role_id,
                        ARRAY[:department_id]::integer[], :primary_department_id,
                        :pgy_level, :cohort, :track,
                        :status, :is_active, :is_deleted,
                        :created_by, :updated_by, :created_at, :updated_at
                    )
                    RETURNING id
                """)
                
                result = await self.db.execute(
                    tenant_user_insert_sql,
                    {
                        "tenant_id": self.tenant_id,
                        "core_user_id": core_user_id,
                        "user_id": None,
                        "role_id": tenant_role_id,
                        "department_id": self.department_id,
                        "primary_department_id": self.department_id,
                        "pgy_level": pgy_level,
                        "cohort": cohort,
                        "track": track,
                        "status": "ACTIVE",
                        "is_active": True,
                        "is_deleted": False,
                        "created_by": user_id,
                        "updated_by": None,
                        "created_at": datetime.utcnow(),
                        "updated_at": datetime.utcnow()
                    }
                )
                
                tenant_user_id = result.scalar_one()
                logger.info(f"Created tenant_user with ID {tenant_user_id} for core_user_id {core_user_id}")
                
                # STEP 3: Create entry in tenant-specific residents table
                await self.db.execute(text(f"SET search_path TO tenant_{self.tenant_id}, core, public"))
                
                resident_insert_sql = text(f"""
                    INSERT INTO tenant_{self.tenant_id}.residents (
                        core_user_id, tenant_id, department_id, first_name, last_name, email,
                        pgy_level, cohort, track, status, preferences, created_at, updated_at
                    ) VALUES (
                        :core_user_id, :tenant_id, :department_id, :first_name, :last_name, :email,
                        :pgy_level, :cohort, :track, :status, :preferences, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
                    ) RETURNING id
                """).bindparams(bindparam("preferences", type_=JSONB))
                
                result = await self.db.execute(
                    resident_insert_sql,
                    {
                        "core_user_id": core_user_id,
                        "tenant_id": self.tenant_id,
                        "department_id": self.department_id,
                        "first_name": first_name,
                        "last_name": last_name,
                        "email": email,
                        "pgy_level": pgy_level,
                        "cohort": cohort,
                        "track": track,
                        "status": "Active",
                        "preferences": {}
                    }
                )
                
                resident_id = result.scalar_one()
                logger.info(f"Created resident with ID {resident_id} for email {email}")
                
                results.append(BulkImportItem(
                    row_number=row_num,
                    email=email,
                    success=True,
                    resident_id=resident_id
                ))
                successful += 1
                
            except Exception as e:
                logger.error(f"Error importing resident at row {row_num}: {str(e)}")
                results.append(BulkImportItem(
                    row_number=row_num,
                    email=row_data.get("email", ""),
                    success=False,
                    error=str(e)
                ))
                failed += 1
        
        # Commit all successful imports
        await self.db.commit()
        
        return BulkImportResponse(
            total_rows=len(residents_data),
            successful=successful,
            failed=failed,
            items=results
        )
    
    async def deactivate_resident(
        self,
        resident_id: int,
        user_id: int
    ) -> ResidentResponse:
        """
        Deactivate resident (set status to Inactive) in tenant schema.
        
        Args:
            resident_id: Resident ID
            user_id: User ID performing the deactivation
            
        Returns:
            Deactivated resident response
            
        Raises:
            NotFoundError: If resident not found
        """
        await self._set_schema_context()
        
        # Get resident
        stmt = select(Resident).where(
            and_(
                Resident.id == resident_id,
                Resident.tenant_id == self.tenant_id,
                Resident.department_id == self.department_id
            )
        )
        result = await self.db.execute(stmt)
        resident = result.scalar_one_or_none()
        
        if not resident:
            raise NotFoundError(f"Resident with ID {resident_id} not found")
        
        # Deactivate (set status to Inactive)
        resident.status = "Inactive"
        await self.db.commit()
        await self.db.refresh(resident)
        
        return ResidentResponse.model_validate(resident)
    
    async def export_residents_to_csv(
        self,
        filters: Optional[ResidentFilterParams] = None
    ) -> str:
        """
        Export residents to CSV format.
        
        Args:
            filters: Optional filter parameters
            
        Returns:
            CSV content as string
        """
        # Get all residents matching filters (no pagination for export)
        await self._set_schema_context()
        
        # Build query
        stmt = select(Resident).where(
            and_(
                Resident.tenant_id == self.tenant_id,
                Resident.department_id == self.department_id
            )
        )
        
        # Apply filters
        if filters:
            if filters.status:
                if filters.status.upper() == "ACTIVE":
                    stmt = stmt.where(Resident.status == "Active")
                elif filters.status.upper() == "INACTIVE":
                    stmt = stmt.where(Resident.status == "Inactive")
            
            if filters.cohort:
                stmt = stmt.where(Resident.cohort == filters.cohort.upper())
            
            if filters.pgy_level:
                stmt = stmt.where(Resident.pgy_level == filters.pgy_level)
            
            if filters.track:
                stmt = stmt.where(Resident.track == filters.track)
            
            if filters.search:
                search_term = f"%{filters.search}%"
                stmt = stmt.where(
                    or_(
                        Resident.first_name.ilike(search_term),
                        Resident.last_name.ilike(search_term),
                        Resident.email.ilike(search_term)
                    )
                )
        
        # Order by name
        stmt = stmt.order_by(Resident.last_name, Resident.first_name)
        
        result = await self.db.execute(stmt)
        residents = result.scalars().all()
        
        if not residents:
            # Return empty CSV with headers only
            output = io.StringIO()
            fieldnames = [
                "id", "first_name", "last_name", "email", "pgy_level",
                "cohort", "track", "status", "created_at", "updated_at"
            ]
            writer = csv.DictWriter(output, fieldnames=fieldnames)
            writer.writeheader()
            return output.getvalue()
        
        # Create CSV
        output = io.StringIO()
        fieldnames = [
            "id", "first_name", "last_name", "email", "pgy_level",
            "cohort", "track", "status", "created_at", "updated_at"
        ]
        
        writer = csv.DictWriter(output, fieldnames=fieldnames)
        writer.writeheader()
        
        for resident in residents:
            writer.writerow({
                "id": resident.id,
                "first_name": resident.first_name,
                "last_name": resident.last_name,
                "email": resident.email,
                "pgy_level": resident.pgy_level,
                "cohort": resident.cohort or "",
                "track": resident.track or "",
                "status": resident.status,
                "created_at": resident.created_at.strftime("%Y-%m-%d %H:%M:%S") if resident.created_at else "",
                "updated_at": resident.updated_at.strftime("%Y-%m-%d %H:%M:%S") if resident.updated_at else ""
            })
        
        return output.getvalue()
    
    async def export_residents_to_excel(
        self,
        filters: Optional[ResidentFilterParams] = None
    ) -> bytes:
        """
        Export residents to Excel format.
        
        Args:
            filters: Optional filter parameters
            
        Returns:
            Excel file as bytes
        """
        # Get all residents matching filters (no pagination for export)
        await self._set_schema_context()
        
        # Build query
        stmt = select(Resident).where(
            and_(
                Resident.tenant_id == self.tenant_id,
                Resident.department_id == self.department_id
            )
        )
        
        # Apply filters
        if filters:
            if filters.status:
                if filters.status.upper() == "ACTIVE":
                    stmt = stmt.where(Resident.status == "Active")
                elif filters.status.upper() == "INACTIVE":
                    stmt = stmt.where(Resident.status == "Inactive")
            
            if filters.cohort:
                stmt = stmt.where(Resident.cohort == filters.cohort.upper())
            
            if filters.pgy_level:
                stmt = stmt.where(Resident.pgy_level == filters.pgy_level)
            
            if filters.track:
                stmt = stmt.where(Resident.track == filters.track)
            
            if filters.search:
                search_term = f"%{filters.search}%"
                stmt = stmt.where(
                    or_(
                        Resident.first_name.ilike(search_term),
                        Resident.last_name.ilike(search_term),
                        Resident.email.ilike(search_term)
                    )
                )
        
        # Order by name
        stmt = stmt.order_by(Resident.last_name, Resident.first_name)
        
        result = await self.db.execute(stmt)
        residents = result.scalars().all()
        
        # Create workbook
        workbook = Workbook()
        sheet = workbook.active
        sheet.title = "Residents"
        
        # Define headers
        headers = [
            "ID", "First Name", "Last Name", "Email", "PGY Level",
            "Cohort", "Track", "Status", "Created At", "Updated At"
        ]
        
        # Style headers
        header_fill = PatternFill(start_color="366092", end_color="366092", fill_type="solid")
        header_font = Font(bold=True, color="FFFFFF", size=11)
        header_alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        
        # Write headers
        for col_idx, header in enumerate(headers, start=1):
            cell = sheet.cell(row=1, column=col_idx, value=header)
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = header_alignment
        
        # Write data rows if residents exist
        if residents:
            for row_idx, resident in enumerate(residents, start=2):
                row_data = [
                    resident.id,
                    resident.first_name,
                    resident.last_name,
                    resident.email,
                    resident.pgy_level,
                    resident.cohort or "",
                    resident.track or "",
                    resident.status,
                    resident.created_at.strftime("%Y-%m-%d %H:%M:%S") if resident.created_at else "",
                    resident.updated_at.strftime("%Y-%m-%d %H:%M:%S") if resident.updated_at else ""
                ]
                
                for col_idx, value in enumerate(row_data, start=1):
                    sheet.cell(row=row_idx, column=col_idx, value=value)
        
        # Auto-adjust column widths
        for col_idx, header in enumerate(headers, start=1):
            column_letter = get_column_letter(col_idx)
            max_length = len(header)
            
            for row in sheet.iter_rows(min_row=2, max_row=sheet.max_row, min_col=col_idx, max_col=col_idx):
                for cell in row:
                    if cell.value:
                        max_length = max(max_length, len(str(cell.value)))
            
            sheet.column_dimensions[column_letter].width = min(max_length + 2, 50)
        
        # Save to bytes
        excel_buffer = io.BytesIO()
        workbook.save(excel_buffer)
        excel_buffer.seek(0)
        
        return excel_buffer.getvalue()
    
