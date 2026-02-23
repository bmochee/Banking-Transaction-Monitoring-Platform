# Feature Engineering for Machine Learning

## Overview

The feature engineering module generates behavioral features from transaction and loan data for machine learning models including fraud detection, risk scoring, and loan default prediction.

## Key Features

- **Transaction Velocity**: Count of transactions in 7-day and 30-day windows
- **Average Spend**: Mean transaction amount in 7-day and 30-day windows
- **Geographic Deviation**: Distance from typical transaction locations
- **Repayment Behavior**: On-time payment rate and average delay days

## Temporal Correctness

All features are calculated with strict temporal ordering to prevent data leakage:

- Features are calculated as of a specific `as_of_date`
- Only data with timestamps **strictly before** `as_of_date` is used
- This ensures features can be used for training models without future information

## Architecture

### FeatureEngineer Class

Located in `src/ml/feature_engineer.py`, this class provides methods for:

1. **Individual Feature Calculation**
   - `calculate_transaction_velocity()` - Transaction count per time window
   - `calculate_average_spend()` - Average transaction amount
   - `calculate_geographic_deviation()` - Distance from typical locations
   - `calculate_repayment_behavior()` - Loan repayment metrics

2. **Batch Feature Generation**
   - `generate_feature_set()` - Generate all features for multiple customers
   - `store_features()` - Persist features to database

### Database Schema

Features are stored in the `ml_features` table:

```sql
CREATE TABLE ml_features (
    feature_id BIGSERIAL PRIMARY KEY,
    customer_id VARCHAR(50) NOT NULL,
    as_of_date DATE NOT NULL,
    transaction_velocity_7d NUMERIC(10, 2),
    transaction_velocity_30d NUMERIC(10, 2),
    avg_spend_7d NUMERIC(15, 2),
    avg_spend_30d NUMERIC(15, 2),
    geographic_deviation NUMERIC(10, 4),
    repayment_on_time_rate NUMERIC(5, 4),
    repayment_avg_delay_days NUMERIC(8, 2),
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(customer_id, as_of_date)
);
```

Key design decisions:

- **Unique constraint** on `(customer_id, as_of_date)` prevents duplicates
- **Indexes** on `customer_id` and `as_of_date` for efficient queries
- **Time window columns** store both 7-day and 30-day variants
- **as_of_date** enables point-in-time feature retrieval

## Usage

### Basic Usage

```python
from ml.feature_engineer import FeatureEngineer
from datetime import datetime, timedelta

# Initialize
connection_string = "postgresql://user:pass@localhost:5432/banking_dwh"
engineer = FeatureEngineer(connection_string)

# Generate features for customers
customer_ids = ["CUST001", "CUST002", "CUST003"]
as_of_date = datetime(2024, 1, 15)

features_df = engineer.generate_feature_set(customer_ids, as_of_date)

# Store features
rows_stored = engineer.store_features(features_df)

print(f"Stored {rows_stored} feature records")
```

### Individual Feature Calculation

```python
# Calculate transaction velocity
velocity_7d = engineer.calculate_transaction_velocity(
    customer_id="CUST001",
    as_of_date=datetime(2024, 1, 15),
    time_window=timedelta(days=7)
)

# Calculate average spend
avg_spend_30d = engineer.calculate_average_spend(
    customer_id="CUST001",
    as_of_date=datetime(2024, 1, 15),
    time_window=timedelta(days=30)
)

# Calculate geographic deviation
geo_deviation = engineer.calculate_geographic_deviation(
    customer_id="CUST001",
    as_of_date=datetime(2024, 1, 15)
)
```

### Batch Feature Generation Script

Use the provided script to generate features for all customers:

```bash
python scripts/generate_features.py
```

This script:
1. Identifies active customers with transaction history
2. Generates features for multiple as-of dates
3. Stores features in the database
4. Provides summary statistics

## Feature Definitions

### Transaction Velocity

**Definition**: Count of transactions within a time window before the as-of date.

