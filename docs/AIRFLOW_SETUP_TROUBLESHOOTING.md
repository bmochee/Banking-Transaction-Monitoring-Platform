# Airflow Setup Troubleshooting Guide

This document covers common issues encountered when setting up Airflow and their solutions.

## Issue 1: "Error! Please contact server admin" on Airflow UI

### Symptoms
- Airflow webserver container is running
- Accessing http://localhost:8080 shows error page
- Error message: "Ooops! Something bad has happened"

### Root Cause
Missing or empty `AIRFLOW__WEBSERVER__SECRET_KEY` environment variable, which is required for Flask session management.

### Error in Logs
```
AttributeError: 'NoneType' object has no attribute 'sign'
```

### Solution

1. **Generate required keys**:
   ```bash
   # Generate Fernet key
   python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
   
   # Generate secret key
   python -c "import secrets; print(secrets.token_hex(32))"
   ```

2. **Create `.env` file** with the generated keys:
   ```bash
   # Copy from example
   cp .env.example .env
   
   # Edit .env and add the keys:
   AIRFLOW_FERNET_KEY=<generated-fernet-key>
   AIRFLOW_SECRET_KEY=<generated-secret-key>
   ```

3. **Restart Airflow services**:
   ```bash
   docker-compose restart airflow-webserver airflow-scheduler
   ```

4. **Verify services are healthy**:
   ```bash
   docker ps
   ```

## Issue 2: "You need to initialize the database"

### Symptoms
- Airflow containers exit immediately after starting
- Error in logs: "ERROR: You need to initialize the database"

### Solution

1. **Initialize Airflow database**:
   ```bash
   docker-compose run --rm airflow-webserver airflow db init
   ```

2. **Create admin user**:
   ```bash
   docker-compose run --rm airflow-webserver airflow users create \
     --username admin \
     --firstname Admin \
     --lastname User \
     --role Admin \
     --email admin@example.com \
     --password admin
   ```

3. **Start services**:
   ```bash
   docker-compose up -d
   ```

## Issue 3: DAGs Not Appearing in UI

### Symptoms
- Airflow UI loads successfully
- No DAGs are visible in the UI
- DAG files exist in `dags/` directory

### Solution

1. **Check for syntax errors in DAG files**:
   ```bash
   python dags/etl_pipeline_dag.py
   python dags/feature_engineering_dag.py
   python dags/ml_pipeline_dag.py
   ```

2. **Check scheduler logs**:
   ```bash
   docker logs airflow-scheduler --tail 50
   ```

3. **Verify DAG directory is mounted**:
   ```bash
   docker exec airflow-scheduler ls -la /opt/airflow/dags
   ```

4. **Restart scheduler**:
   ```bash
   docker restart airflow-scheduler
   ```

5. **Wait for DAG parsing** (can take 30-60 seconds):
   ```bash
   # Check if DAGs are being parsed
   docker exec airflow-scheduler airflow dags list
   ```

## Issue 4: Container Exits with Code 1

### Symptoms
- Container starts but exits immediately
- `docker ps` doesn't show the container
- `docker ps -a` shows container with "Exited (1)"

### Solution

1. **Check container logs**:
   ```bash
   docker logs <container-name>
   ```

2. **Common causes**:
   - Missing environment variables
   - Database connection issues
   - Port conflicts
   - Missing dependencies

3. **Verify environment variables**:
   ```bash
   docker-compose config
   ```

4. **Check database connectivity**:
   ```bash
   docker exec airflow-postgres pg_isready -U airflow
   ```

## Issue 5: Port Already in Use

### Symptoms
- Error: "port is already allocated"
- Container fails to start

### Solution

1. **Check what's using the port**:
   ```bash
   # Windows
   netstat -ano | findstr :8080
   
   # Linux/Mac
   lsof -i :8080
   ```

2. **Stop conflicting service** or **change port in docker-compose.yml**:
   ```yaml
   ports:
     - "8081:8080"  # Use different host port
   ```

3. **Restart services**:
   ```bash
   docker-compose down
   docker-compose up -d
   ```

## Issue 6: Database Connection Errors

### Symptoms
- Tasks fail with database connection errors
- Error: "could not connect to server"

### Solution

1. **Verify PostgreSQL is running**:
   ```bash
   docker ps | grep postgres
   ```

2. **Check PostgreSQL health**:
   ```bash
   docker exec banking-postgres pg_isready -U banking_user
   ```

