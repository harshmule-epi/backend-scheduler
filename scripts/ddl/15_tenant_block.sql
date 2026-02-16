-- =====================================================
-- DDL Script: tenant_X.blocks
-- Block Table (Tenant Schema)
-- =====================================================
-- Note: This script should be executed in the tenant schema context
-- Replace {SCHEMA} with the actual tenant schema name (e.g., tenant_1)

CREATE TABLE IF NOT EXISTS {SCHEMA}.blocks (
    id SERIAL PRIMARY KEY,
    tenant_id INTEGER,
    department_id INTEGER REFERENCES {SCHEMA}.departments(id) ON DELETE CASCADE,
    academic_year VARCHAR(10) NOT NULL,
    block_number SMALLINT NOT NULL CHECK (block_number BETWEEN 1 AND 26),
    start_date DATE NOT NULL,
    end_date DATE NOT NULL CHECK (end_date > start_date),
    is_active BOOLEAN DEFAULT false,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL,
    UNIQUE(academic_year, block_number)
);

-- Indexes
CREATE INDEX IF NOT EXISTS idx_blocks_tenant ON {SCHEMA}.blocks(tenant_id);
CREATE INDEX IF NOT EXISTS idx_blocks_department ON {SCHEMA}.blocks(department_id);
CREATE INDEX IF NOT EXISTS idx_blocks_academic_year ON {SCHEMA}.blocks(academic_year);
CREATE INDEX IF NOT EXISTS idx_blocks_number ON {SCHEMA}.blocks(block_number);
CREATE INDEX IF NOT EXISTS idx_blocks_active ON {SCHEMA}.blocks(is_active);
CREATE INDEX IF NOT EXISTS idx_blocks_dates ON {SCHEMA}.blocks(start_date, end_date);

-- Comments
COMMENT ON TABLE {SCHEMA}.blocks IS 'Block table for tenant schemas';
COMMENT ON COLUMN {SCHEMA}.blocks.block_number IS 'Block number (1-26)';
COMMENT ON COLUMN {SCHEMA}.blocks.academic_year IS 'Academic year (e.g., 2024-2025)';

