# Airflow Monitoring and Alerting

This document describes the monitoring and alerting capabilities for the Banking Transaction Monitoring Platform's Airflow workflows.

## Overview

The platform implements comprehensive monitoring and alerting for all Airflow DAGs to ensure reliable pipeline execution and quick response to failures.

## Monitoring Components

### 1. Airflow UI Dashboard

Access the Airflow UI at `http://localhost:8080` to monitor:

- **DAG Status**: View all DAGs and their current state (running, success, failed)
- **Task Instances**: Monitor individual task execution status
- **Execution History**: View historical DAG runs and their outcomes
- **Task Logs**: Access detailed logs for each task execution
- **Gantt Chart**: Visualize task execution timeline
- **Task Duration**: Monitor task execution times

### 2. Pipeline Status Dashboard

Run the monitoring script to get a comprehensive view of pipeline status:

```bash
python scripts/monitor_airflow_pipelines.py
```

This displays:
- Current status of all pipelines (ETL, Feature Engineering, ML)
- Records processed and rejected
- Data quality metrics
- Model performance metrics

### 3. Database Monitoring

Query the following tables for detailed monitoring:

#### ETL Execution Log
```sql
SELECT * FROM etl_execution_log 
WHERE start_time >= NOW() - INTERVAL '7 days'
ORDER BY start_time DESC;
```

#### Data Quality Violations
```sql
SELECT 
    rule_name,
    severity,
    COUNT(*) as violation_count
FROM data_quality_violations
WHERE created_at >= NOW() - INTERVAL '7 days'
GROUP BY rule_name, severity;
```

#### Model Performance
```sql
SELECT * FROM model_performance_log
WHERE evaluation_date >= CURRENT_DATE - INTERVAL '30 days'
ORDER BY evaluation_date DESC;
```

## Alerting Configuration

### 1. Email Alerts

Configure email alerts in `.env` file:

```bash
# Email Configuration
ALERT_EMAIL_ENABLED=true
ALERT_EMAIL_SMTP_HOST=smtp.gmail.com
ALERT_EMAIL_SMTP_PORT=587
ALERT_EMAIL_FROM=alerts@banking-platform.com
ALERT_EMAIL_TO=admin@banking-platform.com
```

For Gmail, you'll need to:
1. Enable 2-factor authentication
2. Generate an app-specific password
3. Use the app password in the configuration

### 2. Task Failure Alerts

All DAGs are configured with email alerts on task failures:

```python
default_args = {
    'email': [os.getenv('ALERT_EMAIL_TO')],
    'email_on_failure': True,
    'email_on_retry': False,
}
```

### 3. Custom Callback Functions

The platform includes custom callback functions in `dags/airflow_callbacks.py`:

- `task_failure_alert()`: Called when a task fails after all retries
- `task_retry_alert()`: Called when a task fails and will retry
- `dag_failure_alert()`: Called when an entire DAG run fails
- `data_quality_violation_alert()`: Called when data quality violations exceed thresholds
- `model_drift_alert()`: Called when significant model drift is detected

### 4. Critical Violation Handling

Critical violations trigger immediate alerts through the `CriticalViolationHandler`:

- Airflow task failures
- Airflow DAG failures
- Data quality threshold breaches
- Model drift detection

## Alert Types

### 1. Task Failure Alerts

**Trigger**: Task fails after exhausting all retries (3 attempts)

**Content**:
- DAG ID and Task ID
- Execution date
- Exception details
- Stack trace

**Action**: Investigate logs in Airflow UI and fix the issue

### 2. Data Quality Alerts

**Trigger**: Data quality violations exceed threshold (default: 5%)

**Content**:
- Execution ID
- Number of violations
- Violation types and severity
- Affected records

**Action**: Review data quality report and investigate source data

### 3. Model Drift Alerts

**Trigger**: Feature drift score exceeds threshold (0.1)

**Content**:
- Model name and version
- Drifted features and drift scores
- Timestamp

**Action**: Review model performance and consider retraining

### 4. Pipeline Failure Alerts

**Trigger**: Entire DAG run fails

**Content**:
- DAG ID
- Execution date
- Failed tasks

**Action**: Check Airflow UI for detailed task logs

## Monitoring Best Practices

### 1. Regular Monitoring

- Check Airflow UI daily for pipeline status
- Run monitoring dashboard script weekly
- Review data quality metrics after each ETL run
- Monitor model performance metrics weekly