3. **Verify connection string**:
   ```bash
   # Check environment variables
   docker exec airflow-webserver env | grep POSTGRES
   ```

4. **Test connection from Airflow container**:
   ```bash
   docker exec airflow-webserver python -c "
   import psycopg2
   conn = psycopg2.connect(
       host='postgres',
       port=5432,
       user='banking_user',
       password='banking_pass',
       database='banking_dw'
   )
   print('Connection successful')
   "
   ```

## Issue 7: Slow DAG Loading

### Symptoms
- DAGs take a long time to appear in UI
- Scheduler seems slow

### Solution

1. **Reduce DAG parsing interval** (in docker-compose.yml):
   ```yaml
   environment:
     AIRFLOW__SCHEDULER__DAG_DIR_LIST_INTERVAL: 30
   ```

2. **Check for heavy imports in DAG files**:
   - Avoid expensive operations at module level
   - Use lazy imports where possible

3. **Increase scheduler resources**:
   ```yaml
   deploy:
     resources:
       limits:
         cpus: '2'
         memory: 2G
   ```

## Complete Setup Checklist

Use this checklist to ensure proper setup:

- [ ] Docker and Docker Compose installed
- [ ] `.env` file created with all required keys
- [ ] Airflow database initialized (`airflow db init`)
- [ ] Admin user created
- [ ] All containers running (`docker ps`)
- [ ] All containers healthy (health status shows "healthy")
- [ ] Airflow UI accessible at http://localhost:8080
- [ ] Can login with admin credentials
- [ ] DAGs visible in UI (may take 30-60 seconds)
- [ ] No errors in container logs

## Verification Commands

Run these commands to verify everything is working:

```bash
# 1. Check all containers are running
docker ps

# 2. Verify orchestration readiness
python scripts/verify_orchestration_ready.py

# 3. Check Airflow webserver logs
docker logs airflow-webserver --tail 50

# 4. Check Airflow scheduler logs
docker logs airflow-scheduler --tail 50

# 5. List DAGs
docker exec airflow-scheduler airflow dags list

# 6. Test database connection
docker exec banking-postgres pg_isready -U banking_user
```

## Getting Help

If you're still experiencing issues:

1. **Collect information**:
   - Container logs: `docker logs <container-name>`
   - Docker Compose config: `docker-compose config`
   - Environment variables: `docker exec <container> env`

2. **Check documentation**:
   - [Airflow Documentation](https://airflow.apache.org/docs/)
   - [Docker Compose Documentation](https://docs.docker.com/compose/)

3. **Search for similar issues**:
   - [Airflow GitHub Issues](https://github.com/apache/airflow/issues)
   - [Stack Overflow](https://stackoverflow.com/questions/tagged/airflow)

4. **Review project documentation**:
   - `docs/orchestration_testing_guide.md`
   - `docs/CHECKPOINT_12_ORCHESTRATION.md`
   - `scripts/README.md`

## Quick Reset

If all else fails, perform a complete reset:

```bash
# 1. Stop all containers
docker-compose down

# 2. Remove volumes (WARNING: This deletes all data)
docker-compose down -v

# 3. Remove .env file
rm .env

# 4. Regenerate keys and create new .env
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
python -c "import secrets; print(secrets.token_hex(32))"
# Add keys to new .env file

# 5. Start fresh
docker-compose up -d

# 6. Initialize database
docker-compose run --rm airflow-webserver airflow db init

# 7. Create admin user
docker-compose run --rm airflow-webserver airflow users create \
  --username admin --firstname Admin --lastname User \
  --role Admin --email admin@example.com --password admin

# 8. Restart services
docker-compose restart airflow-webserver airflow-scheduler

# 9. Verify
python scripts/verify_orchestration_ready.py
```

## Prevention

To avoid these issues in the future:

1. **Always create `.env` file** before starting services
2. **Initialize database** before first run
3. **Check logs** if containers exit unexpectedly
4. **Verify health** before assuming services are ready
5. **Wait for DAG parsing** (30-60 seconds after startup)
6. **Keep backups** of working `.env` files
7. **Document custom configurations**

## Summary

Most Airflow setup issues are related to:
1. Missing environment variables (especially secret keys)
2. Uninitialized database
3. Port conflicts
4. Database connection issues

Following the setup steps in order and verifying each step will prevent most issues.
