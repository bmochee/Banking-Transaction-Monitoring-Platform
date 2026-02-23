# Analytics Views Documentation

This document describes the analytics views created for the Banking Transaction Monitoring Platform.

## Overview

The analytics views provide pre-aggregated data for common analytics queries, improving query performance and simplifying data access for business analysts and reporting tools.

**Requirements:** 8.1, 8.2, 8.3, 8.5

## Views

### 1. vw_daily_transaction_volume

**Purpose:** Aggregates daily transaction volume by channel for trend analysis and reporting.

**Validates:** Property 19 - Daily transaction volume aggregation (Requirement 8.1)

**Columns:**
- `full_date` - Transaction date
- `year`, `month`, `quarter` - Date components for grouping
- `day_of_week` - Day of week (1-7)
- `is_weekend` - Boolean flag for weekend days
- `channel_id`, `channel_name`, `channel_type` - Channel information
- `transaction_count` - Number of transactions
- `total_volume` - Sum of transaction amounts
- `avg_transaction_amount` - Average transaction amount
- `min_transaction_amount` - Minimum transaction amount
- `max_transaction_amount` - Maximum transaction amount
- `stddev_transaction_amount` - Standard deviation of transaction amounts

**Example Query:**
```sql
-- Get daily transaction volume for the last 30 days by channel
SELECT 
    full_date,
    channel_name,
    transaction_count,
    total_volume,
    avg_transaction_amount
FROM vw_daily_transaction_volume
WHERE full_date >= CURRENT_DATE - INTERVAL '30 days'
ORDER BY full_date DESC, channel_name;
```

**Use Cases:**
- Daily transaction volume reporting
- Channel performance analysis
- Trend analysis over time
- Weekend vs weekday comparison
- Seasonal pattern detection

---

### 2. vw_high_risk_customers

**Purpose:** Identifies customers with high or critical risk ratings for enhanced monitoring.

**Validates:** Property 20 - High-risk customer filtering (Requirement 8.2)

**Columns:**
- `customer_sk` - Customer surrogate key
- `customer_id` - Customer natural key
- `full_name` - Customer name
- `risk_rating` - Current risk rating (high, critical)
- `income_bracket` - Customer income bracket
- `kyc_status` - KYC verification status
- `effective_date` - Date when current risk rating became effective
- `transaction_count` - Total number of transactions
- `total_transaction_volume` - Sum of all transaction amounts
- `avg_transaction_amount` - Average transaction amount
- `max_transaction_amount` - Maximum transaction amount
- `last_transaction_date` - Date of most recent transaction

**Example Query:**
```sql
-- Get high-risk customers with recent activity
SELECT 
    customer_id,
    full_name,
    risk_rating,
    transaction_count,
    total_transaction_volume,
    last_transaction_date
FROM vw_high_risk_customers
WHERE last_transaction_date >= CURRENT_DATE - INTERVAL '7 days'
ORDER BY total_transaction_volume DESC;
```

**Use Cases:**
- High-risk customer monitoring
- Compliance reporting
- Enhanced due diligence
- Risk-based customer segmentation
- Alert prioritization

---

### 3. vw_abnormal_frequency

**Purpose:** Detects customers with unusual transaction frequency patterns using statistical analysis.

**Validates:** Property 21 - Abnormal frequency detection (Requirement 8.3)

**Columns:**
- `customer_sk` - Customer surrogate key
- `customer_id` - Customer natural key
- `full_name` - Customer name
- `risk_rating` - Current risk rating
- `transaction_count_30d` - Number of transactions in last 30 days
- `active_days_30d` - Number of days with transactions in last 30 days
- `avg_daily_frequency` - Average transactions per active day
- `population_mean_frequency` - Mean frequency across all customers
- `population_stddev_frequency` - Standard deviation of frequency
- `frequency_z_score` - Number of standard deviations from mean
- `is_abnormal` - Boolean flag (TRUE if >3 standard deviations above mean)

**Statistical Method:**
The view uses z-score analysis to detect abnormal patterns:
- Calculates each customer's average daily transaction frequency
- Compares to population mean and standard deviation
- Flags customers with frequency >3 standard deviations above mean
- Requires minimum 5 transactions for statistical significance

**Example Query:**
```sql
-- Get customers with abnormal transaction frequency
SELECT 
    customer_id,
    full_name,
    risk_rating,
    transaction_count_30d,
    avg_daily_frequency,
    frequency_z_score
FROM vw_abnormal_frequency
WHERE is_abnormal = TRUE
ORDER BY frequency_z_score DESC
LIMIT 20;
```

