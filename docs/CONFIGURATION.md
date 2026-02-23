# Configuration Guide

This document describes all configuration options for the Banking Transaction Monitoring Platform.

## Table of Contents

1. [Environment Variables](#environment-variables)
2. [Configuration Files](#configuration-files)
3. [Security Configuration](#security-configuration)
4. [Database Configuration](#database-configuration)
5. [ETL Configuration](#etl-configuration)
6. [Model Configuration](#model-configuration)
7. [Monitoring and Alerting](#monitoring-and-alerting)

## Environment Variables

All environment variables are defined in the `.env` file. Use `.env.example` as a template.

### Database Configuration

| Variable | Description | Default | Required |
|----------|-------------|---------|----------|
| `POSTGRES_USER` | PostgreSQL username | `banking_user` | Yes |
| `POSTGRES_PASSWORD` | PostgreSQL password | `banking_pass` | Yes |
| `POSTGRES_DB` | Database name | `banking_dw` | Yes |
| `POSTGRES_HOST` | Database host | `localhost` | Yes |
| `POSTGRES_PORT` | Database port | `5432` | Yes |
| `DATABASE_URL` | Full connection string | Auto-generated | Yes |

### Airflow Configuration

| Variable | Description | Default | Required |
|----------|-------------|---------|----------|
| `AIRFLOW_FERNET_KEY` | Encryption key for Airflow | Generate with `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"` | Yes |
| `AIRFLOW_SECRET_KEY` | Secret key for Airflow webserver | Generate random string | Yes |
| `AIRFLOW_HOME` | Airflow home directory | `/opt/airflow` | Yes |
| `AIRFLOW__CORE__EXECUTOR` | Executor type | `LocalExecutor` | Yes |
| `AIRFLOW__CORE__LOAD_EXAMPLES` | Load example DAGs | `false` | No |

### API Configuration

| Variable | Description | Default | Required |
|----------|-------------|---------|----------|
| `API_HOST` | API server host | `0.0.0.0` | Yes |
| `API_PORT` | API server port | `8000` | Yes |
| `API_SECRET_KEY` | Secret key for API | Generate random string | Yes |

### Security Configuration

| Variable | Description | Default | Required |
|----------|-------------|---------|----------|
| `ENCRYPTION_KEY` | Fernet encryption key | Generate with Fernet | Yes |
| `JWT_SECRET_KEY` | JWT signing key | Generate random string | Yes |
| `JWT_ALGORITHM` | JWT algorithm | `HS256` | Yes |
| `JWT_EXPIRATION_MINUTES` | JWT token expiration | `30` | Yes |

**Generating Encryption Keys:**

```bash
# Generate Fernet key for encryption
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"

# Generate random secret key
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

### Data Paths

| Variable | Description | Default | Required |
|----------|-------------|---------|----------|
| `RAW_DATA_PATH` | Raw zone storage path | `./data/raw` | Yes |
| `CLEANED_DATA_PATH` | Cleaned zone storage path | `./data/cleaned` | Yes |
| `CURATED_DATA_PATH` | Curated zone storage path | `./data/curated` | Yes |
| `MODELS_PATH` | ML models storage path | `./models` | Yes |
| `LOGS_PATH` | Logs storage path | `./logs` | Yes |

### ETL Configuration

| Variable | Description | Default | Required |
|----------|-------------|---------|----------|
| `ETL_BATCH_SIZE` | Records per batch | `1000` | No |
| `ETL_MAX_RETRIES` | Max retry attempts | `3` | No |
| `ETL_RETRY_DELAY_SECONDS` | Delay between retries | `60` | No |

### Data Quality Configuration

| Variable | Description | Default | Required |
|----------|-------------|---------|----------|
| `DQ_ERROR_THRESHOLD_PERCENT` | Error threshold % | `5` | No |
| `DQ_CRITICAL_VIOLATION_HALT` | Halt on critical violations | `true` | No |

### Feature Engineering Configuration

| Variable | Description | Default | Required |
|----------|-------------|---------|----------|
| `FEATURE_VELOCITY_WINDOW_DAYS` | Velocity calculation windows | `7,30` | No |
| `FEATURE_SPEND_WINDOW_DAYS` | Spend calculation windows | `7,30` | No |

### Model Configuration

| Variable | Description | Default | Required |
|----------|-------------|---------|----------|
| `MODEL_TRAINING_SPLIT_RATIO` | Training data ratio | `0.8` | No |
| `MODEL_VALIDATION_SPLIT_RATIO` | Validation data ratio | `0.1` | No |
| `MODEL_TEST_SPLIT_RATIO` | Test data ratio | `0.1` | No |
| `MODEL_RANDOM_SEED` | Random seed for reproducibility | `42` | No |

### Monitoring Configuration

| Variable | Description | Default | Required |
|----------|-------------|---------|----------|
| `METRICS_RETENTION_DAYS` | Metrics retention period | `90` | No |
| `LOG_LEVEL` | Logging level | `INFO` | No |
| `LOG_FORMAT` | Log format | `json` | No |

### Alert Configuration

| Variable | Description | Default | Required |
|----------|-------------|---------|----------|
| `ALERT_EMAIL_ENABLED` | Enable email alerts | `false` | No |
| `ALERT_EMAIL_SMTP_HOST` | SMTP server host | `smtp.gmail.com` | No |
| `ALERT_EMAIL_SMTP_PORT` | SMTP server port | `587` | No |
| `ALERT_EMAIL_FROM` | From email address | `alerts@banking-platform.com` | No |
| `ALERT_EMAIL_TO` | To email address | `admin@banking-platform.com` | No |

### Data Retention Configuration

| Variable | Description | Default | Required |
|----------|-------------|---------|----------|
| `RETENTION_CLEANUP_ENABLED` | Enable automated cleanup | `true` | No |
| `RETENTION_CLEANUP_SCHEDULE` | Cleanup cron schedule | `0 2 * * 0` | No |
| `RAW_ZONE_RETENTION_DAYS` | Raw data retention | `90` | No |
| `CLEANED_ZONE_RETENTION_DAYS` | Cleaned data retention | `60` | No |
| `CURATED_ZONE_RETENTION_DAYS` | Curated data retention | `365` | No |
| `AUDIT_TRAIL_RETENTION_DAYS` | Audit trail retention | `2555` (7 years) | No |

### Web Dashboard Configuration

| Variable | Description | Default | Required |
|----------|-------------|---------|----------|
| `DASHBOARD_PORT` | Dashboard port | `3000` | Yes |
| `DASHBOARD_REFRESH_INTERVAL_SECONDS` | Auto-refresh interval | `30` | No |

## Configuration Files

### config/config.yaml

The main application configuration file. This file uses environment variable substitution.

**Key Sections:**

1. **database**: Database connection settings
2. **data_paths**: File system paths for data storage
3. **etl**: ETL pipeline configuration
4. **data_quality**: Data quality rules and thresholds
5. **feature_engineering**: Feature calculation parameters
6. **models**: ML model configurations
7. **monitoring**: Monitoring and drift detection settings
8. **security**: Security policies and RBAC configuration
9. **alerts**: Alert rules and notification channels

**Example:**

```yaml
database:
  host: ${POSTGRES_HOST}
  port: ${POSTGRES_PORT}
  database: ${POSTGRES_DB}
  user: ${POSTGRES_USER}
  password: ${POSTGRES_PASSWORD}
```

### Schema Files

SQL schema files are located in `config/schema/`:

- `01_create_dimension_tables.sql`: Dimension table definitions
- `02_create_fact_tables.sql`: Fact table definitions
- `03_create_metadata_tables.sql`: Metadata and audit tables
- `04_create_ml_tables.sql`: ML feature and monitoring tables
- `05_create_indexes.sql`: Index definitions
- `06_create_views.sql`: Analytical view definitions

## Security Configuration

### Encryption

The platform uses Fernet symmetric encryption for data at rest:

```python
from cryptography.fernet import Fernet

# Generate a new key
key = Fernet.generate_key()
print(key.decode())
```

Set the `ENCRYPTION_KEY` environment variable to this value.

### JWT Authentication

API endpoints use JWT tokens for authentication:

1. Generate a secret key: `python -c "import secrets; print(secrets.token_urlsafe(32))"`
2. Set `JWT_SECRET_KEY` environment variable
3. Configure token expiration with `JWT_EXPIRATION_MINUTES`

### Role-Based Access Control (RBAC)

Roles are defined in `config/config.yaml`:

```yaml
security:
  rbac:
    roles:
      - name: admin
        permissions: [read, write, delete, admin]
      - name: data_engineer
        permissions: [read, write]
      - name: analyst
        permissions: [read]
      - name: auditor
        permissions: [read, audit]
```

## Database Configuration

### Connection Pooling

Configure connection pool settings in `config/config.yaml`:

```yaml
database:
  pool_size: 10
  max_overflow: 20
```

### Partitioning

The `fact_transactions` table is partitioned by date. Create partitions using:

```bash
psql -h localhost -U banking_user -d banking_dw -f scripts/create_partitions.sql
```

## ETL Configuration

### Batch Processing

Control batch size for memory management:

```yaml
etl:
  batch_size: 1000  # Records per batch
  max_retries: 3
  retry_delay_seconds: 60
```

### Data Quality Rules

Enable/disable specific rules:

```yaml
data_quality:
  validation_rules:
    - name: non_negative_amounts
      severity: critical
      enabled: true
    - name: structuring_detection
      severity: error
      enabled: true
```

## Model Configuration

### Training Configuration

```yaml
models:
  training:
    split_ratio: 0.8
    validation_ratio: 0.1
    test_ratio: 0.1
    random_seed: 42
```

### Model-Specific Hyperparameters

```yaml
models:
  fraud_detection:
    algorithm: xgboost
    hyperparameters:
      max_depth: 6
      learning_rate: 0.1
      n_estimators: 100
```

## Monitoring and Alerting

### Drift Detection

```yaml
monitoring:
  drift_detection:
    enabled: true
    statistical_test: ks_test
    significance_level: 0.05
```

### Performance Thresholds

```yaml
monitoring:
  performance_thresholds:
    accuracy_min: 0.85
    precision_min: 0.80
    recall_min: 0.75
    f1_min: 0.80
```

### Email Alerts

Configure SMTP settings for email notifications:

```bash
ALERT_EMAIL_ENABLED=true
ALERT_EMAIL_SMTP_HOST=smtp.gmail.com
ALERT_EMAIL_SMTP_PORT=587
ALERT_EMAIL_FROM=alerts@banking-platform.com
ALERT_EMAIL_TO=admin@banking-platform.com
```

For Gmail, you may need to:
1. Enable 2-factor authentication
2. Generate an app-specific password
3. Use the app password in place of your regular password

## Best Practices

1. **Never commit `.env` file**: Keep it in `.gitignore`
2. **Use strong secrets**: Generate cryptographically secure keys
3. **Rotate keys regularly**: Update encryption and JWT keys periodically
4. **Environment-specific configs**: Use different `.env` files for dev/staging/prod
5. **Validate configuration**: Run `scripts/check_environment.py` before deployment
6. **Document changes**: Update this file when adding new configuration options

## Troubleshooting

### Configuration Not Loading

1. Check `.env` file exists in project root
2. Verify environment variables are exported
3. Check for syntax errors in YAML files
4. Ensure proper file permissions

### Database Connection Issues

1. Verify PostgreSQL is running: `docker-compose ps postgres`
2. Check connection string format
3. Test connection: `psql -h localhost -U banking_user -d banking_dw`
4. Check firewall rules

### Airflow Configuration Issues

1. Verify Fernet key is set: `echo $AIRFLOW_FERNET_KEY`
2. Check Airflow database initialization: `docker-compose logs airflow-webserver`
3. Verify connections: Airflow UI → Admin → Connections

## Additional Resources

- [Docker Compose Documentation](https://docs.docker.com/compose/)
- [PostgreSQL Configuration](https://www.postgresql.org/docs/current/runtime-config.html)
- [Apache Airflow Configuration](https://airflow.apache.org/docs/apache-airflow/stable/configurations-ref.html)
- [FastAPI Settings](https://fastapi.tiangolo.com/advanced/settings/)
