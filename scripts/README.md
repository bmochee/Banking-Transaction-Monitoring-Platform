# Scripts Directory

This directory contains utility scripts for managing and testing the Banking Transaction Monitoring Platform.

## Orchestration and Testing Scripts

### verify_orchestration_ready.py
Quick readiness check for orchestration testing.

**Purpose**: Verify that all required services, files, and configurations are in place before running tests.

**Usage**:
```bash
python scripts/verify_orchestration_ready.py
```

**Checks**:
- Docker is running
- Required containers are running
- DAG files exist
- Configuration files exist
- Test scripts exist

---

### test_orchestration.py
Comprehensive end-to-end orchestration test.

**Purpose**: Automated testing of complete Airflow orchestration setup.

**Usage**:
```bash
# Full test with workflow trigger and property tests
python scripts/test_orchestration.py

# Skip workflow trigger (only check configuration)
python scripts/test_orchestration.py --skip-trigger

# Skip property tests
python scripts/test_orchestration.py --skip-tests

# Don't wait for workflow completion
python scripts/test_orchestration.py --no-wait
```

**Features**:
- Service health checks
- DAG availability verification
- Task dependency verification
- Complete workflow trigger
- Execution monitoring
- Retry behavior verification
- Property test execution
- Detailed test report generation

---

### trigger_dag.py
Manual DAG trigger utility.

**Purpose**: Trigger Airflow DAGs manually with custom parameters.

**Usage**:
```bash
# Trigger ETL pipeline
python scripts/trigger_dag.py etl

# Trigger ETL with date range
python scripts/trigger_dag.py etl --start-date 2024-01-01 --end-date 2024-01-31

# Trigger feature engineering
python scripts/trigger_dag.py features --as-of-date 2024-01-15

# Trigger ML pipeline in training mode
python scripts/trigger_dag.py ml --mode training

# Force ML training even if not scheduled
python scripts/trigger_dag.py ml --force-training
```

**Supported DAGs**:
- `etl`: ETL Pipeline DAG
- `features`: Feature Engineering DAG
- `ml`: ML Pipeline DAG

---

### monitor_airflow_pipelines.py
Pipeline monitoring dashboard.

**Purpose**: Display current status of all pipelines and metrics.

**Usage**:
```bash
python scripts/monitor_airflow_pipelines.py
```

**Displays**:
- Pipeline execution status
- Records processed and rejected
- Data quality metrics
- Model performance metrics
- Recent executions

---

## Data Management Scripts

### load_all_data.py
Load all data from Dataset folder to raw zone.

**Purpose**: Initial data loading from existing CSV files.

**Usage**:
```bash
python scripts/load_all_data.py
```

---

### run_full_etl.py
Execute complete ETL pipeline manually.

**Purpose**: Run ETL pipeline outside of Airflow for testing.

**Usage**:
```bash
python scripts/run_full_etl.py
```

---

### load_cleaned_to_warehouse.py
Load cleaned data to data warehouse.

**Purpose**: Populate data warehouse from cleaned zone.

**Usage**:
```bash
python scripts/load_cleaned_to_warehouse.py
```

---

## Feature Engineering Scripts

### setup_ml_features.py
Initialize ML feature tables.

**Purpose**: Create database tables for ML features.

**Usage**:
```bash
python scripts/setup_ml_features.py
```

---

### generate_features.py
Generate ML features for all customers.

**Purpose**: Calculate and store behavioral features.

**Usage**:
```bash
python scripts/generate_features.py
```

---

## ML Model Scripts

### train_initial_models.py
Train initial ML models.

**Purpose**: Train fraud detection, risk scoring, and default prediction models.

**Usage**:
```bash
python scripts/train_initial_models.py
```

---

### run_model_monitoring.py
Run model monitoring and drift detection.

**Purpose**: Calculate model performance metrics and detect drift.

**Usage**:
```bash
python scripts/run_model_monitoring.py
```

---

### test_ml_components.py
Test ML components.

**Purpose**: Verify ML model manager and monitor functionality.

**Usage**:
```bash
python scripts/test_ml_components.py
```

---

## Analytics Scripts

### optimize_analytics_views.py
Optimize analytics views with indexes.

**Purpose**: Add indexes and partitioning to improve query performance.

**Usage**:
```bash
python scripts/optimize_analytics_views.py
```

---

## Common Workflows

### Initial Setup
```bash
# 1. Verify readiness
python scripts/verify_orchestration_ready.py

# 2. Load initial data
python scripts/load_all_data.py

# 3. Run ETL pipeline
python scripts/run_full_etl.py

# 4. Setup ML features
python scripts/setup_ml_features.py

# 5. Generate features
python scripts/generate_features.py

# 6. Train models
python scripts/train_initial_models.py
```

### Testing Orchestration
```bash
# Quick check
python scripts/verify_orchestration_ready.py

# Full automated test
python scripts/test_orchestration.py

# Manual trigger
python scripts/trigger_dag.py etl
```

### Monitoring
```bash
# View pipeline status
python scripts/monitor_airflow_pipelines.py

# Run model monitoring
python scripts/run_model_monitoring.py
```

### Manual Pipeline Execution
```bash
# Trigger ETL
python scripts/trigger_dag.py etl

# Trigger feature engineering
python scripts/trigger_dag.py features

# Trigger ML pipeline
python scripts/trigger_dag.py ml
```

## Environment Variables

Most scripts use these environment variables (defined in `.env`):

```bash
# Database
POSTGRES_HOST=localhost
POSTGRES_PORT=5432
POSTGRES_USER=banking_user
POSTGRES_PASSWORD=banking_pass
POSTGRES_DB=banking_dw

# Paths
RAW_DATA_PATH=./data/raw
CLEANED_DATA_PATH=./data/cleaned
CURATED_DATA_PATH=./data/curated
MODELS_PATH=./models

# Configuration
ETL_BATCH_SIZE=1000
DQ_ERROR_THRESHOLD_PERCENT=5
```

## Troubleshooting

### Script Fails with Import Error

**Solution**: Ensure you're running from the project root directory:
```bash
cd /path/to/banking-transaction-monitoring
python scripts/script_name.py
```

### Database Connection Error

**Solution**: Verify PostgreSQL is running:
```bash
docker ps | grep postgres
docker exec banking-postgres pg_isready -U banking_user
```

### Airflow Command Not Found

**Solution**: Run commands inside Airflow container:
```bash
docker exec airflow-scheduler airflow dags list
```

### Permission Denied

**Solution**: Make scripts executable:
```bash
chmod +x scripts/*.py
```

## Adding New Scripts

When adding new scripts:

1. Add shebang line: `#!/usr/bin/env python3`
2. Add docstring with purpose and usage
3. Add to this README
4. Make executable: `chmod +x scripts/new_script.py`
5. Follow existing patterns for error handling and logging

## References

- [Orchestration Testing Guide](../docs/orchestration_testing_guide.md)
- [Airflow Monitoring Guide](../docs/airflow_monitoring_alerting.md)
- [Manual DAG Triggers](../docs/manual_dag_triggers.md)
- [Checkpoint 12 Documentation](../docs/CHECKPOINT_12_ORCHESTRATION.md)
