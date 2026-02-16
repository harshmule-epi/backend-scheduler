-- =====================================================
-- DDL Script: core.mst_roles
-- Platform-Level Roles and Permissions Table
-- =====================================================

CREATE TABLE IF NOT EXISTS core.mst_roles (
    id SERIAL PRIMARY KEY,
    role_code VARCHAR(30) UNIQUE NOT NULL,
    role_name VARCHAR(100) NOT NULL,
    description TEXT,
    role_level VARCHAR(30) CHECK (role_level IN ('PLATFORM_ADMIN', 'TENANT_ADMIN', 'PROGRAM_DIRECTOR', 'CHIEF_RESIDENT', 'RESIDENT', 'COORDINATOR')),
    permissions JSONB DEFAULT '[]' NOT NULL,
    is_system_role BOOLEAN DEFAULT false NOT NULL,
    is_active BOOLEAN DEFAULT true NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL
);

-- Indexes
CREATE INDEX IF NOT EXISTS idx_roles_code ON core.mst_roles(role_code);
CREATE INDEX IF NOT EXISTS idx_roles_level ON core.mst_roles(role_level);
CREATE INDEX IF NOT EXISTS idx_roles_active ON core.mst_roles(is_active);

-- Comments
COMMENT ON TABLE core.mst_roles IS 'Platform-level user roles and permissions (tenant-scoped roles are in tenant_X.roles)';
COMMENT ON COLUMN core.mst_roles.role_code IS 'Unique role identifier code';
COMMENT ON COLUMN core.mst_roles.role_level IS 'Role hierarchy level';
COMMENT ON COLUMN core.mst_roles.permissions IS 'JSON array of permission strings';
COMMENT ON COLUMN core.mst_roles.is_system_role IS 'True if this is a system-defined role';