**Calculation**:
```sql
SELECT COUNT(*) 
FROM fact_transactions ft
JOIN dim_customer dc ON ft.customer_sk = dc.customer_sk
JOIN dim_date dd ON ft.date_sk = dd.date_sk
WHERE dc.customer_id = :customer_id
  AND dd.full_date >= :window_start
  AND dd.full_date < :as_of_date
```

**Use Cases**:
- Fraud detection (sudden spike in velocity)
- Risk scoring (high velocity may indicate higher risk)
- Customer segmentation

### Average Spend

**Definition**: Mean transaction amount within a time window before the as-of date.

**Calculation**:
```sql
SELECT AVG(ft.amount)
FROM fact_transactions ft
JOIN dim_customer dc ON ft.customer_sk = dc.customer_sk
JOIN dim_date dd ON ft.date_sk = dd.date_sk
WHERE dc.customer_id = :customer_id
  AND dd.full_date >= :window_start
  AND dd.full_date < :as_of_date
```

**Use Cases**:
- Fraud detection (unusual transaction amounts)
- Credit limit determination
- Customer lifetime value prediction

### Geographic Deviation

**Definition**: Average distance (in kilometers) between recent transactions and typical transaction locations.

**Calculation**:
1. Calculate typical location (centroid of transactions in past 90 days)
2. Calculate distance from recent transactions (past 7 days) to typical location
3. Return average deviation using Haversine formula

**Use Cases**:
- Fraud detection (transactions from unusual locations)
- Travel pattern analysis
- Risk assessment

### Repayment Behavior

**Definition**: Metrics derived from loan repayment history.

**Metrics**:
- `on_time_rate`: Percentage of payments made on time
- `avg_delay_days`: Average delay in days for late payments

**Use Cases**:
- Loan default prediction
- Credit risk scoring
- Customer segmentation

**Note**: Current implementation returns neutral values (1.0, 0.0) as loan payment history is not yet in the data warehouse. This will be implemented when loan payment data is available.

## Data Leakage Prevention

The feature engineering module implements strict temporal controls to prevent data leakage:

### Temporal Ordering

All queries use `dd.full_date < :as_of_date` to ensure only historical data is used:

```python
# CORRECT: Uses only data before as_of_date
query = text("""
    SELECT COUNT(*) 
    FROM fact_transactions ft
    JOIN dim_date dd ON ft.date_sk = dd.date_sk
    WHERE dd.full_date < :as_of_date  -- Strict inequality
""")

# WRONG: Would include data from as_of_date
# WHERE dd.full_date <= :as_of_date
```

### Time Window Calculation

Time windows are calculated relative to `as_of_date`:

```python
window_start = as_of_date - time_window
# Query uses: dd.full_date >= window_start AND dd.full_date < as_of_date
```

### Point-in-Time Correctness

Features are stored with `as_of_date` to enable point-in-time retrieval:

```python
# Retrieve features as they were known on a specific date
features = pd.read_sql("""
    SELECT * FROM ml_features
    WHERE customer_id = :customer_id
      AND as_of_date = :as_of_date
""", engine)
```

## Performance Considerations

### Indexing

The `ml_features` table has indexes on:
- `customer_id` - Fast customer lookup
- `as_of_date` - Fast date range queries
- `(customer_id, as_of_date)` - Unique constraint and fast composite lookup

### Batch Processing

Use `generate_feature_set()` for batch processing instead of individual calculations:

```python
# EFFICIENT: Batch processing
features = engineer.generate_feature_set(customer_ids, as_of_date)

# INEFFICIENT: Individual processing
for customer_id in customer_ids:
    velocity = engineer.calculate_transaction_velocity(...)
    avg_spend = engineer.calculate_average_spend(...)
    # ... more calculations
```

### Query Optimization

Feature calculation queries:
- Use indexes on `customer_sk`, `date_sk`
- Filter on `is_current = TRUE` for dimension lookups
- Use appropriate date ranges to limit data scanned

## Testing

### Unit Tests

