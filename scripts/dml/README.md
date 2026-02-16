# DML Scripts Documentation

This directory contains Data Manipulation Language (DML) scripts for seeding sample data into all database tables.

## Structure

### Core Schema Seed Scripts
1. **01_seed_tenant.sql** - Sample tenant data
2. **02_seed_role.sql** - Sample role data
3. **03_seed_user.sql** - Sample user data
4. **04_seed_auth_identity.sql** - Sample auth identity data
5. **05_seed_platform_config.sql** - Sample platform configuration data

### Tenant Schema Seed Scripts
11. **11_seed_department.sql** - Sample department data
12. **12_seed_chief_resident.sql** - Sample chief resident data
13. **13_seed_resident.sql** - Sample resident data
14. **14_seed_rotation.sql** - Sample rotation data
15. **15_seed_block.sql** - Sample block data
16. **16_seed_schedule_run.sql** - Sample schedule run data
17. **17_seed_assignment.sql** - Sample assignment data
18. **18_seed_rule.sql** - Sample rule data
19. **19_seed_violation.sql** - Sample violation data
20. **20_seed_preference.sql** - Sample preference data
21. **21_seed_report.sql** - Sample report data

## Usage

### Execution Order
Execute scripts in the following order to maintain referential integrity:

1. Core schema scripts (in order):
   ```bash
   psql -U postgres -d database_name -f scripts/dml/01_seed_tenant.sql
   psql -U postgres -d database_name -f scripts/dml/02_seed_role.sql
   psql -U postgres -d database_name -f scripts/dml/03_seed_user.sql
   psql -U postgres -d database_name -f scripts/dml/04_seed_auth_identity.sql
   psql -U postgres -d database_name -f scripts/dml/05_seed_platform_config.sql
   ```

2. Tenant schema scripts (replace `{SCHEMA}` with actual schema name):
   ```bash
   # Set schema context
   psql -U postgres -d database_name -c "SET search_path TO tenant_1, core, public;"
   
   # Execute tenant scripts
   psql -U postgres -d database_name -f scripts/dml/11_seed_department.sql
   psql -U postgres -d database_name -f scripts/dml/12_seed_chief_resident.sql
   # ... continue with remaining tenant scripts
   ```

### Schema Replacement
For tenant schema scripts, replace `{SCHEMA}` with the actual tenant schema name:

```sql
-- Before execution, replace {SCHEMA} with tenant_1, tenant_2, etc.
-- Example: In 11_seed_department.sql, replace {SCHEMA} with tenant_1
```

Or use sed/awk to replace:
```bash
sed 's/{SCHEMA}/tenant_1/g' scripts/dml/11_seed_department.sql | psql -U postgres -d database_name
```

## Sample Data

### Tenants
- Montefiore Medical Center (MONTE)
- NYU Langone Health (NYU)
- Columbia University Medical Center (COLUMBIA)

### Users
- Platform Administrator
- Tenant Administrator (Montefiore)
- Program Director

### Departments (Montefiore)
- Internal Medicine (IM)
- Emergency Medicine (EM)
- Surgery (SURG)

### Residents (Montefiore - Internal Medicine)
- Alice Johnson (PGY-1, Cohort A)
- Bob Williams (PGY-2, Cohort B)
- Carol Brown (PGY-3, Cohort C)

### Rotations (Montefiore - Internal Medicine)
- IM-ICU (Internal Medicine ICU)
- IM-WARD (Internal Medicine Ward)
- IM-ELECTIVE (Internal Medicine Elective)

## Important Notes

1. **Password Hashes**: All password hashes in the seed scripts are examples. Replace with actual bcrypt hashes:
   ```python
   import bcrypt
   password_hash = bcrypt.hashpw('password123'.encode(), bcrypt.gensalt()).decode()
   ```

2. **Foreign Key Dependencies**: Scripts use `SELECT` subqueries to resolve foreign keys, ensuring data exists before insertion.

3. **Conflict Handling**: All scripts use `ON CONFLICT DO NOTHING` to allow safe re-execution.

4. **Conditional Execution**: Scripts check for prerequisite data using `WHERE EXISTS` clauses.

5. **Schema Context**: Tenant schema scripts must be executed in the correct schema context.

## Customization

To customize seed data:
1. Modify the INSERT statements in each script
2. Adjust foreign key references to match your data
3. Update tenant IDs, department codes, etc. as needed
4. Replace example password hashes with actual hashes