**Use Cases:**
- Fraud detection
- Unusual activity monitoring
- Behavioral anomaly detection
- Risk scoring input
- Investigation prioritization

---

## Supporting Indexes

The following indexes are created to optimize view performance:

1. **idx_fact_trans_date_channel** - Composite index on (date_sk, channel_sk)
   - Supports: vw_daily_transaction_volume
   - Improves: Date and channel filtering

2. **idx_dim_customer_risk_current** - Composite index on (risk_rating, is_current)
   - Supports: vw_high_risk_customers
   - Improves: Risk rating filtering for current customers

3. **idx_fact_trans_customer_date** - Composite index on (customer_sk, date_sk)
   - Supports: vw_abnormal_frequency
   - Improves: Customer transaction history queries

## Installation

### Using the Application Script

```bash
python scripts/apply_analytics_views.py
```

This script will:
1. Connect to the database
2. Create all three analytics views
3. Create supporting indexes
4. Verify successful creation

### Manual Installation

```bash
psql -U banking_user -d banking_dw -f config/schema/06_create_analytics_views.sql
```

### Docker Environment

If using Docker Compose, the views will be automatically created when the database container initializes (if the SQL file is in the `/docker-entrypoint-initdb.d` directory).

## Performance Considerations

### View Refresh

These are **standard views** (not materialized), so they:
- Always show current data (no refresh needed)
- Execute the underlying query each time they're accessed
- May be slower for large datasets

**Validates:** Property 22 - Aggregated view refresh (Requirement 8.4)

### Optimization Tips

1. **Use date filters** - Always filter by date range to limit data scanned
2. **Leverage indexes** - The supporting indexes are optimized for common query patterns
3. **Consider materialized views** - For very large datasets, consider converting to materialized views with scheduled refresh

### Example Optimized Query

```sql
-- Good: Uses date filter to limit scan
SELECT * FROM vw_daily_transaction_volume
WHERE full_date >= '2024-01-01'
  AND full_date < '2024-02-01';

-- Less optimal: Scans all data
SELECT * FROM vw_daily_transaction_volume;
```

## Testing

### Unit Tests

Run unit tests to verify SQL structure:

```bash
python -m pytest tests/unit/test_analytics_views.py -v
```

### Integration Tests

Integration tests require a running database with data:

```bash
python -m pytest tests/unit/test_analytics_views.py -v -m integration
```

## Monitoring

### View Usage

Monitor view usage with:

```sql
SELECT 
    schemaname,
    viewname,
    pg_size_pretty(pg_relation_size(schemaname||'.'||viewname)) as size
FROM pg_views
WHERE schemaname = 'public'
  AND viewname LIKE 'vw_%';
```

### Query Performance

Check slow queries accessing views:

```sql
SELECT 
    query,
    calls,
    total_time,
    mean_time
FROM pg_stat_statements
WHERE query LIKE '%vw_%'
ORDER BY mean_time DESC
LIMIT 10;
```

## Maintenance

### Updating Views

To modify a view, edit `06_create_analytics_views.sql` and rerun:

```bash
python scripts/apply_analytics_views.py
```

The `CREATE OR REPLACE VIEW` syntax ensures views are updated without dropping dependent objects.

### Dropping Views

To remove all analytics views:

```sql
DROP VIEW IF EXISTS vw_daily_transaction_volume CASCADE;
DROP VIEW IF EXISTS vw_high_risk_customers CASCADE;
DROP VIEW IF EXISTS vw_abnormal_frequency CASCADE;
```

## Integration with BI Tools

These views are designed to be easily consumed by BI tools:

- **Power BI**: Connect to PostgreSQL and import views as tables
- **Tableau**: Use views as data sources for dashboards
- **Python/Pandas**: Query views directly with SQLAlchemy
- **Excel**: Connect via ODBC and use views as data sources

## Related Documentation

- [Database Schema](01_create_dimensions.sql) - Dimension tables
- [Fact Table](02_create_fact_table.sql) - Transaction fact table
- [Design Document](../../.kiro/specs/banking-transaction-monitoring/design.md) - Overall system design
- [Requirements](../../.kiro/specs/banking-transaction-monitoring/requirements.md) - Requirements 8.1-8.5

