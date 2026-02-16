-- =====================================================
-- DDL Script: tenant_X.schedule_runs
-- Schedule Run Table (Tenant Schema)
-- =====================================================
-- Note: This script should be executed in the tenant schema context
-- Replace {SCHEMA} with the actual tenant schema name (e.g., tenant_1)

CREATE TABLE IF NOT EXISTS {SCHEMA}.schedule_runs (
    id SERIAL PRIMARY KEY,
    tenant_id INTEGER NOT NULL,
    department_id INTEGER NOT NULL REFERENCES {SCHEMA}.departments(id) ON DELETE CASCADE,
    academic_year VARCHAR(10) NOT NULL,
    start_block INTEGER NOT NULL,
    end_block INTEGER NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'INITIATED' CHECK (status IN ('INITIATED', 'RUNNING', 'COMPLETED', 'FAILED', 'CANCELLED', 'PUBLISHED')),
    algorithm_version VARCHAR(20) DEFAULT 'v2.1.0',
    configuration JSONB DEFAULT '{}',
    created_by INTEGER,  -- References core.mst_users(id) but no FK constraint
    execution_time_seconds FLOAT,
    fairness_score FLOAT,
    total_assignments INTEGER DEFAULT 0,
    total_violations INTEGER DEFAULT 0,
    critical_violations INTEGER DEFAULT 0,
    completed_at TIMESTAMP,
    error_message VARCHAR(500),
    published BOOLEAN DEFAULT false,
    published_at TIMESTAMP,
    published_by INTEGER,  -- References core.mst_users(id) but no FK constraint
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL
);

-- Indexes
CREATE INDEX IF NOT EXISTS idx_schedule_runs_tenant ON {SCHEMA}.schedule_runs(tenant_id);
CREATE INDEX IF NOT EXISTS idx_schedule_runs_department ON {SCHEMA}.schedule_runs(department_id);
CREATE INDEX IF NOT EXISTS idx_schedule_runs_academic_year ON {SCHEMA}.schedule_runs(academic_year);
CREATE INDEX IF NOT EXISTS idx_schedule_runs_status ON {SCHEMA}.schedule_runs(status);
CREATE INDEX IF NOT EXISTS idx_schedule_runs_created_by ON {SCHEMA}.schedule_runs(created_by);
CREATE INDEX IF NOT EXISTS idx_schedule_runs_published ON {SCHEMA}.schedule_runs(published);

-- Comments
COMMENT ON TABLE {SCHEMA}.schedule_runs IS 'Schedule run table for tenant schemas';
COMMENT ON COLUMN {SCHEMA}.schedule_runs.status IS 'Run status: INITIATED, RUNNING, COMPLETED, FAILED, CANCELLED, PUBLISHED';
COMMENT ON COLUMN {SCHEMA}.schedule_runs.published IS 'True if the schedule has been published';


-- Add new Archived Status in the DB:
-- 1. Drop existing CHECK constraint
ALTER TABLE {SCHEMA}.schedule_runs
DROP CONSTRAINT IF EXISTS schedule_runs_status_check;

-- 2. Recreate CHECK constraint with ARCHIVED added
ALTER TABLE {SCHEMA}.schedule_runs
ADD CONSTRAINT schedule_runs_status_check
CHECK (
    status IN (
        'INITIATED',
        'RUNNING',
        'COMPLETED',
        'FAILED',
        'CANCELLED',
        'PUBLISHED',
        'ARCHIVED'
    )
);