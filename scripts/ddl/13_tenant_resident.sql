-- =====================================================
-- DDL Script: tenant_X.residents
-- Resident Table (Tenant Schema)
-- =====================================================
-- Note: This script should be executed in the tenant schema context
-- Replace {SCHEMA} with the actual tenant schema name (e.g., tenant_1)

CREATE TABLE IF NOT EXISTS {SCHEMA}.residents (
    id SERIAL PRIMARY KEY,
    tenant_id INTEGER,
    department_id INTEGER REFERENCES {SCHEMA}.departments(id) ON DELETE CASCADE,
    first_name VARCHAR(50) NOT NULL,
    last_name VARCHAR(50) NOT NULL,
    email VARCHAR(100) UNIQUE NOT NULL,
    password_hash VARCHAR(255),  -- For resident authentication
    pgy_level SMALLINT NOT NULL CHECK (pgy_level BETWEEN 1 AND 7),
    cohort VARCHAR(1) CHECK (cohort IN ('A', 'B', 'C', 'D') OR cohort IS NULL),
    track VARCHAR(50),
    status VARCHAR(20) DEFAULT 'Active' NOT NULL CHECK (status IN ('Active', 'Inactive')),
    preferences JSONB,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL,
    
    -- Authentication tracking
    last_login TIMESTAMP,
    failed_login_attempts INTEGER DEFAULT 0 NOT NULL,
    account_locked_until TIMESTAMP
);

-- Indexes
CREATE INDEX IF NOT EXISTS idx_residents_tenant ON {SCHEMA}.residents(tenant_id);
CREATE INDEX IF NOT EXISTS idx_residents_department ON {SCHEMA}.residents(department_id);
CREATE INDEX IF NOT EXISTS idx_residents_email ON {SCHEMA}.residents(email);
CREATE INDEX IF NOT EXISTS idx_residents_pgy ON {SCHEMA}.residents(pgy_level);
CREATE INDEX IF NOT EXISTS idx_residents_status ON {SCHEMA}.residents(status);
CREATE INDEX IF NOT EXISTS idx_residents_name ON {SCHEMA}.residents(last_name, first_name);
CREATE INDEX IF NOT EXISTS idx_residents_cohort ON {SCHEMA}.residents(cohort);

-- Comments
COMMENT ON TABLE {SCHEMA}.residents IS 'Resident table for tenant schemas';
COMMENT ON COLUMN {SCHEMA}.residents.pgy_level IS 'Post-graduate year level (1-7)';
COMMENT ON COLUMN {SCHEMA}.residents.cohort IS 'Resident cohort: A, B, C, or D';

