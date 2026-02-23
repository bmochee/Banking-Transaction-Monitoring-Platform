-- Fact Table for Banking Transaction Monitoring Data Warehouse
-- Requirements: 4.1, 4.4, 4.5, 4.6

-- Fact Table: fact_transactions
-- Central fact table storing transaction records with foreign keys to dimensions
CREATE TABLE IF NOT EXISTS fact_transactions (
    transaction_sk BIGSERIAL,
    transaction_id INTEGER NOT NULL,
    customer_sk INTEGER NOT NULL,
    account_sk INTEGER NOT NULL,
    date_sk INTEGER NOT NULL,
    channel_sk INTEGER NOT NULL,
    amount NUMERIC(15, 2) NOT NULL,
    merchant_category VARCHAR(50),
    location_latitude NUMERIC(10, 7),
    location_longitude NUMERIC(10, 7),
    execution_id VARCHAR(100) NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (transaction_sk, date_sk)
) PARTITION BY RANGE (date_sk);

-- Create indexes on frequently queried columns
CREATE INDEX IF NOT EXISTS idx_fact_trans_customer ON fact_transactions(customer_sk);
CREATE INDEX IF NOT EXISTS idx_fact_trans_date ON fact_transactions(date_sk);
CREATE INDEX IF NOT EXISTS idx_fact_trans_amount ON fact_transactions(amount);
CREATE INDEX IF NOT EXISTS idx_fact_trans_execution ON fact_transactions(execution_id);

-- Note: Foreign key constraints will be added after partitions are created
-- to avoid issues with partitioned tables
