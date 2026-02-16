"""
Resident ORM Model

Design: Person-level identity vs year-level instance
- resident_master_id: Stable identity for the same human across all academic years (never changed).
- Each row in residents is a year-level residency instance (one per academic year).
- Rollover creates a NEW row for the next year; the old row is never overwritten.
"""

from sqlalchemy import Column, String, SmallInteger, Integer, DateTime, Boolean, Index, CheckConstraint, ForeignKey
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import relationship
from .base import Base, TimestampMixin


class Resident(Base, TimestampMixin):
    """Resident model for tenant schemas. Each row = one residency year instance."""
    
    __tablename__ = "residents"
    
    # Primary key (year-specific row id)
    id = Column(Integer, primary_key=True, autoincrement=True)
    
    # Stable identity: same for the same person across all years. Used for rollover linkage.
    resident_master_id = Column(UUID(as_uuid=True), nullable=True, index=True)
    
    # Foreign key to core.mst_users (auth). Same core_user_id can have multiple resident rows (one per year).
    core_user_id = Column(Integer, index=True, nullable=True)
    # Multi-tenant fields
    tenant_id = Column(Integer, nullable=True, index=True)
    department_id = Column(Integer, ForeignKey('departments.id', ondelete='CASCADE'), nullable=True, index=True)
    
    # Base schema fields
    first_name = Column(String(50), nullable=False)
    last_name = Column(String(50), nullable=False)
    # Email unique per (tenant, department, academic_year) - see migration 22; same person can have same email in different years
    email = Column(String(100), nullable=False, index=True)
    phone = Column(String(20), nullable=True)
    avatar = Column(String, nullable=True)  # Base64-encoded profile image or URL
    password_hash = Column(String(255), nullable=True)  # For resident authentication
    
    # Authentication provider
    auth_provider = Column(String(30), default="LOCAL", nullable=False)
    cognito_user_id = Column(String(100), nullable=True)
    
    # Resident-specific fields
    pgy_level = Column(SmallInteger, nullable=False, index=True)
    cohort = Column(String(1), nullable=True, index=True)
    track = Column(String(50), nullable=True)
    academic_year = Column(String(10), nullable=True, index=True)
    status = Column(String(20), default='Active', index=True)
    preferences = Column(JSONB, nullable=True)
    meta_data = Column("metadata", JSONB, default={}, nullable=False)
    
    # Authentication tracking
    last_login = Column(DateTime, nullable=True, index=True)
    failed_login_attempts = Column(Integer, default=0, nullable=False)
    account_locked_until = Column(DateTime, nullable=True)
    
    # Password reset
    password_reset_token = Column(String(255), nullable=True)
    password_reset_expires = Column(DateTime, nullable=True)
    
    # Email verification
    email_verified = Column(Boolean, default=False, nullable=False)
    
    # Two-factor authentication
    two_factor_enabled = Column(Boolean, default=False, nullable=False)
    two_factor_secret = Column(String(100), nullable=True)
    
    # Relationships
    assignments = relationship("Assignment", back_populates="resident", cascade="all, delete-orphan")
    
    __table_args__ = (
        CheckConstraint('pgy_level BETWEEN 1 AND 7', name='chk_pgy_level'),
        CheckConstraint("cohort IN ('A', 'B', 'C', 'D') OR cohort IS NULL", name='chk_cohort'),
        CheckConstraint("status IN ('Active', 'Inactive')", name='chk_resident_status'),
        Index('idx_residents_name', 'last_name', 'first_name'),
        # Schema will be set dynamically based on tenant
    )

