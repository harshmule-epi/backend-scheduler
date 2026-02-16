-- =====================================================
-- SQL Script: Add Permissions for Chief Residents
-- =====================================================
-- 
-- This script provides multiple ways to add/update permissions for chief residents:
-- 1. Update permissions for a specific chief resident
-- 2. Update permissions for all chief residents in a tenant
-- 3. Update permissions for all chief residents across all tenants
--
-- IMPORTANT NOTES:
-- - Permissions must be in proper JSONB format: ["permission:action"] (NOT ["\"permission:action\""])
-- - The code automatically normalizes permissions with escaped quotes, but proper format is recommended
-- - After updating permissions, Chief Residents MUST log out and log back in to refresh JWT tokens
-- - CRUD permissions included: resident:read, resident:create, resident:update, resident:delete
--
-- Usage Examples:
--   -- For a specific chief resident (ID = 1) in tenant_1:
--   UPDATE tenant_1.mst_chief_resident 
--   SET permissions = '["permission1", "permission2"]'::jsonb 
--   WHERE id = 1;
--
--   -- For all chief residents in tenant_1:
--   UPDATE tenant_1.mst_chief_resident 
--   SET permissions = '["permission1", "permission2"]'::jsonb 
--   WHERE is_active = true AND is_deleted = false;
--
-- =====================================================

-- =====================================================
-- OPTION 1: Update permissions for a SPECIFIC chief resident
-- =====================================================
-- Replace:
--   - tenant_1 with your tenant schema (e.g., tenant_2, tenant_3)
--   - 1 with the chief resident ID
--   - The permissions array with your desired permissions

-- Example: Update chief resident with ID = 1 in tenant_1
/*
UPDATE tenant_1.mst_chief_resident 
SET permissions = '[
                    "tenant:view_own",
                    "department:view_own",
                    "user:view_department",
                    "resident:read",
                    "resident:create",
                    "resident:update",
                    "resident:delete",
                    "resident:view_all_dept",
                    "resident:view_detail",
                    "resident:update_limited",
                    "resident:view_assignment_history",
    "rotation:view_all_dept",
    "rotation:view_capacity",
    "block:view_all_dept",
    "block:view_current",
    "schedule:view_status",
    "schedule:view_published",
    "schedule:view_history",
    "validation:review_violations",
    "validation:view_reports",
    "publish:view_published",
    "override:suggest",
    "history:view_schedule",
    "assignment:view_all_dept",
    "assignment:view_by_block",
    "assignment:view_by_resident",
    "assignment:view_by_rotation",
    "assignment:search_filter",
    "assignment:request_changes",
    "rule:view",
    "violation:view_dept",
    "violation:view_conflict_reports",
    "violation:view_status",
    "violation:flag_for_review",
    "violation:add_comment",
    "preference:read",
    "preference:create",
    "preference:update",
    "preference:delete",
    "preference:view_all_aggregated",
    "preference:view_individual",
    "preference:view_stats",
    "preference:view_submission_status",
    "preference:export",
    "preference:send_reminders",
    "report:generate_basic_limited",
    "report:generate_individual_summary_basic",
    "report:view",
    "report:download",
    "audit:view_department_limited",
    "audit:view_own_activity"
]'::jsonb
WHERE id = 1 
  AND tenant_id = 1
  AND is_active = true 
  AND is_deleted = false;
*/

-- =====================================================
-- OPTION 2: Update permissions for ALL chief residents in a SPECIFIC tenant
-- =====================================================
-- Replace tenant_1 with your tenant schema

-- Example: Update all active chief residents in tenant_1
/*
UPDATE tenant_1.mst_chief_resident 
SET permissions = '[
                    "tenant:view_own",
                    "department:view_own",
                    "user:view_department",
                    "resident:read",
                    "resident:create",
                    "resident:update",
                    "resident:delete",
                    "resident:view_all_dept",
                    "resident:view_detail",
                    "resident:update_limited",
                    "resident:view_assignment_history",
    "rotation:view_all_dept",
    "rotation:view_capacity",
    "block:view_all_dept",
    "block:view_current",
    "schedule:view_status",
    "schedule:view_published",
    "schedule:view_history",
    "validation:review_violations",
    "validation:view_reports",
    "publish:view_published",
    "override:suggest",
    "history:view_schedule",
    "assignment:view_all_dept",
    "assignment:view_by_block",
    "assignment:view_by_resident",
    "assignment:view_by_rotation",
    "assignment:search_filter",
    "assignment:request_changes",
    "rule:view",
    "violation:view_dept",
    "violation:view_conflict_reports",
    "violation:view_status",
    "violation:flag_for_review",
    "violation:add_comment",
    "preference:read",
    "preference:create",
    "preference:update",
    "preference:delete",
    "preference:view_all_aggregated",
    "preference:view_individual",
    "preference:view_stats",
    "preference:view_submission_status",
    "preference:export",
    "preference:send_reminders",
    "report:generate_basic_limited",
    "report:generate_individual_summary_basic",
    "report:view",
    "report:download",
    "audit:view_department_limited",
    "audit:view_own_activity"
]'::jsonb
WHERE is_active = true 
  AND is_deleted = false;
*/

