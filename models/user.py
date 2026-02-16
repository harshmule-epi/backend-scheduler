"""
SQLAlchemy model for User entity
"""
from sqlalchemy import Column, String, Boolean, Integer, DateTime, ForeignKey
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import relationship
from datetime import datetime

from config.database import Base


class User(Base):
    """User model matching mst_users table in core schema"""
    
    __tablename__ = "mst_users"
    __table_args__ = ({"schema": "core"},)
    
    # Primary key
    id = Column(Integer, primary_key=True, autoincrement=True, index=True)
    
    # Foreign keys
    tenant_id = Column(Integer, ForeignKey("core.mst_tenants.id", ondelete="CASCADE"), nullable=False, index=True)
    role_id = Column(Integer, ForeignKey("core.mst_roles.id"), nullable=True, index=True)
    created_by = Column(Integer, ForeignKey("core.mst_users.id"), nullable=True)
    updated_by = Column(Integer, ForeignKey("core.mst_users.id"), nullable=True)
    
    # User identification
    username = Column(String(50), unique=True, nullable=False, index=True)
    email = Column(String(100), unique=True, nullable=False, index=True)
    password_hash = Column(String(255), nullable=True)
    
    # Personal information
    first_name = Column(String(50), nullable=False)
    last_name = Column(String(50), nullable=False)
    phone = Column(String(20), nullable=True)
    avatar = Column(String, nullable=True)  # Base64-encoded profile image
    
    # Authentication
    auth_provider = Column(String(30), default="LOCAL", nullable=False)
    cognito_user_id = Column(String(100), nullable=True)
    
    # Status
    status = Column(String(20), default="ACTIVE", nullable=False, index=True)
    last_login = Column(DateTime, nullable=True)
    failed_login_attempts = Column(Integer, default=0, nullable=False)
    account_locked_until = Column(DateTime, nullable=True)  # Account lockout timestamp
    
    # Password reset
    password_reset_token = Column(String(255), nullable=True)
    password_reset_expires = Column(DateTime, nullable=True)
    
    # Security
    email_verified = Column(Boolean, default=False, nullable=False)
    two_factor_enabled = Column(Boolean, default=False, nullable=False)
    two_factor_secret = Column(String(100), nullable=True)
    
    # Additional data
    preferences = Column(JSONB, default={}, nullable=False)
    meta_data = Column("metadata", JSONB, default={}, nullable=False)
    
    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    
    # Relationships
    tenant = relationship("Tenant", foreign_keys=[tenant_id], back_populates="users", primaryjoin="User.tenant_id == Tenant.id")
    role = relationship("Role", back_populates="users")
    access_controls = relationship("UserAccessControl", foreign_keys="UserAccessControl.user_id", back_populates="user", cascade="all, delete-orphan", primaryjoin="User.id == UserAccessControl.user_id")
    
    def __repr__(self):
        return f"<User(id={self.id}, username={self.username}, email={self.email})>"
