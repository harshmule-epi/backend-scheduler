"""
Preference ORM Model
Matches the actual database table structure: tenant_X.preferences
"""

from sqlalchemy import Column, String, Integer, SmallInteger, Numeric, Text, ForeignKey, UniqueConstraint, CheckConstraint
from .base import Base, TimestampMixin


class Preference(Base, TimestampMixin):
    """Preference model for tenant schemas"""
    
    __tablename__ = "preferences"
    
    # Primary key - Integer (matches database)
    id = Column(Integer, primary_key=True, autoincrement=True, nullable=False)
    
    # Multi-tenant fields
    # Note: tenant_id has no FK constraint (like Resident/Rotation models) to avoid cross-schema FK issues
    tenant_id = Column(Integer, nullable=False, index=True)
    department_id = Column(Integer, ForeignKey('departments.id', ondelete='CASCADE'), nullable=False, index=True)
    
    # Foreign keys
    resident_id = Column(Integer, ForeignKey('residents.id', ondelete='CASCADE'), nullable=True, index=True)
    rotation_id = Column(Integer, ForeignKey('rotations.id', ondelete='CASCADE'), nullable=True, index=True)
    
    # Preference fields
    # Note: academic_year is required by business logic but missing from CREATE script
    # Run scripts/add_academic_year_to_preferences.sql to add this column
    academic_year = Column(String(20), nullable=True, index=True)
    rank = Column(SmallInteger, nullable=True)
    weight = Column(Numeric(4, 2), nullable=True)  # numeric(4,2) as per CREATE script
    notes = Column(Text, nullable=True)
    
    __table_args__ = (
        CheckConstraint('rank >= 1', name='chk_rank_positive'),
        CheckConstraint('weight >= 0.0 AND weight <= 1.0', name='chk_weight_range'),
        # Unique constraint - uncomment after adding academic_year column via migration
        UniqueConstraint('tenant_id', 'department_id', 'resident_id', 'rotation_id', 'academic_year', name='uq_preference_unique'),
        # Schema will be set dynamically based on tenant
    )

