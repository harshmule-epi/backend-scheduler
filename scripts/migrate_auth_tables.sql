-- Migration Script: Add Authentication Tables and Columns
-- Run this script to add authentication-related tables and columns
-- Date: 2025-11-19

-- =====================================================
-- 1. Add account_locked_until column to mst_users
-- =====================================================

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns 
        WHERE table_schema = 'core' 
        AND table_name = 'mst_users' 
        AND column_name = 'account_locked_until'
    ) THEN
        ALTER TABLE core.mst_users 
        ADD COLUMN account_locked_until TIMESTAMP NULL;
        
        COMMENT ON COLUMN core.mst_users.account_locked_until IS 'Account lockout timestamp - locks account after failed login attempts';
    END IF;
END $$;

-- =====================================================
-- 2. Create Token Blacklist Table
-- =====================================================

CREATE TABLE IF NOT EXISTS core.token_blacklist (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES core.mst_users(id) ON DELETE CASCADE,
    tenant_id INTEGER NOT NULL REFERENCES core.mst_tenants(id) ON DELETE CASCADE,
    token_id VARCHAR(255) UNIQUE NOT NULL,
    token_type VARCHAR(20) NOT NULL DEFAULT 'ACCESS',
    issued_at TIMESTAMP NOT NULL,
    expires_at TIMESTAMP NOT NULL,
    revoked_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    revocation_reason VARCHAR(50) NULL,
    ip_address VARCHAR(45) NULL,
    user_agent VARCHAR(500) NULL
);

-- Indexes for token_blacklist
CREATE INDEX IF NOT EXISTS idx_token_blacklist_token_id ON core.token_blacklist(token_id);
CREATE INDEX IF NOT EXISTS idx_token_blacklist_user_id ON core.token_blacklist(user_id);
CREATE INDEX IF NOT EXISTS idx_token_blacklist_tenant_id ON core.token_blacklist(tenant_id);
CREATE INDEX IF NOT EXISTS idx_token_blacklist_expires_at ON core.token_blacklist(expires_at);

COMMENT ON TABLE core.token_blacklist IS 'Stores revoked JWT tokens until expiration';
COMMENT ON COLUMN core.token_blacklist.token_id IS 'JWT token ID (jti claim)';
COMMENT ON COLUMN core.token_blacklist.token_type IS 'Token type: ACCESS or REFRESH';
COMMENT ON COLUMN core.token_blacklist.revocation_reason IS 'Reason for revocation: LOGOUT, PASSWORD_CHANGED, SECURITY_INCIDENT';

-- =====================================================
-- 3. Create Refresh Tokens Table
-- =====================================================

CREATE TABLE IF NOT EXISTS core.refresh_tokens (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES core.mst_users(id) ON DELETE CASCADE,
    tenant_id INTEGER NOT NULL REFERENCES core.mst_tenants(id) ON DELETE CASCADE,
    token_id VARCHAR(255) UNIQUE NOT NULL,
    token_hash VARCHAR(255) NULL,
    issued_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    expires_at TIMESTAMP NOT NULL,
    last_used_at TIMESTAMP NULL,
    use_count INTEGER NOT NULL DEFAULT 0,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    revoked_at TIMESTAMP NULL,
    revocation_reason VARCHAR(50) NULL,
    device_id VARCHAR(100) NULL,
    device_name VARCHAR(200) NULL,
    ip_address VARCHAR(45) NULL,
    user_agent VARCHAR(500) NULL
);

-- Indexes for refresh_tokens
CREATE INDEX IF NOT EXISTS idx_refresh_tokens_token_id ON core.refresh_tokens(token_id);
CREATE INDEX IF NOT EXISTS idx_refresh_tokens_user_id ON core.refresh_tokens(user_id);
CREATE INDEX IF NOT EXISTS idx_refresh_tokens_tenant_id ON core.refresh_tokens(tenant_id);
CREATE INDEX IF NOT EXISTS idx_refresh_tokens_expires_at ON core.refresh_tokens(expires_at);
CREATE INDEX IF NOT EXISTS idx_refresh_tokens_is_active ON core.refresh_tokens(is_active);

COMMENT ON TABLE core.refresh_tokens IS 'Tracks active refresh tokens for security monitoring';
COMMENT ON COLUMN core.refresh_tokens.token_id IS 'JWT token ID (jti claim)';
COMMENT ON COLUMN core.refresh_tokens.token_hash IS 'Optional: hashed token for additional security';
COMMENT ON COLUMN core.refresh_tokens.revocation_reason IS 'Reason for revocation: LOGOUT, PASSWORD_CHANGED, SECURITY_INCIDENT';

