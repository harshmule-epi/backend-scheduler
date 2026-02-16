"""
Block ORM Model
"""

from sqlalchemy import Column, DateTime, String, SmallInteger, Date, Boolean, Integer, Index, UniqueConstraint, CheckConstraint, ForeignKey
from sqlalchemy.orm import relationship
from datetime import datetime
from .base import Base


class Block(Base):
    """Block model for tenant schemas"""
    
    __tablename__ = "blocks"
    
    # Primary key
    id = Column(Integer, primary_key=True, autoincrement=True)
    
    # Multi-tenant fields
    tenant_id = Column(Integer, nullable=True, index=True)
    department_id = Column(Integer, ForeignKey('departments.id', ondelete='CASCADE'), nullable=True, index=True)
    
    # Base schema fields
    academic_year = Column(String(10), nullable=False, index=True)
    block_number = Column(SmallInteger, nullable=False, index=True)
    start_date = Column(Date, nullable=False)
    end_date = Column(Date, nullable=False)
    is_active = Column(Boolean, default=False, index=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    
    # Relationships
    assignments = relationship("Assignment", back_populates="block", cascade="all, delete-orphan")
    
    __table_args__ = (
        CheckConstraint('block_number BETWEEN 1 AND 26', name='chk_block_number'),
        CheckConstraint('end_date > start_date', name='chk_dates'),
        UniqueConstraint('academic_year', 'block_number', name='uq_academic_block'),
        # Schema will be set dynamically based on tenant
    )
