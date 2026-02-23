# Manual DAG Triggers

This document describes how to manually trigger Airflow DAGs for ad-hoc pipeline executions.

## Overview

All DAGs in the Banking Transaction Monitoring Platform support manual triggering with optional parameters for customized execution.

## Triggering Methods

### 1. Airflow UI (Recommended)

The easiest way to trigger DAGs manually:

1. Navigate to Airflow UI: `http://localhost:8080`
2. Login with credentials (default: admin/admin)
3. Find the DAG you want to trigger
4. Click the "Play" button (▶) on the right side
5. (Optional) Click "Trigger DAG w/ config" to provide parameters
6. Enter configuration JSON if needed
7. Click "Trigger"

### 2. Command Line Scripts

Use the provided shell scripts for quick manual triggers:

```bash
# ETL Pipeline
./scripts/trigger_etl_pipeline.sh [start_date] [end_date] [source]

# Feature Engineering
./scripts/trigger_feature_engineering.sh [as_of_date]

# ML Pipeline
./scripts/trigger_ml_pipeline.sh [mode]
```

### 3. Airflow CLI

Trigger DAGs directly using Airflow CLI:

```bash
# Basic trigger
docker exec airflow-scheduler airflow dags trigger <dag_id>

# Trigger with configuration
docker exec airflow-scheduler airflow dags trigger <dag_id> --conf '{"key": "value"}'

# Trigger with execution date
docker exec airflow-scheduler airflow dags trigger <dag_id> --exec-date 2024-01-15
```

### 4. Airflow REST API

Trigger DAGs programmatically via REST API:

```bash
curl -X POST \
  http://localhost:8080/api/v1/dags/<dag_id>/dagRuns \
  -H 'Content-Type: application/json' \
  -u admin:admin \
  -d '{
    "conf": {
      "key": "value"
    }
  }'
```

## DAG-Specific Parameters

### ETL Pipeline DAG

**DAG ID**: `etl_pipeline_dag`

**Parameters**:
- `start_date` (optional): Start date for data extraction (format: YYYY-MM-DD)
- `end_date` (optional): End date for data extraction (format: YYYY-MM-DD)
- `source` (optional): Specific data source to process ("transactions", "customers", "accounts", "loans", or "all")

**Examples**:

```bash
# Trigger with default parameters (yesterday's data)
./scripts/trigger_etl_pipeline.sh

# Trigger for specific date range
./scripts/trigger_etl_pipeline.sh 2024-01-01 2024-01-31

# Trigger for specific source
./scripts/trigger_etl_pipeline.sh 2024-01-15 2024-01-15 transactions
```

**Configuration JSON**:
```json
{
  "start_date": "2024-01-01",
  "end_date": "2024-01-31",
  "source": "transactions"
}
```

### Feature Engineering DAG

**DAG ID**: `feature_engineering_dag`

**Parameters**:
- `as_of_date` (optional): Date for feature calculation (format: YYYY-MM-DD)
- `customer_ids` (optional): List of specific customer IDs to process
- `force_recalculate` (optional): Force recalculation even if features exist (boolean)

**Examples**:

```bash
# Trigger with default parameters (yesterday's date)
./scripts/trigger_feature_engineering.sh

# Trigger for specific date
./scripts/trigger_feature_engineering.sh 2024-01-15
```

**Configuration JSON**:
```json
{
  "as_of_date": "2024-01-15",
  "customer_ids": ["CUST001", "CUST002"],
  "force_recalculate": true
}
```

### ML Pipeline DAG

**DAG ID**: `ml_pipeline_dag`

**Parameters**:
- `mode` (optional): Execution mode ("training" or "scoring", default: "scoring")
- `model_types` (optional): List of models to train/score ("fraud_detection", "risk_scoring", "default_prediction")
- `force_training` (optional): Force training even if not Sunday (boolean)

**Examples**:

```bash
# Trigger scoring (default)
./scripts/trigger_ml_pipeline.sh

# Trigger training
./scripts/trigger_ml_pipeline.sh training
```

**Configuration JSON**:
```json
{
  "mode": "training",
  "model_types": ["fraud_detection", "risk_scoring"],
  "force_training": true
}
```

## Common Use Cases

### 1. Backfill Historical Data

Process historical data for a date range:

```bash
# Process January 2024 data
./scripts/trigger_etl_pipeline.sh 2024-01-01 2024-01-31 all

# Wait for ETL to complete, then trigger feature engineering
./scripts/trigger_feature_engineering.sh 2024-01-31

# Finally, trigger model scoring
./scripts/trigger_ml_pipeline.sh scoring
```

### 2. Reprocess Failed Pipeline

