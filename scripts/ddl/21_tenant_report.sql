-- =====================================================
-- DDL Script: tenant_X.reports
-- Report Table (Tenant Schema)
-- =====================================================
-- Note: This script should be executed in the tenant schema context
-- Replace {SCHEMA} with the actual tenant schema name (e.g., tenant_1)

CREATE TABLE IF NOT EXISTS {SCHEMA}.reports (
    id SERIAL PRIMARY KEY,
    tenant_id INTEGER NOT NULL REFERENCES core.mst_tenants(id) ON DELETE CASCADE,
    department_id INTEGER NOT NULL REFERENCES {SCHEMA}.departments(id) ON DELETE CASCADE,
    schedule_run_id INTEGER REFERENCES {SCHEMA}.schedule_runs(id),
    run_id INTEGER REFERENCES {SCHEMA}.schedule_runs(id),
    report_type VARCHAR(50),
    report_name VARCHAR(200),
    file_name VARCHAR(255),
    report_format VARCHAR(20) CHECK (report_format IN ('PDF', 'EXCEL', 'CSV', 'JSON')),
    file_format VARCHAR(10),
    file_path VARCHAR(500),
    file_size_kb INTEGER,
    file_size_bytes BIGINT,
    status VARCHAR(20) DEFAULT 'PENDING' CHECK (status IN ('PENDING', 'GENERATING', 'COMPLETED', 'FAILED')),
    generated_by INTEGER,  -- References core.mst_users(id) but no FK constraint
    generated_at TIMESTAMP,
    expires_at TIMESTAMP,
    download_count INTEGER DEFAULT 0,
    parameters JSONB DEFAULT '{}',
    error_message TEXT,
    metadata JSONB DEFAULT '{}',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL
);

-- Indexes
CREATE INDEX IF NOT EXISTS idx_reports_tenant ON {SCHEMA}.reports(tenant_id);
CREATE INDEX IF NOT EXISTS idx_reports_department ON {SCHEMA}.reports(department_id);
CREATE INDEX IF NOT EXISTS idx_reports_run_id ON {SCHEMA}.reports(run_id);
CREATE INDEX IF NOT EXISTS idx_reports_type ON {SCHEMA}.reports(report_type);
CREATE INDEX IF NOT EXISTS idx_reports_status ON {SCHEMA}.reports(status);
CREATE INDEX IF NOT EXISTS idx_reports_generated ON {SCHEMA}.reports(generated_at);

-- Comments
COMMENT ON TABLE {SCHEMA}.reports IS 'Report table for tenant schemas';
COMMENT ON COLUMN {SCHEMA}.reports.status IS 'Report status: PENDING, GENERATING, COMPLETED, FAILED';
COMMENT ON COLUMN {SCHEMA}.reports.report_format IS 'Report format: PDF, EXCEL, CSV, JSON';

