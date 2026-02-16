-- =====================================================
-- SEED DATA FOR TXN_ROLES TABLE (Tenant-Specific Roles Only)
-- TQ-Montifiore Multi-Tenant Scheduling System
-- =====================================================
-- 
-- This script populates the tenant_X.txn_roles table with tenant-specific
-- role definitions for the following roles only:
--   - TENANT_ADMIN
--   - CHIEF_RESIDENT
--   - RESIDENT
--   - COORDINATOR
--   - PROGRAM_DIRECTOR
--
-- These roles link to core.mst_roles for base permissions but allow
-- tenant customization.
--
-- Usage:
--   psql -U postgres -d database_name -f 1.7.seed_txn_roles_v2.sql
--
-- Prerequisites:
--   - Tenant schema (tenant_1) must exist
--   - Tenant with id=1 must exist in core.mst_tenants
--   - Roles must exist in core.mst_roles (TENANT_ADMIN, CHIEF_RESIDENT, RESIDENT, COORDINATOR, PROGRAM_DIRECTOR)
--
-- Note: This script is idempotent and will skip existing entries.
-- =====================================================

-- Set the schema search path
SET search_path = tenant_1, core, public;

-- Reset the sequence to start from 1
-- Note: Table name is 'roles' (not 'txn_roles') as per DDL
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM information_schema.sequences WHERE sequence_schema = 'tenant_1' AND sequence_name = 'roles_id_seq') THEN
        PERFORM setval('tenant_1.roles_id_seq', 1, false);
    END IF;
END $$;

-- =====================================================
-- SEED TXN_ROLES FROM CORE.MST_ROLES
-- =====================================================

DO $$
DECLARE
    v_count INTEGER := 0;
    v_inserted_count INTEGER := 0;
    v_updated_count INTEGER := 0;
    v_role RECORD;
    v_found_roles INTEGER;
BEGIN
    RAISE NOTICE '=====================================================';
    RAISE NOTICE 'Seeding tenant-specific roles from core.mst_roles...';
    RAISE NOTICE 'Roles: TENANT_ADMIN, CHIEF_RESIDENT, RESIDENT, COORDINATOR, PROGRAM_DIRECTOR';
    RAISE NOTICE '=====================================================';
    
    -- First, check how many roles we'll be processing
        SELECT COUNT(*) INTO v_found_roles
        FROM core.mst_roles r
        WHERE r.role_code IN ('TENANT_ADMIN', 'CHIEF_RESIDENT', 'RESIDENT', 'COORDINATOR', 'PROGRAM_DIRECTOR');
    
    RAISE NOTICE 'Found % roles in core.mst_roles to seed', v_found_roles;
    
    IF v_found_roles = 0 THEN
        RAISE WARNING 'No roles found in core.mst_roles matching: TENANT_ADMIN, CHIEF_RESIDENT, RESIDENT, COORDINATOR, PROGRAM_DIRECTOR';
        RAISE NOTICE 'Available roles in core.mst_roles:';
        FOR v_role IN SELECT role_code, role_name FROM core.mst_roles WHERE tenant_id IS NULL OR tenant_id = 1 ORDER BY role_code
        LOOP
            RAISE NOTICE '  - % (%)', v_role.role_code, v_role.role_name;
        END LOOP;
    END IF;
    
    -- Create tenant-specific roles based on core.mst_roles
    -- Only seed specific tenant roles: TENANT_ADMIN, CHIEF_RESIDENT, RESIDENT, COORDINATOR, PROGRAM_DIRECTOR
    FOR v_role IN 
        SELECT 
            r.id as core_role_id,
            r.role_code,
            r.role_name,
            r.description,
            r.permissions,
            r.is_active
        FROM core.mst_roles r
        WHERE r.role_code IN ('TENANT_ADMIN', 'CHIEF_RESIDENT', 'RESIDENT', 'COORDINATOR', 'PROGRAM_DIRECTOR')
          AND r.role_code IN ('TENANT_ADMIN', 'CHIEF_RESIDENT', 'RESIDENT', 'COORDINATOR', 'PROGRAM_DIRECTOR')
        ORDER BY 
            CASE r.role_code
                WHEN 'TENANT_ADMIN' THEN 1
                WHEN 'PROGRAM_DIRECTOR' THEN 2
                WHEN 'CHIEF_RESIDENT' THEN 3
                WHEN 'COORDINATOR' THEN 4
                WHEN 'RESIDENT' THEN 5
                ELSE 6
            END
    LOOP
        -- Check if role already exists
        IF EXISTS (SELECT 1 FROM tenant_1.roles WHERE tenant_id = 1 AND role_code = v_role.role_code) THEN
            -- Update existing
            UPDATE tenant_1.roles SET
                core_role_id = v_role.core_role_id,
                role_name = v_role.role_name,
                description = v_role.description,
                permissions = COALESCE(v_role.permissions, '[]'::jsonb),
                is_active = COALESCE(v_role.is_active, true),
                updated_at = CURRENT_TIMESTAMP
            WHERE tenant_id = 1 AND role_code = v_role.role_code;
            v_updated_count := v_updated_count + 1;
            RAISE NOTICE 'Updated role: % (%)', v_role.role_code, v_role.role_name;
        ELSE
            -- Insert new
            INSERT INTO tenant_1.roles (
                tenant_id, core_role_id, role_code, role_name, description,
                permissions, is_active, created_at, updated_at
            )
            VALUES (
                1,  -- tenant_id
                v_role.core_role_id,
                v_role.role_code,
                v_role.role_name,
                v_role.description,
                COALESCE(v_role.permissions, '[]'::jsonb),
                COALESCE(v_role.is_active, true),
                CURRENT_TIMESTAMP,
                CURRENT_TIMESTAMP
            );
            v_inserted_count := v_inserted_count + 1;
            RAISE NOTICE 'Inserted role: % (%)', v_role.role_code, v_role.role_name;
        END IF;
        v_count := v_count + 1;
    END LOOP;
    
    RAISE NOTICE '=====================================================';
    RAISE NOTICE 'Seeding complete:';
    RAISE NOTICE '  Total processed: %', v_count;
    RAISE NOTICE '  Inserted: %', v_inserted_count;
    RAISE NOTICE '  Updated: %', v_updated_count;
    RAISE NOTICE '=====================================================';
