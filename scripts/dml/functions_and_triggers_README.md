# Database Functions and Triggers Documentation

This document provides a complete reference for all functions and triggers in the TQ-Montifiore database.

## Overview

The database uses PostgreSQL functions and triggers to automate common tasks such as:
- Automatic timestamp updates
- Tenant schema creation
- Default data seeding
- Token cleanup
- Row Level Security (RLS) context management

## Functions

### Core Functions

#### 1. `core.update_timestamp()`
**Type:** Trigger Function  
**Purpose:** Automatically updates the `updated_at` timestamp column when a row is updated.  
**Used By:** All tables with an `updated_at` column  
**Returns:** `TRIGGER`

```sql
CREATE OR REPLACE FUNCTION core.update_timestamp()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$;
```

#### 2. `core.get_tenant_schema_name(p_tenant_id INTEGER)`
**Type:** Immutable Function  
**Purpose:** Returns the schema name for a given tenant ID.  
**Parameters:**
- `p_tenant_id` - The tenant ID  
**Returns:** `VARCHAR` (e.g., 'tenant_1')  
**Example:** `SELECT core.get_tenant_schema_name(1);` → `'tenant_1'`

#### 3. `core.create_tenant_schema(p_tenant_id INTEGER)`
**Type:** Security Definer Function  
**Purpose:** Creates a complete tenant schema with all required tables, indexes, and triggers.  
**Parameters:**
- `p_tenant_id` - The tenant ID  
**Returns:** `VOID`  
**Usage:** `SELECT core.create_tenant_schema(1);`

This function:
- Creates the tenant schema (e.g., `tenant_1`)
- Creates all tenant-specific tables
- Creates indexes and constraints
- Creates update timestamp triggers
- Grants necessary permissions

#### 4. `core.seed_default_department_data(p_tenant_id INTEGER, p_department_id INTEGER)`
**Type:** Security Definer Function  
**Purpose:** Seeds default rules and rotations for a department.  
**Parameters:**
- `p_tenant_id` - The tenant ID
- `p_department_id` - The department ID  
**Returns:** `VOID`  
**Usage:** `SELECT core.seed_default_department_data(1, 1);`

This function calls:
- `core._seed_rules_for_department()` - Seeds 11 default rules
- `core._seed_rotations_for_department()` - Seeds 30+ default rotations

#### 5. `core._seed_rules_for_department(p_schema_name VARCHAR, p_tenant_id INTEGER, p_department_id INTEGER)`
**Type:** Internal Function (Security Definer)  
**Purpose:** Inserts default rules for a department.  
**Note:** This is an internal function called by `seed_default_department_data()`.  
**Seeds:** 11 default rules (R001-R010, E001-E003)

#### 6. `core._seed_rotations_for_department(p_schema_name VARCHAR, p_tenant_id INTEGER, p_department_id INTEGER)`
**Type:** Internal Function (Security Definer)  
**Purpose:** Inserts default rotations for a department.  
**Note:** This is an internal function called by `seed_default_department_data()`.  
**Seeds:** 30+ default rotations (ICU, Night, Clinic, Electives, etc.)

#### 7. `core.set_audit_rls_context(...)`
**Type:** Security Definer Function  
**Purpose:** Sets Row Level Security context variables for audit log access control.  
**Parameters:**
- `p_tenant_id` - Current tenant ID
- `p_department_id` - Current department ID (optional)
- `p_user_id` - Current user ID (optional)
- `p_role` - Current user role (optional)
- `p_has_audit_read` - Has audit read permission (default: false)
- `p_has_audit_write` - Has audit write permission (default: false)
- `p_is_service_token` - Is service token (default: false)  
**Returns:** `VOID`  
**Usage:** `SELECT core.set_audit_rls_context(1, 1, 1, 'TENANT_ADMIN', true, true, false);`

#### 8. `core.cleanup_expired_tokens()`
**Type:** Function  
**Purpose:** Removes expired tokens from all token tables.  
**Returns:** `TABLE(deleted_blacklist INTEGER, deleted_refresh INTEGER, deleted_reset INTEGER)`  
**Usage:** `SELECT * FROM core.cleanup_expired_tokens();`

Cleans:
- Expired blacklisted tokens
- Expired or revoked refresh tokens (older than 7 days)
- Used or expired password reset tokens

## Trigger Functions

### 1. `core.trigger_create_tenant_schema()`
**Type:** Trigger Function (Security Definer)  
**Purpose:** Automatically creates tenant schema when a new tenant is inserted.  
**Trigger:** `trg_create_tenant_schema` on `core.mst_tenants`  
**Condition:** Only executes when `status = 'ACTIVE'`  
**Event:** `AFTER INSERT`

### 2. `core.trigger_seed_department_data()`
**Type:** Trigger Function (Security Definer)  
**Purpose:** Automatically seeds default rules and rotations when a department is created.  
**Trigger:** `trg_seed_department_data` on `tenant_X.departments` (created dynamically)  
**Condition:** Only executes when `status = 'Active'`  
**Event:** `AFTER INSERT`

## Triggers

### Core Schema Triggers

#### 1. `trg_create_tenant_schema`
**Table:** `core.mst_tenants`  
**Event:** `AFTER INSERT`  
**Condition:** `WHEN (NEW.status = 'ACTIVE')`  
**Function:** `core.trigger_create_tenant_schema()`  
**Purpose:** Automatically creates tenant schema when a new active tenant is inserted.

