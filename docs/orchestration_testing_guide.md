# Orchestration Testing Guide

This guide provides step-by-step instructions for testing the complete Airflow orchestration setup for the Banking Transaction Monitoring Platform.

## Prerequisites

Before testing, ensure all services are running:

```bash
# Start all services
docker-compose up -d

# Verify services are healthy
docker ps
```

Expected services:
- `banking-postgres` - Data warehouse PostgreSQL
- `airflow-postgres` - Airflow metadata database
- `airflow-webserver` - Airflow UI (port 8080)
- `airflow-scheduler` - Airflow task scheduler
- `banking-api` - FastAPI server (port 8000)
- `banking-dashboard` - Web dashboard (port 3000)

## Test 1: Service Health Check

### 1.1 Check PostgreSQL Data Warehouse

```bash
docker exec banking-postgres pg_isready -U banking_user
```

Expected output: `postgres:5432 - accepting connections`

### 1.2 Check Airflow Webserver

```bash
curl http://localhost:8080/health
```

Expected output: `{"status": "healthy"}`

### 1.3 Check Airflow Scheduler

```bash
docker exec airflow-scheduler airflow jobs check --job-type SchedulerJob
```

Expected output: Scheduler job is running

## Test 2: DAG Availability

### 2.1 Access Airflow UI

1. Open browser and navigate to: `http://localhost:8080`
2. Login with default credentials:
   - Username: `admin`
   - Password: `admin` (or as configured in your setup)

### 2.2 Verify DAGs are Listed

You should see three DAGs:

1. **etl_pipeline_dag**
   - Schedule: Daily at 2:00 AM
   - Tags: etl, banking, daily
   - Status: Should be paused initially

2. **feature_engineering_dag**
   - Schedule: Daily at 4:00 AM
   - Tags: feature-engineering, ml, daily
   - Status: Should be paused initially

3. **ml_pipeline_dag**
   - Schedule: Daily at 5:00 AM
   - Tags: ml, training, scoring, daily
   - Status: Should be paused initially

### 2.3 Check DAG Configuration

For each DAG:

1. Click on the DAG name
2. Click on "Graph" view
3. Verify task structure and dependencies
4. Click on "Code" view to review DAG definition

## Test 3: Task Dependencies

### 3.1 ETL Pipeline DAG Dependencies

Expected task flow:
```
extract_raw_data 
  → validate_schema 
    → cleanse_data 
      → check_quality 
        → load_dimensions 
          → load_facts
```

Verify in Airflow UI:
1. Go to `etl_pipeline_dag`
2. Click "Graph" view
3. Confirm tasks are connected in the correct order

### 3.2 Feature Engineering DAG Dependencies

Expected task flow:
```
wait_for_etl 
  → [calculate_velocity, calculate_spend, calculate_geo_deviation, calculate_repayment] 
    → store_features
```

Note: The four calculation tasks run in parallel after ETL completes.

### 3.3 ML Pipeline DAG Dependencies

Expected task flow:
```
wait_for_features 
  → decide_training_or_scoring 
    → [train_fraud_model → train_risk_model → train_default_model → batch_score] OR [batch_score]
    → monitor_performance 
      → check_drift
```

Note: Training runs weekly on Sundays, scoring runs daily.

## Test 4: Manual DAG Trigger

### 4.1 Trigger ETL Pipeline

**Via Airflow UI:**
1. Go to `etl_pipeline_dag`
2. Click the "Play" button (▶) on the right
3. Click "Trigger DAG"
4. Optionally add configuration JSON:
   ```json
   {
     "start_date": "2024-01-01",
     "end_date": "2024-01-31"
   }
   ```
5. Click "Trigger"

**Via Command Line:**
```bash
python scripts/trigger_dag.py etl
```

### 4.2 Monitor Execution

1. Click on the DAG run (colored circle)
2. View task status:
   - ⬜ Queued
   - 🟡 Running
   - 🟢 Success
   - 🔴 Failed
   - 🟠 Upstream failed
3. Click on individual tasks to view logs
4. Monitor execution time in "Gantt" view

### 4.3 Verify ETL Completion

Check that all tasks completed successfully:
- ✓ extract_raw_data
- ✓ validate_schema
- ✓ cleanse_data
- ✓ check_quality
- ✓ load_dimensions
- ✓ load_facts

