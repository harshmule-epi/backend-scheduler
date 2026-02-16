"""
SQLAlchemy model for PlatformConfig entity
"""
from sqlalchemy import Column, String, Boolean, Integer, DateTime, Text
from datetime import datetime

from config.database import Base


class PlatformConfig(Base):
    """PlatformConfig model matching cfg_platform_config table in core schema"""
    
    __tablename__ = "cfg_platform_config"
    __table_args__ = ({"schema": "core"},)
    
    # Primary key
    id = Column(Integer, primary_key=True, autoincrement=True, index=True)
    
    # Configuration fields
    config_key = Column(String(100), unique=True, nullable=False, index=True)
    config_value = Column(Text, nullable=True)
    data_type = Column(String(20), nullable=True)
    category = Column(String(50), nullable=True)
    description = Column(Text, nullable=True)
    is_sensitive = Column(Boolean, default=False, nullable=False)
    editable = Column(Boolean, default=True, nullable=False)
    
    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    
    def __repr__(self):
        return f"<PlatformConfig(id={self.id}, config_key={self.config_key})>"

