-- =====================================================
-- DDL Script: tenant_X.scheduler_documents
-- Scheduler Document Table (Tenant Schema)
-- =====================================================
-- Note: This script should be executed in the tenant schema context
-- Replace {SCHEMA} with the actual tenant schema name (e.g., tenant_1)

CREATE TABLE IF NOT EXISTS {SCHEMA}.scheduler_documents (
    id SERIAL PRIMARY KEY,
    tenant_id INTEGER NOT NULL,
    department_id INTEGER NOT NULL REFERENCES {SCHEMA}.departments(id) ON DELETE CASCADE,
    document_type VARCHAR(50) NOT NULL DEFAULT 'SCHEDULER_GUIDE' CHECK (document_type IN ('SCHEDULER_GUIDE', 'OTHER')),
    document_name VARCHAR(200) NOT NULL,
    version VARCHAR(50) NOT NULL DEFAULT '1.0',
    description TEXT,
    file_name VARCHAR(255),
    file_format VARCHAR(10) NOT NULL DEFAULT 'pdf',
    file_path VARCHAR(500),
    file_size_kb INTEGER,
    file_size_bytes BIGINT,
    base64_content TEXT,  -- Base64 encoded PDF content
    status VARCHAR(20) DEFAULT 'GENERATING' CHECK (status IN ('GENERATING', 'COMPLETED', 'FAILED')),
    generated_by INTEGER,  -- References core.mst_users(id) but no FK constraint
    generated_at TIMESTAMP,
    metadata JSONB DEFAULT '{}',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL
);

-- Indexes
CREATE INDEX IF NOT EXISTS idx_scheduler_documents_tenant ON {SCHEMA}.scheduler_documents(tenant_id);
CREATE INDEX IF NOT EXISTS idx_scheduler_documents_department ON {SCHEMA}.scheduler_documents(department_id);
CREATE INDEX IF NOT EXISTS idx_scheduler_documents_type ON {SCHEMA}.scheduler_documents(document_type);
CREATE INDEX IF NOT EXISTS idx_scheduler_documents_status ON {SCHEMA}.scheduler_documents(status);
CREATE INDEX IF NOT EXISTS idx_scheduler_documents_version ON {SCHEMA}.scheduler_documents(version);
CREATE INDEX IF NOT EXISTS idx_scheduler_documents_generated ON {SCHEMA}.scheduler_documents(generated_at);

-- Unique constraint: one document per type, version, department
CREATE UNIQUE INDEX IF NOT EXISTS uq_scheduler_documents_type_version_dept 
    ON {SCHEMA}.scheduler_documents(document_type, version, department_id) 
    WHERE status = 'COMPLETED';

-- Comments
COMMENT ON TABLE {SCHEMA}.scheduler_documents IS 'Scheduler document table for storing guide documents with versioning';
COMMENT ON COLUMN {SCHEMA}.scheduler_documents.version IS 'Document version (e.g., "1.0", "2.0", "v1.0")';
COMMENT ON COLUMN {SCHEMA}.scheduler_documents.base64_content IS 'Base64 encoded PDF content for quick access';