## Test 5: Complete Workflow Execution

### 5.1 Trigger Complete Workflow

**Option 1: Automated Script**
```bash
python scripts/test_orchestration.py
```

This will:
- Check service health
- Verify DAG configuration
- Trigger ETL → Features → ML pipeline
- Monitor execution
- Generate test report

**Option 2: Manual Sequential Triggers**

1. Trigger ETL Pipeline:
   ```bash
   python scripts/trigger_dag.py etl
   ```

2. Wait for ETL to complete (monitor in Airflow UI)

3. Trigger Feature Engineering:
   ```bash
   python scripts/trigger_dag.py features
   ```

4. Wait for Feature Engineering to complete

5. Trigger ML Pipeline:
   ```bash
   python scripts/trigger_dag.py ml
   ```

### 5.2 Verify External Task Sensors

The Feature Engineering DAG should wait for ETL completion:

1. Go to `feature_engineering_dag` in Airflow UI
2. Find the `wait_for_etl` task
3. Verify it's in "sensing" state until ETL completes
4. Once ETL completes, it should turn green and downstream tasks should start

Similarly, ML Pipeline waits for Feature Engineering:

1. Go to `ml_pipeline_dag`
2. Find the `wait_for_features` task
3. Verify it waits for feature engineering completion

## Test 6: Retry Behavior

### 6.1 Simulate Task Failure

To test retry behavior, temporarily modify a task to fail:

1. Edit `dags/etl_pipeline_dag.py`
2. Add a failure condition to a task (e.g., in `validate_schema`):
   ```python
   def validate_schema(**context):
       # Simulate failure on first attempt
       attempt = context['task_instance'].try_number
       if attempt == 1:
           raise ValueError("Simulated failure for testing")
       # Normal execution continues...
   ```

3. Save the file (Airflow will auto-reload)
4. Trigger the DAG
5. Observe retry behavior in Airflow UI

### 6.2 Verify Retry Configuration

Expected retry behavior:
- **Retries**: 3 attempts
- **Retry Delay**: 5 minutes (first retry)
- **Exponential Backoff**: Yes
  - 1st retry: 5 minutes
  - 2nd retry: 10 minutes
  - 3rd retry: 20 minutes
- **Max Retry Delay**: 30 minutes

### 6.3 Monitor Retry Attempts

In Airflow UI:
1. Click on the failed task
2. View "Task Instance Details"
3. Check "Try Number" field
4. View logs for each attempt
5. Verify timing between retries

### 6.4 Restore Normal Operation

After testing, remove the simulated failure:
1. Revert changes to `dags/etl_pipeline_dag.py`
2. Save the file
3. Clear failed task instances:
   ```bash
   docker exec airflow-scheduler airflow tasks clear etl_pipeline_dag -t validate_schema
   ```

## Test 7: Data Quality Threshold Breach

### 7.1 Test Critical Violation Handling

The ETL pipeline halts if data quality violations exceed the threshold (default: 5%).

To test:
1. Temporarily lower the threshold in `.env`:
   ```bash
   DQ_ERROR_THRESHOLD_PERCENT=1
   ```

2. Restart Airflow services:
   ```bash
   docker-compose restart airflow-webserver airflow-scheduler
   ```

3. Trigger ETL with data that has violations
4. Observe that `check_quality` task fails
5. Verify downstream tasks are not executed

### 7.2 Verify Alert Generation

Check that alerts are generated:
1. View task logs for error details
2. Check email alerts (if configured)
3. Query data quality violations table:
   ```sql
   SELECT * FROM data_quality_violations 
   ORDER BY created_at DESC 
   LIMIT 10;
   ```

## Test 8: Monitoring and Alerting

### 8.1 View Pipeline Status

Run the monitoring script:
```bash
python scripts/monitor_airflow_pipelines.py
```

This displays:
- Current status of all pipelines
- Records processed and rejected
- Data quality metrics
- Model performance metrics

### 8.2 Check Execution Logs

Query the execution log table:
```bash
docker exec banking-postgres psql -U banking_user -d banking_dw -c "
SELECT 
    pipeline_name,
    execution_id,
    start_time,
    end_time,
    status,
    records_processed,
    records_rejected
FROM etl_execution_log
ORDER BY start_time DESC
LIMIT 10;
"
```

