"""
SQLAlchemy model for Refresh Tokens
Tracks active refresh tokens for security monitoring
"""
from sqlalchemy import Column, String, Integer, DateTime, ForeignKey, Boolean, Index
from datetime import datetime
from config.database import Base


class RefreshToken(Base):
    """Refresh token model for tracking active refresh tokens"""
    
    __tablename__ = "refresh_tokens"
    __table_args__ = ({"schema": "core"},)
    
    # Primary key
    id = Column(Integer, primary_key=True, autoincrement=True, index=True)
    
    # Foreign keys
    user_id = Column(Integer, ForeignKey("core.mst_users.id", ondelete="CASCADE"), nullable=False, index=True)
    tenant_id = Column(Integer, ForeignKey("core.mst_tenants.id", ondelete="CASCADE"), nullable=False, index=True)
    
    # User type (USER, CHIEF_RESIDENT, RESIDENT)
    user_type = Column(String(50), nullable=False, index=True)  # USER, CHIEF_RESIDENT, RESIDENT
    
    # Token identification
    token_id = Column(String(255), unique=True, nullable=False, index=True)  # JWT jti claim
    token_hash = Column(String(255), nullable=True)  # Optional: hashed token for additional security
    
    # Token metadata
    issued_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    expires_at = Column(DateTime, nullable=False, index=True)
    last_used_at = Column(DateTime, nullable=True)
    use_count = Column(Integer, default=0, nullable=False)
    
    # Status
    is_active = Column(Boolean, default=True, nullable=False, index=True)
    revoked_at = Column(DateTime, nullable=True)
    revocation_reason = Column(String(50), nullable=True)  # LOGOUT, PASSWORD_CHANGED, SECURITY_INCIDENT
    
    # Device/Session tracking
    device_id = Column(String(100), nullable=True)
    device_name = Column(String(200), nullable=True)
    ip_address = Column(String(45), nullable=True)
    user_agent = Column(String(500), nullable=True)
    
    # Indexes for fast lookups
    __table_args__ = (
        Index('idx_refresh_tokens_token_id', 'token_id'),
        Index('idx_refresh_tokens_user_id', 'user_id'),
        Index('idx_refresh_tokens_expires_at', 'expires_at'),
        Index('idx_refresh_tokens_is_active', 'is_active'),
        {"schema": "core"},
    )
    
    def __repr__(self):
        return f"<RefreshToken(id={self.id}, token_id={self.token_id}, user_id={self.user_id}, is_active={self.is_active})>"

