-- ============================================================================
-- Fix: Remove foreign key constraint on password_reset_tokens.user_id
-- ============================================================================
-- This script removes the foreign key constraint that prevents chief residents
-- and residents from creating password reset tokens, since their user_id references
-- different tables (mst_chief_resident or residents) rather than mst_users.
-- Also adds user_type column to distinguish between USER, CHIEF_RESIDENT, and RESIDENT.
-- ============================================================================

DO $$
BEGIN
    -- Step 1: Drop the existing foreign key constraint on user_id
    IF EXISTS (
        SELECT 1 
        FROM information_schema.table_constraints 
        WHERE constraint_schema = 'core' 
          AND table_name = 'password_reset_tokens' 
          AND constraint_name = 'password_reset_tokens_user_id_fkey'
    ) THEN
        ALTER TABLE core.password_reset_tokens 
        DROP CONSTRAINT password_reset_tokens_user_id_fkey;
        
        RAISE NOTICE 'Dropped foreign key constraint password_reset_tokens_user_id_fkey';
    END IF;
    
    -- Step 2: Make user_id nullable
    IF EXISTS (
        SELECT 1 
        FROM information_schema.columns 
        WHERE table_schema = 'core' 
          AND table_name = 'password_reset_tokens' 
          AND column_name = 'user_id'
          AND is_nullable = 'NO'
    ) THEN
        ALTER TABLE core.password_reset_tokens 
        ALTER COLUMN user_id DROP NOT NULL;
        
        RAISE NOTICE 'Made user_id column nullable';
    END IF;
    
    -- Step 3: Add user_type column if it doesn't exist
    IF NOT EXISTS (
        SELECT 1 
        FROM information_schema.columns 
        WHERE table_schema = 'core' 
          AND table_name = 'password_reset_tokens' 
          AND column_name = 'user_type'
    ) THEN
        ALTER TABLE core.password_reset_tokens 
        ADD COLUMN user_type VARCHAR(50) NOT NULL DEFAULT 'USER';
        
        RAISE NOTICE 'Added user_type column';
    END IF;
    
    -- Step 4: Update existing records to have user_type = 'USER' (if they don't already)
    UPDATE core.password_reset_tokens 
    SET user_type = 'USER' 
    WHERE user_type IS NULL OR user_type = '';
    
    -- Step 5: Remove default from user_type (now that existing records are updated)
    ALTER TABLE core.password_reset_tokens 
    ALTER COLUMN user_type DROP DEFAULT;
    
    -- Step 6: DO NOT recreate foreign key constraint on user_id
    -- The user_id can reference different tables based on user_type:
    -- - USER: references core.mst_users(id)
    -- - CHIEF_RESIDENT: references tenant_{id}.mst_chief_resident(id)
    -- - RESIDENT: references tenant_{id}.residents(id)
    -- Therefore, we cannot enforce a foreign key constraint at the database level.
    -- Referential integrity is maintained at the application level via user_type.
    RAISE NOTICE 'Skipping foreign key constraint on user_id (multi-table reference)';
    
    -- Step 7: Add index on user_type if it doesn't exist
    IF NOT EXISTS (
        SELECT 1 
        FROM pg_indexes 
        WHERE schemaname = 'core' 
          AND tablename = 'password_reset_tokens' 
          AND indexname = 'idx_password_reset_tokens_user_type'
    ) THEN
        CREATE INDEX idx_password_reset_tokens_user_type ON core.password_reset_tokens(user_type);
        
        RAISE NOTICE 'Created index on user_type column';
    END IF;
    
    -- Step 8: Add composite index for (user_type, user_id) for efficient lookups
    IF NOT EXISTS (
        SELECT 1 
        FROM pg_indexes 
        WHERE schemaname = 'core' 
          AND tablename = 'password_reset_tokens' 
          AND indexname = 'idx_password_reset_tokens_user_type_user_id'
    ) THEN
        CREATE INDEX idx_password_reset_tokens_user_type_user_id ON core.password_reset_tokens(user_type, user_id);
        
        RAISE NOTICE 'Created composite index on (user_type, user_id)';
    END IF;
    
    RAISE NOTICE 'Fix completed successfully';
END $$;

