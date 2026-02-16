-- ============================================================================
-- Quick Fix: Remove foreign key constraint on refresh_tokens.user_id
-- ============================================================================
-- This script removes the foreign key constraint that prevents chief residents
-- and residents from creating refresh tokens, since their user_id references
-- different tables (mst_chief_resident or residents) rather than mst_users.
-- ============================================================================

DO $$
BEGIN
    -- Drop the foreign key constraint if it exists
    IF EXISTS (
        SELECT 1 
        FROM information_schema.table_constraints 
        WHERE constraint_schema = 'core' 
          AND table_name = 'refresh_tokens' 
          AND constraint_name = 'refresh_tokens_user_id_fkey'
    ) THEN
        ALTER TABLE core.refresh_tokens 
        DROP CONSTRAINT refresh_tokens_user_id_fkey;
        
        RAISE NOTICE 'Dropped foreign key constraint refresh_tokens_user_id_fkey';
    ELSE
        RAISE NOTICE 'Foreign key constraint refresh_tokens_user_id_fkey does not exist';
    END IF;
    
    -- Ensure user_id is nullable (in case it's not already)
    IF EXISTS (
        SELECT 1 
        FROM information_schema.columns 
        WHERE table_schema = 'core' 
          AND table_name = 'refresh_tokens' 
          AND column_name = 'user_id'
          AND is_nullable = 'NO'
    ) THEN
        ALTER TABLE core.refresh_tokens 
        ALTER COLUMN user_id DROP NOT NULL;
        
        RAISE NOTICE 'Made user_id column nullable';
    ELSE
        RAISE NOTICE 'user_id column is already nullable';
    END IF;
    
    RAISE NOTICE 'Fix completed successfully';
END $$;

