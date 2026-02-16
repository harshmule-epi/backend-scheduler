"""
SQLAlchemy model for Tenant entity
"""
from sqlalchemy import Column, String, Integer, DateTime, ForeignKey, CheckConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import relationship
from datetime import datetime

from config.database import Base


class Tenant(Base):
    """Tenant model matching mst_tenants table in core schema"""
    
    __tablename__ = "mst_tenants"
    __table_args__ = (
        CheckConstraint("status IN ('ACTIVE', 'SUSPENDED', 'DELETED')", name="check_tenant_status"),
        CheckConstraint("subscription_tier IN ('BASIC', 'PROFESSIONAL', 'ENTERPRISE')", name="check_subscription_tier"),
        {"schema": "core"},
    )
    
    # Primary key
    id = Column(Integer, primary_key=True, autoincrement=True, index=True)
    
    # Tenant identification
    tenant_code = Column(String(20), unique=True, nullable=False, index=True)
    tenant_name = Column(String(100), nullable=False)
    domain = Column(String(100), unique=True, nullable=True, index=True)
    logo_url = Column(String(255), nullable=True)
    
    # Configuration
    timezone = Column(String(50), default="America/New_York", nullable=False)
    status = Column(String(20), default="ACTIVE", nullable=False, index=True)
    subscription_tier = Column(String(30), default="BASIC", nullable=False)
    
    # Limits
    max_hospitals = Column(Integer, default=5, nullable=False)
    max_users = Column(Integer, default=100, nullable=False)
    
    # Additional data
    features = Column(JSONB, default={}, nullable=False)
    meta_data = Column("metadata", JSONB, default={}, nullable=False)
    
    # Foreign keys
    created_by = Column(Integer, ForeignKey("core.mst_users.id", ondelete="SET NULL"), nullable=True)
    updated_by = Column(Integer, ForeignKey("core.mst_users.id", ondelete="SET NULL"), nullable=True)
    
    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    
    # Relationships
    users = relationship("User", back_populates="tenant", cascade="all, delete-orphan", primaryjoin="Tenant.id == User.tenant_id")
    
    def __repr__(self):
        return f"<Tenant(id={self.id}, tenant_code={self.tenant_code}, tenant_name={self.tenant_name})>"
