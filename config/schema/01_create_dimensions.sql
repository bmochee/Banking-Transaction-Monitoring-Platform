-- Dimension Tables for Banking Transaction Monitoring Data Warehouse
-- Requirements: 4.2, 4.3, 4.7, 4.8

-- Dimension Table: dim_customer (SCD Type 2)
-- Tracks customer information with historical changes for risk ratings
CREATE TABLE IF NOT EXISTS dim_customer (
    customer_sk SERIAL PRIMARY KEY,
    customer_id INTEGER NOT NULL,
    full_name VARCHAR(200),
    date_of_birth DATE,
    income_bracket VARCHAR(50),
    risk_rating VARCHAR(20),
    kyc_status VARCHAR(20),
    effective_date DATE NOT NULL,
    expiration_date DATE,
    is_current BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_dim_customer_id ON dim_customer(customer_id);
CREATE INDEX IF NOT EXISTS idx_dim_customer_current ON dim_customer(customer_id, is_current);

-- Dimension Table: dim_account
-- Tracks account information
CREATE TABLE IF NOT EXISTS dim_account (
    account_sk SERIAL PRIMARY KEY,
    account_id INTEGER NOT NULL UNIQUE,
    account_type VARCHAR(50) NOT NULL,
    account_status VARCHAR(20) NOT NULL,
    opening_date DATE,
    customer_id INTEGER NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_dim_account_customer ON dim_account(customer_id);

-- Dimension Table: dim_date
-- Date dimension for time-based analysis
CREATE TABLE IF NOT EXISTS dim_date (
    date_sk INTEGER PRIMARY KEY,
    full_date DATE NOT NULL UNIQUE,
    day_of_week INTEGER NOT NULL,
    day_of_month INTEGER NOT NULL,
    day_of_year INTEGER NOT NULL,
    week_of_year INTEGER NOT NULL,
    month INTEGER NOT NULL,
    quarter INTEGER NOT NULL,
    year INTEGER NOT NULL,
    is_weekend BOOLEAN NOT NULL,
    is_holiday BOOLEAN NOT NULL
);

-- Dimension Table: dim_channel
-- Transaction channel information
CREATE TABLE IF NOT EXISTS dim_channel (
    channel_sk SERIAL PRIMARY KEY,
    channel_id VARCHAR(50) NOT NULL UNIQUE,
    channel_name VARCHAR(100) NOT NULL,
    channel_type VARCHAR(50) NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
