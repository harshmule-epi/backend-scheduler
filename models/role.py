from sqlalchemy import Column, Integer, String, Boolean, DateTime, CheckConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import relationship
from datetime import datetime

from config.database import Base

class Role(Base):
    """Core Role model in core schema (mst_roles) - Platform-level roles only"""

    __tablename__ = "mst_roles"
    __table_args__ = {"schema": "core"}

    # Primary key
    id = Column(Integer, primary_key=True, autoincrement=True, index=True)

    # Role identification (globally unique)
    role_code = Column(String(30), unique=True, nullable=False, index=True)
    role_name = Column(String(100), nullable=False)
    description = Column(String, nullable=True)

    # Role configuration
    role_level = Column(String(30), nullable=True, index=True)
    permissions = Column(JSONB, default=[], nullable=False)
    is_system_role = Column(Boolean, default=False, nullable=False)
    is_active = Column(Boolean, default=True, nullable=False, index=True)

    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    # Relationships
    users = relationship("User", back_populates="role")  # core users

    # Removed tenant_roles back_populates to avoid mapper errors

    __table_args__ = (
        CheckConstraint(
            "role_level IN ('PLATFORM_ADMIN', 'TENANT_ADMIN', 'PROGRAM_DIRECTOR', 'CHIEF_RESIDENT', 'RESIDENT', 'COORDINATOR')",
            name="check_role_level"
        ),
        {"schema": "core"},
    )

    def __repr__(self):
        return f"<Role(id={self.id}, role_code={self.role_code}, role_name={self.role_name})>"
