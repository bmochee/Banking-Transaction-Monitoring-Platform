# Data Retention Policy Manager

## Overview

The Data Retention Policy Manager implements configurable retention policies for all storage zones in the Banking Transaction Monitoring Platform. It provides automated cleanup of expired data while ensuring regulatory compliance for audit trails.

**Requirements:** 13.7, 14.8

## Features

- **Configurable Retention Periods**: Set different retention periods for each zone
- **Automated Cleanup**: Remove expired data from all zones
- **Regulatory Compliance**: Special long-term retention for audit trails (default: 7 years)
- **Safe Operations**: Audit cleanup requires explicit confirmation
- **Statistics Gathering**: Monitor data volumes and expiration status
- **Comprehensive Logging**: Track all cleanup operations

## Retention Policies

### Default Retention Periods

| Zone | Default Retention | Purpose |
|------|------------------|---------|
| Raw Zone | 90 days | Original immutable data |
| Cleaned Zone | 60 days | Validated and standardized data |
| Curated Zone | 365 days (1 year) | Data warehouse records |
| Audit Trail | 2555 days (7 years) | Regulatory compliance |

### Configurable via config.yaml

```yaml
security:
  retention:
    raw_zone_days: 90
    cleaned_zone_days: 60
    curated_zone_days: 365
    audit_trail_days: 2555  # 7 years for regulatory compliance
    
    cleanup:
      enabled: true
      schedule_cron: "0 2 * * 0"  # Weekly at 2 AM Sunday
      include_audit_cleanup: false  # Safety: require explicit audit cleanup
```

## Usage

### Python API

```python
from src.security.retention_policy import RetentionPolicy

# Initialize with default retention periods
policy = RetentionPolicy(
    raw_retention_days=90,
    cleaned_retention_days=60,
    curated_retention_days=365,
    audit_retention_days=2555,
    db_connection_string="postgresql://user:pass@host:port/db"
)

# Clean up individual zones
files_deleted, bytes_freed = policy.cleanup_raw_zone()
files_deleted, bytes_freed = policy.cleanup_cleaned_zone()
rows_deleted = policy.cleanup_curated_zone()
rows_deleted = policy.cleanup_audit_trail()

# Clean up all zones at once
results = policy.cleanup_all_zones(
    raw_path="data/raw",
    cleaned_path="data/cleaned",
    include_audit=False  # Safety: audit cleanup requires explicit flag
)

# Get statistics about data in each zone
stats = policy.get_zone_statistics(
    raw_path="data/raw",
    cleaned_path="data/cleaned"
)
```

### Command Line Interface

```bash
# Show statistics only (no cleanup)
python scripts/run_retention_cleanup.py --stats-only

# Dry run (show what would be deleted)
python scripts/run_retention_cleanup.py --dry-run

# Execute cleanup (excluding audit trail)
python scripts/run_retention_cleanup.py

# Execute cleanup including audit trail (requires confirmation)
python scripts/run_retention_cleanup.py --include-audit

# Use custom config file
python scripts/run_retention_cleanup.py --config /path/to/config.yaml
```

## Cleanup Behavior

### Raw Zone Cleanup

- **Target**: File-based storage in `data/raw/`
- **Identification**: Files are identified by timestamp in filename or modification time
- **Action**: Deletes files older than retention period
- **Preserves**: Recent files within retention period

### Cleaned Zone Cleanup

- **Target**: File-based storage in `data/cleaned/`
- **Identification**: Files identified by modification time
- **Action**: Deletes files older than retention period
- **Preserves**: Recent files within retention period

### Curated Zone Cleanup

- **Target**: PostgreSQL database tables
- **Tables Cleaned**:
  - `fact_transactions`: Based on `date_sk` column
  - `data_quality_violations`: Based on `created_at` column
  - `data_lineage`: Based on `created_at` (preserves recent execution references)
  - `etl_execution_log`: Based on `start_time` (preserves referenced executions)
- **Preserves**: Dimension tables (reference data), recent records

### Audit Trail Cleanup

- **Target**: `audit_trail` table
- **Retention**: 7 years (2555 days) by default for regulatory compliance
- **Safety**: Requires explicit `include_audit=True` flag
- **Action**: Deletes audit records older than retention period

## Safety Features

### Audit Trail Protection

The audit trail has special protection:
- **Long Retention**: Default 7 years to meet regulatory requirements
- **Explicit Confirmation**: Requires `include_audit=True` flag
- **Interactive Prompt**: CLI asks for confirmation before audit cleanup
- **Separate Method**: Can only be cleaned via explicit method call

### Error Handling

- **Graceful Degradation**: Failures in one zone don't stop cleanup of other zones
- **Comprehensive Logging**: All operations logged with timestamps and details
- **Transaction Safety**: Database operations use transactions
- **Validation**: Checks for valid zones, positive retention periods

### Referential Integrity

- **Lineage Preservation**: Keeps lineage records for recent executions
- **Execution Logs**: Preserves execution logs referenced by lineage
- **Dimension Tables**: Never deletes dimension reference data

## Monitoring and Logging

### Cleanup Logs

All cleanup operations are logged to:
- **Console**: Real-time progress and results
- **Log Files**: `logs/retention/cleanup_YYYYMMDD_HHMMSS.json`

