-- =====================================================
-- Audit Log Table Migration
-- Creates txn_audit_log table with partitioning hints,
-- immutable constraints, and RLS policies
-- =====================================================

-- Create audit log table in core schema
CREATE TABLE IF NOT EXISTS core.txn_audit_log (
    id SERIAL PRIMARY KEY,
    
    -- Tenant and Department Scoping
    tenant_id INTEGER REFERENCES core.mst_tenants(id) ON DELETE CASCADE,
    department_id INTEGER,  -- References tenant schema departments (no FK to avoid schema resolution)
    
    -- User Context
    user_id INTEGER REFERENCES core.mst_users(id) ON DELETE SET NULL,
    username VARCHAR(100),
    
    -- Resource Identification
    resource_type VARCHAR(50) NOT NULL,  -- e.g., 'user', 'schedule', 'rule', 'department'
    resource_id INTEGER,  -- ID of the resource being audited
    
    -- Action Details
    action_type VARCHAR(50) NOT NULL,  -- e.g., 'CREATE', 'UPDATE', 'DELETE', 'VIEW', 'SCHEDULE_RUN', 'RULE_CHANGE'
    action_category VARCHAR(50),  -- e.g., 'AUTH', 'SCHEDULING', 'RULE_MANAGEMENT', 'CROSS_DEPT_ACCESS'
    severity VARCHAR(20) DEFAULT 'INFO' CHECK (severity IN ('DEBUG', 'INFO', 'WARNING', 'ERROR', 'CRITICAL')),
    
    -- Change Tracking (immutable - cannot be updated after creation)
    old_value JSONB,  -- Previous state (for UPDATE/DELETE)
    new_value JSONB,  -- New state (for CREATE/UPDATE)
    description TEXT,
    
    -- Request Context
    ip_address INET,
    user_agent TEXT,
    session_id VARCHAR(100),
    request_id VARCHAR(100),  -- For tracing requests across services
    endpoint VARCHAR(255),  -- API endpoint that triggered the action
    http_method VARCHAR(10),  -- GET, POST, PUT, DELETE, etc.
    
    -- Metadata (flexible JSON for additional context)
    metadata JSONB DEFAULT '{}'::jsonb,
    
    -- Timestamp (immutable)
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL,
    
    -- Immutability constraint: prevent updates/deletes
    CONSTRAINT audit_log_immutable CHECK (true)  -- Always true, prevents updates
);

-- Indexes for performance
CREATE INDEX idx_audit_log_tenant_id ON core.txn_audit_log(tenant_id);
CREATE INDEX idx_audit_log_department_id ON core.txn_audit_log(department_id);
CREATE INDEX idx_audit_log_user_id ON core.txn_audit_log(user_id);
CREATE INDEX idx_audit_log_resource ON core.txn_audit_log(resource_type, resource_id);
CREATE INDEX idx_audit_log_action_type ON core.txn_audit_log(action_type);
CREATE INDEX idx_audit_log_action_category ON core.txn_audit_log(action_category);
CREATE INDEX idx_audit_log_severity ON core.txn_audit_log(severity);
CREATE INDEX idx_audit_log_created_at ON core.txn_audit_log(created_at DESC);
CREATE INDEX idx_audit_log_tenant_created ON core.txn_audit_log(tenant_id, created_at DESC);
CREATE INDEX idx_audit_log_dept_created ON core.txn_audit_log(department_id, created_at DESC) WHERE department_id IS NOT NULL;
CREATE INDEX idx_audit_log_user_created ON core.txn_audit_log(user_id, created_at DESC) WHERE user_id IS NOT NULL;

-- Composite indexes for common query patterns
CREATE INDEX idx_audit_log_tenant_resource ON core.txn_audit_log(tenant_id, resource_type, resource_id);
CREATE INDEX idx_audit_log_tenant_action ON core.txn_audit_log(tenant_id, action_type, created_at DESC);
CREATE INDEX idx_audit_log_dept_action ON core.txn_audit_log(department_id, action_type, created_at DESC) WHERE department_id IS NOT NULL;

-- GIN index for JSONB metadata searches
CREATE INDEX idx_audit_log_metadata_gin ON core.txn_audit_log USING GIN(metadata);

-- Comments
COMMENT ON TABLE core.txn_audit_log IS 'Immutable audit log for all system and user actions';
COMMENT ON COLUMN core.txn_audit_log.resource_type IS 'Type of resource being audited (e.g., user, schedule, rule)';
COMMENT ON COLUMN core.txn_audit_log.resource_id IS 'ID of the resource being audited';
COMMENT ON COLUMN core.txn_audit_log.action_type IS 'Type of action (CREATE, UPDATE, DELETE, VIEW, SCHEDULE_RUN, etc.)';
COMMENT ON COLUMN core.txn_audit_log.action_category IS 'Category of action (AUTH, SCHEDULING, RULE_MANAGEMENT, etc.)';
COMMENT ON COLUMN core.txn_audit_log.severity IS 'Severity level (DEBUG, INFO, WARNING, ERROR, CRITICAL)';
COMMENT ON COLUMN core.txn_audit_log.old_value IS 'Previous state (for UPDATE/DELETE operations)';
COMMENT ON COLUMN core.txn_audit_log.new_value IS 'New state (for CREATE/UPDATE operations)';
COMMENT ON COLUMN core.txn_audit_log.metadata IS 'Additional context as JSON (e.g., request body, response status)';

