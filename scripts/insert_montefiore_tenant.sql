-- =====================================================
-- INSERT QUERY: Add Montefiore Tenant
-- =====================================================

INSERT INTO core.mst_tenants (
    tenant_code,
    tenant_name,
    domain,
    logo_url,
    timezone,
    status,
    subscription_tier,
    max_hospitals,
    max_users,
    features,
    metadata
) VALUES (
    'MONTE',
    'Montefiore Medical Center',
    'montefiore.local',
    NULL,
    'America/New_York',
    'ACTIVE',
    'ENTERPRISE',
    10,
    500,
    '{}',
    '{}'
);

-- Verify the insert
SELECT 
    id,
    tenant_code,
    tenant_name,
    domain,
    status,
    subscription_tier,
    created_at
FROM core.mst_tenants
WHERE tenant_code = 'MONTE';