#### 2. `trg_tenants_update_timestamp`
**Table:** `core.mst_tenants`  
**Event:** `BEFORE UPDATE`  
**Function:** `core.update_timestamp()`  
**Purpose:** Updates `updated_at` timestamp on tenant updates.

#### 3. `trg_roles_update_timestamp`
**Table:** `core.mst_roles`  
**Event:** `BEFORE UPDATE`  
**Function:** `core.update_timestamp()`  
**Purpose:** Updates `updated_at` timestamp on role updates.

#### 4. `trg_users_update_timestamp`
**Table:** `core.mst_users`  
**Event:** `BEFORE UPDATE`  
**Function:** `core.update_timestamp()`  
**Purpose:** Updates `updated_at` timestamp on user updates.

#### 5. `trg_user_access_control_update_timestamp`
**Table:** `core.txn_user_access_control`  
**Event:** `BEFORE UPDATE`  
**Function:** `core.update_timestamp()`  
**Purpose:** Updates `updated_at` timestamp on access control updates.

#### 6. `trg_platform_config_update_timestamp`
**Table:** `core.cfg_platform_config`  
**Event:** `BEFORE UPDATE`  
**Function:** `core.update_timestamp()`  
**Purpose:** Updates `updated_at` timestamp on platform config updates.

### Tenant Schema Triggers

These triggers are created dynamically for each tenant schema (tenant_1, tenant_2, etc.) by the `core.create_tenant_schema()` function.

#### 1. `trg_departments_update_timestamp`
**Table:** `tenant_X.departments`  
**Event:** `BEFORE UPDATE`  
**Function:** `core.update_timestamp()`

#### 2. `trg_mst_chief_resident_update_timestamp`
**Table:** `tenant_X.mst_chief_resident`  
**Event:** `BEFORE UPDATE`  
**Function:** `core.update_timestamp()`

#### 3. `trg_residents_update_timestamp`
**Table:** `tenant_X.residents`  
**Event:** `BEFORE UPDATE`  
**Function:** `core.update_timestamp()`

#### 4. `trg_preferences_update_timestamp`
**Table:** `tenant_X.preferences`  
**Event:** `BEFORE UPDATE`  
**Function:** `core.update_timestamp()`

#### 5. `trg_schedule_runs_update_timestamp`
**Table:** `tenant_X.schedule_runs`  
**Event:** `BEFORE UPDATE`  
**Function:** `core.update_timestamp()`

#### 6. `trg_seed_department_data` (Optional)
**Table:** `tenant_X.departments`  
**Event:** `AFTER INSERT`  
**Condition:** `WHEN (NEW.status = 'Active')`  
**Function:** `core.trigger_seed_department_data()`  
**Purpose:** Automatically seeds default rules and rotations when a department is created.

## Usage Examples

### Create a New Tenant (Schema Created Automatically)
```sql
INSERT INTO core.mst_tenants (tenant_code, tenant_name, status)
VALUES ('NEW_TENANT', 'New Tenant Name', 'ACTIVE');
-- Schema tenant_X will be created automatically via trigger
```

### Manually Create Tenant Schema
```sql
SELECT core.create_tenant_schema(1);
```

### Seed Default Department Data
```sql
SELECT core.seed_default_department_data(1, 1);
```

### Cleanup Expired Tokens
```sql
SELECT * FROM core.cleanup_expired_tokens();
-- Returns: deleted_blacklist, deleted_refresh, deleted_reset
```

### Set Audit RLS Context
```sql
SELECT core.set_audit_rls_context(
    1,              -- tenant_id
    1,              -- department_id
    1,              -- user_id
    'TENANT_ADMIN', -- role
    true,           -- has_audit_read
    true,           -- has_audit_write
    false           -- is_service_token
);
```

## Maintenance

### View All Functions
```sql
SELECT 
    n.nspname as schema,
    p.proname as function_name,
    pg_get_function_arguments(p.oid) as arguments,
    pg_get_function_result(p.oid) as return_type
FROM pg_proc p
JOIN pg_namespace n ON p.pronamespace = n.oid
WHERE n.nspname = 'core'
ORDER BY p.proname;
```

### View All Triggers
```sql
SELECT 
    n.nspname as schema,
    c.relname as table_name,
    t.tgname as trigger_name,
    pg_get_triggerdef(t.oid) as trigger_definition
FROM pg_trigger t
JOIN pg_class c ON t.tgrelid = c.oid
JOIN pg_namespace n ON c.relnamespace = n.oid
WHERE n.nspname IN ('core', 'tenant_1', 'tenant_2')
ORDER BY n.nspname, c.relname, t.tgname;
```

## Notes

1. **Security Definer Functions:** Functions marked as `SECURITY DEFINER` run with the privileges of the function owner, not the caller. Use with caution.

2. **Dynamic Trigger Creation:** Tenant schema triggers are created dynamically when the tenant schema is created. They are not visible in the main DDL scripts but are created by `core.create_tenant_schema()`.

3. **Idempotency:** All functions and triggers use `CREATE OR REPLACE` and `DROP TRIGGER IF EXISTS` to allow safe re-execution.

4. **Performance:** The `update_timestamp()` function is lightweight and has minimal performance impact.

5. **Token Cleanup:** Consider scheduling `cleanup_expired_tokens()` to run periodically (e.g., daily via cron or pg_cron).