Log format:
```json
{
  "timestamp": "2024-01-15T10:30:00",
  "config": {
    "raw_retention_days": 90,
    "cleaned_retention_days": 60,
    "curated_retention_days": 365,
    "audit_retention_days": 2555
  },
  "results": {
    "raw": {"files_deleted": 45, "bytes_freed": 1048576},
    "cleaned": {"files_deleted": 30, "bytes_freed": 524288},
    "curated": {
      "fact_transactions": 1000,
      "data_quality_violations": 50,
      "data_lineage": 100,
      "etl_execution_log": 25
    },
    "audit": 0
  }
}
```

### Statistics

Get detailed statistics about each zone:

```python
stats = policy.get_zone_statistics()

# Raw Zone stats
print(f"Total Files: {stats['raw']['total_files']}")
print(f"Total Size: {stats['raw']['total_size_mb']} MB")
print(f"Files Expired: {stats['raw']['files_expired']}")

# Curated Zone stats
print(f"Fact Rows: {stats['curated']['fact_transactions']['total_rows']}")
print(f"Audit Rows: {stats['curated']['audit_trail']['total_rows']}")
```

## Scheduling

### Airflow DAG

Create a DAG for automated cleanup:

```python
from airflow import DAG
from airflow.operators.python import PythonOperator
from datetime import datetime, timedelta

def run_retention_cleanup():
    from src.security.retention_policy import RetentionPolicy
    
    policy = RetentionPolicy(
        db_connection_string=os.environ['DB_CONNECTION_STRING']
    )
    
    results = policy.cleanup_all_zones(
        include_audit=False  # Safety: never auto-cleanup audit
    )
    
    return results

dag = DAG(
    'data_retention_cleanup',
    default_args={
        'owner': 'data_engineering',
        'depends_on_past': False,
        'email_on_failure': True,
        'email_on_retry': False,
        'retries': 1,
        'retry_delay': timedelta(minutes=5),
    },
    description='Automated data retention cleanup',
    schedule_interval='0 2 * * 0',  # Weekly at 2 AM Sunday
    start_date=datetime(2024, 1, 1),
    catchup=False,
    tags=['maintenance', 'retention'],
)

cleanup_task = PythonOperator(
    task_id='run_retention_cleanup',
    python_callable=run_retention_cleanup,
    dag=dag,
)
```

### Cron Job

Schedule via cron:

```bash
# Weekly cleanup every Sunday at 2 AM
0 2 * * 0 cd /path/to/project && python scripts/run_retention_cleanup.py >> logs/retention/cron.log 2>&1
```

## Best Practices

### Retention Period Selection

1. **Raw Zone (90 days)**:
   - Long enough for reprocessing if needed
   - Short enough to manage storage costs
   - Consider data generation rate

2. **Cleaned Zone (60 days)**:
   - Shorter than raw (data is in warehouse)
   - Allows for validation and troubleshooting
   - Balance between storage and recovery needs

3. **Curated Zone (365 days)**:
   - One year for historical analysis
   - Adjust based on business requirements
   - Consider regulatory requirements

4. **Audit Trail (7 years)**:
   - Meet regulatory compliance (SOX, GDPR, etc.)
   - Never reduce below regulatory minimum
   - Consider industry-specific requirements

### Operational Guidelines

1. **Test First**: Always run with `--dry-run` or `--stats-only` first
2. **Monitor Storage**: Track storage usage trends
3. **Review Logs**: Check cleanup logs for anomalies
4. **Backup Critical Data**: Ensure backups before cleanup
5. **Audit Cleanup**: Only perform audit cleanup during maintenance windows
6. **Document Changes**: Log any retention policy changes

### Troubleshooting

**Issue**: Cleanup deletes too much data
- **Solution**: Increase retention period, restore from backup

**Issue**: Storage still growing after cleanup
- **Solution**: Check data generation rate, adjust retention periods

**Issue**: Audit cleanup fails
- **Solution**: Check database connectivity, verify table exists

**Issue**: File cleanup misses old files
- **Solution**: Check filename patterns, verify file timestamps

## Compliance Considerations

### Regulatory Requirements

Different regulations have different retention requirements:

- **SOX (Sarbanes-Oxley)**: 7 years for financial records
- **GDPR**: Right to erasure (may require shorter retention)
- **GLBA (Gramm-Leach-Bliley)**: 5 years for financial institutions
- **HIPAA**: 6 years for healthcare-related data

### Audit Trail Importance

The audit trail is critical for:
- **Compliance Audits**: Demonstrate data access controls
- **Security Investigations**: Track unauthorized access attempts
- **Data Lineage**: Prove data provenance
- **Legal Requirements**: Evidence in legal proceedings

**Never reduce audit retention below regulatory requirements!**

## Testing

Run unit tests:

```bash
python -m pytest tests/unit/test_retention_policy.py -v
```

Test coverage includes:
- Configuration management
- File-based zone cleanup
- Database zone cleanup
- Audit trail cleanup
- Statistics gathering
- Error handling
- Safety features

## Related Components

- **Audit Logger** (`src/security/audit_logger.py`): Creates audit trail records
- **Lineage Tracker** (`src/security/lineage_tracker.py`): Creates lineage records
- **Data Warehouse** (`src/storage/data_warehouse.py`): Manages curated zone
- **Raw Zone Storage** (`src/storage/raw_zone.py`): Manages raw zone
- **Cleaned Zone Storage** (`src/storage/cleaned_zone.py`): Manages cleaned zone

## Future Enhancements

Potential improvements:
- Archive to cold storage before deletion
- Compression of old data
- Selective retention by data type
- Integration with backup systems
- Automated retention policy recommendations
- Cost-based retention optimization
