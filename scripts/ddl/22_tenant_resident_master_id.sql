-- =====================================================
-- DDL: Add resident_master_id to residents (stable identity across academic years)
-- =====================================================
-- Purpose: Support "Move Resident to Next Academic Year" (rollover) by linking
--          all year-specific resident rows for the same person to one stable ID.
-- Rules:
--   - resident_master_id is the same for the same human across all years.
--   - It is never changed after assignment.
--   - Every yearly resident record points to this ID.
--   - (tenant_id, department_id, academic_year, resident_master_id) is unique.
--
-- Execute in each tenant schema. Replace {SCHEMA} with tenant schema (e.g. tenant_1).
-- =====================================================

-- 1. Add column (nullable first for backfill)
ALTER TABLE {SCHEMA}.residents
ADD COLUMN IF NOT EXISTS resident_master_id UUID;

-- 2. Backfill: assign a new UUID to each existing row (each becomes its own "person" until rollover)
UPDATE {SCHEMA}.residents
SET resident_master_id = gen_random_uuid()
WHERE resident_master_id IS NULL;

-- 3. Make non-null after backfill (optional - uncomment when ready to enforce for new inserts)
-- ALTER TABLE {SCHEMA}.residents ALTER COLUMN resident_master_id SET NOT NULL;

-- 4. Unique constraint: one person per academic year per tenant/department
--    (allows same person to have one row per year)
ALTER TABLE {SCHEMA}.residents
DROP CONSTRAINT IF EXISTS uq_residents_tenant_dept_year_master;

ALTER TABLE {SCHEMA}.residents
ADD CONSTRAINT uq_residents_tenant_dept_year_master
UNIQUE (tenant_id, department_id, academic_year, resident_master_id);

-- 5. Index for lookups by resident_master_id (e.g. "find all years for this person")
CREATE INDEX IF NOT EXISTS idx_residents_master_id
ON {SCHEMA}.residents(resident_master_id);

-- 6. Relax email uniqueness: same email may appear in different academic years (same person)
--    Drop old unique on email if it exists (name may vary by schema)
ALTER TABLE {SCHEMA}.residents
DROP CONSTRAINT IF EXISTS residents_email_key;

ALTER TABLE {SCHEMA}.residents
DROP CONSTRAINT IF EXISTS uq_residents_email;

--    Add composite unique so email is unique per (tenant, department, academic_year)
ALTER TABLE {SCHEMA}.residents
DROP CONSTRAINT IF EXISTS uq_residents_tenant_dept_year_email;

ALTER TABLE {SCHEMA}.residents
ADD CONSTRAINT uq_residents_tenant_dept_year_email
UNIQUE (tenant_id, department_id, academic_year, email);

COMMENT ON COLUMN {SCHEMA}.residents.resident_master_id IS 'Stable identity for the same person across academic years; used for rollover linkage.';
