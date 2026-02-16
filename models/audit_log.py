"""
SQLAlchemy model for AuditLog entity
Immutable audit log for all system and user actions
"""
from sqlalchemy import Column, String, Integer, DateTime, ForeignKey, Text, CheckConstraint
from sqlalchemy.dialects.postgresql import INET, JSONB
from datetime import datetime

from config.database import Base


class AuditLog(Base):
    """AuditLog model matching txn_audit_log table in core schema"""
    
    __tablename__ = "txn_audit_log"
    __table_args__ = (
        {"schema": "core"},
    )
    
    # Primary key
    id = Column(Integer, primary_key=True, autoincrement=True, index=True)
    
    # Tenant and Department Scoping
    tenant_id = Column(Integer, ForeignKey("core.mst_tenants.id", ondelete="CASCADE"), nullable=True, index=True)
    department_id = Column(Integer, nullable=True, index=True)  # References tenant schema departments
    
    # User Context
    user_id = Column(Integer, ForeignKey("core.mst_users.id", ondelete="SET NULL"), nullable=True, index=True)
    username = Column(String(100), nullable=True)
    
    # Resource Identification
    resource_type = Column(String(50), nullable=False, index=True)  # e.g., 'user', 'schedule', 'rule', 'department'
    resource_id = Column(Integer, nullable=True, index=True)  # ID of the resource being audited
    
    # Action Details
    action_type = Column(String(50), nullable=False, index=True)  # e.g., 'CREATE', 'UPDATE', 'DELETE', 'VIEW', 'SCHEDULE_RUN'
    action_category = Column(String(50), nullable=True, index=True)  # e.g., 'AUTH', 'SCHEDULING', 'RULE_MANAGEMENT'
    severity = Column(
        String(20), 
        default='INFO', 
        nullable=False, 
        index=True,
        # Check constraint is defined in database migration, not here to avoid __table_args__ issues
    )  # DEBUG, INFO, WARNING, ERROR, CRITICAL
    
    # Change Tracking (immutable - cannot be updated after creation)
    old_value = Column(JSONB, nullable=True)  # Previous state (for UPDATE/DELETE)
    new_value = Column(JSONB, nullable=True)  # New state (for CREATE/UPDATE)
    description = Column(Text, nullable=True)
    
    # Request Context
    ip_address = Column(INET, nullable=True)
    user_agent = Column(Text, nullable=True)
    session_id = Column(String(100), nullable=True)
    request_id = Column(String(100), nullable=True)  # For tracing requests across services
    endpoint = Column(String(255), nullable=True)  # API endpoint that triggered the action
    http_method = Column(String(10), nullable=True)  # GET, POST, PUT, DELETE, etc.
    
    # Metadata (flexible JSON for additional context)
    # Note: Using 'meta_data' as Python attribute name because 'metadata' is reserved by SQLAlchemy
    meta_data = Column("metadata", JSONB, default={}, nullable=False)
    
    # Timestamp (immutable)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False, index=True)
    
    def __repr__(self):
        return f"<AuditLog(id={self.id}, resource_type={self.resource_type}, action_type={self.action_type}, tenant_id={self.tenant_id})>"

