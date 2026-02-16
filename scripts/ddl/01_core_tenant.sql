-- =====================================================
-- DDL Script: core.mst_tenants
-- Tenant Registry Table
-- =====================================================

CREATE TABLE IF NOT EXISTS core.mst_tenants (
    id SERIAL PRIMARY KEY,
    tenant_code VARCHAR(20) UNIQUE NOT NULL,
    tenant_name VARCHAR(100) NOT NULL,
    domain VARCHAR(100) UNIQUE,
    logo_url VARCHAR(255),
    timezone VARCHAR(50) DEFAULT 'America/New_York' NOT NULL,
    status VARCHAR(20) DEFAULT 'ACTIVE' NOT NULL CHECK (status IN ('ACTIVE', 'SUSPENDED', 'DELETED')),
    subscription_tier VARCHAR(30) DEFAULT 'BASIC' NOT NULL CHECK (subscription_tier IN ('BASIC', 'PROFESSIONAL', 'ENTERPRISE')),
    max_hospitals INTEGER DEFAULT 5 NOT NULL,
    max_users INTEGER DEFAULT 100 NOT NULL,
    features JSONB DEFAULT '{}' NOT NULL,
    metadata JSONB DEFAULT '{}' NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL,
    created_by INTEGER REFERENCES core.mst_users(id),
    updated_by INTEGER REFERENCES core.mst_users(id)
);

-- Indexes
CREATE INDEX IF NOT EXISTS idx_tenants_code ON core.mst_tenants(tenant_code);
CREATE INDEX IF NOT EXISTS idx_tenants_status ON core.mst_tenants(status);
CREATE INDEX IF NOT EXISTS idx_tenants_domain ON core.mst_tenants(domain);
CREATE INDEX IF NOT EXISTS idx_tenants_created_at ON core.mst_tenants(created_at);

-- Comments
COMMENT ON TABLE core.mst_tenants IS 'Tenant registry - root level organizations with isolated schemas';
COMMENT ON COLUMN core.mst_tenants.tenant_code IS 'Unique tenant identifier code';
COMMENT ON COLUMN core.mst_tenants.tenant_name IS 'Display name of the tenant';
COMMENT ON COLUMN core.mst_tenants.domain IS 'Optional domain name for tenant-specific access';
COMMENT ON COLUMN core.mst_tenants.status IS 'Tenant status: ACTIVE, SUSPENDED, DELETED';
COMMENT ON COLUMN core.mst_tenants.subscription_tier IS 'Subscription tier: BASIC, PROFESSIONAL, ENTERPRISE';