### 2. Log Review

- Review task logs for warnings and errors
- Check for performance degradation (increasing execution times)
- Monitor resource usage (memory, CPU)

### 3. Proactive Monitoring

- Set up alerts for:
  - Task execution time exceeding SLA
  - Increasing data quality violations
  - Model performance degradation
  - Disk space usage

### 4. Incident Response

When an alert is received:

1. **Assess Severity**: Determine if immediate action is required
2. **Check Logs**: Review Airflow task logs for error details
3. **Investigate Root Cause**: Identify the source of the failure
4. **Fix Issue**: Apply necessary fixes (code, data, configuration)
5. **Rerun Pipeline**: Trigger manual DAG run if needed
6. **Document**: Record the incident and resolution

## Retry Configuration

All tasks are configured with exponential backoff retry policy:

```python
'retries': 3,
'retry_delay': timedelta(minutes=5),
'retry_exponential_backoff': True,
'max_retry_delay': timedelta(minutes=30),
```

This means:
- First retry: 5 minutes after failure
- Second retry: 10 minutes after failure
- Third retry: 20 minutes after failure
- Maximum delay: 30 minutes

## SLA Configuration

Service Level Agreements (SLAs) can be configured for critical tasks:

```python
sla = timedelta(hours=2)  # Task must complete within 2 hours
```

When an SLA is missed, Airflow sends an alert.

## Health Checks

### Airflow Services

Check Airflow service health:

```bash
# Check webserver
curl http://localhost:8080/health

# Check scheduler
docker exec airflow-scheduler airflow jobs check --job-type SchedulerJob
```

### Database Connectivity

Test database connections:

```bash
# From Airflow container
docker exec airflow-scheduler python -c "
from airflow.hooks.postgres_hook import PostgresHook
hook = PostgresHook(postgres_conn_id='banking_postgres')
conn = hook.get_conn()
print('Database connection successful')
"
```

## Troubleshooting

### Common Issues

#### 1. DAG Not Appearing in UI

**Symptoms**: DAG file exists but doesn't show in Airflow UI

**Solutions**:
- Check for syntax errors: `python dags/<dag_file>.py`
- Check scheduler logs: `docker logs airflow-scheduler`
- Verify DAG file is in correct directory
- Restart scheduler: `docker restart airflow-scheduler`

#### 2. Task Stuck in Running State

**Symptoms**: Task shows as running but makes no progress

**Solutions**:
- Check task logs for errors
- Verify database connectivity
- Check resource availability (memory, CPU)
- Kill zombie tasks: `airflow tasks clear <dag_id> -t <task_id>`

#### 3. Email Alerts Not Sending

**Symptoms**: Task failures don't trigger email alerts

**Solutions**:
- Verify SMTP configuration in `.env`
- Check Airflow logs for email errors
- Test SMTP connection manually
- Verify email addresses are correct

#### 4. High Task Failure Rate

**Symptoms**: Multiple tasks failing frequently

**Solutions**:
- Review data quality at source
- Check database connection stability
- Verify sufficient resources (memory, disk space)
- Review recent code changes

## Metrics to Monitor

### Pipeline Metrics
- Execution frequency and duration
- Success/failure rate
- Records processed per run
- Records rejected per run

### Data Quality Metrics
- Violation count and rate
- Violations by severity
- Violations by rule type
- Trend over time

### Model Metrics
- Prediction accuracy
- Precision and recall
- F1 score
- Feature drift scores
- Prediction drift

### System Metrics
- Task execution time
- Queue wait time
- Resource usage (CPU, memory, disk)
- Database query performance

## Reporting

### Daily Report

Generate daily pipeline status report:

```bash
python scripts/monitor_airflow_pipelines.py > reports/daily_$(date +%Y%m%d).txt
```

### Weekly Summary

Review weekly metrics:
- Total pipeline executions
- Success rate
- Average execution time
- Data quality trends
- Model performance trends

## References

- [Airflow Monitoring Documentation](https://airflow.apache.org/docs/apache-airflow/stable/logging-monitoring/index.html)
- [Airflow Email Configuration](https://airflow.apache.org/docs/apache-airflow/stable/howto/email-config.html)
- [Airflow Callbacks](https://airflow.apache.org/docs/apache-airflow/stable/administration-and-deployment/logging-monitoring/callbacks.html)
