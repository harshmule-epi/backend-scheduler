-- =====================================================
-- Migration Script: Add mst_chief_resident Table
-- =====================================================
-- This script adds the mst_chief_resident table to all existing tenant schemas.
-- It can be run safely multiple times (idempotent).
-- 
-- The table tracks chief resident assignments per department with:
-- - One active chief resident per department (enforced by unique constraint)
-- - Full audit trail (created_by, updated_by, timestamps)
-- - Soft delete support (is_deleted flag)
-- =====================================================

DO $$
DECLARE
    v_tenant_id INTEGER;
    v_schema_name TEXT;
    v_table_exists BOOLEAN;
    v_index_exists BOOLEAN;
    v_trigger_exists BOOLEAN;
BEGIN
    -- Loop through all active tenants
    FOR v_tenant_id IN
        SELECT id FROM core.mst_tenants WHERE status = 'ACTIVE'
    LOOP
        v_schema_name := 'tenant_' || v_tenant_id;
        
        -- Check if schema exists
        IF NOT EXISTS (
            SELECT 1 FROM information_schema.schemata WHERE schema_name = v_schema_name
        ) THEN
            RAISE NOTICE 'Schema % does not exist, skipping...', v_schema_name;
            CONTINUE;
        END IF;
        
        -- Check if table already exists
        SELECT EXISTS (
            SELECT 1 
            FROM information_schema.tables 
            WHERE table_schema = v_schema_name 
            AND table_name = 'mst_chief_resident'
        ) INTO v_table_exists;
        
        IF v_table_exists THEN
            RAISE NOTICE 'Table mst_chief_resident already exists in schema %, skipping...', v_schema_name;
            CONTINUE;
        END IF;
        
        RAISE NOTICE 'Creating mst_chief_resident table in schema %...', v_schema_name;
        
        -- Create the table
        EXECUTE format('
            CREATE TABLE %I.mst_chief_resident (
                id SERIAL PRIMARY KEY,
                dept_id INTEGER NOT NULL REFERENCES %I.departments(id) ON DELETE CASCADE,
                user_id INTEGER NOT NULL REFERENCES core.mst_users(id) ON DELETE CASCADE,
                assigned_from TIMESTAMP NOT NULL,
                assigned_to TIMESTAMP,
                is_active BOOLEAN NOT NULL DEFAULT true,
                assigned_by INTEGER NOT NULL REFERENCES core.mst_users(id),
                remarks TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                created_by INTEGER REFERENCES core.mst_users(id),
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_by INTEGER REFERENCES core.mst_users(id),
                is_deleted BOOLEAN DEFAULT false
            )', v_schema_name, v_schema_name);
        
        -- Create partial unique index to ensure only one active chief resident per department
        EXECUTE format('
            CREATE UNIQUE INDEX uq_active_chief_resident_per_dept 
            ON %I.mst_chief_resident(dept_id, is_active) 
            WHERE is_active = true', v_schema_name);
        
        -- Create indexes for performance
        EXECUTE format('CREATE INDEX idx_chief_resident_dept ON %I.mst_chief_resident(dept_id)', v_schema_name);
        EXECUTE format('CREATE INDEX idx_chief_resident_user ON %I.mst_chief_resident(user_id)', v_schema_name);
        EXECUTE format('CREATE INDEX idx_chief_resident_assigned_by ON %I.mst_chief_resident(assigned_by)', v_schema_name);
        EXECUTE format('CREATE INDEX idx_chief_resident_is_active ON %I.mst_chief_resident(is_active)', v_schema_name);
        EXECUTE format('CREATE INDEX idx_chief_resident_assigned_from ON %I.mst_chief_resident(assigned_from)', v_schema_name);
        EXECUTE format('CREATE INDEX idx_chief_resident_assigned_to ON %I.mst_chief_resident(assigned_to)', v_schema_name);
        EXECUTE format('CREATE INDEX idx_chief_resident_created_by ON %I.mst_chief_resident(created_by)', v_schema_name);
        EXECUTE format('CREATE INDEX idx_chief_resident_updated_by ON %I.mst_chief_resident(updated_by)', v_schema_name);
        EXECUTE format('CREATE INDEX idx_chief_resident_is_deleted ON %I.mst_chief_resident(is_deleted)', v_schema_name);
        
        -- Check if update timestamp trigger already exists
        SELECT EXISTS (
            SELECT 1 
            FROM pg_trigger 
            WHERE tgname = 'trg_mst_chief_resident_update_timestamp'
            AND tgrelid = (v_schema_name || '.mst_chief_resident')::regclass
        ) INTO v_trigger_exists;
        
        -- Create update timestamp trigger if it doesn't exist
        IF NOT v_trigger_exists THEN
            EXECUTE format('
                CREATE TRIGGER trg_mst_chief_resident_update_timestamp
                BEFORE UPDATE ON %I.mst_chief_resident
                FOR EACH ROW
                EXECUTE FUNCTION core.update_timestamp()', v_schema_name);
        END IF;
        
        -- Add table comment
        EXECUTE format('
            COMMENT ON TABLE %I.mst_chief_resident IS 
            ''Chief resident assignments per department. Enforces one active chief resident per department.''', v_schema_name);
        
        RAISE NOTICE 'Successfully created mst_chief_resident table in schema %', v_schema_name;
        
    END LOOP;
    
    RAISE NOTICE '=====================================================';
    RAISE NOTICE 'Migration completed!';
    RAISE NOTICE '=====================================================';
    
EXCEPTION WHEN OTHERS THEN
    RAISE EXCEPTION 'Error during migration: %', SQLERRM;
END $$;

-- Verify the table was created in all tenant schemas
SELECT 
    table_schema,
    table_name,
    (SELECT COUNT(*)::INTEGER 
     FROM information_schema.columns 
     WHERE table_schema = t.table_schema 
     AND table_name = t.table_name) AS column_count
FROM information_schema.tables t
WHERE table_name = 'mst_chief_resident'
  AND table_schema LIKE 'tenant_%'
ORDER BY table_schema;