END $$;

-- Update sequence to continue from the highest ID
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_schema = 'tenant_1' AND table_name = 'roles') THEN
        PERFORM setval('tenant_1.roles_id_seq', (SELECT COALESCE(MAX(id), 1) FROM tenant_1.roles), true);
    END IF;
END $$;

-- =====================================================
-- VERIFICATION
-- =====================================================

DO $$
DECLARE
    v_total_count INTEGER;
    v_by_core_role RECORD;
    v_txn_role RECORD;
BEGIN
    SELECT COUNT(*) INTO v_total_count FROM tenant_1.roles;
    
    RAISE NOTICE '';
    RAISE NOTICE '=====================================================';
    RAISE NOTICE 'TXN_ROLES SEED DATA LOADED SUCCESSFULLY!';
    RAISE NOTICE '=====================================================';
    RAISE NOTICE 'Total txn_roles: %', v_total_count;
    RAISE NOTICE '';
    RAISE NOTICE 'Txn_roles by core role:';
    
    FOR v_by_core_role IN 
        SELECT 
            r.role_code, r.role_name,
            COUNT(tr.id) as txn_role_count
        FROM core.mst_roles r
        LEFT JOIN tenant_1.roles tr ON tr.core_role_id = r.id
        WHERE r.role_code IN ('TENANT_ADMIN', 'CHIEF_RESIDENT', 'RESIDENT', 'COORDINATOR', 'PROGRAM_DIRECTOR')
        GROUP BY r.id, r.role_code, r.role_name
        ORDER BY 
            CASE r.role_code
                WHEN 'TENANT_ADMIN' THEN 1
                WHEN 'PROGRAM_DIRECTOR' THEN 2
                WHEN 'CHIEF_RESIDENT' THEN 3
                WHEN 'COORDINATOR' THEN 4
                WHEN 'RESIDENT' THEN 5
                ELSE 6
            END
    LOOP
        RAISE NOTICE '  % (%): % tenant roles', 
            v_by_core_role.role_code,
            v_by_core_role.role_name,
            v_by_core_role.txn_role_count;
    END LOOP;
    
    RAISE NOTICE '';
    RAISE NOTICE 'Sample txn_roles (first 10):';
    
    FOR v_txn_role IN 
        SELECT 
            tr.id, tr.role_code, tr.role_name, tr.core_role_id,
            r.role_code as core_role_code,
            tr.is_active
        FROM tenant_1.roles tr
        LEFT JOIN core.mst_roles r ON r.id = tr.core_role_id
        ORDER BY tr.id
        LIMIT 10
    LOOP
        RAISE NOTICE '  [%] % (%) - Core Role: % (%), Active: %', 
            v_txn_role.id,
            v_txn_role.role_code,
            v_txn_role.role_name,
            v_txn_role.core_role_id,
            v_txn_role.core_role_code,
            v_txn_role.is_active;
    END LOOP;
    
    RAISE NOTICE '';
    RAISE NOTICE 'Current sequence value: %', currval('tenant_1.roles_id_seq');
    RAISE NOTICE '=====================================================';
END $$;

