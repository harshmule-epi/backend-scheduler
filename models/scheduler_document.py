"""
Scheduler Document ORM Model
Stores scheduler guide documents with versioning support
"""

from sqlalchemy import Column, String, Integer, BigInteger, DateTime, ForeignKey, Text, CheckConstraint
from sqlalchemy.dialects.postgresql import JSONB
from datetime import datetime
from .base import Base, TimestampMixin


class SchedulerDocument(Base, TimestampMixin):
    """Scheduler Document model for tenant schemas"""
    
    __tablename__ = "scheduler_documents"
    __table_args__ = (
        CheckConstraint("document_type IN ('SCHEDULER_GUIDE', 'OTHER')", name="scheduler_documents_document_type_check"),
        CheckConstraint("status IN ('GENERATING', 'COMPLETED', 'FAILED')", name="scheduler_documents_status_check"),
        # Schema will be set dynamically based on tenant
    )
    
    # Primary key
    id = Column(Integer, primary_key=True, autoincrement=True)
    
    # Foreign keys
    tenant_id = Column(Integer, nullable=False, index=True)
    department_id = Column(Integer, ForeignKey('departments.id', ondelete='CASCADE'), nullable=False, index=True)
    
    # Document fields
    document_type = Column(String(50), nullable=False, default='SCHEDULER_GUIDE')
    document_name = Column(String(200), nullable=False)
    version = Column(String(50), nullable=False, default='1.0')  # e.g., "1.0", "2.0", "v1.0"
    description = Column(Text, nullable=True)
    
    # File information
    file_name = Column(String(255), nullable=True)
    file_format = Column(String(10), nullable=False, default='pdf')
    file_path = Column(String(500), nullable=True)  # Path to stored file
    file_size_kb = Column(Integer, nullable=True)
    file_size_bytes = Column(BigInteger, nullable=True)
    
    # Base64 content (stored in database for quick access)
    base64_content = Column(Text, nullable=True)  # Base64 encoded PDF content
    
    # Status
    status = Column(String(20), default='GENERATING', nullable=False)
    generated_by = Column(Integer, nullable=True)  # References core.mst_users.id
    generated_at = Column(DateTime, nullable=True)
    
    # Metadata
    meta_data = Column("metadata", JSONB, default={}, nullable=True)  # Additional metadata
    
    # Indexes will be created via DDL script
    
    def __repr__(self):
        return f"<SchedulerDocument(id={self.id}, name={self.document_name}, version={self.version}, type={self.document_type})>"