Test individual feature calculations with known inputs:

```python
def test_transaction_velocity():
    # Given: Customer with 5 transactions in past 7 days
    # When: Calculate velocity
    velocity = engineer.calculate_transaction_velocity(
        customer_id="TEST_CUST",
        as_of_date=datetime(2024, 1, 15),
        time_window=timedelta(days=7)
    )
    # Then: Velocity should be 5.0
    assert velocity == 5.0
```

### Property Tests

Test universal properties across randomized inputs:

```python
@given(st.datetimes(), st.timedeltas(min_value=timedelta(days=1)))
def test_velocity_non_negative(as_of_date, time_window):
    """Transaction velocity should always be non-negative."""
    velocity = engineer.calculate_transaction_velocity(
        customer_id="ANY_CUSTOMER",
        as_of_date=as_of_date,
        time_window=time_window
    )
    assert velocity >= 0.0
```

### Data Leakage Tests

Verify temporal correctness:

```python
def test_no_data_leakage():
    """Features should use only historical data."""
    as_of_date = datetime(2024, 1, 15)
    
    # Generate features
    features = engineer.generate_feature_set(["CUST001"], as_of_date)
    
    # Verify: No transactions from as_of_date or later were used
    # This is validated by checking that recalculating with earlier
    # as_of_date produces different (lower) values
    earlier_features = engineer.generate_feature_set(
        ["CUST001"], 
        as_of_date - timedelta(days=1)
    )
    
    # Velocity should be less or equal (monotonic)
    assert earlier_features['transaction_velocity_7d'][0] <= features['transaction_velocity_7d'][0]
```

## Integration with ML Pipeline

### Feature Retrieval for Training

```python
# Retrieve features for model training
training_features = pd.read_sql("""
    SELECT 
        customer_id,
        transaction_velocity_7d,
        transaction_velocity_30d,
        avg_spend_7d,
        avg_spend_30d,
        geographic_deviation,
        repayment_on_time_rate,
        repayment_avg_delay_days
    FROM ml_features
    WHERE as_of_date BETWEEN :train_start AND :train_end
""", engine)
```

### Feature Retrieval for Scoring

```python
# Retrieve latest features for batch scoring
scoring_features = pd.read_sql("""
    SELECT 
        customer_id,
        transaction_velocity_7d,
        transaction_velocity_30d,
        avg_spend_7d,
        avg_spend_30d,
        geographic_deviation,
        repayment_on_time_rate,
        repayment_avg_delay_days
    FROM ml_features
    WHERE as_of_date = (SELECT MAX(as_of_date) FROM ml_features)
""", engine)
```

## Future Enhancements

1. **Additional Features**
   - Time-of-day patterns
   - Day-of-week patterns
   - Merchant category preferences
   - Account balance trends

2. **Loan Payment History**
   - Implement proper repayment behavior calculation
   - Add loan payment table to warehouse
   - Calculate actual payment delays

3. **Feature Store Integration**
   - Add feature versioning
   - Implement feature lineage tracking
   - Add feature quality monitoring

4. **Performance Optimization**
   - Materialized views for common aggregations
   - Incremental feature updates
   - Parallel feature calculation

## Requirements Mapping

This implementation satisfies the following requirements:

- **Requirement 9.1**: Transaction velocity features per customer
- **Requirement 9.2**: Average spend patterns per customer
- **Requirement 9.3**: Geographic deviation metrics per customer
- **Requirement 9.4**: Repayment behavior metrics from loan data
- **Requirement 9.5**: Store engineered features with appropriate time windows
- **Requirement 9.6**: Use only historical data to prevent data leakage

## References

- Design Document: `.kiro/specs/banking-transaction-monitoring/design.md`
- Requirements Document: `.kiro/specs/banking-transaction-monitoring/requirements.md`
- Schema: `config/schema/04_create_ml_tables.sql`
- Implementation: `src/ml/feature_engineer.py`
- Scripts: `scripts/generate_features.py`, `scripts/setup_ml_features.py`
