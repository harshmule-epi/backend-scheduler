"""
Report ORM Model
"""

from sqlalchemy import Column, String, Integer, BigInteger, DateTime, ForeignKey, Text, CheckConstraint
from sqlalchemy.dialects.postgresql import JSONB
from datetime import datetime
from .base import Base


class Report(Base):
    """Report model for tenant schemas"""
    
    __tablename__ = "reports"
    __table_args__ = (
        CheckConstraint("report_format IN ('PDF', 'EXCEL', 'CSV', 'JSON') OR report_format IS NULL", name="reports_report_format_check"),
        CheckConstraint("status IN ('PENDING', 'GENERATING', 'COMPLETED', 'FAILED')", name="reports_status_check"),
        # Schema will be set dynamically based on tenant
    )
    
    # Primary key
    id = Column(Integer, primary_key=True, autoincrement=True)
    
    # Foreign keys
    # tenant_id = Column(Integer, ForeignKey('core.mst_tenants.id', ondelete='CASCADE'), nullable=False, index=True)
    tenant_id = Column(Integer, nullable=True)
    department_id = Column(Integer, ForeignKey('departments.id', ondelete='CASCADE'), nullable=False, index=True)
    schedule_run_id = Column(Integer, ForeignKey('schedule_runs.id', ondelete='NO ACTION'), nullable=True)
    run_id = Column(Integer, ForeignKey('schedule_runs.id', ondelete='NO ACTION'), nullable=True)
    
    # Report fields
    report_type = Column(String(50), nullable=False)
    report_name = Column(String(200), nullable=False)
    file_name = Column(String(255), nullable=True)
    report_format = Column(String(20), nullable=True)
    file_format = Column(String(10), nullable=True)
    file_path = Column(String(500), nullable=True)
    file_size_kb = Column(Integer, nullable=True)
    file_size_bytes = Column(BigInteger, nullable=True)
    status = Column(String(20), default='PENDING', nullable=False)
    # generated_by = Column(Integer, ForeignKey('core.mst_users.id', ondelete='NO ACTION'), nullable=True)
    generated_by = Column(Integer, nullable=True)
    generated_at = Column(DateTime, nullable=True)
    expires_at = Column(DateTime, nullable=True)
    download_count = Column(Integer, default=0, nullable=False)
    parameters = Column(JSONB, default={}, nullable=False)
    error_message = Column(Text, nullable=True)
    meta_data = Column("metadata", JSONB, default={}, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    
    # Note: Schema will be set dynamically based on tenant

