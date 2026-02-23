# Banking Transaction Monitoring Platform - Operations Guide

## Table of Contents

- [Overview](#overview)
- [Platform Monitoring](#platform-monitoring)
- [Troubleshooting Common Issues](#troubleshooting-common-issues)
- [Backup and Recovery](#backup-and-recovery)
- [Scaling and Performance Tuning](#scaling-and-performance-tuning)
- [Maintenance Procedures](#maintenance-procedures)
- [Alerting and Notifications](#alerting-and-notifications)
- [Security Operations](#security-operations)
- [Disaster Recovery](#disaster-recovery)

## Overview

This operations guide provides comprehensive instructions for monitoring, maintaining, and troubleshooting the Banking Transaction Monitoring Platform. It covers day-to-day operations, performance optimization, backup procedures, and disaster recovery.

### Target Audience

- Platform Operators
- DevOps Engineers
- Site Reliability Engineers (SRE)
- Database Administrators
- System Administrators

### Prerequisites

- Access to Docker host
- Database credentials
- Airflow admin credentials
- Basic knowledge of Docker, PostgreSQL, and Python

## Platform Monitoring

### Health Check Dashboard

#### Quick Health Check

```bash
# Check all services status
docker-compose ps

# Expected output: All services should be "Up" and "healthy"
```

#### Detailed Health Checks

**1. API Server Health**
```bash
curl http://localhost:8000/health

# Expected response:
# {
#   "status": "healthy",
#   "timestamp": "2024-01-15T10:30:45Z",
#   "version": "1.0.0",
#   "database": "connected"
# }
```

**2. Database Health**
```bash
docker-compose exec postgres pg_isready -U banking_user

# Expected output: accepting connections
```

**3. Airflow Health**
```bash
# Check Airflow webserver
curl -u admin:admin http://localhost:8080/health

# Check Airflow scheduler
docker-compose logs airflow-scheduler --tail=50 | grep "Scheduler heartbeat"
```

**4. Pipeline Status**
```bash
curl -u admin:admin http://localhost:8000/api/v1/pipeline/status

# Check for "overall_health": "HEALTHY"
```

### Key Metrics to Monitor

#### System Metrics

| Metric | Command | Healthy Range | Alert Threshold |
|--------|---------|---------------|-----------------|
| CPU Usage | `docker stats --no-stream` | <70% | >85% |
| Memory Usage | `docker stats --no-stream` | <80% | >90% |
| Disk Space | `df -h` | >20% free | <10% free |
| Network I/O | `docker stats --no-stream` | Varies | Sudden spikes |

**Monitor CPU and Memory**:
```bash
# Real-time monitoring
docker stats

# Specific container
docker stats postgres --no-stream
```

**Monitor Disk Space**:
```bash
# Check disk usage
df -h

# Check data directory sizes
du -sh data/raw data/cleaned data/curated

# Check PostgreSQL database size
docker-compose exec postgres psql -U banking_user -d banking_dw -c "
  SELECT pg_size_pretty(pg_database_size('banking_dw')) as db_size;
"
```

#### Application Metrics

**1. ETL Pipeline Metrics**
```bash
# Check latest ETL execution
docker-compose exec postgres psql -U banking_user -d banking_dw -c "
  SELECT 
    execution_id,
    pipeline_name,
    status,
    records_processed,
    records_rejected,
    start_time,
    end_time,
    end_time - start_time as duration
  FROM etl_execution_log
  ORDER BY start_time DESC
  LIMIT 5;
"
```

**2. Data Quality Metrics**
```bash
# Check data quality violations
docker-compose exec postgres psql -U banking_user -d banking_dw -c "
  SELECT 
    rule_name,
    severity,
    COUNT(*) as violation_count
  FROM data_quality_violations
  WHERE created_at > NOW() - INTERVAL '24 hours'
  GROUP BY rule_name, severity
  ORDER BY violation_count DESC;
"
```

**3. Model Performance Metrics**
```bash
# Check model performance
docker-compose exec postgres psql -U banking_user -d banking_dw -c "
  SELECT 
    model_name,
    model_version,
    evaluation_date,
    accuracy,
    precision_score,
    recall,
    f1_score
  FROM model_performance_log
  ORDER BY evaluation_date DESC
  LIMIT 5;
"
```

#### Database Metrics

**Connection Pool Status**:
```bash
docker-compose exec postgres psql -U banking_user -d banking_dw -c "
  SELECT 
    count(*) as total_connections,
    count(*) FILTER (WHERE state = 'active') as active,
    count(*) FILTER (WHERE state = 'idle') as idle
  FROM pg_stat_activity
  WHERE datname = 'banking_dw';
"
```

**Table Sizes**:
```bash
docker-compose exec postgres psql -U banking_user -d banking_dw -c "
  SELECT 
    schemaname,
    tablename,
    pg_size_pretty(pg_total_relation_size(schemaname||'.'||tablename)) as size
  FROM pg_tables
  WHERE schemaname = 'public'
  ORDER BY pg_total_relation_size(schemaname||'.'||tablename) DESC
  LIMIT 10;
"
```

**Query Performance**:
```bash
docker-compose exec postgres psql -U banking_user -d banking_dw -c "
  SELECT 
    query,
    calls,
    total_time,
    mean_time,
    max_time
  FROM pg_stat_statements
  ORDER BY mean_time DESC
  LIMIT 10;
"
```

### Monitoring Scripts

**Automated Health Check Script** (`scripts/health_check.sh`):
```bash
#!/bin/bash

echo "=== Platform Health Check ==="
echo ""

# Check Docker services
echo "1. Docker Services:"
docker-compose ps

# Check API health
echo ""
echo "2. API Health:"
curl -s http://localhost:8000/health | jq '.'

# Check database
echo ""
echo "3. Database Health:"
docker-compose exec -T postgres pg_isready -U banking_user

# Check Airflow
echo ""
echo "4. Airflow DAGs:"
curl -s -u admin:admin http://localhost:8080/api/v1/dags | jq '.dags[] | {dag_id, is_paused, is_active}'

# Check disk space
echo ""
echo "5. Disk Space:"
df -h | grep -E "Filesystem|/dev/"

# Check recent pipeline executions
echo ""
echo "6. Recent Pipeline Executions:"
docker-compose exec -T postgres psql -U banking_user -d banking_dw -c "
  SELECT execution_id, pipeline_name, status, start_time
  FROM etl_execution_log
  ORDER BY start_time DESC
  LIMIT 5;
"

echo ""
echo "=== Health Check Complete ==="
```

### Log Monitoring

**View Application Logs**:
```bash
# All logs
docker-compose logs -f

# Specific service
docker-compose logs -f api
docker-compose logs -f airflow-scheduler

# Last N lines
docker-compose logs --tail=100 postgres

# Filter by time
docker-compose logs --since 1h airflow-webserver
```

**View Platform Logs**:
```bash
# ETL logs
tail -f logs/platform.log

# Airflow DAG logs
ls -lh logs/dag_id=etl_pipeline_dag/
tail -f logs/dag_id=etl_pipeline_dag/run_id=*/task_id=*/attempt=*.log
```

**Search Logs for Errors**:
```bash
# Search for errors in last hour
docker-compose logs --since 1h | grep -i error

# Search for specific error code
docker-compose logs | grep "ERROR_CODE"

# Count errors by service
docker-compose logs | grep -i error | cut -d'|' -f1 | sort | uniq -c
```


## Troubleshooting Common Issues

### Service Won't Start

#### Problem: Docker Compose Fails to Start

**Symptoms**:
- `docker-compose up` exits with error
- Services show as "Exited" or "Restarting"

**Diagnosis**:
```bash
# Check service status
docker-compose ps

# Check logs for errors
docker-compose logs

# Check specific service
docker-compose logs postgres
```

**Solutions**:

1. **Port Already in Use**:
```bash
# Find process using port
lsof -i :5432  # Mac/Linux
netstat -ano | findstr :5432  # Windows

# Kill process or change port in docker-compose.yml
```

2. **Insufficient Resources**:
```bash
# Check Docker resources
docker system df

# Increase Docker memory limit
# Docker Desktop → Settings → Resources → Memory (increase to 8GB+)
```

3. **Corrupted Volumes**:
```bash
# Remove and recreate volumes
docker-compose down -v
docker-compose up -d
```

4. **Missing Environment Variables**:
```bash
# Check .env file exists
ls -la .env

# Verify required variables
cat .env | grep -E "POSTGRES_|AIRFLOW_|ENCRYPTION_"
```

#### Problem: PostgreSQL Won't Start

**Symptoms**:
- PostgreSQL container exits immediately
- "database system was interrupted" error

**Diagnosis**:
```bash
docker-compose logs postgres
```

**Solutions**:

1. **Corrupted Data Directory**:
```bash
# Backup and remove data
docker-compose down
mv postgres-data postgres-data.backup
docker-compose up -d postgres
```

2. **Permission Issues**:
```bash
# Fix permissions
docker-compose down
sudo chown -R 999:999 postgres-data
docker-compose up -d postgres
```

3. **Insufficient Disk Space**:
```bash
# Check disk space
df -h

# Clean up old data
bash scripts/run_retention_cleanup.py
```

#### Problem: Airflow Won't Start

**Symptoms**:
- Airflow webserver or scheduler fails
- "Fernet key must be 32 url-safe base64-encoded bytes" error

**Diagnosis**:
```bash
docker-compose logs airflow-webserver
docker-compose logs airflow-scheduler
```

**Solutions**:

1. **Missing Fernet Key**:
```bash
# Generate Fernet key
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"

# Add to .env
echo "AIRFLOW_FERNET_KEY=<generated-key>" >> .env

# Restart Airflow
docker-compose restart airflow-webserver airflow-scheduler
```

2. **Database Not Initialized**:
```bash
# Initialize Airflow database
docker-compose exec airflow-webserver airflow db init

# Create admin user
docker-compose exec airflow-webserver airflow users create \
  --username admin \
  --password admin \
  --firstname Admin \
  --lastname User \
  --role Admin \
  --email admin@example.com
```

3. **DAG Import Errors**:
```bash
# Check DAG errors
docker-compose exec airflow-webserver airflow dags list-import-errors

# Fix DAG syntax errors
python -m py_compile dags/etl_pipeline_dag.py
```

### Pipeline Failures

#### Problem: ETL Pipeline Fails

**Symptoms**:
- Pipeline shows "FAILED" status in Airflow
- Data not appearing in warehouse

**Diagnosis**:
```bash
# Check Airflow task logs
# Navigate to: http://localhost:8080 → DAG → Task → Logs

# Check execution log
docker-compose exec postgres psql -U banking_user -d banking_dw -c "
  SELECT * FROM etl_execution_log
  WHERE status = 'FAILED'
  ORDER BY start_time DESC
  LIMIT 5;
"

# Check error logs
tail -f logs/platform.log | grep ERROR
```

**Solutions**:

1. **Data Quality Violations**:
```bash
# Check violations
docker-compose exec postgres psql -U banking_user -d banking_dw -c "
  SELECT rule_name, severity, COUNT(*)
  FROM data_quality_violations
  WHERE execution_id = '<execution_id>'
  GROUP BY rule_name, severity;
"

# Review rejected records
ls -lh data/error/

# Fix data issues and rerun
bash scripts/trigger_etl_pipeline.sh
```

2. **Database Connection Issues**:
```bash
# Test database connection
docker-compose exec postgres psql -U banking_user -d banking_dw -c "SELECT 1;"

# Check connection pool
docker-compose exec postgres psql -U banking_user -d banking_dw -c "
  SELECT count(*) FROM pg_stat_activity WHERE datname = 'banking_dw';
"

# Restart database if needed
docker-compose restart postgres
```

3. **Out of Memory**:
```bash
# Check memory usage
docker stats --no-stream

# Reduce batch size in .env
echo "ETL_BATCH_SIZE=500" >> .env

# Restart services
docker-compose restart
```

4. **Missing Source Data**:
```bash
# Check raw data exists
ls -lh data/raw/

# Generate sample data if missing
bash scripts/generate_sample_data.sh
```

#### Problem: Feature Engineering Fails

**Symptoms**:
- Feature engineering DAG fails
- ML features not updated

**Diagnosis**:
```bash
# Check Airflow logs
docker-compose logs airflow-scheduler | grep feature_engineering

# Check feature table
docker-compose exec postgres psql -U banking_user -d banking_dw -c "
  SELECT COUNT(*), MAX(as_of_date)
  FROM ml_features;
"
```

**Solutions**:

1. **Missing Transaction Data**:
```bash
# Verify transactions exist
docker-compose exec postgres psql -U banking_user -d banking_dw -c "
  SELECT COUNT(*) FROM fact_transactions;
"

# Run ETL first
bash scripts/trigger_etl_pipeline.sh
```

2. **Calculation Errors**:
```bash
# Check for NULL values
docker-compose exec postgres psql -U banking_user -d banking_dw -c "
  SELECT 
    COUNT(*) FILTER (WHERE transaction_velocity_7d IS NULL) as null_velocity,
    COUNT(*) FILTER (WHERE avg_spend_7d IS NULL) as null_spend
  FROM ml_features;
"

# Rerun feature engineering
bash scripts/trigger_feature_engineering.sh
```

#### Problem: ML Model Training Fails

**Symptoms**:
- ML pipeline DAG fails
- Models not updated

**Diagnosis**:
```bash
# Check model files
ls -lh models/fraud_detection/

# Check training logs
docker-compose logs airflow-scheduler | grep ml_pipeline
```

**Solutions**:

1. **Insufficient Training Data**:
```bash
# Check feature count
docker-compose exec postgres psql -U banking_user -d banking_dw -c "
  SELECT COUNT(*) FROM ml_features;
"

# Need at least 1000 records for training
# Generate more data if needed
bash scripts/generate_sample_data.sh
```

2. **Model File Permissions**:
```bash
# Fix permissions
chmod -R 755 models/
```

3. **Memory Issues**:
```bash
# Reduce training data size
# Edit scripts/train_initial_models.py
# Reduce sample_size parameter
```

### Performance Issues

#### Problem: Slow Queries

**Symptoms**:
- API responses slow
- Dashboard takes long to load

**Diagnosis**:
```bash
# Check slow queries
docker-compose exec postgres psql -U banking_user -d banking_dw -c "
  SELECT 
    query,
    calls,
    mean_time,
    max_time
  FROM pg_stat_statements
  WHERE mean_time > 1000  -- queries taking >1 second
  ORDER BY mean_time DESC
  LIMIT 10;
"

# Check table sizes
docker-compose exec postgres psql -U banking_user -d banking_dw -c "
  SELECT 
    tablename,
    pg_size_pretty(pg_total_relation_size('public.'||tablename)) as size
  FROM pg_tables
  WHERE schemaname = 'public'
  ORDER BY pg_total_relation_size('public.'||tablename) DESC;
"
```

**Solutions**:

1. **Missing Indexes**:
```bash
# Check index usage
docker-compose exec postgres psql -U banking_user -d banking_dw -c "
  SELECT 
    schemaname,
    tablename,
    indexname,
    idx_scan
  FROM pg_stat_user_indexes
  WHERE idx_scan = 0
  ORDER BY pg_relation_size(indexrelid) DESC;
"

# Add indexes if needed (see Scaling section)
```

2. **Outdated Statistics**:
```bash
# Analyze tables
docker-compose exec postgres psql -U banking_user -d banking_dw -c "
  ANALYZE fact_transactions;
  ANALYZE dim_customer;
  ANALYZE dim_account;
"
```

3. **Large Result Sets**:
```bash
# Use pagination in API calls
curl "http://localhost:8000/api/v1/transactions/summary?customer_id=CUST_001&start_date=2024-01-01&end_date=2024-01-31&limit=100&offset=0"
```

#### Problem: High Memory Usage

**Symptoms**:
- Containers using >90% memory
- Out of memory errors

**Diagnosis**:
```bash
# Check memory usage
docker stats --no-stream

# Check PostgreSQL memory
docker-compose exec postgres psql -U banking_user -d banking_dw -c "
  SHOW shared_buffers;
  SHOW work_mem;
"
```

**Solutions**:

1. **Increase Docker Memory**:
```
Docker Desktop → Settings → Resources → Memory
Increase to 8GB or more
```

2. **Optimize PostgreSQL Memory**:
```bash
# Edit docker-compose.yml
# Add under postgres service:
command: >
  postgres
  -c shared_buffers=256MB
  -c work_mem=16MB
  -c maintenance_work_mem=64MB

# Restart
docker-compose restart postgres
```

3. **Reduce Batch Sizes**:
```bash
# Edit .env
echo "ETL_BATCH_SIZE=500" >> .env
echo "FEATURE_BATCH_SIZE=1000" >> .env

# Restart services
docker-compose restart
```

### Data Issues

#### Problem: Data Not Loading

**Symptoms**:
- Empty tables in warehouse
- Zero records processed

**Diagnosis**:
```bash
# Check table counts
docker-compose exec postgres psql -U banking_user -d banking_dw -c "
  SELECT 
    'fact_transactions' as table_name, COUNT(*) FROM fact_transactions
  UNION ALL
  SELECT 'dim_customer', COUNT(*) FROM dim_customer
  UNION ALL
  SELECT 'dim_account', COUNT(*) FROM dim_account;
"

# Check raw data
ls -lh data/raw/
```

**Solutions**:

1. **Run Initial Load**:
```bash
bash scripts/run_initial_load.sh
```

2. **Check Data Format**:
```bash
# Verify CSV format
head -5 data/raw/transactions/*.csv

# Check for encoding issues
file data/raw/transactions/*.csv
```

3. **Manual Load**:
```bash
python scripts/load_all_data.py
```

#### Problem: Duplicate Records

**Symptoms**:
- Duplicate transactions in warehouse
- Incorrect aggregation results

**Diagnosis**:
```bash
# Check for duplicates
docker-compose exec postgres psql -U banking_user -d banking_dw -c "
  SELECT 
    transaction_id,
    COUNT(*) as count
  FROM fact_transactions
  GROUP BY transaction_id
  HAVING COUNT(*) > 1
  LIMIT 10;
"
```

**Solutions**:

1. **Remove Duplicates**:
```bash
# Backup first
docker-compose exec postgres pg_dump -U banking_user banking_dw > backup.sql

# Remove duplicates
docker-compose exec postgres psql -U banking_user -d banking_dw -c "
  DELETE FROM fact_transactions a
  USING fact_transactions b
  WHERE a.transaction_sk > b.transaction_sk
    AND a.transaction_id = b.transaction_id;
"
```

2. **Fix ETL Pipeline**:
```bash
# Check incremental loader state
docker-compose exec postgres psql -U banking_user -d banking_dw -c "
  SELECT * FROM etl_execution_log
  ORDER BY start_time DESC
  LIMIT 10;
"

# Reset state if needed
# Edit src/etl/state_store.py
```


## Backup and Recovery

### Backup Strategy

#### Full Backup Schedule

- **Daily**: Full database backup at 2 AM
- **Hourly**: Incremental backups during business hours
- **Weekly**: Full system backup (database + files)
- **Monthly**: Archive backup to cold storage

#### What to Backup

1. **PostgreSQL Database** (Critical)
   - All tables and indexes
   - Metadata tables
   - User accounts and permissions

2. **Raw Zone Data** (Critical)
   - Original source files
   - Immutable audit trail

3. **Models** (Important)
   - Trained ML models
   - Model metadata and versions

4. **Configuration** (Important)
   - Environment variables (.env)
   - Configuration files (config/)
   - DAG definitions (dags/)

5. **Logs** (Optional)
   - Application logs
   - Audit logs

### Database Backup

#### Manual Backup

**Full Database Backup**:
```bash
# Create backup directory
mkdir -p backups/$(date +%Y%m%d)

# Backup database
docker-compose exec -T postgres pg_dump -U banking_user banking_dw \
  > backups/$(date +%Y%m%d)/banking_dw_$(date +%Y%m%d_%H%M%S).sql

# Compress backup
gzip backups/$(date +%Y%m%d)/banking_dw_*.sql
```

**Backup Specific Tables**:
```bash
# Backup fact table only
docker-compose exec -T postgres pg_dump -U banking_user -t fact_transactions banking_dw \
  > backups/fact_transactions_$(date +%Y%m%d).sql
```

**Backup with Custom Format** (faster restore):
```bash
docker-compose exec -T postgres pg_dump -U banking_user -Fc banking_dw \
  > backups/banking_dw_$(date +%Y%m%d).dump
```

#### Automated Backup Script

Create `scripts/backup_database.sh`:
```bash
#!/bin/bash

BACKUP_DIR="backups/$(date +%Y%m%d)"
BACKUP_FILE="banking_dw_$(date +%Y%m%d_%H%M%S).sql"
RETENTION_DAYS=30

# Create backup directory
mkdir -p "$BACKUP_DIR"

# Perform backup
echo "Starting database backup..."
docker-compose exec -T postgres pg_dump -U banking_user banking_dw \
  > "$BACKUP_DIR/$BACKUP_FILE"

# Compress backup
echo "Compressing backup..."
gzip "$BACKUP_DIR/$BACKUP_FILE"

# Verify backup
if [ -f "$BACKUP_DIR/$BACKUP_FILE.gz" ]; then
  echo "Backup successful: $BACKUP_DIR/$BACKUP_FILE.gz"
  SIZE=$(du -h "$BACKUP_DIR/$BACKUP_FILE.gz" | cut -f1)
  echo "Backup size: $SIZE"
else
  echo "Backup failed!"
  exit 1
fi

# Clean up old backups
echo "Cleaning up old backups..."
find backups/ -name "*.sql.gz" -mtime +$RETENTION_DAYS -delete

echo "Backup complete!"
```

**Schedule with Cron**:
```bash
# Edit crontab
crontab -e

# Add daily backup at 2 AM
0 2 * * * /path/to/scripts/backup_database.sh >> /path/to/logs/backup.log 2>&1
```

### File System Backup

**Backup Raw Zone**:
```bash
# Create archive
tar -czf backups/raw_zone_$(date +%Y%m%d).tar.gz data/raw/

# Verify archive
tar -tzf backups/raw_zone_$(date +%Y%m%d).tar.gz | head
```

**Backup Models**:
```bash
tar -czf backups/models_$(date +%Y%m%d).tar.gz models/
```

**Backup Configuration**:
```bash
tar -czf backups/config_$(date +%Y%m%d).tar.gz \
  .env config/ dags/ scripts/
```

### Database Restore

#### Restore from SQL Backup

**Full Restore**:
```bash
# Stop services
docker-compose down

# Start only PostgreSQL
docker-compose up -d postgres

# Wait for PostgreSQL to be ready
sleep 10

# Drop and recreate database
docker-compose exec postgres psql -U banking_user -c "DROP DATABASE IF EXISTS banking_dw;"
docker-compose exec postgres psql -U banking_user -c "CREATE DATABASE banking_dw;"

# Restore from backup
gunzip -c backups/20240115/banking_dw_20240115_020000.sql.gz | \
  docker-compose exec -T postgres psql -U banking_user banking_dw

# Verify restore
docker-compose exec postgres psql -U banking_user -d banking_dw -c "
  SELECT COUNT(*) FROM fact_transactions;
"

# Start all services
docker-compose up -d
```

**Restore Specific Table**:
```bash
# Restore single table
gunzip -c backups/fact_transactions_20240115.sql.gz | \
  docker-compose exec -T postgres psql -U banking_user banking_dw
```

#### Restore from Custom Format

```bash
# Restore from .dump file
docker-compose exec -T postgres pg_restore -U banking_user -d banking_dw \
  < backups/banking_dw_20240115.dump

# Restore with parallel jobs (faster)
docker-compose exec -T postgres pg_restore -U banking_user -d banking_dw -j 4 \
  < backups/banking_dw_20240115.dump
```

### Point-in-Time Recovery

**Enable WAL Archiving** (for PITR):

Edit `docker-compose.yml`:
```yaml
postgres:
  command: >
    postgres
    -c wal_level=replica
    -c archive_mode=on
    -c archive_command='cp %p /var/lib/postgresql/wal_archive/%f'
  volumes:
    - ./wal_archive:/var/lib/postgresql/wal_archive
```

**Perform PITR**:
```bash
# Restore base backup
gunzip -c backups/banking_dw_base.sql.gz | \
  docker-compose exec -T postgres psql -U banking_user banking_dw

# Apply WAL files up to specific time
docker-compose exec postgres pg_restore \
  --target-time='2024-01-15 10:30:00' \
  /var/lib/postgresql/wal_archive
```

### File System Restore

**Restore Raw Zone**:
```bash
# Extract archive
tar -xzf backups/raw_zone_20240115.tar.gz

# Verify files
ls -lh data/raw/
```

**Restore Models**:
```bash
tar -xzf backups/models_20240115.tar.gz
```

**Restore Configuration**:
```bash
tar -xzf backups/config_20240115.tar.gz
```

### Backup Verification

**Test Restore Procedure**:
```bash
# Create test environment
docker-compose -f docker-compose.test.yml up -d

# Restore backup to test environment
gunzip -c backups/latest.sql.gz | \
  docker-compose -f docker-compose.test.yml exec -T postgres psql -U banking_user banking_dw

# Verify data integrity
docker-compose -f docker-compose.test.yml exec postgres psql -U banking_user -d banking_dw -c "
  SELECT 
    'fact_transactions' as table_name, COUNT(*) as count FROM fact_transactions
  UNION ALL
  SELECT 'dim_customer', COUNT(*) FROM dim_customer;
"

# Clean up test environment
docker-compose -f docker-compose.test.yml down -v
```

### Backup Best Practices

1. **Test Restores Regularly**
   - Monthly restore test to verify backup integrity
   - Document restore time for RTO planning

2. **Multiple Backup Locations**
   - Local backups for quick restore
   - Remote backups for disaster recovery
   - Cloud storage for long-term retention

3. **Encryption**
   - Encrypt backups at rest
   - Use secure transfer protocols (SFTP, S3 with encryption)

4. **Monitoring**
   - Alert on backup failures
   - Monitor backup size trends
   - Track backup duration

5. **Documentation**
   - Document backup procedures
   - Maintain restore runbook
   - Update contact information

## Scaling and Performance Tuning

### Vertical Scaling

#### Increase Container Resources

**Edit `docker-compose.yml`**:
```yaml
postgres:
  deploy:
    resources:
      limits:
        cpus: '4'
        memory: 8G
      reservations:
        cpus: '2'
        memory: 4G
```

#### PostgreSQL Configuration Tuning

**For 8GB RAM System**:
```yaml
postgres:
  command: >
    postgres
    -c shared_buffers=2GB
    -c effective_cache_size=6GB
    -c maintenance_work_mem=512MB
    -c checkpoint_completion_target=0.9
    -c wal_buffers=16MB
    -c default_statistics_target=100
    -c random_page_cost=1.1
    -c effective_io_concurrency=200
    -c work_mem=32MB
    -c min_wal_size=1GB
    -c max_wal_size=4GB
    -c max_worker_processes=4
    -c max_parallel_workers_per_gather=2
    -c max_parallel_workers=4
```

**For 16GB RAM System**:
```yaml
postgres:
  command: >
    postgres
    -c shared_buffers=4GB
    -c effective_cache_size=12GB
    -c maintenance_work_mem=1GB
    -c work_mem=64MB
```

### Horizontal Scaling

#### Read Replicas

**Add Read Replica** in `docker-compose.yml`:
```yaml
postgres-replica:
  image: postgres:15
  environment:
    POSTGRES_USER: banking_user
    POSTGRES_PASSWORD: banking_pass
  command: >
    postgres
    -c hot_standby=on
  volumes:
    - postgres-replica-data:/var/lib/postgresql/data
```

**Configure Replication**:
```bash
# On primary
docker-compose exec postgres psql -U banking_user -c "
  CREATE USER replicator WITH REPLICATION ENCRYPTED PASSWORD 'repl_pass';
"

# Configure pg_hba.conf for replication
docker-compose exec postgres bash -c "
  echo 'host replication replicator 0.0.0.0/0 md5' >> /var/lib/postgresql/data/pg_hba.conf
"

# Restart primary
docker-compose restart postgres
```

#### API Scaling

**Multiple API Instances** with Load Balancer:
```yaml
api:
  deploy:
    replicas: 3
  
nginx:
  image: nginx:latest
  ports:
    - "8000:80"
  volumes:
    - ./nginx.conf:/etc/nginx/nginx.conf
  depends_on:
    - api
```

**nginx.conf**:
```nginx
upstream api_backend {
  server api:8000;
  server api:8001;
  server api:8002;
}

server {
  listen 80;
  location / {
    proxy_pass http://api_backend;
  }
}
```

#### Airflow Scaling

**Multiple Workers**:
```yaml
airflow-worker:
  <<: *airflow-common
  command: celery worker
  deploy:
    replicas: 3
```

### Query Optimization

#### Add Indexes

**Identify Missing Indexes**:
```sql
-- Check index usage
SELECT 
  schemaname,
  tablename,
  indexname,
  idx_scan,
  idx_tup_read,
  idx_tup_fetch
FROM pg_stat_user_indexes
WHERE idx_scan = 0
ORDER BY pg_relation_size(indexrelid) DESC;
```

**Add Indexes for Common Queries**:
```sql
-- Transaction queries by customer and date
CREATE INDEX idx_fact_trans_cust_date 
ON fact_transactions(customer_sk, date_sk);

-- Transaction queries by amount range
CREATE INDEX idx_fact_trans_amount_range 
ON fact_transactions(amount) 
WHERE amount > 1000;

-- Customer queries by risk rating
CREATE INDEX idx_dim_customer_risk 
ON dim_customer(risk_rating) 
WHERE is_current = TRUE;
```

#### Partition Tables

**Partition fact_transactions by Month**:
```sql
-- Create partitioned table
CREATE TABLE fact_transactions_partitioned (
  LIKE fact_transactions INCLUDING ALL
) PARTITION BY RANGE (date_sk);

-- Create monthly partitions
CREATE TABLE fact_transactions_202401 
PARTITION OF fact_transactions_partitioned
FOR VALUES FROM (20240101) TO (20240201);

CREATE TABLE fact_transactions_202402 
PARTITION OF fact_transactions_partitioned
FOR VALUES FROM (20240201) TO (20240301);

-- Migrate data
INSERT INTO fact_transactions_partitioned 
SELECT * FROM fact_transactions;
```

#### Materialized Views

**Create Materialized Views for Aggregations**:
```sql
-- Daily transaction volume
CREATE MATERIALIZED VIEW mv_daily_volume AS
SELECT 
  d.full_date,
  c.channel_name,
  COUNT(*) as transaction_count,
  SUM(f.amount) as total_amount
FROM fact_transactions f
JOIN dim_date d ON f.date_sk = d.date_sk
JOIN dim_channel c ON f.channel_sk = c.channel_sk
GROUP BY d.full_date, c.channel_name;

CREATE INDEX ON mv_daily_volume(full_date);

-- Refresh daily
REFRESH MATERIALIZED VIEW CONCURRENTLY mv_daily_volume;
```

### Caching Strategy

#### Application-Level Caching

**Add Redis for Caching**:
```yaml
redis:
  image: redis:7
  ports:
    - "6379:6379"
  volumes:
    - redis-data:/data
```

**Cache API Responses**:
```python
import redis
import json

redis_client = redis.Redis(host='redis', port=6379, db=0)

def get_risk_score(customer_id):
    # Check cache
    cache_key = f"risk_score:{customer_id}"
    cached = redis_client.get(cache_key)
    if cached:
        return json.loads(cached)
    
    # Query database
    risk_score = query_database(customer_id)
    
    # Cache for 1 hour
    redis_client.setex(cache_key, 3600, json.dumps(risk_score))
    
    return risk_score
```

### Performance Monitoring

**Enable pg_stat_statements**:
```sql
CREATE EXTENSION IF NOT EXISTS pg_stat_statements;
```

**Monitor Slow Queries**:
```sql
SELECT 
  query,
  calls,
  total_time,
  mean_time,
  max_time,
  stddev_time
FROM pg_stat_statements
WHERE mean_time > 1000  -- queries taking >1 second
ORDER BY mean_time DESC
LIMIT 20;
```

**Monitor Table Bloat**:
```sql
SELECT 
  schemaname,
  tablename,
  pg_size_pretty(pg_total_relation_size(schemaname||'.'||tablename)) as size,
  n_dead_tup,
  n_live_tup,
  ROUND(n_dead_tup * 100.0 / NULLIF(n_live_tup + n_dead_tup, 0), 2) as dead_ratio
FROM pg_stat_user_tables
WHERE n_dead_tup > 1000
ORDER BY n_dead_tup DESC;
```

**Vacuum and Analyze**:
```bash
# Manual vacuum
docker-compose exec postgres psql -U banking_user -d banking_dw -c "
  VACUUM ANALYZE fact_transactions;
"

# Enable autovacuum (should be on by default)
docker-compose exec postgres psql -U banking_user -d banking_dw -c "
  ALTER TABLE fact_transactions SET (autovacuum_enabled = true);
"
```


## Maintenance Procedures

### Routine Maintenance

#### Daily Tasks

1. **Health Check**
```bash
bash scripts/health_check.sh
```

2. **Check Pipeline Status**
```bash
curl -u admin:admin http://localhost:8000/api/v1/pipeline/status
```

3. **Review Error Logs**
```bash
docker-compose logs --since 24h | grep -i error | wc -l
```

4. **Monitor Disk Space**
```bash
df -h
du -sh data/raw data/cleaned data/curated
```

#### Weekly Tasks

1. **Review Data Quality Metrics**
```bash
docker-compose exec postgres psql -U banking_user -d banking_dw -c "
  SELECT 
    DATE(created_at) as date,
    rule_name,
    COUNT(*) as violations
  FROM data_quality_violations
  WHERE created_at > NOW() - INTERVAL '7 days'
  GROUP BY DATE(created_at), rule_name
  ORDER BY date DESC, violations DESC;
"
```

2. **Check Model Performance**
```bash
docker-compose exec postgres psql -U banking_user -d banking_dw -c "
  SELECT 
    model_name,
    model_version,
    evaluation_date,
    accuracy,
    f1_score
  FROM model_performance_log
  WHERE evaluation_date > NOW() - INTERVAL '7 days'
  ORDER BY evaluation_date DESC;
"
```

3. **Review Audit Trail**
```bash
docker-compose exec postgres psql -U banking_user -d banking_dw -c "
  SELECT 
    action,
    COUNT(*) as count
  FROM audit_trail
  WHERE timestamp > NOW() - INTERVAL '7 days'
  GROUP BY action
  ORDER BY count DESC;
"
```

4. **Vacuum Database**
```bash
docker-compose exec postgres psql -U banking_user -d banking_dw -c "
  VACUUM ANALYZE;
"
```

#### Monthly Tasks

1. **Full Database Backup**
```bash
bash scripts/backup_database.sh
```

2. **Archive Old Data**
```bash
bash scripts/run_retention_cleanup.py
```

3. **Review and Optimize Indexes**
```bash
docker-compose exec postgres psql -U banking_user -d banking_dw -c "
  SELECT 
    schemaname,
    tablename,
    indexname,
    idx_scan,
    pg_size_pretty(pg_relation_size(indexrelid)) as size
  FROM pg_stat_user_indexes
  ORDER BY pg_relation_size(indexrelid) DESC
  LIMIT 20;
"
```

4. **Update Statistics**
```bash
docker-compose exec postgres psql -U banking_user -d banking_dw -c "
  ANALYZE;
"
```

5. **Review Security Events**
```bash
docker-compose exec postgres psql -U banking_user -d banking_dw -c "
  SELECT 
    action,
    COUNT(*) as count
  FROM audit_trail
  WHERE action LIKE '%SECURITY%'
    AND timestamp > NOW() - INTERVAL '30 days'
  GROUP BY action;
"
```

### Upgrade Procedures

#### Upgrade Docker Images

```bash
# Pull latest images
docker-compose pull

# Stop services
docker-compose down

# Start with new images
docker-compose up -d

# Verify services
docker-compose ps
```

#### Upgrade PostgreSQL

**Before Upgrade**:
1. Backup database
2. Test upgrade in non-production environment
3. Plan downtime window

**Upgrade Steps**:
```bash
# Backup database
bash scripts/backup_database.sh

# Stop services
docker-compose down

# Update PostgreSQL version in docker-compose.yml
# FROM: image: postgres:15
# TO:   image: postgres:16

# Start PostgreSQL
docker-compose up -d postgres

# Check logs for upgrade messages
docker-compose logs postgres

# Verify version
docker-compose exec postgres psql -U banking_user -c "SELECT version();"

# Start all services
docker-compose up -d
```

#### Upgrade Python Dependencies

```bash
# Update requirements.txt
pip list --outdated

# Update specific package
pip install --upgrade pandas

# Regenerate requirements.txt
pip freeze > requirements.txt

# Rebuild Docker image
docker-compose build

# Restart services
docker-compose up -d
```

### Data Retention and Cleanup

#### Configure Retention Policies

Edit `config/config.yaml`:
```yaml
retention:
  raw_zone_days: 90
  cleaned_zone_days: 30
  audit_trail_days: 2555  # 7 years
  error_zone_days: 30
  logs_days: 90
```

#### Run Cleanup Script

```bash
# Dry run (show what would be deleted)
python scripts/run_retention_cleanup.py --dry-run

# Execute cleanup
python scripts/run_retention_cleanup.py

# Check results
docker-compose logs | grep "Cleanup complete"
```

#### Manual Cleanup

**Clean Old Raw Files**:
```bash
# Delete files older than 90 days
find data/raw/ -type f -mtime +90 -delete

# Verify
ls -lh data/raw/
```

**Clean Old Logs**:
```bash
# Delete logs older than 90 days
find logs/ -type f -name "*.log" -mtime +90 -delete
```

**Clean Docker Resources**:
```bash
# Remove unused images
docker image prune -a

# Remove unused volumes
docker volume prune

# Remove unused networks
docker network prune

# Full cleanup
docker system prune -a --volumes
```

## Alerting and Notifications

### Configure Email Alerts

**Airflow Email Configuration**:

Edit `docker-compose.yml`:
```yaml
airflow-webserver:
  environment:
    AIRFLOW__SMTP__SMTP_HOST: smtp.gmail.com
    AIRFLOW__SMTP__SMTP_PORT: 587
    AIRFLOW__SMTP__SMTP_USER: your-email@gmail.com
    AIRFLOW__SMTP__SMTP_PASSWORD: your-app-password
    AIRFLOW__SMTP__SMTP_MAIL_FROM: your-email@gmail.com
```

**Configure DAG Alerts**:
```python
# In dags/etl_pipeline_dag.py
default_args = {
    'email': ['ops-team@example.com'],
    'email_on_failure': True,
    'email_on_retry': False,
}
```

### Alert Rules

#### Critical Alerts (Immediate Response)

1. **Pipeline Failure**
   - ETL pipeline fails 3 times in a row
   - Action: Investigate logs, fix issue, rerun

2. **Database Connection Lost**
   - Cannot connect to PostgreSQL
   - Action: Check database status, restart if needed

3. **Disk Space Critical (<10%)**
   - Disk usage >90%
   - Action: Clean up old data, expand storage

4. **Security Breach Attempt**
   - Multiple failed authentication attempts
   - Action: Review audit logs, block IP if needed

#### Warning Alerts (Review Within 1 Hour)

1. **Data Quality Degradation**
   - Violation rate >5%
   - Action: Review data quality report, investigate source

2. **Model Performance Degradation**
   - Accuracy drops >5%
   - Action: Review model metrics, consider retraining

3. **High Memory Usage (>85%)**
   - Container memory usage high
   - Action: Monitor, optimize queries, scale if needed

4. **Slow Queries**
   - Query execution time >10 seconds
   - Action: Review query, add indexes, optimize

#### Info Alerts (Daily Review)

1. **Pipeline Success**
   - Daily summary of successful runs

2. **Data Quality Report**
   - Daily data quality metrics

3. **System Health Report**
   - Daily health check summary

### Monitoring Dashboard

**Grafana Setup** (Optional):

```yaml
# Add to docker-compose.yml
grafana:
  image: grafana/grafana:latest
  ports:
    - "3001:3000"
  environment:
    GF_SECURITY_ADMIN_PASSWORD: admin
  volumes:
    - grafana-data:/var/lib/grafana
```

**Prometheus for Metrics** (Optional):

```yaml
prometheus:
  image: prom/prometheus:latest
  ports:
    - "9090:9090"
  volumes:
    - ./prometheus.yml:/etc/prometheus/prometheus.yml
    - prometheus-data:/prometheus
```

## Security Operations

### Security Monitoring

#### Review Access Logs

```bash
# Recent access attempts
docker-compose exec postgres psql -U banking_user -d banking_dw -c "
  SELECT 
    user_id,
    action,
    resource_type,
    timestamp
  FROM audit_trail
  WHERE timestamp > NOW() - INTERVAL '24 hours'
  ORDER BY timestamp DESC
  LIMIT 50;
"
```

#### Check Failed Authentication

```bash
# Failed login attempts
docker-compose logs api | grep "authentication failed"

# Count by IP
docker-compose logs api | grep "authentication failed" | \
  awk '{print $NF}' | sort | uniq -c | sort -rn
```

#### Review Security Events

```bash
docker-compose exec postgres psql -U banking_user -d banking_dw -c "
  SELECT 
    user_id,
    details->>'event_type' as event_type,
    details->>'ip_address' as ip_address,
    timestamp
  FROM audit_trail
  WHERE action = 'SECURITY_EVENT'
    AND timestamp > NOW() - INTERVAL '7 days'
  ORDER BY timestamp DESC;
"
```

### Security Hardening

#### Change Default Passwords

```bash
# Generate strong password
openssl rand -base64 32

# Update .env
nano .env
# Change POSTGRES_PASSWORD, JWT_SECRET_KEY, etc.

# Restart services
docker-compose down
docker-compose up -d
```

#### Rotate Encryption Keys

```bash
# Generate new Fernet key
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"

# Update .env with new key
# Re-encrypt sensitive data with new key
python scripts/rotate_encryption_keys.py
```

#### Update SSL Certificates

```bash
# Generate new certificates
openssl req -x509 -nodes -days 365 -newkey rsa:2048 \
  -keyout certs/server.key -out certs/server.crt

# Update docker-compose.yml to use new certs
# Restart services
docker-compose restart
```

### Compliance Audits

#### Generate Audit Report

```bash
# Access report
docker-compose exec postgres psql -U banking_user -d banking_dw -c "
  COPY (
    SELECT 
      user_id,
      resource_type,
      action,
      timestamp
    FROM audit_trail
    WHERE timestamp BETWEEN '2024-01-01' AND '2024-01-31'
    ORDER BY timestamp
  ) TO STDOUT WITH CSV HEADER
" > audit_report_202401.csv
```

#### Data Lineage Report

```bash
# Lineage for specific record
docker-compose exec postgres psql -U banking_user -d banking_dw -c "
  SELECT 
    source_path,
    destination_path,
    transformation_type,
    execution_id,
    created_at
  FROM data_lineage
  WHERE destination_path LIKE '%TXN_12345%'
  ORDER BY created_at;
"
```

## Disaster Recovery

### Disaster Recovery Plan

#### Recovery Time Objective (RTO)

- **Critical Services**: 1 hour
- **Full Platform**: 4 hours

#### Recovery Point Objective (RPO)

- **Database**: 1 hour (hourly backups)
- **Raw Data**: 0 (immutable, always available)

### Disaster Scenarios

#### Scenario 1: Database Corruption

**Recovery Steps**:
1. Stop all services
2. Restore database from latest backup
3. Replay transactions from Raw zone if needed
4. Verify data integrity
5. Restart services

**Commands**:
```bash
# Stop services
docker-compose down

# Restore database
gunzip -c backups/latest.sql.gz | \
  docker-compose exec -T postgres psql -U banking_user banking_dw

# Verify
docker-compose exec postgres psql -U banking_user -d banking_dw -c "
  SELECT COUNT(*) FROM fact_transactions;
"

# Restart
docker-compose up -d
```

#### Scenario 2: Complete System Failure

**Recovery Steps**:
1. Provision new infrastructure
2. Install Docker and Docker Compose
3. Clone repository
4. Restore configuration files
5. Restore database backup
6. Restore raw data files
7. Restore ML models
8. Start services
9. Verify functionality

**Estimated Time**: 4 hours

#### Scenario 3: Data Center Failure

**Recovery Steps**:
1. Failover to backup data center
2. Restore from offsite backups
3. Update DNS/load balancer
4. Verify services
5. Monitor for issues

**Prerequisites**:
- Offsite backups (S3, Azure Blob, etc.)
- Backup data center provisioned
- Documented failover procedures

### Testing Disaster Recovery

**Quarterly DR Test**:
```bash
# 1. Create test environment
docker-compose -f docker-compose.dr-test.yml up -d

# 2. Restore from backup
gunzip -c backups/latest.sql.gz | \
  docker-compose -f docker-compose.dr-test.yml exec -T postgres psql -U banking_user banking_dw

# 3. Verify data
docker-compose -f docker-compose.dr-test.yml exec postgres psql -U banking_user -d banking_dw -c "
  SELECT COUNT(*) FROM fact_transactions;
"

# 4. Test API
curl http://localhost:8001/health

# 5. Document results
echo "DR Test $(date): SUCCESS" >> dr_test_log.txt

# 6. Clean up
docker-compose -f docker-compose.dr-test.yml down -v
```

---

## Summary

This operations guide provides comprehensive procedures for:

- **Monitoring**: Health checks, metrics, logs, and dashboards
- **Troubleshooting**: Common issues and their solutions
- **Backup/Recovery**: Database and file system backup procedures
- **Scaling**: Vertical and horizontal scaling strategies
- **Maintenance**: Routine tasks and upgrade procedures
- **Alerting**: Alert configuration and response procedures
- **Security**: Security monitoring and hardening
- **Disaster Recovery**: DR planning and testing

For additional support, refer to:
- [README](../README.md) - Quick start and setup
- [Architecture Documentation](architecture.md) - System architecture
- [API Documentation](api_documentation.md) - API reference
- [Configuration Guide](CONFIGURATION.md) - Configuration options

**Last Updated**: 2024-01-15  
**Version**: 1.0.0
