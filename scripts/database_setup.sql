-- ================================================================
-- TQ-Monitfore- Complete Database Schema
-- PostgreSQL 18+
-- ================================================================
-- This script creates all tables, relationships, indexes, and triggers
-- ================================================================

-- Drop existing tables if they exist (in reverse order of dependencies)
DROP TABLE IF EXISTS audit_logs CASCADE;
DROP TABLE IF EXISTS reports CASCADE;
DROP TABLE IF EXISTS violations CASCADE;
DROP TABLE IF EXISTS preferences CASCADE;
DROP TABLE IF EXISTS assignments CASCADE;
DROP TABLE IF EXISTS rules CASCADE;
DROP TABLE IF EXISTS blocks CASCADE;
DROP TABLE IF EXISTS rotations CASCADE;
DROP TABLE IF EXISTS residents CASCADE;
DROP TABLE IF EXISTS users CASCADE;
DROP TABLE IF EXISTS roles CASCADE;

-- Drop existing functions
DROP FUNCTION IF EXISTS update_updated_at_column() CASCADE;

-- ================================================================
-- SECTION 1: CREATE TRIGGER FUNCTION
-- ================================================================

CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- ================================================================
-- SECTION 2: CREATE CORE TABLES
-- ================================================================

-- Table 1: roles
-- Defines system-wide roles for RBAC (Role-Based Access Control)
CREATE TABLE roles (
    role_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name VARCHAR(50) NOT NULL UNIQUE,
    description TEXT,
    permissions JSONB,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Table 2: users
-- Stores all system users including administrators, program directors, etc.
CREATE TABLE users (
    user_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    username VARCHAR(50) NOT NULL UNIQUE,
    email VARCHAR(100) NOT NULL UNIQUE,
    password_hash VARCHAR(255),
    auth_provider VARCHAR(30) DEFAULT 'LOCAL',
    role_id UUID NOT NULL,
    status VARCHAR(20) DEFAULT 'Active' CHECK (status IN ('Active', 'Suspended', 'Deleted')),
    last_login TIMESTAMP,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_users_role FOREIGN KEY (role_id) 
        REFERENCES roles(role_id) ON DELETE RESTRICT
);

-- Table 3: residents
-- Stores all information related to residents
CREATE TABLE residents (
    resident_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    first_name VARCHAR(50) NOT NULL,
    last_name VARCHAR(50) NOT NULL,
    email VARCHAR(100) NOT NULL UNIQUE,
    pgy_level SMALLINT NOT NULL CHECK (pgy_level BETWEEN 1 AND 3),
    cohort VARCHAR(1) CHECK (cohort IN ('A', 'B', 'C', 'D')),
    track VARCHAR(50) CHECK (track IN ('Categorical', 'Preliminary')),
    status VARCHAR(20) DEFAULT 'Active' CHECK (status IN ('Active', 'Inactive')),
    preferences JSONB,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Table 4: rotations
-- Defines all possible rotations, their capacity, and rule constraints
CREATE TABLE rotations (
    rotation_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    code VARCHAR(20) NOT NULL UNIQUE,
    name VARCHAR(100) NOT NULL,
    department_id UUID,
    min_capacity SMALLINT DEFAULT 0,
    max_capacity SMALLINT,
    duration_weeks SMALLINT,
    rules JSONB,
    is_elective BOOLEAN DEFAULT FALSE,
    eligible_pgy JSONB,
    requires_weekend_coverage BOOLEAN DEFAULT FALSE,
    exclusive_rule VARCHAR(50),
    min_required SMALLINT,
    max_allowed SMALLINT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT chk_capacity CHECK (max_capacity >= min_capacity)
);

-- Table 5: blocks
-- Defines academic scheduling periods per year (Block 1–26)
CREATE TABLE blocks (
    block_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    academic_year VARCHAR(10) NOT NULL,
    block_number SMALLINT NOT NULL CHECK (block_number BETWEEN 1 AND 26),
    start_date DATE NOT NULL,
    end_date DATE NOT NULL,
    is_active BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT chk_dates CHECK (end_date > start_date),
    CONSTRAINT uq_academic_block UNIQUE (academic_year, block_number)
);

-- Table 6: assignments
-- Central table mapping residents to rotations and blocks
CREATE TABLE assignments (
    assignment_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    resident_id UUID NOT NULL,
    rotation_id UUID NOT NULL,
    block_id UUID NOT NULL,
    status VARCHAR(20) DEFAULT 'Assigned' CHECK (status IN ('Assigned', 'Confirmed', 'Validated')),
    source VARCHAR(20) DEFAULT 'Manual' CHECK (source IN ('Manual', 'Auto-generated')),
    fairness_score NUMERIC(5,2),
    validation_status VARCHAR(20) CHECK (validation_status IN ('Pass', 'Warning', 'Failed')),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_assignments_resident FOREIGN KEY (resident_id) 
        REFERENCES residents(resident_id) ON DELETE CASCADE,
    CONSTRAINT fk_assignments_rotation FOREIGN KEY (rotation_id) 
        REFERENCES rotations(rotation_id) ON DELETE CASCADE,
    CONSTRAINT fk_assignments_block FOREIGN KEY (block_id) 
        REFERENCES blocks(block_id) ON DELETE CASCADE,
    CONSTRAINT uq_resident_block UNIQUE (resident_id, block_id)
);

-- Table 7: rules
-- Stores validation and optimization rules
CREATE TABLE rules (
    rule_id SERIAL PRIMARY KEY,
    rule_code VARCHAR(10) NOT NULL UNIQUE,
    rule_type VARCHAR(10) NOT NULL CHECK (rule_type IN ('Hard', 'Soft')),
    description TEXT NOT NULL,
    severity VARCHAR(10) CHECK (severity IN ('Critical', 'Major', 'Minor')),
    parameters JSONB,
    active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Table 8: violations
-- Logs each rule violation detected during schedule validation
CREATE TABLE violations (
    violation_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    assignment_id UUID,
    rule_id INTEGER NOT NULL,
    resident_id UUID,
    block_id UUID,
    message TEXT NOT NULL,
    severity VARCHAR(10) CHECK (severity IN ('Critical', 'Major', 'Minor')),
    resolved BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_violations_assignment FOREIGN KEY (assignment_id) 
        REFERENCES assignments(assignment_id) ON DELETE CASCADE,
    CONSTRAINT fk_violations_rule FOREIGN KEY (rule_id) 
        REFERENCES rules(rule_id) ON DELETE RESTRICT,
    CONSTRAINT fk_violations_resident FOREIGN KEY (resident_id) 
        REFERENCES residents(resident_id) ON DELETE CASCADE,
    CONSTRAINT fk_violations_block FOREIGN KEY (block_id) 
        REFERENCES blocks(block_id) ON DELETE CASCADE
);

-- Table 9: preferences
-- Captures individual resident's ranked rotation choices
CREATE TABLE preferences (
    preference_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    resident_id UUID NOT NULL,
    rotation_id UUID NOT NULL,
    rank SMALLINT NOT NULL CHECK (rank > 0),
    weight NUMERIC(4,2) DEFAULT 1.00,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_preferences_resident FOREIGN KEY (resident_id) 
        REFERENCES residents(resident_id) ON DELETE CASCADE,
    CONSTRAINT fk_preferences_rotation FOREIGN KEY (rotation_id) 
        REFERENCES rotations(rotation_id) ON DELETE CASCADE,
    CONSTRAINT uq_resident_rotation_rank UNIQUE (resident_id, rotation_id)
);

-- Table 10: audit_logs
-- Tracks system and user activities for compliance
CREATE TABLE audit_logs (
    audit_log_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID,
    action_type VARCHAR(50) NOT NULL,
    description TEXT,
    ip_address VARCHAR(50),
    metadata JSONB,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_audit_logs_user FOREIGN KEY (user_id) 
        REFERENCES users(user_id) ON DELETE SET NULL
);

-- Table 11: reports
-- Tracks generated reports metadata and file links
CREATE TABLE reports (
    report_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    report_type VARCHAR(50) NOT NULL,
    file_path VARCHAR(255),
    generated_by UUID,
    generated_at TIMESTAMP,
    status VARCHAR(20) DEFAULT 'Completed' CHECK (status IN ('Completed', 'Failed', 'Processing')),
    remarks TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_reports_user FOREIGN KEY (generated_by) 
        REFERENCES users(user_id) ON DELETE SET NULL
);

-- ================================================================
-- SECTION 3: CREATE INDEXES FOR PERFORMANCE OPTIMIZATION
-- ================================================================

-- Indexes for roles table
CREATE INDEX idx_roles_name ON roles(name);

-- Indexes for users table
CREATE INDEX idx_users_email ON users(email);
CREATE INDEX idx_users_username ON users(username);
CREATE INDEX idx_users_role_id ON users(role_id);
CREATE INDEX idx_users_status ON users(status);

-- Indexes for residents table
CREATE INDEX idx_residents_email ON residents(email);
CREATE INDEX idx_residents_pgy_level ON residents(pgy_level);
CREATE INDEX idx_residents_cohort ON residents(cohort);
CREATE INDEX idx_residents_status ON residents(status);
CREATE INDEX idx_residents_name ON residents(last_name, first_name);

-- Indexes for rotations table
CREATE INDEX idx_rotations_code ON rotations(code);
CREATE INDEX idx_rotations_is_elective ON rotations(is_elective);
CREATE INDEX idx_rotations_department ON rotations(department_id);

-- Indexes for blocks table
CREATE INDEX idx_blocks_academic_year ON blocks(academic_year);
CREATE INDEX idx_blocks_is_active ON blocks(is_active);
CREATE INDEX idx_blocks_dates ON blocks(start_date, end_date);

-- Indexes for assignments table
CREATE INDEX idx_assignments_resident ON assignments(resident_id);
CREATE INDEX idx_assignments_rotation ON assignments(rotation_id);
CREATE INDEX idx_assignments_block ON assignments(block_id);
CREATE INDEX idx_assignments_status ON assignments(status);
CREATE INDEX idx_assignments_validation ON assignments(validation_status);

-- Indexes for rules table
CREATE INDEX idx_rules_code ON rules(rule_code);
CREATE INDEX idx_rules_type ON rules(rule_type);
CREATE INDEX idx_rules_active ON rules(active);
CREATE INDEX idx_rules_severity ON rules(severity);

-- Indexes for violations table
CREATE INDEX idx_violations_assignment ON violations(assignment_id);
CREATE INDEX idx_violations_rule ON violations(rule_id);
CREATE INDEX idx_violations_resident ON violations(resident_id);
CREATE INDEX idx_violations_block ON violations(block_id);
CREATE INDEX idx_violations_resolved ON violations(resolved);
CREATE INDEX idx_violations_severity ON violations(severity);

-- Indexes for preferences table
CREATE INDEX idx_preferences_resident ON preferences(resident_id);
CREATE INDEX idx_preferences_rotation ON preferences(rotation_id);
CREATE INDEX idx_preferences_rank ON preferences(rank);

-- Indexes for audit_logs table
CREATE INDEX idx_audit_logs_user ON audit_logs(user_id);
CREATE INDEX idx_audit_logs_action ON audit_logs(action_type);
CREATE INDEX idx_audit_logs_created ON audit_logs(created_at DESC);

-- Indexes for reports table
CREATE INDEX idx_reports_type ON reports(report_type);
CREATE INDEX idx_reports_generated_by ON reports(generated_by);
CREATE INDEX idx_reports_status ON reports(status);
CREATE INDEX idx_reports_generated_at ON reports(generated_at DESC);

-- ================================================================
-- SECTION 4: CREATE TRIGGERS FOR AUTOMATIC TIMESTAMP UPDATES
-- ================================================================

-- Trigger for roles table
CREATE TRIGGER update_roles_updated_at 
    BEFORE UPDATE ON roles
    FOR EACH ROW 
    EXECUTE FUNCTION update_updated_at_column();

-- Trigger for users table
CREATE TRIGGER update_users_updated_at 
    BEFORE UPDATE ON users
    FOR EACH ROW 
    EXECUTE FUNCTION update_updated_at_column();

-- Trigger for residents table
CREATE TRIGGER update_residents_updated_at 
    BEFORE UPDATE ON residents
    FOR EACH ROW 
    EXECUTE FUNCTION update_updated_at_column();

-- ================================================================
-- SECTION 5: INSERT DEFAULT/SEED DATA (OPTIONAL)
-- ================================================================

-- Insert default roles
INSERT INTO roles (name, description, permissions) VALUES
('Admin', 'System Administrator with full access', '["*"]'::jsonb),
('Program Director', 'Program Director with scheduling and reporting access', '["schedule:*", "report:*", "resident:view"]'::jsonb),
('Chief Resident', 'Chief Resident with limited scheduling access', '["schedule:view", "schedule:edit", "report:view"]'::jsonb),
('Resident', 'Resident with view-only access', '["schedule:view", "preference:edit"]'::jsonb),
('Staff', 'Administrative staff with limited access', '["report:view", "resident:view"]'::jsonb);

-- ================================================================
-- SECTION 6: VERIFICATION QUERIES
-- ================================================================

-- Verify all tables were created
DO $$
DECLARE
    table_count INTEGER;
BEGIN
    SELECT COUNT(*) INTO table_count
    FROM information_schema.tables
    WHERE table_schema = 'public'
    AND table_type = 'BASE TABLE';
    
    RAISE NOTICE 'Total tables created: %', table_count;
END $$;

-- ================================================================
-- END OF SCHEMA CREATION SCRIPT
-- ================================================================

-- Success message
DO $$
BEGIN
    RAISE NOTICE '========================================';
    RAISE NOTICE 'Database schema created successfully!';
    RAISE NOTICE '========================================';
    RAISE NOTICE 'Tables created: 11';
    RAISE NOTICE 'Indexes created: 40+';
    RAISE NOTICE 'Triggers created: 3';
    RAISE NOTICE 'Default roles inserted: 5';
    RAISE NOTICE '========================================';
END $$;