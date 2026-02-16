"""
Department ORM Model - departments table in tenant schemas
Schema will be set dynamically based on tenant (tenant_1.departments, tenant_2.departments, etc.)
"""
from sqlalchemy import Column, String, Integer, ForeignKey, CheckConstraint, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import relationship
from datetime import datetime

from .base import Base, TimestampMixin


class Department(Base, TimestampMixin):
    """
    Department model for tenant schemas.
    Table: departments (in tenant_X schema)
    Schema will be set dynamically based on tenant.
    """
    
    __tablename__ = "departments"
    __table_args__ = (
        CheckConstraint("status IN ('ACTIVE', 'INACTIVE', 'Active', 'Inactive')", name="check_department_status"),
        # Schema will be set dynamically based on tenant
    )
    
    # Primary key - Integer following project pattern
    id = Column(Integer, primary_key=True, autoincrement=True, index=True)
    
    # Foreign keys - References to core schema tables
    # Note: tenant_id is kept for reference but schema isolation provides security
    # tenant_id has no FK constraint (like Resident/Rotation models) to avoid schema resolution issues
    tenant_id = Column(Integer, nullable=False, index=True)
    created_by = Column(Integer, nullable=True)  # References core.mst_users.id (no FK constraint)
    
    # Department fields
    name = Column(String(100), nullable=False)
    code = Column(String(20), nullable=True, index=True)
    specialty = Column(String(100), nullable=True)
    configuration = Column(JSONB, default={}, nullable=False)
    status = Column(String(20), default="ACTIVE", nullable=False, index=True)
    
    # Relationships (if needed)
    # program_director = relationship("User", foreign_keys=[program_director_id])
    
    def __repr__(self):
        return f"<Department(id={self.id}, name={self.name}, code={self.code})>"
