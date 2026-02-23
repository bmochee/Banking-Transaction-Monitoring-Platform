# Monitoring and Logging Implementation Summary

## Overview

This document summarizes the implementation of Task 16: Logging and monitoring infrastructure for the Banking Transaction Monitoring Platform.

## Implemented Components

### 1. Structured Logging (`src/utils/logger.py`)

**Features:**
- JSON-formatted logs for easy parsing
- Multiple log levels (DEBUG, INFO, WARNING, ERROR, CRITICAL)
- Log rotation with configurable size limits (default: 10MB per file)
- Log retention policies (default: 90 days)
- Component-specific loggers (ETL, API, ML, Security)
- Context-aware logging with execution_id and user_id
- Automatic log cleanup for old files

**Key Classes:**
- `JSONFormatter`: Custom formatter for JSON log output
- `StructuredLogger`: Main logging configuration class
- Convenience functions: `get_component_logger()`, `log_etl_event()`, `log_api_event()`, etc.

**Configuration:**
```python
from src.utils.logger import get_structured_logger, get_component_logger

# Initialize global logger
structured_logger = get_structured_logger(
    log_dir="logs",
    retention_days=90,
    max_bytes=10 * 1024 * 1024,  # 10 MB
    backup_count=10
)

# Get component-specific logger
etl_logger = get_component_logger("etl", dedicated_file=True)
```

### 2. Metrics Collection (`src/monitoring/metrics_collector.py`)

**Features:**
- Time-series metrics storage in PostgreSQL
- ETL pipeline metrics (records processed, rejected, duration, throughput, rejection rate)
- Data quality metrics (violations, quality scores)
- Model performance metrics (accuracy, precision, recall, F1)
- Metric aggregation and trending
- Summary statistics (min, max, avg, sum, count)
- Export to CSV/JSON for analysis

**Key Classes:**
- `MetricsCollector`: Main metrics collection and storage class
- `MetricType`: Constants for metric types

**Database Table:**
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

**Usage Example:**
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

# Get metric trends
trend = collector.get_metric_trend(
    metric_name="records_processed",
    time_window_hours=24,
    aggregation="sum"
)
```

### 3. Alerting System (`src/monitoring/alerting.py`)

**Features:**
- Configurable alert rules with thresholds
- Multiple alert types (data quality, pipeline failure, model degradation, security)
- Severity levels (INFO, WARNING, ERROR, CRITICAL)
- Email notifications via SMTP
- Alert history tracking in database
- Alert resolution workflow
- Default alert rules for common scenarios

**Key Classes:**
- `AlertingSystem`: Main alerting management class
- `AlertRule`: Alert rule definition
- `Alert`: Alert instance
- `AlertSeverity`: Severity level enum
- `AlertType`: Alert type enum

**Default Alert Rules:**
1. Critical data quality violations (threshold: 0)
2. High ETL rejection rate (threshold: 10%)
3. Pipeline execution failures
4. Model accuracy degradation (threshold: 85%)
5. Unauthorized access attempts

**Database Table:**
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

**Usage Example:**
```python
from src.monitoring.alerting import AlertingSystem

alerting = AlertingSystem(
    connection_string="postgresql://...",
    smtp_config={
        "host": "smtp.gmail.com",
        "port": 587,
        "username": "alerts@example.com",
        "password": "password",
        "from_address": "alerts@example.com",
        "to_addresses": ["admin@example.com"]
    }
)

# Check for critical violations
alerting.check_critical_violations(
    execution_id="exec_123",
    critical_count=5
)

# Get active alerts
active_alerts = alerting.get_active_alerts()
```

### 4. Dashboard Queries (`src/monitoring/dashboard_queries.py`)

**Features:**
- Platform overview metrics
- ETL execution trends (hourly aggregation)
- Data quality trends (violation counts by severity)
- Recent executions and alerts
- Model performance trends
- Transaction volume by channel
- High-risk customer identification
- Pipeline health status
- Data quality score calculation

**Key Classes:**
- `DashboardQueries`: SQL query provider for monitoring dashboard

**Available Queries:**
1. `get_platform_overview()`: Overall platform metrics (24h)
2. `get_etl_execution_trend()`: Hourly ETL execution statistics
3. `get_data_quality_trend()`: Hourly data quality violation trends
4. `get_recent_executions()`: Latest ETL executions
5. `get_active_alerts()`: Current unresolved alerts
6. `get_model_performance_trend()`: Model metrics over time
7. `get_transaction_volume_by_channel()`: Transaction analysis
8. `get_high_risk_customers()`: High-risk customer list
9. `get_metrics_summary()`: Aggregated metrics summary
10. `get_pipeline_health_status()`: Pipeline health indicators
11. `get_data_quality_score()`: Calculated quality score (0-100)

**Usage Example:**
```python
from src.monitoring.dashboard_queries import DashboardQueries

queries = DashboardQueries(connection_string="postgresql://...")

# Get platform overview
overview = queries.get_platform_overview()
# Returns: total_executions, successful_executions, failed_executions,
#          total_records_processed, total_records_rejected, total_violations,
#          critical_violations, active_alerts

