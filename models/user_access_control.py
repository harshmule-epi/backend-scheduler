"""
SQLAlchemy model for UserAccessControl entity
"""
from sqlalchemy import Column, Integer, String, Boolean, DateTime, ForeignKey, CheckConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import relationship
from datetime import datetime

from config.database import Base


class UserAccessControl(Base):
    """UserAccessControl model matching txn_user_access_control table in core schema"""
    
    __tablename__ = "txn_user_access_control"
    
    # Primary key
    id = Column(Integer, primary_key=True, autoincrement=True, index=True)
    
    # Foreign keys
    user_id = Column(Integer, ForeignKey("core.mst_users.id", ondelete="CASCADE"), nullable=False, index=True)
    tenant_id = Column(Integer, ForeignKey("core.mst_tenants.id", ondelete="CASCADE"), nullable=False, index=True)
    hospital_id = Column(Integer, nullable=True, index=True)  # References tenant schema table
    department_id = Column(Integer, nullable=True, index=True)  # References tenant schema table
    program_id = Column(Integer, nullable=True, index=True)  # References tenant schema table
    granted_by = Column(Integer, ForeignKey("core.mst_users.id"), nullable=True)
    
    # Access configuration
    access_level = Column(String(20), nullable=False, index=True)
    permissions = Column(JSONB, default=[], nullable=False)
    is_primary = Column(Boolean, default=False, nullable=False)
    
    # Status
    status = Column(String(20), default="ACTIVE", nullable=False, index=True)
    granted_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    expires_at = Column(DateTime, nullable=True)
    
    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    
    # Relationships
    user = relationship("User", back_populates="access_controls", foreign_keys=[user_id])
    
    # Constraints and schema
    __table_args__ = (
        CheckConstraint(
            "access_level IN ('PLATFORM', 'TENANT', 'HOSPITAL', 'DEPARTMENT', 'PROGRAM')",
            name="check_access_level"
        ),
        CheckConstraint(
            "status IN ('ACTIVE', 'REVOKED', 'EXPIRED')",
            name="check_access_status"
        ),
        {"schema": "core"},
    )
    
    def __repr__(self):
        return f"<UserAccessControl(id={self.id}, user_id={self.user_id}, access_level={self.access_level})>"
