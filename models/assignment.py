"""
Assignment ORM Model
"""

from sqlalchemy import Column, String, Numeric, Integer, ForeignKey, DateTime, Index, CheckConstraint
from sqlalchemy.orm import relationship
from datetime import datetime
from .base import Base


class Assignment(Base):
    """Assignment model for tenant schemas"""
    
    __tablename__ = "assignments"
    
    # Primary key
    id = Column(Integer, primary_key=True, autoincrement=True)
    
    # Multi-tenant fields
    tenant_id = Column(Integer, nullable=True, index=True)
    department_id = Column(Integer, nullable=True, index=True)
    schedule_run_id = Column(Integer, ForeignKey('schedule_runs.id'), nullable=True, index=True)
    
    # Base schema fields
    resident_id = Column(Integer, ForeignKey('residents.id', ondelete='CASCADE'), nullable=False, index=True)
    rotation_id = Column(Integer, ForeignKey('rotations.id', ondelete='CASCADE'), nullable=False, index=True)
    block_id = Column(Integer, ForeignKey('blocks.id', ondelete='CASCADE'), nullable=False, index=True)
    status = Column(String(20), default='Assigned', index=True)
    source = Column(String(20), default='Manual')
    fairness_score = Column(Numeric(5, 2), nullable=True)
    validation_status = Column(String(20), nullable=True, index=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    
    # Relationships
    resident = relationship("Resident", back_populates="assignments")
    rotation = relationship("Rotation", back_populates="assignments")
    block = relationship("Block", back_populates="assignments")
    
    __table_args__ = (
        CheckConstraint("status IN ('Assigned', 'Confirmed', 'Validated')", name='chk_assignment_status'),
        CheckConstraint("source IN ('Manual', 'Auto-generated')", name='chk_assignment_source'),
        CheckConstraint("validation_status IN ('Pass', 'Warning', 'Failed') OR validation_status IS NULL", name='chk_validation_status'),
        # Unique constraint: Within a schedule run, a resident can only be assigned once per block
        # This allows multiple schedule runs with different assignments for the same resident+block
        Index('uq_schedule_resident_block', 'schedule_run_id', 'resident_id', 'block_id', unique=True),
        # Schema will be set dynamically based on tenant
    )
