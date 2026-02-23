# Storage Layer Components

This directory contains the storage layer implementation for the Banking Transaction Monitoring Platform, implementing the three-zone architecture: Raw, Cleaned, and Curated zones.

## Components

### 1. Raw Zone Storage (`raw_zone.py`)
Immutable storage for original data files.

**Features:**
- Preserves data without modification
- Supports CSV and Parquet formats
- Timestamp and source tracking
- Date range queries

**Usage:**
```python
from src.storage.raw_zone import RawZoneStorage

raw_zone = RawZoneStorage("data/raw")
file_path = raw_zone.write_raw_data(df, "transactions", datetime.now())
data = raw_zone.read_raw_data(file_path)
files = raw_zone.list_raw_files("transactions", start_date, end_date)
```

### 2. Cleaned Zone Storage (`cleaned_zone.py`)
Storage for validated and standardized data.

**Features:**
- Parquet format for efficient storage
- Execution tracking for lineage
- Validated data only

**Usage:**
```python
from src.storage.cleaned_zone import CleanedZoneStorage

cleaned_zone = CleanedZoneStorage("data/cleaned")
file_path = cleaned_zone.write_cleaned_data(df, "transactions", "exec_001")
data = cleaned_zone.read_cleaned_data(file_path)
```

### 3. Data Warehouse (`data_warehouse.py`)
PostgreSQL-based dimensional data warehouse (Curated Zone).

**Features:**
- Star schema with fact and dimension tables
- SCD Type 1 (overwrite) and Type 2 (historical tracking) support
- Surrogate key management
- Foreign key enforcement

**Schema:**
- **Fact Table:** `fact_transactions`
- **Dimension Tables:** `dim_customer`, `dim_account`, `dim_date`, `dim_channel`
- **Metadata Tables:** `etl_execution_log`, `data_lineage`, `audit_trail`, `data_quality_violations`
- **ML Tables:** `ml_features`, `model_performance_log`, `model_drift_log`

**Usage:**
```python
from src.storage.data_warehouse import DataWarehouse

# Connect to warehouse
dw = DataWarehouse("postgresql://user:pass@localhost:5432/banking_dw")

# Upsert dimensions
dw.upsert_dimension('dim_customer', customers_df, scd_type=2)  # Type 2 for history
dw.upsert_dimension('dim_account', accounts_df, scd_type=1)    # Type 1 for overwrite

# Get surrogate keys
customer_sk = dw.get_surrogate_key('dim_customer', {'customer_id': 'CUST001'})

# Load fact transactions
dw.load_fact_transactions(transactions_df, execution_id='etl_20240115')

# Close connection
dw.close()
```

## Database Schema

### Dimension Tables

#### dim_customer (SCD Type 2)
Tracks customer information with historical changes for risk ratings.
- Primary Key: `customer_sk` (surrogate key)
- Natural Key: `customer_id`
- Tracked Attributes: `risk_rating`, `income_bracket`, `kyc_status`
- History Fields: `effective_date`, `expiration_date`, `is_current`

#### dim_account (SCD Type 1)
Tracks account information.
- Primary Key: `account_sk` (surrogate key)
- Natural Key: `account_id`
- Attributes: `account_type`, `account_status`, `opening_date`, `customer_id`

#### dim_date
Date dimension for time-based analysis.
- Primary Key: `date_sk` (YYYYMMDD format)
- Natural Key: `full_date`
- Attributes: `day_of_week`, `month`, `quarter`, `year`, `is_weekend`, `is_holiday`

#### dim_channel
Transaction channel information.
- Primary Key: `channel_sk` (surrogate key)
- Natural Key: `channel_id`
- Attributes: `channel_name`, `channel_type`

### Fact Table

#### fact_transactions
Central fact table storing transaction records.
- Primary Key: `transaction_sk`, `date_sk` (partitioned by date_sk)
- Foreign Keys: `customer_sk`, `account_sk`, `date_sk`, `channel_sk`
- Measures: `amount`
- Attributes: `merchant_category`, `location_latitude`, `location_longitude`
- Lineage: `execution_id`, `created_at`

**Partitioning:** Table is partitioned by `date_sk` for query performance.

**Indexes:**
- `idx_fact_trans_customer` on `customer_sk`
- `idx_fact_trans_date` on `date_sk`
- `idx_fact_trans_amount` on `amount`
- `idx_fact_trans_execution` on `execution_id`

## SCD Type 2 Logic

For `dim_customer`, when a tracked attribute changes:

1. **Expire Old Record:**
   - Set `is_current = FALSE`
   - Set `expiration_date = today`
   - Update `updated_at`

2. **Insert New Record:**
   - Create new record with new `customer_sk`
   - Set `is_current = TRUE`
   - Set `effective_date = today`
   - Set `expiration_date = NULL`

3. **Surrogate Key Lookup:**
   - Always returns the current record (`is_current = TRUE`)

## Setup

### 1. Start PostgreSQL
```bash
docker-compose up -d postgres
```

### 2. Initialize Schema
The schema files in `config/schema/` are automatically executed on first startup:
- `01_create_dimensions.sql` - Dimension tables
- `02_create_fact_table.sql` - Fact table
- `03_create_metadata_tables.sql` - Metadata tables
- `04_create_ml_tables.sql` - ML feature and monitoring tables

### 3. Create Partitions (Manual)
For the fact table, create partitions for date ranges:
```sql
CREATE TABLE fact_transactions_2024_q1 PARTITION OF fact_transactions
    FOR VALUES FROM (20240101) TO (20240401);
```

## Testing

Run unit tests:
```bash
pytest tests/unit/test_data_warehouse.py -v
```

Run property tests:
```bash
pytest tests/property/test_storage_properties.py -v
```

## Requirements Mapping

- **Requirement 2.3:** Curated Zone implementation with dimensional model
- **Requirement 4.1:** Star schema with fact table for transactions
- **Requirement 4.2:** Dimension tables for customers, accounts, dates, channels
- **Requirement 4.3:** Surrogate keys for all dimension records
- **Requirement 4.4:** Foreign key constraints between fact and dimension tables
- **Requirement 4.7:** SCD Type 2 logic for tracking historical changes
- **Requirement 4.8:** Historical tracking in customer risk profiles

## Notes

- All dimension upserts use database transactions for consistency
- SCD Type 2 is currently only supported for `dim_customer`
- Fact table partitioning must be set up manually for production use
- Connection pooling is handled by SQLAlchemy
- Always call `close()` to properly dispose of database connections
