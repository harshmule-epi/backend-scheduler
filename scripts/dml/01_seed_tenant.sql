-- =====================================================
-- DML Script: Seed core.mst_tenants
-- Sample Tenant Data
-- =====================================================

-- Insert sample tenants
INSERT INTO core.mst_tenants (tenant_code, tenant_name, domain, timezone, status, subscription_tier, max_hospitals, max_users, features, metadata, created_at, updated_at)
VALUES
    ('MONTE', 'Montefiore Medical Center', 'montefiore.example.com', 'America/New_York', 'ACTIVE', 'ENTERPRISE', 10, 500, 
     '{"scheduling": true, "reporting": true, "api_access": true}'::jsonb,
     '{"industry": "Healthcare", "region": "NYC"}'::jsonb,
     CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
    
    ('NYU', 'NYU Langone Health', 'nyu.example.com', 'America/New_York', 'ACTIVE', 'PROFESSIONAL', 5, 200,
     '{"scheduling": true, "reporting": true}'::jsonb,
     '{"industry": "Healthcare", "region": "NYC"}'::jsonb,
     CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
    
    ('COLUMBIA', 'Columbia University Medical Center', 'columbia.example.com', 'America/New_York', 'ACTIVE', 'BASIC', 3, 100,
     '{"scheduling": true}'::jsonb,
     '{"industry": "Healthcare", "region": "NYC"}'::jsonb,
     CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
ON CONFLICT (tenant_code) DO NOTHING;

-- Comments
COMMENT ON TABLE core.mst_tenants IS 'Tenant registry - root level organizations with isolated schemas';

