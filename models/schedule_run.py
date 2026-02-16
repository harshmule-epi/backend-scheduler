"""
Schedule Run ORM Model
"""

from sqlalchemy import Column, String, Integer, Float, DateTime, ForeignKey, JSON, Boolean, CheckConstraint
from .base import Base, TimestampMixin


class ScheduleRun(Base, TimestampMixin):
    """ScheduleRun model for tenant schemas"""
    
    __tablename__ = "schedule_runs"
    
    # Primary key
    id = Column(Integer, primary_key=True, autoincrement=True)
    
    # Foreign keys
    tenant_id = Column(Integer, nullable=False, index=True)
    department_id = Column(Integer, ForeignKey('departments.id', ondelete='CASCADE'), nullable=False, index=True)
    
    # Schedule run fields
    academic_year = Column(String(10), nullable=False)
    start_block = Column(Integer, nullable=False)
    end_block = Column(Integer, nullable=False)
    status = Column(String(20), nullable=False, default='INITIATED', index=True)
    algorithm_version = Column(String(20), default='v2.1.0')
    configuration = Column(JSON, default={})
    created_by = Column(Integer, nullable=True)  # References core.mst_users.id (no FK constraint to avoid schema resolution issues)
    execution_time_seconds = Column(Float, nullable=True)
    fairness_score = Column(Float, nullable=True)
    total_assignments = Column(Integer, default=0)
    total_violations = Column(Integer, default=0)
    critical_violations = Column(Integer, default=0)
    completed_at = Column(DateTime, nullable=True)
    error_message = Column(String(500), nullable=True)
    published = Column(Boolean, default=False)
    published_at = Column(DateTime, nullable=True)
    published_by = Column(Integer, nullable=True)  # References core.mst_users.id (no FK constraint to avoid schema resolution issues)
    
    # Table constraints
    __table_args__ = (
        CheckConstraint(
            "status IN ('INITIATED', 'RUNNING', 'COMPLETED', 'FAILED', 'CANCELLED', 'PUBLISHED')",
            name="schedule_runs_status_check"
        ),
    )
    
    # Note: Schema will be set dynamically based on tenant
