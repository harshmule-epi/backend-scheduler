"""
SQLAlchemy model for Token Blacklist
Stores revoked tokens until expiration
"""
from sqlalchemy import Column, String, Integer, DateTime, ForeignKey, Index
from datetime import datetime
from config.database import Base


class TokenBlacklist(Base):
    """Token blacklist model for storing revoked tokens"""
    
    __tablename__ = "token_blacklist"
    __table_args__ = ({"schema": "core"},)
    
    # Primary key
    id = Column(Integer, primary_key=True, autoincrement=True, index=True)
    
    # Foreign keys
    user_id = Column(Integer, ForeignKey("core.mst_users.id", ondelete="CASCADE"), nullable=False, index=True)
    tenant_id = Column(Integer, ForeignKey("core.mst_tenants.id", ondelete="CASCADE"), nullable=False, index=True)
    
    # Token identification
    token_id = Column(String(255), unique=True, nullable=False, index=True)  # JWT jti claim
    token_type = Column(String(20), nullable=False, default="ACCESS")  # ACCESS or REFRESH
    
    # Token metadata
    issued_at = Column(DateTime, nullable=False)
    expires_at = Column(DateTime, nullable=False, index=True)
    revoked_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    revocation_reason = Column(String(50), nullable=True)  # LOGOUT, PASSWORD_CHANGED, SECURITY_INCIDENT
    
    # Request metadata
    ip_address = Column(String(45), nullable=True)
    user_agent = Column(String(500), nullable=True)
    
    # Index for fast lookups
    __table_args__ = (
        Index('idx_token_blacklist_token_id', 'token_id'),
        Index('idx_token_blacklist_expires_at', 'expires_at'),
        {"schema": "core"},
    )
    
    def __repr__(self):
        return f"<TokenBlacklist(id={self.id}, token_id={self.token_id}, user_id={self.user_id})>"

