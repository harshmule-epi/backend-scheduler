"""
Rotation ORM Model
Enhanced for cohort-based scheduling with PGY-specific rules.
"""

from sqlalchemy import Column, String, SmallInteger, Boolean, DateTime, Integer, ForeignKey, CheckConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import relationship
from datetime import datetime
from .base import Base


class Rotation(Base):
    """
    Rotation model for tenant schemas.
    
    Enhanced to support:
    - Day/Night classification
    - Inpatient/Outpatient/Elective/Clinic categorization
    - PGY-specific min/max block counts
    - Cohort-based scheduling requirements
    """
    
    __tablename__ = "rotations"
    
    # Primary key
    id = Column(Integer, primary_key=True, autoincrement=True)
    
    # Multi-tenant fields
    tenant_id = Column(Integer, nullable=True, index=True)
    department_id = Column(Integer, ForeignKey('departments.id', ondelete='CASCADE'), nullable=True, index=True)
    
    # Base schema fields
    code = Column(String(20), nullable=False, unique=True, index=True)
    name = Column(String(100), nullable=False)
    min_capacity = Column(SmallInteger, default=0)
    max_capacity = Column(SmallInteger, nullable=True)
    duration_weeks = Column(SmallInteger, nullable=True)
    rules = Column(JSONB, nullable=True)
    is_elective = Column(Boolean, default=False, index=True)
    eligible_pgy = Column(JSONB, nullable=True)  # [1, 2, 3] - which PGY levels can do this rotation
    requires_weekend_coverage = Column(Boolean, default=False)
    exclusive_rule = Column(String(50), nullable=True)
    min_required = Column(SmallInteger, nullable=True)
    max_allowed = Column(SmallInteger, nullable=True)
    status = Column(String(20), default='Active', index=True)
    duty_hours_per_week = Column(SmallInteger, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    
    # ===== NEW FIELDS FOR COHORT-BASED SCHEDULING =====
    
    # Rotation classification
    rotation_category = Column(String(20), default='INPATIENT', index=True)  # INPATIENT, OUTPATIENT, ELECTIVE, CLINIC, VACATION, NIGHT
    shift_type = Column(String(10), default='DAY', index=True)  # DAY, NIGHT
    is_clinic = Column(Boolean, default=False, index=True)  # True for clinic/outpatient blocks
    is_floor = Column(Boolean, default=False, index=True)  # True for floor rotations (GMF, TELE, HOSP, etc.)
    
    # PGY-specific block counts (JSONB for flexibility)
    # Format: {"pgy1": {"min": 3, "max": 4, "target": 3}, "pgy2": {"min": 2, "max": 3}, ...}
    pgy_block_limits = Column(JSONB, nullable=True)
    
    # Forbidden PGY levels (explicit list of PGY levels that CANNOT do this rotation)
    # Complementary to eligible_pgy - useful for explicit exclusions
    forbidden_pgy = Column(JSONB, nullable=True)  # [1] means PGY1 cannot do this rotation
    
    # Mandatory rotation settings
    is_mandatory = Column(Boolean, default=False)  # True if this rotation is mandatory for certain PGY levels
    mandatory_block = Column(SmallInteger, nullable=True)  # Specific block number if rotation must occur at fixed block
    mandatory_pgy = Column(JSONB, nullable=True)  # Which PGY levels this is mandatory for: [2, 3]
    
    # Pairing rules (e.g., ED requires exactly 2 PGY3 together)
    requires_pairing = Column(Boolean, default=False)
    pairing_count = Column(SmallInteger, nullable=True)  # Number of residents that must be paired
    pairing_pgy = Column(JSONB, nullable=True)  # PGY levels that must be paired: [3]
    
    # Night-specific fields
    allows_night = Column(Boolean, default=False)  # True if this rotation has a night version
    night_rotation_code = Column(String(20), nullable=True)  # Code of the night version (e.g., GMFN for GMF)
    day_rotation_code = Column(String(20), nullable=True)  # Code of the day version (e.g., GMF for GMFN)
    
    # Track-specific (Categorical vs Prelim)
    track_eligibility = Column(JSONB, nullable=True)  # ["CATEGORICAL", "PRELIM"] or null for all
    
    # Sequence/order information
    display_order = Column(SmallInteger, nullable=True)  # For UI ordering
    
    # Relationships
    assignments = relationship("Assignment", back_populates="rotation", cascade="all, delete-orphan")
    
    __table_args__ = (
        CheckConstraint('max_capacity >= min_capacity', name='chk_capacity'),
        CheckConstraint("rotation_category IN ('INPATIENT', 'OUTPATIENT', 'ELECTIVE', 'CLINIC', 'VACATION', 'NIGHT', 'JEOPARDY') OR rotation_category IS NULL", name='chk_rotation_category'),
        CheckConstraint("shift_type IN ('DAY', 'NIGHT') OR shift_type IS NULL", name='chk_shift_type'),
        # Schema will be set dynamically based on tenant
    )
