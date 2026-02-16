"""
Violation ORM Model
"""

from sqlalchemy import Column, String, Boolean, Text, Integer, ForeignKey, DateTime, Index, CheckConstraint
from datetime import datetime
from .base import Base


class Violation(Base):
    """Violation model for tenant schemas"""
    
    __tablename__ = "violations"
    
    # Primary key
    id = Column(Integer, primary_key=True, autoincrement=True)
    
    # Multi-tenant fields
    tenant_id = Column(Integer, nullable=True, index=True)
    department_id = Column(Integer, nullable=True, index=True)
    schedule_run_id = Column(Integer, ForeignKey('schedule_runs.id'), nullable=True, index=True)
    
    # Base schema fields
    assignment_id = Column(Integer, ForeignKey('assignments.id', ondelete='CASCADE'), nullable=True, index=True)
    rule_id = Column(Integer, ForeignKey('rules.id', ondelete='RESTRICT'), nullable=False, index=True)
    resident_id = Column(Integer, ForeignKey('residents.id', ondelete='CASCADE'), nullable=True, index=True)
    block_id = Column(Integer, ForeignKey('blocks.id', ondelete='CASCADE'), nullable=True, index=True)
    message = Column(Text, nullable=False)
    severity = Column(String(10), nullable=True, index=True)
    resolved = Column(Boolean, default=False, index=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    
    __table_args__ = (
        CheckConstraint("severity IN ('Critical', 'Major', 'Minor') OR severity IS NULL", name='chk_violation_severity'),
        # Schema will be set dynamically based on tenant
    )