Rerun a failed pipeline execution:

```bash
# Clear failed task instances
docker exec airflow-scheduler airflow tasks clear etl_pipeline_dag -s 2024-01-15 -e 2024-01-15

# Trigger the DAG again
./scripts/trigger_etl_pipeline.sh 2024-01-15 2024-01-15
```

### 3. Emergency Model Retraining

Retrain models immediately (outside of weekly schedule):

```bash
# Force model training
./scripts/trigger_ml_pipeline.sh training
```

### 4. Process Specific Data Source

Process only transactions without touching other data:

```bash
./scripts/trigger_etl_pipeline.sh 2024-01-15 2024-01-15 transactions
```

### 5. Recalculate Features for Specific Customers

Recalculate features for a subset of customers:

```json
{
  "as_of_date": "2024-01-15",
  "customer_ids": ["CUST001", "CUST002", "CUST003"],
  "force_recalculate": true
}
```

Trigger via UI with this configuration.

## Monitoring Manual Runs

### Check Run Status

```bash
# List recent DAG runs
docker exec airflow-scheduler airflow dags list-runs -d etl_pipeline_dag --limit 10

# Check specific run status
docker exec airflow-scheduler airflow dags state etl_pipeline_dag <execution_date>
```

### View Task Logs

1. Go to Airflow UI: `http://localhost:8080`
2. Click on the DAG
3. Click on the specific DAG run
4. Click on a task to view its logs

### Cancel Running DAG

```bash
# Mark DAG run as failed (stops execution)
docker exec airflow-scheduler airflow dags delete etl_pipeline_dag -y
```

Or use the UI:
1. Go to DAG runs view
2. Click on the running DAG run
3. Click "Mark Failed" button

## Best Practices

### 1. Parameter Validation

Always validate parameters before triggering:
- Dates should be in YYYY-MM-DD format
- Date ranges should be reasonable (not too large)
- Customer IDs should exist in the database

### 2. Dependency Awareness

Respect DAG dependencies:
- Run ETL before Feature Engineering
- Run Feature Engineering before ML Pipeline
- Don't trigger dependent DAGs simultaneously

### 3. Resource Consideration

Be mindful of system resources:
- Don't trigger multiple heavy DAGs simultaneously
- Consider off-peak hours for large backfills
- Monitor system resources during execution

### 4. Testing

Test with small datasets first:
- Use single-day date ranges for testing
- Process specific sources before "all"
- Verify results before large-scale processing

### 5. Documentation

Document manual triggers:
- Record why the manual trigger was needed
- Note any special parameters used
- Document the outcome

## Troubleshooting

### DAG Won't Trigger

**Symptoms**: Trigger command succeeds but DAG doesn't run

**Solutions**:
- Check if DAG is paused (toggle in UI)
- Verify scheduler is running: `docker ps | grep airflow-scheduler`
- Check scheduler logs: `docker logs airflow-scheduler`
- Verify DAG has no syntax errors

### Parameters Not Working

**Symptoms**: DAG runs but ignores provided parameters

**Solutions**:
- Verify JSON format is correct
- Check DAG code reads from `dag_run.conf`
- Review task logs for parameter values
- Ensure parameters are passed correctly

### Trigger Fails with Error

**Symptoms**: Trigger command returns an error

**Solutions**:
- Check Airflow database connectivity
- Verify DAG ID is correct
- Check user permissions
- Review Airflow logs for details

## Advanced Usage

### Programmatic Triggering

Create a Python script to trigger DAGs:

```python
from airflow.api.client.local_client import Client

client = Client(None, None)

# Trigger DAG with configuration
client.trigger_dag(
    dag_id='etl_pipeline_dag',
    conf={
        'start_date': '2024-01-01',
        'end_date': '2024-01-31',
        'source': 'all'
    }
)
```

### Scheduled Manual Triggers

Create a cron job for regular manual triggers:

```bash
# Add to crontab
0 3 * * 0 /path/to/scripts/trigger_ml_pipeline.sh training
```

### Conditional Triggering

Trigger based on conditions:

```bash
#!/bin/bash
# Trigger ETL only if new data exists

if [ -f /data/raw/new_data_flag ]; then
    ./scripts/trigger_etl_pipeline.sh
    rm /data/raw/new_data_flag
fi
```

## References

- [Airflow CLI Reference](https://airflow.apache.org/docs/apache-airflow/stable/cli-and-env-variables-ref.html)
- [Airflow REST API](https://airflow.apache.org/docs/apache-airflow/stable/stable-rest-api-ref.html)
- [DAG Runs](https://airflow.apache.org/docs/apache-airflow/stable/core-concepts/dag-run.html)
