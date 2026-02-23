# Airflow Dataset-Based Scheduling Guide

## Overview

Airflow Datasets allow you to trigger DAGs based on data availability rather than time schedules. When a producer DAG writes data and marks a dataset as updated, consumer DAGs that depend on that dataset are automatically triggered.

## How It Works

1. **Producer DAG** writes data and marks datasets as updated using `outlets`
2. **Consumer DAG** listens to datasets using `schedule` parameter
3. When all required datasets are updated, the consumer DAG runs automatically

## Current Setup

### ETL Pipeline DAG (Consumer)

The `etl_pipeline_dag` can work in two modes:

**Mode 1: Time-Based (Current - Active)**
```python
schedule_interval='0 2 * * *'  # Runs daily at 2:00 AM
```

**Mode 2: Dataset-Based (Available)**
```python
schedule=[
    raw_transactions_dataset,
    raw_customers_dataset,
    raw_accounts_dataset,
    raw_loans_dataset
]
```

### Switching to Dataset-Based Scheduling

To enable dataset-based scheduling:

1. Open `dags/etl_pipeline_dag.py`
2. Comment out the `schedule_interval` line
3. Uncomment the `schedule=[...]` line
4. Save and wait for Airflow to reload the DAG

```python
# OPTION 1: Time-based scheduling (comment this out)
# schedule_interval='0 2 * * *',

# OPTION 2: Dataset-based scheduling (uncomment this)
schedule=[raw_transactions_dataset, raw_customers_dataset, 
          raw_accounts_dataset, raw_loans_dataset],
```

## Dataset URIs

Datasets are identified by URIs. Our datasets use file-based URIs:

- `file:///opt/airflow/data/raw/transactions`
- `file:///opt/airflow/data/raw/customers`
- `file:///opt/airflow/data/raw/accounts`
- `file:///opt/airflow/data/raw/loans`

**Note**: The URI is a logical identifier, not necessarily the exact file path.

## Using the Data Producer DAG

A sample producer DAG (`data_producer_dag`) is provided to demonstrate dataset production:

1. Go to Airflow UI → DAGs
2. Find `data_producer_dag`
3. Click "Trigger DAG"
4. The producer will mark all datasets as updated
5. If dataset scheduling is enabled, `etl_pipeline_dag` will automatically trigger

## Viewing Dataset Dependencies

In the Airflow UI:

1. Click on **Datasets** in the top menu
2. You'll see all defined datasets
3. Click on a dataset to see:
   - Which DAGs produce it (outlets)
   - Which DAGs consume it (schedule)
   - Update history

## Real-World Usage

In production, you would typically:

### Option A: External System Produces Data
```python
# External system writes CSV files
# Then calls Airflow API to mark dataset as updated
curl -X POST "http://airflow:8080/api/v1/datasets/events" \
  -H "Content-Type: application/json" \
  -d '{
    "dataset_uri": "file:///opt/airflow/data/raw/transactions",
    "extra": {"source": "banking_system"}
  }'
```

### Option B: Separate Producer DAG
```python
def fetch_and_write_data(**context):
    # Fetch from source system
    data = fetch_from_banking_api()
    
    # Write to raw zone
    output_path = f"/opt/airflow/data/raw/transactions_{datetime.now():%Y%m%d}.csv"
    data.to_csv(output_path, index=False)
    
    # Dataset is automatically marked as updated via outlets

produce_task = PythonOperator(
    task_id='produce_transactions',
    python_callable=fetch_and_write_data,
    outlets=[raw_transactions_dataset],  # Marks dataset as updated
)
```

## Benefits of Dataset Scheduling

1. **Data-Driven**: ETL runs when data is available, not on a fixed schedule
2. **Dependency Management**: Clear lineage between producer and consumer DAGs
3. **Reduced Waste**: No empty runs when data isn't ready
4. **Better Monitoring**: Track data freshness and dependencies in UI

## Combining Time and Dataset Schedules

You can use both:

```python
# Run daily OR when datasets are updated (whichever comes first)
schedule_interval='0 2 * * *',
schedule=[raw_transactions_dataset],
```

## Troubleshooting

### ETL Not Triggering After Dataset Update

1. Check that dataset URIs match exactly between producer and consumer
2. Verify dataset scheduling is enabled (not `schedule_interval`)
3. Check Datasets page in UI to see if updates are recorded
4. Ensure producer task completed successfully

### Multiple Triggers

If you have 4 datasets and want ETL to run when ANY dataset updates (not all):

```python
# Create separate consumer DAGs for each dataset
# OR use a single dataset that represents "any banking data"
banking_data_dataset = Dataset("file:///opt/airflow/data/raw/banking_data")
```

## Best Practices

1. **Use Logical URIs**: Don't include timestamps in dataset URIs
   - Good: `file:///opt/airflow/data/raw/transactions`
   - Bad: `file:///opt/airflow/data/raw/transactions_20260214.csv`

2. **Granular Datasets**: Create separate datasets for different data types
   - Allows fine-grained dependency management

3. **Document Dependencies**: Use clear dataset names and document what they represent

4. **Monitor Dataset Health**: Use the Datasets UI to track update frequency

## Example: Hybrid Approach

For the banking ETL, you might want:
- **Scheduled**: Run daily at 2 AM regardless
- **Dataset-Triggered**: Also run immediately when urgent data arrives

```python
# Keep time schedule for regular runs
schedule_interval='0 2 * * *',

# Add a separate "urgent" DAG that uses datasets
urgent_etl_dag = DAG(
    'urgent_etl_pipeline',
    schedule=[urgent_transactions_dataset],
    ...
)
```
