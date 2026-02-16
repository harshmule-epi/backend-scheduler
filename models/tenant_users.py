"""
Tenant User Model

This model represents users within a specific tenant schema.
It maps core users to tenant-specific configurations including
departments, roles, and academic tracking.
"""

from sqlalchemy import (
    Column,
    Integer,
    String,
    Boolean,
    DateTime,
    ForeignKey,
    UniqueConstraint,
    Index,
    SmallInteger,
)
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import relationship
from datetime import datetime
from .base import Base, TimestampMixin


class TenantUser(Base, TimestampMixin):
    """
    Tenant User ORM Model

    Represents users within a specific tenant schema.
    This model is aligned with the tenant_users table created via
    the dynamic tenant schema creation script and is compatible
    with registration and legacy inserts.

    Attributes:
        id: Primary key, auto-incrementing integer
        tenant_id: Foreign key to core.mst_tenants
        core_user_id: Foreign key to core.mst_users (links to global user)
        user_id: Optional legacy/external user reference
        role_id: Tenant-scoped role assignment
        department_ids: JSON array of department IDs user has access to
        primary_department_id: User's primary/default department
        pgy_level: Post-Graduate Year level (for residents)
        cohort: Academic cohort identifier
        track: Training track/specialization
        status: User status (ACTIVE, INACTIVE, SUSPENDED, etc.)
        is_active: Boolean flag for active status
        is_deleted: Soft delete flag
        created_by: User ID who created this record
        updated_by: User ID who last updated this record
        created_at: Timestamp of creation (from TimestampMixin)
        updated_at: Timestamp of last update (from TimestampMixin)
    """

    __tablename__ = "tenant_users"

    # Primary key
    id = Column(Integer, primary_key=True, autoincrement=True)

    # Core references
    tenant_id = Column(
        Integer,
        nullable=False,
        index=True,
        comment="Reference to the tenant this user belongs to (FK to core.mst_tenants.id)"
    )
    core_user_id = Column(
        Integer,
        nullable=False,
        index=True,
        comment="Reference to the core user in mst_users table (FK to core.mst_users.id)"
    )

    # Optional legacy / external user reference
    user_id = Column(
        Integer,
        nullable=True,
        index=True,
        comment="Optional legacy or external system user ID"
    )

    # Role mapping (tenant scoped)
    role_id = Column(
        Integer,
        nullable=True,
        comment="Tenant-specific role assignment"
    )

    # Department mapping
    department_ids = Column(
        ARRAY(Integer),
        default=list,
        nullable=False,
        comment="Array of department IDs the user has access to"
    )
    primary_department_id = Column(
        Integer,
        nullable=True,
        index=True,
        comment="User's primary/default department"
    )

    # Resident / academic attributes
    pgy_level = Column(
        SmallInteger,
        nullable=True,
        comment="Post-Graduate Year level (1-7 typically)"
    )
    cohort = Column(
        String(1),
        nullable=True,
        comment="Academic cohort identifier (A, B, C, etc.)"
    )
    track = Column(
        String(50),
        nullable=True,
        comment="Training track or specialization"
    )

    # Status flags
    status = Column(
        String(20),
        default="ACTIVE",
        nullable=False,
        comment="User status: ACTIVE, INACTIVE, SUSPENDED, etc."
    )
    is_active = Column(
        Boolean,
        default=True,
        nullable=False,
        index=True,
        comment="Boolean flag indicating if user is active"
    )
    is_deleted = Column(
        Boolean,
        default=False,
        nullable=False,
        comment="Soft delete flag"
    )

    # Audit fields (overrides only if needed beyond TimestampMixin)
    created_by = Column(
        Integer,
        nullable=True,
        comment="User ID who created this record (FK to core.mst_users.id)"
    )
    updated_by = Column(
        Integer,
        nullable=True,
        comment="User ID who last updated this record (FK to core.mst_users.id)"
    )

    # Relationships (optional - can be commented out if causing issues)
    # tenant = relationship("Tenant", foreign_keys=[tenant_id])
    # core_user = relationship("User", foreign_keys=[core_user_id])
    # creator = relationship("User", foreign_keys=[created_by])
    # updater = relationship("User", foreign_keys=[updated_by])

    # Table constraints and indexes
    __table_args__ = (
        # Unique constraint: one tenant_user record per core_user per tenant
        UniqueConstraint(
            "tenant_id",
            "core_user_id",
            name="uq_tenant_user_unique",
        ),
        # Indexes for performance
        Index("idx_tenant_users_tenant", "tenant_id"),
        Index("idx_tenant_users_core_user", "core_user_id"),
        Index("idx_tenant_users_user", "user_id"),
        Index("idx_tenant_users_active", "is_active"),
        Index("idx_tenant_users_status", "status"),
        Index("idx_tenant_users_primary_dept", "primary_department_id"),
        Index("idx_tenant_users_deleted", "is_deleted"),
        # Composite indexes for common queries
        Index("idx_tenant_users_tenant_core", "tenant_id", "core_user_id"),
        Index("idx_tenant_users_active_status", "is_active", "status"),
        {"extend_existing": True}
    )

    def __repr__(self):
        return (
            f"<TenantUser(id={self.id}, tenant_id={self.tenant_id}, "
            f"core_user_id={self.core_user_id}, status={self.status}, "
            f"departments={self.department_ids})>"
        )

    def to_dict(self):
        """
        Convert model to dictionary representation
        
        Returns:
            dict: Dictionary representation of the tenant user
        """
        return {
            "id": self.id,
            "tenant_id": self.tenant_id,
            "core_user_id": self.core_user_id,
            "user_id": self.user_id,
            "role_id": self.role_id,
            "department_ids": self.department_ids,
            "primary_department_id": self.primary_department_id,
            "pgy_level": self.pgy_level,
            "cohort": self.cohort,
            "track": self.track,
            "status": self.status,
            "is_active": self.is_active,
            "is_deleted": self.is_deleted,
            "created_by": self.created_by,
            "updated_by": self.updated_by,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }

    @property
    def is_resident(self):
        """Check if this tenant user is a resident"""
        return self.pgy_level is not None

    @property
    def department_count(self):
        """Get count of departments user has access to"""
        if self.department_ids and isinstance(self.department_ids, list):
            return len(self.department_ids)
        return 0

    def has_department_access(self, department_id: int) -> bool:
        """
        Check if user has access to a specific department
        
        Args:
            department_id: Department ID to check
            
        Returns:
            bool: True if user has access, False otherwise
        """
        if not self.department_ids:
            return False
        return department_id in self.department_ids

    def add_department(self, department_id: int):
        """
        Add a department to user's access list
        
        Args:
            department_id: Department ID to add
        """
        if not self.department_ids:
            self.department_ids = []
        if department_id not in self.department_ids:
            self.department_ids.append(department_id)

    def remove_department(self, department_id: int):
        """
        Remove a department from user's access list
        
        Args:
            department_id: Department ID to remove
        """
        if self.department_ids and department_id in self.department_ids:
            self.department_ids.remove(department_id)


# Example usage for base.py (Base and TimestampMixin)
"""
# base.py example:

from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy import Column, DateTime
from datetime import datetime

Base = declarative_base()

class TimestampMixin:
    '''Mixin to add created_at and updated_at timestamps'''
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(
        DateTime,
        default=datetime.utcnow,
        onupdate=datetime.utcnow,
        nullable=False
    )
"""