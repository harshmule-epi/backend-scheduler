from sqlalchemy import Column, String, Integer, Boolean, ForeignKey, UniqueConstraint, ForeignKeyConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import relationship, foreign
from datetime import datetime
from .base import Base, TimestampMixin
from models.role import Role
from models.tenant_users import TenantUser  # ✅ Correct import

class TenantRole(Base, TimestampMixin):
    __tablename__ = "roles"
    __table_args__ = (
        UniqueConstraint("tenant_id", "role_code", name="uq_roles_tenant_code"),
        ForeignKeyConstraint(
            ["core_role_id"], ["core.mst_roles.id"], name="fk_tenantrole_core_role"
        ),
    )

    id = Column(Integer, primary_key=True, autoincrement=True, index=True)
    tenant_id = Column(Integer, ForeignKey("core.mst_tenants.id", ondelete="CASCADE"), nullable=False, index=True)
    core_role_id = Column(Integer, nullable=True, index=True)

    role_code = Column(String(30), nullable=False, index=True)
    role_name = Column(String(100), nullable=False)
    description = Column(String, nullable=True)
    permissions = Column(JSONB, default=[], nullable=False)
    is_active = Column(Boolean, default=True, nullable=False, index=True)

    # Relationship to core Role
    core_role = relationship(
        Role,
        primaryjoin=lambda: foreign(TenantRole.core_role_id) == Role.id,
        viewonly=True
    )

    # Relationship to tenant users ✅ Corrected
    tenant_users = relationship(
        TenantUser,
        primaryjoin=lambda: foreign(TenantUser.role_id) == TenantRole.id,
        viewonly=True,
        backref="tenant_role"
    )

    def __repr__(self):
        return f"<TenantRole(id={self.id}, role_code={self.role_code}, role_name={self.role_name})>"