# Calculate data quality score
score = queries.get_data_quality_score(execution_id="exec_123")
```

## Integration Points

### 1. ETL Pipeline Integration

```python
from src.utils.logger import log_etl_event
from src.monitoring.metrics_collector import MetricsCollector
from src.monitoring.alerting import AlertingSystem

# In ETL pipeline
execution_id = generate_execution_id()
start_time = datetime.utcnow()

log_etl_event("Starting ETL pipeline", execution_id)

# ... ETL processing ...

end_time = datetime.utcnow()
duration = (end_time - start_time).total_seconds()

# Record metrics
collector.record_etl_metrics(
    execution_id=execution_id,
    pipeline_name="transaction_etl",
    records_processed=records_processed,
    records_rejected=records_rejected,
    processing_duration_seconds=duration
)

# Check for alerts
if critical_violations > 0:
    alerting.check_critical_violations(execution_id, critical_violations)

rejection_rate = (records_rejected / (records_processed + records_rejected)) * 100
alerting.check_rejection_rate(execution_id, rejection_rate)
```

### 2. Web Dashboard Integration

```python
from src.monitoring.dashboard_queries import DashboardQueries

# In API endpoint
@app.get("/api/monitoring/overview")
def get_monitoring_overview():
    queries = DashboardQueries(connection_string)
    return queries.get_platform_overview()

@app.get("/api/monitoring/quality-score")
def get_quality_score(execution_id: Optional[str] = None):
    queries = DashboardQueries(connection_string)
    return {"quality_score": queries.get_data_quality_score(execution_id)}
```

### 3. Airflow Integration

```python
from airflow import DAG
from src.monitoring.alerting import AlertingSystem

def on_failure_callback(context):
    alerting = AlertingSystem(connection_string)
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

## Requirements Mapping

| Requirement | Component | Implementation |
|------------|-----------|----------------|
| 12.1 - ETL execution logging | `logger.py` | Structured logging with execution context |
| 12.2 - Data quality violation logging | `logger.py` | JSON-formatted logs with record identifiers |
| 12.3 - Error stack trace logging | `logger.py` | Exception info in JSON logs |
| 12.4 - Processing metrics | `metrics_collector.py` | Time-series metrics storage |
| 12.5 - Critical error alerts | `alerting.py` | Configurable alert rules with notifications |

## File Structure

```
src/
├── utils/
│   └── logger.py                    # Structured logging configuration
└── monitoring/
    ├── __init__.py                  # Module initialization
    ├── metrics_collector.py         # Metrics collection and storage
    ├── alerting.py                  # Alert rules and notifications
    ├── dashboard_queries.py         # SQL queries for dashboard
    └── README.md                    # Module documentation

docs/
└── MONITORING_IMPLEMENTATION.md     # This document
```

## Testing

All Python files have been syntax-checked and compile successfully:
- `src/utils/logger.py` ✓
- `src/monitoring/metrics_collector.py` ✓
- `src/monitoring/alerting.py` ✓
- `src/monitoring/dashboard_queries.py` ✓

## Next Steps

1. **Integration Testing**: Test monitoring components with actual ETL pipeline
2. **SMTP Configuration**: Configure email notifications for production
3. **Dashboard Integration**: Add monitoring endpoints to web dashboard
4. **Alert Tuning**: Adjust alert thresholds based on baseline performance
5. **Property Tests**: Implement optional property tests (16.2, 16.3)

## Configuration Examples

### Environment Variables

```bash
# Logging
LOG_DIR=logs
LOG_RETENTION_DAYS=90
LOG_MAX_BYTES=10485760  # 10 MB
LOG_BACKUP_COUNT=10

# SMTP for Alerts
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USERNAME=alerts@example.com
SMTP_PASSWORD=your_password
SMTP_FROM=alerts@example.com
SMTP_TO=admin@example.com,ops@example.com

# Database
DATABASE_URL=postgresql://user:password@localhost:5432/banking_platform
```

### Docker Compose Integration

```yaml
services:
  etl:
    environment:
      - LOG_DIR=/app/logs
      - DATABASE_URL=postgresql://postgres:password@postgres:5432/banking_platform
    volumes:
      - ./logs:/app/logs
```

## Monitoring Best Practices

1. **Log Levels**: Use appropriate log levels (DEBUG for development, INFO for production)
2. **Execution IDs**: Always include execution_id for traceability
3. **Metric Frequency**: Record metrics at key pipeline stages
4. **Alert Thresholds**: Start conservative and adjust based on false positive rate
5. **Log Retention**: Balance storage costs with compliance requirements
6. **Dashboard Refresh**: Update dashboard every 1-5 minutes for real-time monitoring
7. **Alert Resolution**: Regularly review and resolve old alerts

## Performance Considerations

- Log rotation prevents disk space issues
- Metrics table uses indexes for fast queries
- Dashboard queries use aggregation for efficiency
- Alert checks are lightweight and non-blocking
- Email notifications are asynchronous

## Compliance and Audit

- All logs are timestamped with UTC
- Logs include user_id for audit trail
- Alert history is immutable (append-only)
- Metrics include execution_id for lineage
- Log retention meets regulatory requirements (90 days default)
