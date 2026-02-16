-- =====================================================
-- Migration Script: Add avatar column to mst_users table
-- =====================================================
-- This script adds the avatar column to core.mst_users table
-- to store Base64-encoded profile images.
-- =====================================================

-- Add avatar column to core.mst_users table
DO $$
BEGIN
    -- Check if column already exists
    IF NOT EXISTS (
        SELECT 1 
        FROM information_schema.columns 
        WHERE table_schema = 'core' 
        AND table_name = 'mst_users' 
        AND column_name = 'avatar'
    ) THEN
        -- Add avatar column (TEXT type to accommodate Base64-encoded images)
        ALTER TABLE core.mst_users 
        ADD COLUMN avatar TEXT;
        
        RAISE NOTICE 'Avatar column added to core.mst_users table';
    ELSE
        RAISE NOTICE 'Avatar column already exists in core.mst_users table';
    END IF;
END $$;

-- Add comment to the column
COMMENT ON COLUMN core.mst_users.avatar IS 'Base64-encoded profile image';

-- Verify the column was added
SELECT 
    column_name,
    data_type,
    is_nullable,
    column_default
FROM information_schema.columns
WHERE table_schema = 'core'
AND table_name = 'mst_users'
AND column_name = 'avatar';

