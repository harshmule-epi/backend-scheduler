"""
SQLAlchemy model for Password Reset Tokens
Stores temporary password reset tokens
"""
from sqlalchemy import Column, String, Integer, DateTime, ForeignKey, Boolean, Index
from datetime import datetime
from config.database import Base


class PasswordResetToken(Base):
    """Password reset token model for temporary reset tokens"""
    
    __tablename__ = "password_reset_tokens"
    __table_args__ = ({"schema": "core"},)
    
    # Primary key
    id = Column(Integer, primary_key=True, autoincrement=True, index=True)
    
    # Foreign keys
    # Note: user_id is nullable to support cases where user_type is used without a specific user_id
    user_id = Column(Integer, nullable=True, index=True)
    tenant_id = Column(Integer, ForeignKey("core.mst_tenants.id", ondelete="CASCADE"), nullable=False, index=True)
    
    # User type (USER, CHIEF_RESIDENT, RESIDENT)
    user_type = Column(String(50), nullable=False, index=True)  # USER, CHIEF_RESIDENT, RESIDENT
    
    # Token identification
    token_hash = Column(String(255), unique=True, nullable=False, index=True)  # SHA-256 hash of token
    token_type = Column(String(30), default="PASSWORD_RESET", nullable=False)  # PASSWORD_RESET, EMAIL_VERIFICATION
    
    # Token metadata
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    expires_at = Column(DateTime, nullable=False, index=True)
    used_at = Column(DateTime, nullable=True)
    is_used = Column(Boolean, default=False, nullable=False, index=True)
    
    # Request metadata
    ip_address = Column(String(45), nullable=True)
    user_agent = Column(String(500), nullable=True)
    
    # Indexes for fast lookups
    __table_args__ = (
        Index('idx_password_reset_tokens_token_hash', 'token_hash'),
        Index('idx_password_reset_tokens_user_id', 'user_id'),
        Index('idx_password_reset_tokens_expires_at', 'expires_at'),
        Index('idx_password_reset_tokens_is_used', 'is_used'),
        {"schema": "core"},
    )
    
    def __repr__(self):
        return f"<PasswordResetToken(id={self.id}, user_id={self.user_id}, is_used={self.is_used})>"

