"""
Models package - SQLAlchemy ORM models
"""

from .base import Base, TimestampMixin

# Core schema models
from .tenant import Tenant
from .user import User
from .role import Role
from .refresh_token import RefreshToken
from .token_blacklist import TokenBlacklist
from .password_reset_token import PasswordResetToken
from .user_access_control import UserAccessControl
from .platform_config import PlatformConfig
from .audit_log import AuditLog

# Tenant schema models (schema set dynamically)
from .department import Department
from .tenant_role import TenantRole
from .tenant_users import TenantUser
from .resident import Resident
# from .tenant_users import TenantUser
from .rotation import Rotation
from .block import Block
from .assignment import Assignment
from .rule import Rule
from .violation import Violation
from .preference import Preference
from .schedule_run import ScheduleRun
from .report import Report
from .cohort_rotation_sequence import CohortRotationSequence
from .scheduler_document import SchedulerDocument

# Note: ChiefResident and AuthIdentity models have been removed as they are no longer
# part of the database schema. Chief resident data is now managed through tenant_users table,
# and all authentication is handled through core.mst_users table.

__all__ = [
    "Base",
    "TimestampMixin",
    # Core schema
    "Tenant",
    "User",
    "Role",
    "RefreshToken",
    "TokenBlacklist",
    "PasswordResetToken",
    "UserAccessControl",
    "PlatformConfig",
    "AuditLog",
    # Tenant schema
    "Department",
    "TenantRole",
    "TenantUser",
    "Resident",
    "TenantUser",
    "Rotation",
    "Block",
    "Assignment",
    "Rule",
    "Violation",
    "Preference",
    "ScheduleRun",
    "Report",
    "CohortRotationSequence",
    "SchedulerDocument",
]

