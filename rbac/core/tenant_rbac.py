"""
Tenant-scoped RBAC helper

Provides permission lookup for tenant-specific roles stored in each tenant schema's `roles` table.
"""
from typing import List, Optional
from sqlalchemy.orm import Session
from sqlalchemy import text


class TenantRBAC:
    def __init__(self, db: Session):
        self.db = db

    def _tenant_schema(self, tenant_id: int) -> str:
        return f"tenant_{tenant_id}"

    def get_permissions(self, role_code: str, tenant_id: int) -> List[str]:
        """Fetch permissions for a role from the tenant's `roles` table.

        Returns an empty list if no role or permissions found.
        """
        if not tenant_id:
            return []

        schema = self._tenant_schema(tenant_id)
        try:
            # ensure tenant schema is first in search_path
            self.db.execute(text(f"SET search_path TO {schema}, core, public"))
            # permissions is JSONB in table `roles`
            sql = text(f"SELECT permissions FROM {schema}.roles WHERE role_code = :role_code AND is_active = true LIMIT 1")
            row = self.db.execute(sql, {"role_code": role_code}).first()
            if not row:
                return []

            perms = row[0]
            if not perms:
                return []

            # ensure list
            return perms if isinstance(perms, list) else []
        except Exception:
            return []

    def get_all_permissions(self, role_code: str, tenant_id: int) -> List[str]:
        # alias for compatibility
        return self.get_permissions(role_code, tenant_id)