-- =====================================================
-- OPTION 3: Update permissions for ALL chief residents across ALL tenants
-- =====================================================
-- This script loops through all tenant schemas and updates permissions

DO $$
DECLARE
    v_schema_name TEXT;
    v_tenant_record RECORD;
    v_updated_count INTEGER;
BEGIN
    RAISE NOTICE '=====================================================';
    RAISE NOTICE 'Updating permissions for all chief residents...';
    RAISE NOTICE '=====================================================';
    
    -- Loop through all tenant schemas
    FOR v_tenant_record IN 
        SELECT id, tenant_code 
        FROM core.mst_tenants 
        WHERE status = 'ACTIVE'
        ORDER BY id
    LOOP
        v_schema_name := 'tenant_' || v_tenant_record.id;
        
        -- Check if schema exists
        IF EXISTS (
            SELECT 1 FROM information_schema.schemata 
            WHERE schema_name = v_schema_name
        ) THEN
            -- Check if mst_chief_resident table exists
            IF EXISTS (
                SELECT 1 FROM information_schema.tables 
                WHERE table_schema = v_schema_name 
                AND table_name = 'mst_chief_resident'
            ) THEN
                -- Update permissions for all active chief residents
                EXECUTE format('
                    UPDATE %I.mst_chief_resident 
                    SET permissions = ''[
                    "tenant:view_own",
                    "department:view_own",
                    "user:view_department",
                    "resident:read",
                    "resident:create",
                    "resident:update",
                    "resident:delete",
                    "resident:view_all_dept",
                    "resident:view_detail",
                    "resident:update_limited",
                    "resident:view_assignment_history",
                        "rotation:view_all_dept",
                        "rotation:view_capacity",
                        "block:view_all_dept",
                        "block:view_current",
                        "schedule:view_status",
                        "schedule:view_published",
                        "schedule:view_history",
                        "validation:review_violations",
                        "validation:view_reports",
                        "publish:view_published",
                        "override:suggest",
                        "history:view_schedule",
                        "assignment:view_all_dept",
                        "assignment:view_by_block",
                        "assignment:view_by_resident",
                        "assignment:view_by_rotation",
                        "assignment:search_filter",
                        "assignment:request_changes",
                        "rule:view",
                        "violation:view_dept",
                        "violation:view_conflict_reports",
                        "violation:view_status",
                        "violation:flag_for_review",
                        "violation:add_comment",
                        "preference:read",
                        "preference:create",
                        "preference:update",
                        "preference:delete",
                        "preference:view_all_aggregated",
                        "preference:view_individual",
                        "preference:view_stats",
                        "preference:view_submission_status",
                        "preference:export",
                        "preference:send_reminders",
                        "report:generate_basic_limited",
                        "report:generate_individual_summary_basic",
                        "report:view",
                        "report:download",
                        "audit:view_department_limited",
                        "audit:view_own_activity"
                    ]''::jsonb
                    WHERE is_active = true 
                      AND is_deleted = false
                ', v_schema_name);
                
                -- Get count of updated records
                EXECUTE format('SELECT COUNT(*) FROM %I.mst_chief_resident WHERE is_active = true AND is_deleted = false', v_schema_name) INTO v_updated_count;
                
                RAISE NOTICE 'Updated % chief resident(s) in schema %', v_updated_count, v_schema_name;
            ELSE
                RAISE NOTICE 'Table mst_chief_resident does not exist in schema %, skipping', v_schema_name;
            END IF;
        ELSE
            RAISE NOTICE 'Schema % does not exist, skipping', v_schema_name;
        END IF;
    END LOOP;
    
    RAISE NOTICE '=====================================================';
    RAISE NOTICE 'Update complete!';
    RAISE NOTICE '=====================================================';
END $$;

-- =====================================================
-- OPTION 4: ADD permissions to existing permissions (merge)
-- =====================================================
-- This adds new permissions to existing ones without replacing them
-- Useful when you want to grant additional permissions

-- Example: Add CRUD permissions to a chief resident
/*
UPDATE tenant_1.mst_chief_resident 
SET permissions = permissions || '["resident:read", "resident:create", "resident:update", "resident:delete"]'::jsonb
WHERE id = 1 
  AND is_active = true 
  AND is_deleted = false
  AND (
      NOT (permissions ? 'resident:read')
      OR NOT (permissions ? 'resident:create')
      OR NOT (permissions ? 'resident:update')
      OR NOT (permissions ? 'resident:delete')
  );
*/

-- Example: Add CRUD permissions to all chief residents in a tenant
/*
UPDATE tenant_1.mst_chief_resident 
SET permissions = permissions || '["resident:read", "resident:create", "resident:update", "resident:delete"]'::jsonb
WHERE is_active = true 
  AND is_deleted = false
  AND (
      NOT (permissions ? 'resident:read')
      OR NOT (permissions ? 'resident:create')
      OR NOT (permissions ? 'resident:update')
      OR NOT (permissions ? 'resident:delete')
  );
*/

-- =====================================================
-- OPTION 5: Remove specific permissions
-- =====================================================
-- Remove specific permissions from existing permissions array

-- Example: Remove specific permissions from a chief resident
/*
UPDATE tenant_1.mst_chief_resident 
SET permissions = (
    SELECT jsonb_agg(elem)
    FROM jsonb_array_elements_text(permissions) AS elem
    WHERE elem NOT IN ('"permission:to_remove1"', '"permission:to_remove2"')
)
WHERE id = 1 
  AND is_active = true 
  AND is_deleted = false;
*/

-- =====================================================
-- OPTION 6: Query current permissions
-- =====================================================
-- View current permissions for chief residents

-- Example: View permissions for a specific chief resident
/*
SELECT 
    id,
    username,
    email,
    first_name || ' ' || last_name AS full_name,
    dept_id,
    permissions,
    jsonb_array_length(permissions) AS permission_count
FROM tenant_1.mst_chief_resident
WHERE id = 1;
*/

-- Example: View permissions for all chief residents in a tenant
/*
SELECT 
    id,
    username,
    email,
    first_name || ' ' || last_name AS full_name,
    dept_id,
    permissions,
    jsonb_array_length(permissions) AS permission_count
FROM tenant_1.mst_chief_resident
WHERE is_active = true 
  AND is_deleted = false
ORDER BY id;
*/

-- =====================================================
-- COMMON PERMISSION PATTERNS
-- =====================================================
-- Below are common permission sets you might want to use:

-- Minimal permissions (view-only)
/*
'[
    "tenant:view_own",
    "department:view_own",
    "resident:read",
    "resident:view_all_dept",
    "rotation:view_all_dept",
    "block:view_all_dept",
    "schedule:view_published"
]'::jsonb
*/

-- Basic CRUD permissions (for Resident Service)
/*
'[
    "tenant:view_own",
    "department:view_own",
    "user:view_department",
    "resident:read",
    "resident:create",
    "resident:update",
    "resident:delete",
    "resident:view_all_dept",
    "resident:view_detail",
    "preference:read",
    "preference:create",
    "preference:update",
    "preference:delete",
    "report:view"
]'::jsonb
*/

-- Standard permissions (most common)
/*
'[
    "tenant:view_own",
    "department:view_own",
    "user:view_department",
    "resident:read",
    "resident:create",
    "resident:update",
    "resident:delete",
    "resident:view_all_dept",
    "resident:view_detail",
    "resident:update_limited",
    "rotation:view_all_dept",
    "block:view_all_dept",
    "schedule:view_published",
    "assignment:view_all_dept",
    "preference:read",
    "preference:view_individual",
    "report:view"
]'::jsonb
*/

-- Full permissions (all available permissions - see OPTION 3 above)
-- Use the full array from OPTION 3

-- =====================================================
-- FIX PERMISSIONS FORMAT (if permissions have escaped quotes)
-- =====================================================
-- If permissions are stored with escaped quotes like ["\"resident:create\""],
-- use this to normalize them to proper format ["resident:create"]

-- Fix format for specific chief resident:
/*
DO $$
DECLARE
    v_permissions JSONB;
    v_cleaned_permissions JSONB;
    v_permission_text TEXT;
BEGIN
    SELECT permissions INTO v_permissions
    FROM tenant_1.mst_chief_resident
    WHERE id = 1;
    
    v_cleaned_permissions := '[]'::jsonb;
    
    FOR v_permission_text IN
        SELECT jsonb_array_elements_text(v_permissions)
    LOOP
        -- Remove escaped quotes and extra quotes
        v_permission_text := REPLACE(v_permission_text, '\"', '');
        v_permission_text := REPLACE(v_permission_text, '"', '');
        v_permission_text := TRIM(v_permission_text);
        
        IF v_permission_text != '' AND NOT (v_cleaned_permissions ? v_permission_text) THEN
            v_cleaned_permissions := v_cleaned_permissions || to_jsonb(v_permission_text);
        END IF;
    END LOOP;
    
    UPDATE tenant_1.mst_chief_resident
    SET permissions = v_cleaned_permissions
    WHERE id = 1;
END $$;
*/

-- =====================================================
-- VERIFY CRUD PERMISSIONS
-- =====================================================
-- Check if chief residents have all CRUD permissions:

/*
SELECT 
    id,
    username,
    email,
    first_name || ' ' || last_name AS full_name,
    CASE WHEN permissions ? 'resident:read' THEN 'YES ✅' ELSE 'NO ❌' END AS has_read,
    CASE WHEN permissions ? 'resident:create' THEN 'YES ✅' ELSE 'NO ❌' END AS has_create,
    CASE WHEN permissions ? 'resident:update' THEN 'YES ✅' ELSE 'NO ❌' END AS has_update,
    CASE WHEN permissions ? 'resident:delete' THEN 'YES ✅' ELSE 'NO ❌' END AS has_delete,
    jsonb_array_length(permissions) AS total_permissions
FROM tenant_1.mst_chief_resident
WHERE is_active = true 
  AND is_deleted = false
ORDER BY id;
*/

