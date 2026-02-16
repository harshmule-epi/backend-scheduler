-- ============================================================================
-- Add password_hash column to residents table
-- ============================================================================
-- This script adds the password_hash column to the residents table
-- for a specific tenant schema or all tenant schemas.
--
-- Usage:
-- 1. For a specific tenant: Replace 'tenant_1' with your tenant schema name
-- 2. For all tenants: Use the dynamic version at the bottom
-- ============================================================================

-- Option 1: Add to a specific tenant schema
-- Replace 'tenant_1' with your actual tenant schema name
DO $$
BEGIN
    -- Check if column already exists before adding
    IF NOT EXISTS (
        SELECT 1 
        FROM information_schema.columns 
        WHERE table_schema = 'tenant_1' 
          AND table_name = 'residents' 
          AND column_name = 'password_hash'
    ) THEN
        ALTER TABLE tenant_1.residents 
        ADD COLUMN password_hash VARCHAR(255);
        
        RAISE NOTICE 'Added password_hash column to tenant_1.residents';
    ELSE
        RAISE NOTICE 'Column password_hash already exists in tenant_1.residents';
    END IF;
END $$;

-- ============================================================================
-- Option 2: Add to ALL tenant schemas dynamically
-- ============================================================================
DO $$
DECLARE
    v_schema_name TEXT;
    v_tenant_id INTEGER;
BEGIN
    -- Loop through all active tenants
    FOR v_tenant_id IN 
        SELECT id 
        FROM core.mst_tenants 
        WHERE status = 'ACTIVE'
    LOOP
        -- Generate schema name from tenant_id (format: tenant_1, tenant_2, etc.)
        v_schema_name := 'tenant_' || v_tenant_id::TEXT;
        
        -- Check if schema exists
        IF EXISTS (
            SELECT 1 
            FROM information_schema.schemata 
            WHERE schema_name = v_schema_name
        ) THEN
            -- Check if column already exists before adding
            IF NOT EXISTS (
                SELECT 1 
                FROM information_schema.columns 
                WHERE table_schema = v_schema_name 
                  AND table_name = 'residents' 
                  AND column_name = 'password_hash'
            ) THEN
                EXECUTE format('ALTER TABLE %I.residents ADD COLUMN password_hash VARCHAR(255)', v_schema_name);
                RAISE NOTICE 'Added password_hash column to %.residents', v_schema_name;
            ELSE
                RAISE NOTICE 'Column password_hash already exists in %.residents', v_schema_name;
            END IF;
        ELSE
            RAISE NOTICE 'Schema % does not exist, skipping', v_schema_name;
        END IF;
    END LOOP;
END $$;

