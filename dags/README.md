# Airflow DAGs for Banking Transaction Monitoring Platform

This directory contains Apache Airflow DAGs (Directed Acyclic Graphs) that orchestrate the data pipelines for the Banking Transaction Monitoring Platform.

## DAG Overview

### 1. ETL Pipeline DAG (`etl_pipeline_dag.py`)
- **Schedule**: Daily at 2:00 AM
- **Purpose**: Extract, transform, and load banking transaction data
- **Tasks**:
  - `extract_raw_data`: Load data from raw zone
  - `validate_schema`: Validate data against schema definitions
  - `cleanse_data`: Clean and standardize data
  - `check_quality`: Run data quality checks and business rules
  - `load_dimensions`: Load dimension tables (customers, accounts, channels, dates)
  - `load_facts`: Load fact table (transactions)
- **Dependencies**: Tasks execute in sequence with proper error handling
- **Retry Policy**: 3 retries with exponential backoff

### 2. Feature Engineering DAG (`feature_engineering_dag.py`)
- **Schedule**: Daily at 4:00 AM (after ETL completion)
- **Purpose**: Calculate behavioral features for machine learning
- **Tasks**:
  - `calculate_velocity`: Calculate transaction velocity (7-day and 30-day windows)
  - `calculate_spend`: Calculate average spend patterns
  - `calculate_geo_deviation`: Calculate geographic deviation metrics
  - `calculate_repayment`: Calculate repayment behavior metrics
  - `store_features`: Persist features to feature store
- **Dependencies**: Waits for ETL pipeline completion
- **Retry Policy**: 3 retries with exponential backoff

### 3. ML Pipeline DAG (`ml_pipeline_dag.py`)
- **Schedule**: 
  - Model training: Weekly on Sundays at 6:00 AM
  - Batch scoring: Daily at 5:00 AM
- **Purpose**: Train ML models and generate predictions
- **Tasks**:
  - `train_fraud_model`: Train fraud detection model (weekly)
  - `train_risk_model`: Train customer risk scoring model (weekly)
  - `train_default_model`: Train loan default prediction model (weekly)
  - `batch_score`: Score new transactions and customers (daily)
  - `monitor_performance`: Calculate model performance metrics
  - `check_drift`: Detect feature and prediction drift
- **Dependencies**: Waits for feature engineering completion
- **Retry Policy**: 3 retries with exponential backoff

## Configuration

### Airflow Connections
- **banking_postgres**: PostgreSQL connection to data warehouse
  - Host: postgres
  - Schema: banking_dw
  - Login: banking_user
  - Port: 5432

### Airflow Variables
- `raw_data_path`: Path to raw data zone
- `cleaned_data_path`: Path to cleaned data zone
- `curated_data_path`: Path to curated data zone
- `models_path`: Path to ML models directory
- `logs_path`: Path to logs directory
- `etl_batch_size`: Batch size for ETL processing
- `etl_max_retries`: Maximum retries for ETL tasks
- `dq_error_threshold_percent`: Data quality error threshold

## Running DAGs

### Via Airflow UI
1. Access Airflow UI at http://localhost:8080
2. Login with credentials (admin/admin)
3. Enable the DAG by toggling the switch
4. Trigger manually using the "Trigger DAG" button or wait for scheduled run

### Via CLI
```bash
# Trigger ETL pipeline
docker exec airflow-scheduler airflow dags trigger etl_pipeline_dag

# Trigger feature engineering
docker exec airflow-scheduler airflow dags trigger feature_engineering_dag

# Trigger ML pipeline
docker exec airflow-scheduler airflow dags trigger ml_pipeline_dag
```

## Monitoring

### Task Status
- **Success**: Task completed successfully (green)
- **Running**: Task is currently executing (light green)
- **Failed**: Task failed and exhausted retries (red)
- **Retry**: Task failed and will retry (orange)
- **Skipped**: Task was skipped due to branching logic (pink)

### Logs
- Task logs are available in the Airflow UI by clicking on a task instance
- Logs are also persisted to `./logs/` directory

### Alerts
- Email alerts configured for task failures (if SMTP configured)
- Critical data quality violations trigger immediate alerts
- Model performance degradation triggers alerts

## Development

### Adding New DAGs
1. Create a new Python file in this directory
2. Define the DAG using Airflow's DAG API
3. Add tasks using operators (PythonOperator, BashOperator, etc.)
4. Set up task dependencies using `>>` or `set_upstream()`/`set_downstream()`
5. Test the DAG: `docker exec airflow-scheduler airflow dags test <dag_id> <execution_date>`

### Best Practices
- Use meaningful task IDs
- Set appropriate retry policies
- Add task documentation in docstrings
- Use XCom for passing small amounts of data between tasks
- Use external storage (database, files) for large data transfers
- Set SLAs for critical tasks
- Add email alerts for failures
- Use sensors for external dependencies

## Troubleshooting

### DAG Not Appearing
- Check for syntax errors: `docker exec airflow-scheduler python /opt/airflow/dags/<dag_file>.py`
- Verify DAG file is in the correct directory
- Check Airflow scheduler logs: `docker logs airflow-scheduler`

### Task Failures
- Check task logs in Airflow UI
- Verify database connections
- Check file permissions and paths
- Verify environment variables are set correctly

### Performance Issues
- Increase parallelism in airflow.cfg
- Use connection pooling for database operations
- Optimize task execution time
- Consider using Celery executor for distributed execution

## References
- [Apache Airflow Documentation](https://airflow.apache.org/docs/)
- [Airflow Best Practices](https://airflow.apache.org/docs/apache-airflow/stable/best-practices.html)
- [DAG Writing Best Practices](https://airflow.apache.org/docs/apache-airflow/stable/best-practices.html#writing-a-dag)