-- =====================================================
-- 4. Create Password Reset Tokens Table
-- =====================================================

CREATE TABLE IF NOT EXISTS core.password_reset_tokens (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES core.mst_users(id) ON DELETE CASCADE,
    tenant_id INTEGER NOT NULL REFERENCES core.mst_tenants(id) ON DELETE CASCADE,
    token_hash VARCHAR(255) UNIQUE NOT NULL,
    token_type VARCHAR(30) NOT NULL DEFAULT 'PASSWORD_RESET',
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    expires_at TIMESTAMP NOT NULL,
    used_at TIMESTAMP NULL,
    is_used BOOLEAN NOT NULL DEFAULT FALSE,
    ip_address VARCHAR(45) NULL,
    user_agent VARCHAR(500) NULL
);

-- Indexes for password_reset_tokens
CREATE INDEX IF NOT EXISTS idx_password_reset_tokens_token_hash ON core.password_reset_tokens(token_hash);
CREATE INDEX IF NOT EXISTS idx_password_reset_tokens_user_id ON core.password_reset_tokens(user_id);
CREATE INDEX IF NOT EXISTS idx_password_reset_tokens_tenant_id ON core.password_reset_tokens(tenant_id);
CREATE INDEX IF NOT EXISTS idx_password_reset_tokens_expires_at ON core.password_reset_tokens(expires_at);
CREATE INDEX IF NOT EXISTS idx_password_reset_tokens_is_used ON core.password_reset_tokens(is_used);

COMMENT ON TABLE core.password_reset_tokens IS 'Stores temporary password reset tokens';
COMMENT ON COLUMN core.password_reset_tokens.token_hash IS 'SHA-256 hash of the reset token';
COMMENT ON COLUMN core.password_reset_tokens.token_type IS 'Token type: PASSWORD_RESET or EMAIL_VERIFICATION';

-- =====================================================
-- 5. Create Cleanup Function for Expired Tokens
-- =====================================================

CREATE OR REPLACE FUNCTION core.cleanup_expired_tokens()
RETURNS TABLE(deleted_blacklist INTEGER, deleted_refresh INTEGER, deleted_reset INTEGER) AS $$
DECLARE
    blacklist_count INTEGER;
    refresh_count INTEGER;
    reset_count INTEGER;
BEGIN
    -- Clean expired blacklisted tokens
    DELETE FROM core.token_blacklist
    WHERE expires_at < CURRENT_TIMESTAMP;
    GET DIAGNOSTICS blacklist_count = ROW_COUNT;
    
    -- Clean expired refresh tokens
    DELETE FROM core.refresh_tokens
    WHERE expires_at < CURRENT_TIMESTAMP
       OR (is_active = FALSE AND revoked_at < CURRENT_TIMESTAMP - INTERVAL '7 days');
    GET DIAGNOSTICS refresh_count = ROW_COUNT;
    
    -- Clean expired or used password reset tokens
    DELETE FROM core.password_reset_tokens
    WHERE is_used = TRUE
       OR expires_at < CURRENT_TIMESTAMP;
    GET DIAGNOSTICS reset_count = ROW_COUNT;
    
    RETURN QUERY SELECT blacklist_count, refresh_count, reset_count;
END;
$$ LANGUAGE plpgsql;

COMMENT ON FUNCTION core.cleanup_expired_tokens() IS 'Cleans up expired tokens from all token tables. Run periodically (e.g., every 6 hours)';

-- =====================================================
-- Migration Complete
-- =====================================================

-- Verify tables were created
DO $$
BEGIN
    RAISE NOTICE 'Migration completed successfully!';
    RAISE NOTICE 'Tables created:';
    RAISE NOTICE '  - core.token_blacklist';
    RAISE NOTICE '  - core.refresh_tokens';
    RAISE NOTICE '  - core.password_reset_tokens';
    RAISE NOTICE 'Column added:';
    RAISE NOTICE '  - core.mst_users.account_locked_until';
    RAISE NOTICE '';
    RAISE NOTICE 'Next steps:';
    RAISE NOTICE '  1. Set up a scheduled job to run core.cleanup_expired_tokens() every 6 hours';
    RAISE NOTICE '  2. Test authentication endpoints';
END $$;