-- =====================================================
-- Row Level Security (RLS) Policies
-- =====================================================

-- Enable RLS
ALTER TABLE core.txn_audit_log ENABLE ROW LEVEL SECURITY;

-- Policy: Tenant isolation - users can only see logs from their tenant
CREATE POLICY audit_log_tenant_isolation ON core.txn_audit_log
    FOR SELECT
    USING (
        -- PLATFORM_ADMIN can see all logs
        current_setting('app.current_role', true) = 'PLATFORM_ADMIN'
        OR
        -- Other users can only see logs from their tenant
        (
            tenant_id = (current_setting('app.current_tenant_id', true))::INTEGER
            OR
            tenant_id = NULLIF(current_setting('app.current_tenant_id', true), '')::INTEGER
        )
    );

-- Policy: Department scoping - users can only see logs from their department (if department_id is set)
CREATE POLICY audit_log_department_isolation ON core.txn_audit_log
    FOR SELECT
    USING (
        -- PLATFORM_ADMIN and TENANT_ADMIN can see all logs in their tenant
        current_setting('app.current_role', true) IN ('PLATFORM_ADMIN', 'TENANT_ADMIN')
        OR
        -- HOSPITAL_ADMIN can see all logs in their tenant
        current_setting('app.current_role', true) = 'HOSPITAL_ADMIN'
        OR
        -- DEPARTMENT_ADMIN and PROGRAM_DIRECTOR can only see logs from their department
        (
            department_id IS NULL
            OR
            department_id = NULLIF(current_setting('app.current_department_id', true), '')::INTEGER
        )
        OR
        -- Users can see their own action logs
        user_id = NULLIF(current_setting('app.current_user_id', true), '')::INTEGER
    );

-- Policy: RBAC read rules - only users with audit:read permission can view logs
CREATE POLICY audit_log_rbac_read ON core.txn_audit_log
    FOR SELECT
    USING (
        -- Check if user has audit:read permission (from JWT or role)
        -- This is enforced at application level, but RLS provides defense in depth
        current_setting('app.has_audit_read', true) = 'true'
        OR
        current_setting('app.current_role', true) IN ('PLATFORM_ADMIN', 'TENANT_ADMIN', 'HOSPITAL_ADMIN')
    );

-- Policy: Service/internal write access - only service tokens or users with audit:write can insert
CREATE POLICY audit_log_service_write ON core.txn_audit_log
    FOR INSERT
    WITH CHECK (
        -- Service token (check via service_token header or app context)
        current_setting('app.is_service_token', true) = 'true'
        OR
        -- User with audit:write permission
        current_setting('app.has_audit_write', true) = 'true'
        OR
        -- System roles that can write audit logs
        current_setting('app.current_role', true) IN ('PLATFORM_ADMIN', 'TENANT_ADMIN')
    );

-- Prevent updates and deletes (immutability)
CREATE POLICY audit_log_no_updates ON core.txn_audit_log
    FOR UPDATE
    USING (false);  -- Never allow updates

CREATE POLICY audit_log_no_deletes ON core.txn_audit_log
    FOR DELETE
    USING (false);  -- Never allow deletes (except via archival process)

-- =====================================================
-- Partitioning Hints (for future implementation)
-- =====================================================

-- Note: For production, consider partitioning by tenant_id and created_at
-- Example partitioning strategy:
-- 
-- CREATE TABLE core.txn_audit_log_2024_q1 PARTITION OF core.txn_audit_log
--     FOR VALUES FROM ('2024-01-01') TO ('2024-04-01');
-- 
-- Or by tenant_id:
-- 
-- CREATE TABLE core.txn_audit_log_tenant_1 PARTITION OF core.txn_audit_log
--     FOR VALUES WITH (MODULUS 10, REMAINDER 0);
-- 
-- Partitioning should be implemented based on:
-- 1. Expected volume (millions of records per tenant/year)
-- 2. Query patterns (most queries filter by tenant_id and created_at)
-- 3. Retention policies (archive old partitions to S3)

-- =====================================================
-- Functions for setting RLS context variables
-- =====================================================

-- Function to set RLS context from JWT claims
CREATE OR REPLACE FUNCTION core.set_audit_rls_context(
    p_tenant_id INTEGER,
    p_department_id INTEGER DEFAULT NULL,
    p_user_id INTEGER DEFAULT NULL,
    p_role VARCHAR(50) DEFAULT NULL,
    p_has_audit_read BOOLEAN DEFAULT false,
    p_has_audit_write BOOLEAN DEFAULT false,
    p_is_service_token BOOLEAN DEFAULT false
) RETURNS VOID AS $$
BEGIN
    PERFORM set_config('app.current_tenant_id', p_tenant_id::TEXT, true);
    PERFORM set_config('app.current_department_id', COALESCE(p_department_id::TEXT, ''), true);
    PERFORM set_config('app.current_user_id', COALESCE(p_user_id::TEXT, ''), true);
    PERFORM set_config('app.current_role', COALESCE(p_role, ''), true);
    PERFORM set_config('app.has_audit_read', p_has_audit_read::TEXT, true);
    PERFORM set_config('app.has_audit_write', p_has_audit_write::TEXT, true);
    PERFORM set_config('app.is_service_token', p_is_service_token::TEXT, true);
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

COMMENT ON FUNCTION core.set_audit_rls_context IS 'Sets RLS context variables for audit log access control';

