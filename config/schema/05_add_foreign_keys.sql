-- Add Foreign Key Constraints to Fact Table
-- Requirements: 4.4 - Enforce foreign key constraints between fact and dimension tables

-- Note: PostgreSQL 11+ supports foreign keys on partitioned tables
-- These constraints ensure referential integrity - transactions can only reference existing dimension records

-- First, check if we need to create a default partition for the fact table
-- This is necessary for foreign keys to work properly with partitioned tables
DO $$
BEGIN
    -- Create a default partition if it doesn't exist
    IF NOT EXISTS (
        SELECT 1 FROM pg_tables 
        WHERE tablename = 'fact_transactions_default'
    ) THEN
        CREATE TABLE fact_transactions_default PARTITION OF fact_transactions DEFAULT;
    END IF;
END $$;

-- Add foreign key constraint for customer dimension
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint 
        WHERE conname = 'fk_fact_trans_customer'
    ) THEN
        ALTER TABLE fact_transactions 
        ADD CONSTRAINT fk_fact_trans_customer 
        FOREIGN KEY (customer_sk) REFERENCES dim_customer(customer_sk);
    END IF;
END $$;

-- Add foreign key constraint for account dimension
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint 
        WHERE conname = 'fk_fact_trans_account'
    ) THEN
        ALTER TABLE fact_transactions 
        ADD CONSTRAINT fk_fact_trans_account 
        FOREIGN KEY (account_sk) REFERENCES dim_account(account_sk);
    END IF;
END $$;

-- Add foreign key constraint for date dimension
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint 
        WHERE conname = 'fk_fact_trans_date'
    ) THEN
        ALTER TABLE fact_transactions 
        ADD CONSTRAINT fk_fact_trans_date 
        FOREIGN KEY (date_sk) REFERENCES dim_date(date_sk);
    END IF;
END $$;

-- Add foreign key constraint for channel dimension
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint 
        WHERE conname = 'fk_fact_trans_channel'
    ) THEN
        ALTER TABLE fact_transactions 
        ADD CONSTRAINT fk_fact_trans_channel 
        FOREIGN KEY (channel_sk) REFERENCES dim_channel(channel_sk);
    END IF;
END $$;
