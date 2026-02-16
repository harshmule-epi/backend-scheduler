-- =====================================================
-- DDL Script: core.password_reset_tokens
-- Password Reset Token Table
-- =====================================================

CREATE TABLE IF NOT EXISTS core.password_reset_tokens (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES core.mst_users(id) ON DELETE CASCADE,
    tenant_id INTEGER NOT NULL REFERENCES core.mst_tenants(id) ON DELETE CASCADE,
    token_hash VARCHAR(255) UNIQUE NOT NULL,  -- SHA-256 hash of token
    token_type VARCHAR(30) DEFAULT 'PASSWORD_RESET' NOT NULL,  -- PASSWORD_RESET, EMAIL_VERIFICATION
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL,
    expires_at TIMESTAMP NOT NULL,
    used_at TIMESTAMP,
    is_used BOOLEAN DEFAULT false NOT NULL,
    ip_address VARCHAR(45),
    user_agent VARCHAR(500)
);

-- Indexes
CREATE INDEX IF NOT EXISTS idx_password_reset_tokens_token_hash ON core.password_reset_tokens(token_hash);
CREATE INDEX IF NOT EXISTS idx_password_reset_tokens_user_id ON core.password_reset_tokens(user_id);
CREATE INDEX IF NOT EXISTS idx_password_reset_tokens_expires_at ON core.password_reset_tokens(expires_at);
CREATE INDEX IF NOT EXISTS idx_password_reset_tokens_is_used ON core.password_reset_tokens(is_used);

-- Comments
COMMENT ON TABLE core.password_reset_tokens IS 'Stores temporary password reset tokens';
COMMENT ON COLUMN core.password_reset_tokens.token_hash IS 'SHA-256 hash of the reset token';
COMMENT ON COLUMN core.password_reset_tokens.token_type IS 'Token type: PASSWORD_RESET, EMAIL_VERIFICATION';

