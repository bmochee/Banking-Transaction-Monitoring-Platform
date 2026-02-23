# Monitoring Module

This module provides comprehensive monitoring and alerting capabilities for the Banking Transaction Monitoring Platform.

## Components

### 1. Metrics Collector (`metrics_collector.py`)

Collects and stores platform metrics in time-series format for trending and analysis.

**Features:**
- ETL pipeline metrics (records processed, rejected, duration, throughput)
- Data quality metrics (violations, quality scores)
- Model performance metrics (accuracy, precision, recall, F1)
- System health metrics
- Time-series storage in PostgreSQL
- Metric aggregation and trending
- Export to CSV/JSON for analysis

**Usage:**
```python
from src.monitoring.metrics_collector import MetricsCollector

collector = MetricsCollector(connection_string="postgresql://...")

# Record ETL metrics
collector.record_etl_metrics(
    execution_id="exec_123",
    pipeline_name="transaction_etl",
    records_processed=10000,
    records_rejected=50,
    processing_duration_seconds=120.5
)

# Record data quality metrics
collector.record_data_quality_metrics(
    execution_id="exec_123",
    total_violations=10,
    critical_violations=2,
    warning_violations=8,
    quality_score=95.5
)

# Get metric trends
trend = collector.get_metric_trend(
    metric_name="records_processed",
    time_window_hours=24,
    aggregation="sum"
)
```

### 2. Alerting System (`alerting.py`)

Provides alerting for critical events with configurable rules and email notifications.

**Features:**
- Configurable alert rules with thresholds
- Multiple alert types (data quality, pipeline failure, model degradation, security)
- Severity levels (INFO, WARNING, ERROR, CRITICAL)
- Email notifications via SMTP
- Alert history tracking
- Alert resolution workflow

**Default Alert Rules:**
- Critical data quality violations (threshold: 0)
- High ETL rejection rate (threshold: 10%)
- Pipeline execution failures
- Model accuracy degradation (threshold: 85%)
- Unauthorized access attempts

**Usage:**
```python
from src.monitoring.alerting import AlertingSystem, AlertRule, AlertType, AlertSeverity

# Initialize with SMTP configuration
smtp_config = {
    "host": "smtp.gmail.com",
    "port": 587,
    "username": "alerts@example.com",
    "password": "password",
    "from_address": "alerts@example.com",
    "to_addresses": ["admin@example.com"]
}

alerting = AlertingSystem(
    connection_string="postgresql://...",
    smtp_config=smtp_config
)

# Check for critical violations
alerting.check_critical_violations(
    execution_id="exec_123",
    critical_count=5
)

# Check for high rejection rate
alerting.check_rejection_rate(
    execution_id="exec_123",
    rejection_rate=15.5
)

# Get active alerts
active_alerts = alerting.get_active_alerts()

# Resolve an alert
alerting.resolve_alert(alert_id=1, resolved_by="admin")
```

### 3. Dashboard Queries (`dashboard_queries.py`)

Provides SQL queries for monitoring dashboard with real-time metrics and historical trends.

**Features:**
- Platform overview metrics
- ETL execution trends
- Data quality trends
- Recent executions and alerts
- Model performance trends
- Transaction volume analysis
- High-risk customer identification
- Pipeline health status
- Data quality score calculation

**Usage:**
```python
from src.monitoring.dashboard_queries import DashboardQueries

queries = DashboardQueries(connection_string="postgresql://...")

# Get platform overview
overview = queries.get_platform_overview()
# Returns: total_executions, successful_executions, failed_executions,
#          total_records_processed, total_records_rejected, total_violations,
#          critical_violations, active_alerts

# Get ETL execution trend
trend = queries.get_etl_execution_trend(hours=24)

# Get data quality trend
dq_trend = queries.get_data_quality_trend(hours=24)

# Get pipeline health status
health = queries.get_pipeline_health_status()

# Calculate data quality score
score = queries.get_data_quality_score(execution_id="exec_123")
```

## Database Tables

### platform_metrics
Stores all platform metrics in time-series format.

```sql
CREATE TABLE platform_metrics (
    metric_id BIGSERIAL PRIMARY KEY,
    metric_type VARCHAR(50) NOT NULL,
    metric_name VARCHAR(100) NOT NULL,
    metric_value NUMERIC(20, 4),
    metric_unit VARCHAR(50),
    execution_id VARCHAR(100),
    component VARCHAR(100),
    timestamp TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    metadata JSONB,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

### alert_history
Stores all alerts with resolution tracking.

```sql
CREATE TABLE alert_history (
    alert_id BIGSERIAL PRIMARY KEY,
    rule_id VARCHAR(100) NOT NULL,
    alert_type VARCHAR(50) NOT NULL,
    severity VARCHAR(20) NOT NULL,
    title VARCHAR(200) NOT NULL,
    message TEXT NOT NULL,
    timestamp TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    resolved BOOLEAN NOT NULL DEFAULT FALSE,
    resolved_at TIMESTAMP,
    resolved_by VARCHAR(100),
    metadata JSONB,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

## Integration with Web Dashboard

The monitoring module integrates with the web dashboard to provide real-time monitoring:

1. **Platform Overview**: Total executions, success rate, records processed, active alerts
2. **ETL Execution Trends**: Hourly execution counts, success/failure rates, processing duration
3. **Data Quality Trends**: Violation counts by severity over time
4. **Active Alerts**: Current unresolved alerts with severity and details
5. **Model Performance**: Accuracy, precision, recall trends over time
6. **Pipeline Health**: Status of all pipelines with success rates

## Integration with Airflow

The alerting system integrates with Airflow for pipeline failure notifications:

```python
from airflow import DAG
from airflow.operators.python import PythonOperator
from src.monitoring.alerting import AlertingSystem

def on_failure_callback(context):
    alerting = AlertingSystem(connection_string="postgresql://...")
    alerting.check_pipeline_failure(
        execution_id=context['dag_run'].run_id,
        pipeline_name=context['dag'].dag_id,
        error_message=str(context['exception'])
    )

dag = DAG(
    'etl_pipeline',
    on_failure_callback=on_failure_callback,
    ...
)
```

## Metrics Collection Best Practices

1. **Record metrics at key points**: Start/end of ETL, after validation, after loading
2. **Use consistent execution IDs**: Link metrics across components
3. **Include metadata**: Add context for debugging and analysis
4. **Monitor trends**: Track metrics over time to identify degradation
5. **Set appropriate thresholds**: Configure alerts based on baseline performance

## Alert Configuration Best Practices

1. **Start with default rules**: Use provided defaults and adjust based on experience
2. **Avoid alert fatigue**: Set thresholds to minimize false positives
3. **Use severity appropriately**: Reserve CRITICAL for issues requiring immediate action
4. **Test email notifications**: Verify SMTP configuration before production
5. **Review and resolve alerts**: Regularly review alert history and resolve old alerts

## Requirements Mapping

- **Requirement 12.1**: ETL execution logging with start/end times and status
- **Requirement 12.2**: Data quality violation logging with record identifiers
- **Requirement 12.3**: Error stack trace logging for debugging
- **Requirement 12.4**: Metrics on records processed, rejected, and processing duration
- **Requirement 12.5**: Alerts for critical errors
