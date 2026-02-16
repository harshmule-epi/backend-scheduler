-- =====================================================
-- DDL Script: core.token_blacklist
-- Token Blacklist Table
-- =====================================================

CREATE TABLE IF NOT EXISTS core.token_blacklist (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES core.mst_users(id) ON DELETE CASCADE,
    tenant_id INTEGER NOT NULL REFERENCES core.mst_tenants(id) ON DELETE CASCADE,
    token_id VARCHAR(255) UNIQUE NOT NULL,  -- JWT jti claim
    token_type VARCHAR(20) NOT NULL DEFAULT 'ACCESS',  -- ACCESS or REFRESH
    issued_at TIMESTAMP NOT NULL,
    expires_at TIMESTAMP NOT NULL,
    revoked_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL,
    revocation_reason VARCHAR(50),  -- LOGOUT, PASSWORD_CHANGED, SECURITY_INCIDENT
    ip_address VARCHAR(45),
    user_agent VARCHAR(500)
);

-- Indexes
CREATE INDEX IF NOT EXISTS idx_token_blacklist_token_id ON core.token_blacklist(token_id);
CREATE INDEX IF NOT EXISTS idx_token_blacklist_expires_at ON core.token_blacklist(expires_at);

-- Comments
COMMENT ON TABLE core.token_blacklist IS 'Stores revoked tokens until expiration';
COMMENT ON COLUMN core.token_blacklist.token_id IS 'JWT jti (JWT ID) claim - unique token identifier';
COMMENT ON COLUMN core.token_blacklist.token_type IS 'Token type: ACCESS or REFRESH';
COMMENT ON COLUMN core.token_blacklist.revocation_reason IS 'Reason for revocation: LOGOUT, PASSWORD_CHANGED, SECURITY_INCIDENT';

