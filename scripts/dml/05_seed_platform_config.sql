-- =====================================================
-- DML Script: Seed core.cfg_platform_config
-- Sample Platform Configuration Data
-- =====================================================

-- Note: config_value is JSONB, so values must be valid JSON
-- is_encrypted: true if the value should be encrypted (e.g., passwords, API keys)
-- is_tenant_specific: true if the config applies to a specific tenant

INSERT INTO core.cfg_platform_config (config_key, config_value, description, is_encrypted, is_tenant_specific, created_at, updated_at)
VALUES
    ('app.name', '"TQ-Montifiore"'::jsonb, 'Application display name', false, false, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
    
    ('app.version', '"1.0.0"'::jsonb, 'Application version', false, false, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
    
    ('scheduling.max_blocks_per_year', '26'::jsonb, 'Maximum number of blocks per academic year', false, false, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
    
    ('scheduling.default_algorithm', '"v2.1.0"'::jsonb, 'Default scheduling algorithm version', false, false, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
    
    ('security.password_min_length', '8'::jsonb, 'Minimum password length', false, false, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
    
    ('security.session_timeout_minutes', '30'::jsonb, 'Session timeout in minutes', false, false, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
    
    ('email.smtp_host', '"smtp.example.com"'::jsonb, 'SMTP server hostname', false, false, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
    
    ('email.smtp_port', '587'::jsonb, 'SMTP server port', false, false, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
    
    ('email.from_address', '"noreply@example.com"'::jsonb, 'Default from email address', false, false, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
    
    ('api.rate_limit_per_minute', '100'::jsonb, 'API rate limit per minute', false, false, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
ON CONFLICT (config_key) DO UPDATE SET
    config_value = EXCLUDED.config_value,
    description = EXCLUDED.description,
    is_encrypted = EXCLUDED.is_encrypted,
    is_tenant_specific = EXCLUDED.is_tenant_specific,
    updated_at = EXCLUDED.updated_at;
