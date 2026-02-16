"""
Cohort Rotation Sequence ORM Model
Defines the block type for each cohort across 26 blocks.
"""

from sqlalchemy import Column, String, Integer, ForeignKey, DateTime, Index, CheckConstraint, UniqueConstraint, Boolean
from datetime import datetime
from .base import Base


class CohortRotationSequence(Base):
    """
    Cohort Rotation Sequence model for tenant schemas.
    
    Defines the block TYPE for each cohort (A, B, C, D) across 26 blocks.
    Block types: CLINIC, NIGHT/ELEC, ROTATION
    
    - CLINIC: Entire cohort together on CLINIC rotation
    - NIGHT/ELEC: Residents assigned to night shifts or electives
    - ROTATION: Residents assigned to floor rotations (GMF, TELE, ICU, etc.)
    
    Pattern (repeating every 4 blocks):
        Cohort A: ROTATION, ROTATION, NIGHT/ELEC, CLINIC
        Cohort B: ROTATION, ROTATION, CLINIC, NIGHT/ELEC
        Cohort C: NIGHT/ELEC, CLINIC, ROTATION, ROTATION
        Cohort D: CLINIC, NIGHT/ELEC, ROTATION, ROTATION
    """
    
    __tablename__ = "cohort_rotation_sequences"
    
    # Primary key
    id = Column(Integer, primary_key=True, autoincrement=True)
    
    # Multi-tenant fields
    tenant_id = Column(Integer, nullable=False, index=True)
    department_id = Column(Integer, ForeignKey('departments.id', ondelete='CASCADE'), nullable=False, index=True)
    
    # Sequence fields
    cohort = Column(String(1), nullable=False, index=True)  # A, B, C, D
    block_number = Column(Integer, nullable=False, index=True)  # 1-26
    academic_year = Column(String(10), nullable=False, index=True)  # 2025-2026
    
    # Block type - determines what category of rotations are allowed
    rotation_type = Column(String(20), nullable=False)  # CLINIC, NIGHT/ELEC, ROTATION
    is_clinic_block = Column(Boolean, default=False)  # True if entire cohort on CLINIC
    
    # Metadata
    notes = Column(String(500), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    __table_args__ = (
        CheckConstraint("cohort IN ('A', 'B', 'C', 'D')", name='chk_cohort_sequence_cohort'),
        CheckConstraint('block_number BETWEEN 1 AND 26', name='chk_cohort_sequence_block'),
        CheckConstraint("rotation_type IN ('CLINIC', 'NIGHT/ELEC', 'ROTATION')", name='chk_rotation_type'),
        UniqueConstraint('tenant_id', 'department_id', 'cohort', 'block_number', 'academic_year', name='uq_cohort_block_year'),
        Index('idx_cohort_seq_lookup', 'tenant_id', 'department_id', 'academic_year', 'cohort'),
        Index('idx_cohort_seq_type', 'rotation_type'),
        # Schema will be set dynamically based on tenant
    )
    
    def __repr__(self):
        return f"<CohortRotationSequence(cohort={self.cohort}, block={self.block_number}, type={self.rotation_type})>"
