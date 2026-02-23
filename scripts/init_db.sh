#!/bin/bash
# PostgreSQL Database Initialization Script
# This script initializes the PostgreSQL schema for the Banking Transaction Monitoring Platform

set -e

echo "=========================================="
echo "PostgreSQL Database Initialization"
echo "=========================================="

# Database connection parameters
POSTGRES_HOST=${POSTGRES_HOST:-localhost}
POSTGRES_PORT=${POSTGRES_PORT:-5432}
POSTGRES_DB=${POSTGRES_DB:-banking_dw}
POSTGRES_USER=${POSTGRES_USER:-banking_user}
POSTGRES_PASSWORD=${POSTGRES_PASSWORD:-banking_pass}

export PGPASSWORD=$POSTGRES_PASSWORD

echo ""
echo "Waiting for PostgreSQL to be ready..."
until pg_isready -h $POSTGRES_HOST -p $POSTGRES_PORT -U $POSTGRES_USER; do
  echo "  PostgreSQL is unavailable - sleeping"
  sleep 2
done
echo "  ✓ PostgreSQL is ready!"

echo ""
echo "Initializing database schema..."

# Execute all SQL schema files in order
SCHEMA_DIR="config/schema"

if [ -d "$SCHEMA_DIR" ]; then
  echo "  Found schema directory: $SCHEMA_DIR"
  
  # Execute schema files in specific order
  SCHEMA_FILES=(
    "01_create_dimension_tables.sql"
    "02_create_fact_tables.sql"
    "03_create_metadata_tables.sql"
    "04_create_ml_tables.sql"
    "05_create_indexes.sql"
    "06_create_views.sql"
  )
  
  for file in "${SCHEMA_FILES[@]}"; do
    filepath="$SCHEMA_DIR/$file"
    if [ -f "$filepath" ]; then
      echo "  Executing: $file"
      psql -h $POSTGRES_HOST -p $POSTGRES_PORT -U $POSTGRES_USER -d $POSTGRES_DB -f "$filepath"
      echo "    ✓ $file executed successfully"
    else
      echo "    ⚠ $file not found, skipping"
    fi
  done
else
  echo "  ⚠ Schema directory not found: $SCHEMA_DIR"
  echo "  Creating tables manually..."
  
  # Fallback: Create essential tables if schema files don't exist
  psql -h $POSTGRES_HOST -p $POSTGRES_PORT -U $POSTGRES_USER -d $POSTGRES_DB <<EOF
-- Create dimension tables
CREATE TABLE IF NOT EXISTS dim_customer (
    customer_sk SERIAL PRIMARY KEY,
    customer_id VARCHAR(50) NOT NULL,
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

CREATE TABLE IF NOT EXISTS dim_account (
    account_sk SERIAL PRIMARY KEY,
    account_id VARCHAR(50) NOT NULL UNIQUE,
    account_type VARCHAR(50) NOT NULL,
    account_status VARCHAR(20) NOT NULL,
    opening_date DATE,
    customer_id VARCHAR(50) NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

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

CREATE TABLE IF NOT EXISTS dim_channel (
    channel_sk SERIAL PRIMARY KEY,
    channel_id VARCHAR(50) NOT NULL UNIQUE,
    channel_name VARCHAR(100) NOT NULL,
    channel_type VARCHAR(50) NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Create fact table
CREATE TABLE IF NOT EXISTS fact_transactions (
    transaction_sk BIGSERIAL PRIMARY KEY,
    transaction_id VARCHAR(50) NOT NULL,
    customer_sk INTEGER NOT NULL,
    account_sk INTEGER NOT NULL,
    date_sk INTEGER NOT NULL,
    channel_sk INTEGER NOT NULL,
    amount NUMERIC(15, 2) NOT NULL,
    merchant_category VARCHAR(50),
    location_latitude NUMERIC(10, 7),
    location_longitude NUMERIC(10, 7),
    execution_id VARCHAR(100) NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Create metadata tables
CREATE TABLE IF NOT EXISTS etl_execution_log (
    execution_id VARCHAR(100) PRIMARY KEY,
    pipeline_name VARCHAR(100) NOT NULL,
    start_time TIMESTAMP NOT NULL,
    end_time TIMESTAMP,
    status VARCHAR(20) NOT NULL,
    records_processed INTEGER,
    records_rejected INTEGER,
    error_message TEXT,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS data_quality_violations (
    violation_id BIGSERIAL PRIMARY KEY,
    execution_id VARCHAR(100) NOT NULL,
    rule_name VARCHAR(100) NOT NULL,
    severity VARCHAR(20) NOT NULL,
    record_identifier VARCHAR(200),
    violation_details TEXT,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS audit_trail (
    audit_id BIGSERIAL PRIMARY KEY,
    user_id VARCHAR(100) NOT NULL,
    resource_type VARCHAR(100) NOT NULL,
    resource_id VARCHAR(200),
    action VARCHAR(50) NOT NULL,
    timestamp TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    ip_address VARCHAR(45),
    details JSONB
);

-- Create indexes
CREATE INDEX IF NOT EXISTS idx_dim_customer_id ON dim_customer(customer_id);
CREATE INDEX IF NOT EXISTS idx_dim_customer_current ON dim_customer(customer_id, is_current);
CREATE INDEX IF NOT EXISTS idx_dim_account_customer ON dim_account(customer_id);
CREATE INDEX IF NOT EXISTS idx_fact_trans_customer ON fact_transactions(customer_sk);
CREATE INDEX IF NOT EXISTS idx_fact_trans_date ON fact_transactions(date_sk);
CREATE INDEX IF NOT EXISTS idx_fact_trans_execution ON fact_transactions(execution_id);
CREATE INDEX IF NOT EXISTS idx_dq_execution ON data_quality_violations(execution_id);
CREATE INDEX IF NOT EXISTS idx_audit_user ON audit_trail(user_id);
CREATE INDEX IF NOT EXISTS idx_audit_timestamp ON audit_trail(timestamp);

EOF
  echo "    ✓ Essential tables created"
fi

echo ""
echo "Verifying database schema..."
psql -h $POSTGRES_HOST -p $POSTGRES_PORT -U $POSTGRES_USER -d $POSTGRES_DB -c "\dt" | grep -E "(dim_|fact_|etl_|audit_)" && echo "  ✓ Tables created successfully" || echo "  ⚠ Some tables may be missing"

echo ""
echo "=========================================="
echo "✓ Database initialization complete!"
echo "=========================================="
echo ""
echo "Database: $POSTGRES_DB"
echo "Host: $POSTGRES_HOST:$POSTGRES_PORT"
echo "User: $POSTGRES_USER"
echo ""

unset PGPASSWORD
