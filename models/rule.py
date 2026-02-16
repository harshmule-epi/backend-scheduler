"""
Rule ORM Model
"""

from sqlalchemy import Column, ForeignKey, String, Boolean, DateTime, Index, CheckConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy import Integer, Text
from datetime import datetime
from .base import Base


class Rule(Base):
    """Rule model for tenant schemas"""
    
    __tablename__ = "rules"
    
    # Primary key
    id = Column(Integer, primary_key=True, autoincrement=True)
    
    # Multi-tenant fields
    tenant_id = Column(Integer, nullable=True, index=True)
    department_id = Column(Integer, ForeignKey('departments.id', ondelete='CASCADE'), nullable=True, index=True)
    
    # Rule fields
    rule_code = Column(String(10), nullable=False, unique=True, index=True)
    rule_type = Column(String(10), nullable=False, index=True)
    description = Column(Text, nullable=False)
    severity = Column(String(10), nullable=True, index=True)
    parameters = Column(JSONB, nullable=True)
    active = Column(Boolean, default=True, index=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    
    __table_args__ = (
        CheckConstraint("rule_type IN ('Hard', 'Soft')", name='chk_rule_type'),
        CheckConstraint("severity IN ('Critical', 'Major', 'Minor') OR severity IS NULL", name='chk_rule_severity'),
        # Schema will be set dynamically based on tenant
    )
