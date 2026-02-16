-- =====================================================
-- DDL Script: core.cfg_platform_config
-- Platform Configuration Table
-- =====================================================

CREATE TABLE IF NOT EXISTS core.cfg_platform_config (
    id SERIAL PRIMARY KEY,
    config_key VARCHAR(100) UNIQUE NOT NULL,
    config_value TEXT,
    data_type VARCHAR(20),
    category VARCHAR(50),
    description TEXT,
    is_sensitive BOOLEAN DEFAULT false NOT NULL,
    editable BOOLEAN DEFAULT true NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL
);

-- Indexes
CREATE INDEX IF NOT EXISTS idx_platform_config_key ON core.cfg_platform_config(config_key);
CREATE INDEX IF NOT EXISTS idx_platform_config_category ON core.cfg_platform_config(category);

-- Comments
COMMENT ON TABLE core.cfg_platform_config IS 'Platform-wide configuration settings';
COMMENT ON COLUMN core.cfg_platform_config.config_key IS 'Unique configuration key';
COMMENT ON COLUMN core.cfg_platform_config.is_sensitive IS 'True if the configuration value is sensitive (should be encrypted)';
COMMENT ON COLUMN core.cfg_platform_config.editable IS 'True if the configuration can be edited via UI';

