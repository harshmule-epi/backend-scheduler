-- =====================================================
-- DDL Script: tenant_X.departments
-- Department Table (Tenant Schema)
-- =====================================================
-- Note: This script should be executed in the tenant schema context
-- Replace {SCHEMA} with the actual tenant schema name (e.g., tenant_1)

CREATE TABLE IF NOT EXISTS {SCHEMA}.departments (
    id SERIAL PRIMARY KEY,
    tenant_id INTEGER NOT NULL,  -- References core.mst_tenants(id) but no FK to avoid schema resolution issues
    name VARCHAR(100) NOT NULL,
    code VARCHAR(20),
    specialty VARCHAR(100),
    program_director_id INTEGER,  -- References core.mst_users(id) but no FK constraint
    configuration JSONB DEFAULT '{}' NOT NULL,
    status VARCHAR(20) DEFAULT 'ACTIVE' NOT NULL CHECK (status IN ('ACTIVE', 'INACTIVE')),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL,
    created_by INTEGER  -- References core.mst_users(id) but no FK constraint
);

-- Indexes
CREATE INDEX IF NOT EXISTS idx_departments_tenant ON {SCHEMA}.departments(tenant_id);
CREATE INDEX IF NOT EXISTS idx_departments_code ON {SCHEMA}.departments(code);
CREATE INDEX IF NOT EXISTS idx_departments_status ON {SCHEMA}.departments(status);
CREATE INDEX IF NOT EXISTS idx_departments_program_director ON {SCHEMA}.departments(program_director_id);
CREATE INDEX IF NOT EXISTS idx_departments_created_by ON {SCHEMA}.departments(created_by);

-- Unique constraint
CREATE UNIQUE INDEX IF NOT EXISTS uq_department_code ON {SCHEMA}.departments(code);

-- Comments
COMMENT ON TABLE {SCHEMA}.departments IS 'Department table for tenant schemas';
COMMENT ON COLUMN {SCHEMA}.departments.code IS 'Unique department code within tenant';
COMMENT ON COLUMN {SCHEMA}.departments.status IS 'Department status: ACTIVE, INACTIVE';