### 8.3 Verify Email Alerts (if configured)

If email alerts are configured:
1. Trigger a DAG
2. Simulate a task failure
3. Verify email alert is received
4. Check alert contains:
   - DAG ID and task ID
   - Execution date
   - Error details
   - Link to Airflow UI

## Test 9: Performance Verification

### 9.1 Check Task Execution Times

In Airflow UI:
1. Go to "Browse" → "Task Instances"
2. Filter by DAG and date range
3. Review "Duration" column
4. Identify slow tasks

### 9.2 View Gantt Chart

For each DAG run:
1. Click on the DAG run
2. Select "Gantt" view
3. Verify tasks run in expected order
4. Check for gaps or delays
5. Identify parallelization opportunities

### 9.3 Monitor Resource Usage

Check Docker container resource usage:
```bash
docker stats
```

Monitor:
- CPU usage
- Memory usage
- Network I/O
- Disk I/O

## Test 10: Property Tests

### 10.1 Run All Property Tests

```bash
# Run all property tests
python -m pytest tests/property/ -v

# Run specific test file
python -m pytest tests/property/test_etl_properties.py -v
```

### 10.2 Verify Test Coverage

Property tests should cover:
- ✓ Raw zone immutability
- ✓ Referential integrity
- ✓ Schema validation
- ✓ Data cleansing
- ✓ Business rule validation
- ✓ SCD Type 2 logic
- ✓ Feature engineering
- ✓ Model training and scoring
- ✓ Security and access control

## Troubleshooting

### Issue: DAGs Not Appearing in UI

**Symptoms**: DAG files exist but don't show in Airflow UI

**Solutions**:
1. Check for syntax errors:
   ```bash
   python dags/etl_pipeline_dag.py
   ```

2. Check scheduler logs:
   ```bash
   docker logs airflow-scheduler
   ```

3. Restart scheduler:
   ```bash
   docker restart airflow-scheduler
   ```

### Issue: Task Stuck in Running State

**Symptoms**: Task shows as running but makes no progress

**Solutions**:
1. Check task logs in Airflow UI
2. Verify database connectivity
3. Check resource availability
4. Kill zombie tasks:
   ```bash
   docker exec airflow-scheduler airflow tasks clear <dag_id> -t <task_id>
   ```

### Issue: External Task Sensor Timeout

**Symptoms**: `wait_for_etl` or `wait_for_features` task times out

**Solutions**:
1. Verify upstream DAG completed successfully
2. Check sensor configuration (timeout, poke_interval)
3. Verify execution dates match
4. Check Airflow logs for sensor details

### Issue: Database Connection Errors

**Symptoms**: Tasks fail with database connection errors

**Solutions**:
1. Verify PostgreSQL is running:
   ```bash
   docker ps | grep postgres
   ```

2. Test connection:
   ```bash
   docker exec banking-postgres pg_isready -U banking_user
   ```

3. Check connection string in environment variables
4. Restart database container:
   ```bash
   docker restart banking-postgres
   ```

## Success Criteria

The orchestration is working correctly if:

✅ All services are healthy and running
✅ All three DAGs are visible in Airflow UI
✅ Task dependencies are correctly configured
✅ ETL pipeline completes successfully
✅ Feature engineering waits for ETL and completes
✅ ML pipeline waits for features and completes
✅ Retry behavior works as configured
✅ Data quality violations are detected and logged
✅ Monitoring scripts show correct status
✅ All property tests pass

## Next Steps

After successful orchestration testing:

1. **Schedule DAGs**: Unpause DAGs to run on schedule
2. **Configure Alerts**: Set up email alerts for production
3. **Monitor Performance**: Regularly review execution times
4. **Optimize**: Identify and optimize slow tasks
5. **Document**: Update runbooks with any issues encountered

## References

- [Airflow Documentation](https://airflow.apache.org/docs/)
- [DAG Trigger Script](../scripts/trigger_dag.py)
- [Monitoring Script](../scripts/monitor_airflow_pipelines.py)
- [Orchestration Test Script](../scripts/test_orchestration.py)
- [Airflow Monitoring Guide](./airflow_monitoring_alerting.md)
