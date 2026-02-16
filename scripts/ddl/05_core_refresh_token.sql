-- =====================================================
-- DDL Script: core.refresh_tokens
-- Refresh Token Tracking Table
-- =====================================================

CREATE TABLE IF NOT EXISTS core.refresh_tokens (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES core.mst_users(id) ON DELETE CASCADE,
    tenant_id INTEGER NOT NULL REFERENCES core.mst_tenants(id) ON DELETE CASCADE,
    user_type VARCHAR(50) NOT NULL,  -- USER, CHIEF_RESIDENT, RESIDENT
    token_id VARCHAR(255) UNIQUE NOT NULL,  -- JWT jti claim
    token_hash VARCHAR(255),  -- Optional: hashed token for additional security
    issued_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL,
    expires_at TIMESTAMP NOT NULL,
    last_used_at TIMESTAMP,
    use_count INTEGER DEFAULT 0 NOT NULL,
    is_active BOOLEAN DEFAULT true NOT NULL,
    revoked_at TIMESTAMP,
    revocation_reason VARCHAR(50),  -- LOGOUT, PASSWORD_CHANGED, SECURITY_INCIDENT
    device_id VARCHAR(100),
    device_name VARCHAR(200),
    ip_address VARCHAR(45),
    user_agent VARCHAR(500)
);

-- Indexes
CREATE INDEX IF NOT EXISTS idx_refresh_tokens_token_id ON core.refresh_tokens(token_id);
CREATE INDEX IF NOT EXISTS idx_refresh_tokens_user_id ON core.refresh_tokens(user_id);
CREATE INDEX IF NOT EXISTS idx_refresh_tokens_expires_at ON core.refresh_tokens(expires_at);
CREATE INDEX IF NOT EXISTS idx_refresh_tokens_is_active ON core.refresh_tokens(is_active);

-- Comments
COMMENT ON TABLE core.refresh_tokens IS 'Tracks active refresh tokens for security monitoring';
COMMENT ON COLUMN core.refresh_tokens.token_id IS 'JWT jti (JWT ID) claim - unique token identifier';
COMMENT ON COLUMN core.refresh_tokens.user_type IS 'Type of user: USER, CHIEF_RESIDENT, RESIDENT';
COMMENT ON COLUMN core.refresh_tokens.revocation_reason IS 'Reason for revocation: LOGOUT, PASSWORD_CHANGED, SECURITY_INCIDENT';

