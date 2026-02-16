-- =====================================================
-- MIGRATION: Add tenant_users table to all existing tenant schemas
-- =====================================================
-- Purpose: Add support for multi-department users per tenant
-- This script creates the tenant_users table in all existing tenant schemas
-- =====================================================

DO $$
DECLARE
    v_tenant_id INTEGER;
    v_schema_name VARCHAR;
BEGIN
    -- Get all existing tenants
    FOR v_tenant_id IN SELECT id FROM core.mst_tenants WHERE status = 'ACTIVE'
    LOOP
        v_schema_name := 'tenant_' || v_tenant_id::VARCHAR;
        
        -- Check if schema exists
        IF EXISTS (SELECT 1 FROM information_schema.schemata WHERE schema_name = v_schema_name) THEN
            RAISE NOTICE 'Adding tenant_users table to schema: %', v_schema_name;
            
            -- Check if table already exists
            IF NOT EXISTS (
                SELECT 1 FROM information_schema.tables 
                WHERE table_schema = v_schema_name AND table_name = 'tenant_users'
            ) THEN
                
                    -- Create the tenant_users table (compatible with application inserts)
                    EXECUTE format('
                        CREATE TABLE %I.tenant_users (
                            id SERIAL PRIMARY KEY,
                            tenant_id INTEGER NOT NULL REFERENCES core.mst_tenants(id) ON DELETE CASCADE,
                            core_user_id INTEGER NOT NULL REFERENCES core.mst_users(id) ON DELETE CASCADE,
                            user_id INTEGER,
                            role_id INTEGER,
                            department_ids JSONB DEFAULT ''[]''::jsonb,
                            primary_department_id INTEGER REFERENCES %I.departments(id) ON DELETE SET NULL,
                            pgy_level SMALLINT,
                            cohort VARCHAR(1),
                            track VARCHAR(50),
                            status VARCHAR(20) DEFAULT ''ACTIVE'',
                            is_active BOOLEAN DEFAULT true,
                            is_deleted BOOLEAN DEFAULT false,
                            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                            created_by INTEGER REFERENCES core.mst_users(id),
                            updated_by INTEGER REFERENCES core.mst_users(id),
                            CONSTRAINT uq_tenant_user_unique UNIQUE (tenant_id, core_user_id)
                        )', v_schema_name, v_schema_name, v_schema_name);
                
                    -- Create indexes
                    EXECUTE format('CREATE INDEX idx_tenant_users_tenant ON %I.tenant_users(tenant_id)', v_schema_name);
                    EXECUTE format('CREATE INDEX idx_tenant_users_core_user ON %I.tenant_users(core_user_id)', v_schema_name);
                    EXECUTE format('CREATE INDEX idx_tenant_users_user ON %I.tenant_users(user_id)', v_schema_name);
                    EXECUTE format('CREATE INDEX idx_tenant_users_active ON %I.tenant_users(is_active)', v_schema_name);
                    EXECUTE format('CREATE INDEX idx_tenant_users_primary_dept ON %I.tenant_users(primary_department_id)', v_schema_name);
                
                RAISE NOTICE 'Successfully created tenant_users table in schema: %', v_schema_name;
            ELSE
                -- Table exists: make sure expected columns/indexes are present (non-destructive)
                RAISE NOTICE 'tenant_users table already exists in schema: % - ensuring columns', v_schema_name;
                -- Add missing columns safely
                EXECUTE format('ALTER TABLE %I.tenant_users ADD COLUMN IF NOT EXISTS core_user_id INTEGER REFERENCES core.mst_users(id)', v_schema_name);
                EXECUTE format('ALTER TABLE %I.tenant_users ADD COLUMN IF NOT EXISTS user_id INTEGER', v_schema_name);
                -- Ensure user_id is nullable (some older schemas had NOT NULL constraint)
                EXECUTE format('ALTER TABLE %I.tenant_users ALTER COLUMN IF EXISTS user_id DROP NOT NULL', v_schema_name);
                EXECUTE format('ALTER TABLE %I.tenant_users ADD COLUMN IF NOT EXISTS role_id INTEGER', v_schema_name);
                -- Remove legacy single-department column; prefer department_ids JSONB
                EXECUTE format('ALTER TABLE %I.tenant_users DROP COLUMN IF EXISTS department_id', v_schema_name);
                EXECUTE format('ALTER TABLE %I.tenant_users ADD COLUMN IF NOT EXISTS department_ids JSONB DEFAULT ''[]''::jsonb', v_schema_name);
                EXECUTE format('ALTER TABLE %I.tenant_users ADD COLUMN IF NOT EXISTS primary_department_id INTEGER REFERENCES %I.departments(id)', v_schema_name, v_schema_name);
                EXECUTE format('ALTER TABLE %I.tenant_users ADD COLUMN IF NOT EXISTS pgy_level SMALLINT', v_schema_name);
                EXECUTE format('ALTER TABLE %I.tenant_users ADD COLUMN IF NOT EXISTS cohort VARCHAR(1)', v_schema_name);
                EXECUTE format('ALTER TABLE %I.tenant_users ADD COLUMN IF NOT EXISTS track VARCHAR(50)', v_schema_name);
                EXECUTE format('ALTER TABLE %I.tenant_users ADD COLUMN IF NOT EXISTS status VARCHAR(20) DEFAULT ''ACTIVE''', v_schema_name);
                EXECUTE format('ALTER TABLE %I.tenant_users ADD COLUMN IF NOT EXISTS is_active BOOLEAN DEFAULT true', v_schema_name);
                EXECUTE format('ALTER TABLE %I.tenant_users ADD COLUMN IF NOT EXISTS is_deleted BOOLEAN DEFAULT false', v_schema_name);
                EXECUTE format('ALTER TABLE %I.tenant_users ADD COLUMN IF NOT EXISTS created_by INTEGER REFERENCES core.mst_users(id)', v_schema_name);
                EXECUTE format('ALTER TABLE %I.tenant_users ADD COLUMN IF NOT EXISTS updated_by INTEGER REFERENCES core.mst_users(id)', v_schema_name);

                -- Add indexes if missing (CREATE INDEX IF NOT EXISTS supported)
                EXECUTE format('CREATE INDEX IF NOT EXISTS idx_tenant_users_tenant ON %I.tenant_users(tenant_id)', v_schema_name);
                EXECUTE format('CREATE INDEX IF NOT EXISTS idx_tenant_users_core_user ON %I.tenant_users(core_user_id)', v_schema_name);
                EXECUTE format('CREATE INDEX IF NOT EXISTS idx_tenant_users_user ON %I.tenant_users(user_id)', v_schema_name);
                EXECUTE format('CREATE INDEX IF NOT EXISTS idx_tenant_users_active ON %I.tenant_users(is_active)', v_schema_name);
                EXECUTE format('CREATE INDEX IF NOT EXISTS idx_tenant_users_primary_dept ON %I.tenant_users(primary_department_id)', v_schema_name);
                
                RAISE NOTICE 'Ensured tenant_users columns/indexes in schema: %', v_schema_name;
            END IF;
        ELSE
            RAISE NOTICE 'Schema does not exist: %', v_schema_name;
        END IF;
    END LOOP;
    
    RAISE NOTICE 'Migration completed: tenant_users table added to all existing tenant schemas';
END $$;

-- Verify the migration
DO $$
DECLARE
    v_tenant_id INTEGER;
    v_schema_name VARCHAR;
    v_table_exists BOOLEAN;
BEGIN
    RAISE NOTICE '--- Verification Report ---';
    FOR v_tenant_id IN SELECT id FROM core.mst_tenants WHERE status = 'ACTIVE'
    LOOP
        v_schema_name := 'tenant_' || v_tenant_id::VARCHAR;
        
        v_table_exists := EXISTS (
            SELECT 1 FROM information_schema.tables 
            WHERE table_schema = v_schema_name AND table_name = 'tenant_users'
        );
        
        IF v_table_exists THEN
            RAISE NOTICE 'Tenant %: tenant_users table EXISTS ✓', v_tenant_id;
        ELSE
            RAISE NOTICE 'Tenant %: tenant_users table MISSING ✗', v_tenant_id;
        END IF;
    END LOOP;
END $$;
