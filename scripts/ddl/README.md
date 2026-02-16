# DDL Scripts Documentation

This directory contains Data Definition Language (DDL) scripts for creating all database tables based on the ORM models.

## Structure

### Core Schema Tables (core.*)
These tables are in the `core` schema and are shared across all tenants:

1. **01_core_tenant.sql** - Tenant registry table
2. **02_core_role.sql** - Role and permissions table
3. **03_core_user.sql** - User registry table
4. **04_core_auth_identity.sql** - Central authentication identity table
5. **05_core_refresh_token.sql** - Refresh token tracking table
6. **06_core_token_blacklist.sql** - Token blacklist table
7. **07_core_password_reset_token.sql** - Password reset token table
8. **08_core_user_access_control.sql** - User access control table
9. **09_core_platform_config.sql** - Platform configuration table
10. **10_core_audit_log.sql** - Audit log table

### Tenant Schema Tables (tenant_X.*)
These tables are created in tenant-specific schemas (e.g., `tenant_1`, `tenant_2`):

11. **11_tenant_department.sql** - Department table
12. **12_tenant_chief_resident.sql** - Chief resident table
13. **13_tenant_resident.sql** - Resident table
14. **14_tenant_rotation.sql** - Rotation table
15. **15_tenant_block.sql** - Block table
16. **16_tenant_schedule_run.sql** - Schedule run table
17. **17_tenant_assignment.sql** - Assignment table
18. **18_tenant_rule.sql** - Rule table
19. **19_tenant_violation.sql** - Violation table
20. **20_tenant_preference.sql** - Preference table
21. **21_tenant_report.sql** - Report table

## Usage

### Core Schema Tables
Execute core schema scripts in order:
```bash
psql -U postgres -d database_name -f scripts/ddl/01_core_tenant.sql
psql -U postgres -d database_name -f scripts/ddl/02_core_role.sql
# ... continue with remaining core scripts
```

### Tenant Schema Tables
For tenant schema tables, replace `{SCHEMA}` with the actual tenant schema name (e.g., `tenant_1`):

```sql
-- Example: Create departments table in tenant_1 schema
SET search_path TO tenant_1, core, public;
-- Then execute the script with {SCHEMA} replaced
```

Or use the dynamic schema creation function:
```sql
SELECT core.create_tenant_schema(1);  -- Creates tenant_1 schema with all tables
```

## Notes

- All scripts use `CREATE TABLE IF NOT EXISTS` for idempotency
- Indexes are created with `CREATE INDEX IF NOT EXISTS`
- Foreign key constraints reference core schema tables appropriately
- Tenant schema tables use `{SCHEMA}` placeholder that must be replaced
- The `auth_identity` table uses a custom enum type `core.login_type_enum`

## Dependencies

Core schema tables should be created first, as tenant schema tables may reference them:
1. `mst_tenants` - Must be created first
2. `mst_roles` - Referenced by `mst_users`
3. `mst_users` - Referenced by many tables
4. `auth_identity` - Requires enum type creation

Tenant schema tables depend on:
- `core.mst_tenants` (for tenant_id foreign keys)
- `core.mst_users` (for created_by, updated_by references)
- Other tenant schema tables (for department_id, etc.)

