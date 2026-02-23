# Banking Transaction Monitoring Platform

A production-ready data engineering system for collecting, processing, and analyzing banking transaction data with comprehensive ETL pipelines, data quality enforcement, and machine learning capabilities.

## Table of Contents

- [Overview](#overview)
- [Architecture](#architecture)
- [Prerequisites](#prerequisites)
- [Quick Start](#quick-start)
- [Detailed Setup](#detailed-setup)
- [Accessing Services](#accessing-services)
- [Running the Platform](#running-the-platform)
- [Development Setup](#development-setup)
- [Testing](#testing)
- [Troubleshooting](#troubleshooting)
- [Documentation](#documentation)

## Overview

The Banking Transaction Monitoring Platform is a comprehensive data engineering solution that:

- Processes banking transaction data through a three-zone architecture (Raw/Cleaned/Curated)
- Implements robust ETL pipelines with data quality enforcement
- Provides a dimensional data warehouse for analytics
- Includes machine learning models for fraud detection and risk scoring
- Offers REST API and web dashboard for monitoring and insights
- Ensures security with RBAC, encryption, and audit trails

## Project Structure

```
banking-transaction-monitoring/
├── src/                    # Source code
│   ├── storage/           # Storage layer (Raw/Cleaned/Curated zones)
│   ├── etl/               # ETL pipeline components
│   ├── quality/           # Data quality and business rules
│   ├── security/          # Security, encryption, and audit
│   ├── ml/                # Machine learning and feature engineering
│   ├── api/               # FastAPI REST endpoints
│   └── web/               # Web dashboard
├── tests/                  # Test suite
│   ├── unit/              # Unit tests
│   ├── property/          # Property-based tests
│   └── integration/       # Integration tests
├── data/                   # Data storage
│   ├── raw/               # Raw zone (immutable original data)
│   ├── cleaned/           # Cleaned zone (validated data)
│   └── curated/           # Curated zone (dimensional model)
├── Dataset/                # Sample banking data (CSV files)
├── models/                 # Trained ML models
├── config/                 # Configuration files
│   └── schema/            # Database schema definitions
├── logs/                   # Application logs
├── dags/                   # Airflow DAG definitions
├── scripts/               # Utility scripts
├── docker-compose.yml      # Multi-container orchestration
├── Dockerfile              # Application container definition
├── requirements.txt        # Python dependencies
└── .env.example           # Environment variable template
```

## Architecture

The platform implements a three-zone architecture:

- **Raw Zone**: Immutable storage for original data (CSV/Parquet)
- **Cleaned Zone**: Validated and standardized data
- **Curated Zone**: PostgreSQL data warehouse with star schema

### Technology Stack

- **Storage**: PostgreSQL (data warehouse), File system (data lake)
- **Processing**: Python 3.10+, Pandas, SQLAlchemy
- **Orchestration**: Apache Airflow
- **ML**: Scikit-learn, XGBoost
- **API**: FastAPI, Uvicorn
- **Containerization**: Docker, Docker Compose
- **Testing**: Pytest, Hypothesis (property-based testing)

## Prerequisites

Before you begin, ensure you have the following installed:

- **Docker Desktop** (version 20.10+)
  - [Download for Windows](https://docs.docker.com/desktop/install/windows-install/)
  - [Download for Mac](https://docs.docker.com/desktop/install/mac-install/)
  - [Download for Linux](https://docs.docker.com/desktop/install/linux-install/)
- **Docker Compose** (included with Docker Desktop)
- **Git** (for cloning the repository)
- **Python 3.10+** (optional, for local development)
- **PostgreSQL client** (optional, for direct database access)
  - [pgAdmin 4](https://www.pgadmin.org/download/) (recommended GUI)
  - Or command-line `psql`
- **Power BI Desktop** (optional, for visualization)
  - [Download Power BI Desktop](https://powerbi.microsoft.com/desktop/)
  - See [Power BI Quick Start](docs/POWERBI_QUICK_START.md) for setup

### System Requirements

- **RAM**: Minimum 8GB, recommended 16GB
- **Disk Space**: Minimum 10GB free space
- **CPU**: 4+ cores recommended

## Quick Start

Get the platform running in 5 minutes:

### 1. Clone the Repository

```bash
git clone <repository-url>
cd banking-transaction-monitoring
```

### 2. Configure Environment

```bash
# Copy the example environment file
cp .env.example .env

# Generate required keys (optional but recommended)
python -c "from cryptography.fernet import Fernet; print('AIRFLOW_FERNET_KEY=' + Fernet.generate_key().decode())" >> .env
python -c "import secrets; print('AIRFLOW_SECRET_KEY=' + secrets.token_urlsafe(32))" >> .env
```

### 3. Start All Services

```bash
docker-compose up -d
```

This command starts all services in the background:
- PostgreSQL database (port 5432)
- Airflow PostgreSQL backend
- Airflow webserver (port 8080)
- Airflow scheduler
- FastAPI server (port 8000)
- Web dashboard (port 3000)

### 4. Initialize Database

```bash
# Wait for PostgreSQL to be ready (about 30 seconds)
docker-compose exec postgres pg_isready -U banking_user

# Initialize database schema
bash scripts/init_db.sh
```

### 5. Load Sample Data

```bash
# Verify sample data exists
bash scripts/generate_sample_data.sh

# Load data into warehouse
bash scripts/run_initial_load.sh
```

### 6. Access the Platform

- **Airflow UI**: http://localhost:8080 (admin/admin)
- **API Docs**: http://localhost:8000/docs
- **Web Dashboard**: http://localhost:3000

**Note**: Screenshots of the web dashboard and Airflow UI can be found in the [screenshots](docs/screenshots/) directory.

## Detailed Setup

### Step-by-Step Installation

#### 1. Environment Configuration

Edit the `.env` file to customize your configuration:

```bash
# Database credentials
POSTGRES_USER=banking_user
POSTGRES_PASSWORD=banking_pass
POSTGRES_DB=banking_dw

# Generate secure keys
AIRFLOW_FERNET_KEY=<generate-with-fernet>
AIRFLOW_SECRET_KEY=<generate-random-string>
ENCRYPTION_KEY=<generate-with-fernet>
JWT_SECRET_KEY=<generate-random-string>
```

**Generate secure keys:**

```bash
# Fernet key for Airflow and encryption
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"

# Random secret keys
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

#### 2. Start Services

```bash
# Start all services
docker-compose up -d

# Check service status
docker-compose ps

# View logs
docker-compose logs -f
```

#### 3. Initialize Airflow

```bash
# Initialize Airflow database and create admin user
docker-compose exec airflow-webserver bash /opt/airflow/scripts/init_airflow.sh
```

#### 4. Initialize Data Warehouse

```bash
# Run database initialization script
bash scripts/init_db.sh

# Verify tables were created
docker-compose exec postgres psql -U banking_user -d banking_dw -c "\dt"
```

#### 5. Load Initial Data

```bash
# Check sample data
ls -lh Dataset/*.csv

# Load data into warehouse
bash scripts/run_initial_load.sh
```

#### 6. Verify Installation

```bash
# Check data in warehouse
docker-compose exec postgres psql -U banking_user -d banking_dw -c "SELECT COUNT(*) FROM fact_transactions;"

# Check Airflow DAGs
curl http://localhost:8080/api/v1/dags -u admin:admin

# Check API health
curl http://localhost:8000/health
```

## Accessing Services

### Airflow Web UI

**URL**: http://localhost:8080

**Default Credentials**:
- Username: `admin`
- Password: `admin`

**Features**:
- View and trigger DAGs
- Monitor pipeline executions
- Check task logs
- Configure connections and variables

### API Documentation

**URL**: http://localhost:8000/docs

**Interactive Swagger UI** with:
- All API endpoints
- Request/response schemas
- Try-it-out functionality
- Authentication examples

**Key Endpoints**:
- `GET /health` - Health check
- `GET /api/v1/transactions/summary` - Transaction summary
- `GET /api/v1/customers/{customer_id}/risk` - Risk score
- `GET /api/v1/quality/metrics` - Data quality metrics
- `GET /api/v1/pipeline/status` - Pipeline status

### Web Dashboard

**URL**: http://localhost:3000

**Features**:
- Platform overview and metrics
- Transaction activity visualization
- Data quality trends
- Model performance charts
- Real-time monitoring

### Power BI Dashboards

**Setup**: See [Power BI Quick Start](docs/POWERBI_QUICK_START.md)

**Connection Details**:
- Server: `localhost:5432`
- Database: `banking_dw`
- Username: `banking_user`
- Password: `banking_pass`

**Available Dashboards**:
- Transaction Analytics - Volume, trends, channel distribution
- Data Quality Metrics - Violations, pipeline status
- Risk Analytics - High-risk customers, suspicious patterns
- Model Performance - Accuracy trends, drift detection

**Documentation**:
- [Quick Start Guide](docs/POWERBI_QUICK_START.md) - 15-minute setup
- [Full Setup Guide](docs/powerbi_setup.md) - Complete instructions
- [Dashboard Specifications](docs/powerbi_dashboards.md) - DAX and layouts
- [Sample Queries](config/powerbi_queries.sql) - Pre-built SQL queries

### PostgreSQL Database

**Connection Details**:
- Host: `localhost`
- Port: `5432`
- Database: `banking_dw`
- Username: `banking_user`
- Password: `banking_pass`

**Using psql**:

```bash
# Connect to database
psql -h localhost -p 5432 -U banking_user -d banking_dw

# Example queries
SELECT COUNT(*) FROM fact_transactions;
SELECT * FROM dim_customer LIMIT 10;
```

**Using pgAdmin 4**:

1. Open pgAdmin 4
2. Right-click "Servers" → "Register" → "Server"
3. General tab: Name = "Banking Platform"
4. Connection tab:
   - Host: `localhost`
   - Port: `5432`
   - Database: `banking_dw`
   - Username: `banking_user`
   - Password: `banking_pass`
5. Click "Save"

## Running the Platform

### Starting Services

```bash
# Start all services
docker-compose up -d

# Start specific service
docker-compose up -d postgres
docker-compose up -d airflow-webserver
```

### Stopping Services

```bash
# Stop all services
docker-compose down

# Stop and remove volumes (WARNING: deletes data)
docker-compose down -v
```

### Viewing Logs

```bash
# View all logs
docker-compose logs -f

# View specific service logs
docker-compose logs -f postgres
docker-compose logs -f airflow-scheduler
docker-compose logs -f api
```

### Triggering ETL Pipelines

**Via Airflow UI**:
1. Navigate to http://localhost:8080
2. Click on DAG name (e.g., `etl_pipeline_dag`)
3. Click "Trigger DAG" button
4. Monitor execution in Graph or Tree view

**Via Command Line**:

```bash
# Trigger ETL pipeline
bash scripts/trigger_etl_pipeline.sh

# Trigger feature engineering
bash scripts/trigger_feature_engineering.sh

# Trigger ML pipeline
bash scripts/trigger_ml_pipeline.sh
```

**Via API**:

```bash
# Trigger DAG via Airflow API
curl -X POST "http://localhost:8080/api/v1/dags/etl_pipeline_dag/dagRuns" \
  -H "Content-Type: application/json" \
  -u admin:admin \
  -d '{"conf": {}}'
```

### Running End-to-End Pipeline

```bash
# Run complete pipeline from data loading to ML
python scripts/run_end_to_end_pipeline.py
```

### Common Operations

#### Generate New Sample Data

```bash
# Generate fresh synthetic data
bash scripts/generate_sample_data.sh

# Load into warehouse
bash scripts/run_initial_load.sh
```

#### Run Complete ETL Pipeline

```bash
# Run end-to-end pipeline
python scripts/run_end_to_end_pipeline.py

# Or trigger via Airflow
bash scripts/trigger_etl_pipeline.sh
```

#### Train ML Models

```bash
# Train all models (fraud, risk, default)
python scripts/train_initial_models.py

# Or trigger via Airflow ML pipeline
bash scripts/trigger_ml_pipeline.sh
```

#### Monitor Platform Health

```bash
# Check all services
docker-compose ps

# View platform metrics
curl http://localhost:8000/api/v1/pipeline/status

# Check data quality
curl http://localhost:8000/api/v1/quality/metrics
```

#### Query Data Warehouse

```bash
# Connect to database
psql -h localhost -p 5432 -U banking_user -d banking_dw

# Example queries
SELECT COUNT(*) FROM fact_transactions;
SELECT * FROM vw_daily_transaction_volume ORDER BY transaction_date DESC LIMIT 10;
SELECT * FROM vw_high_risk_customers;
```

## Development Setup

### Local Development (Without Docker)

#### 1. Install Dependencies

```bash
# Create virtual environment
python -m venv venv

# Activate virtual environment
# On Windows:
venv\Scripts\activate
# On Mac/Linux:
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

#### 2. Set Up Local PostgreSQL

```bash
# Start PostgreSQL with Docker
docker-compose up -d postgres

# Or install PostgreSQL locally and create database
createdb banking_dw
```

#### 3. Configure Environment

```bash
# Copy and edit .env
cp .env.example .env

# Update DATABASE_URL for local connection
DATABASE_URL=postgresql://banking_user:banking_pass@localhost:5432/banking_dw
```

#### 4. Initialize Database

```bash
bash scripts/init_db.sh
```

#### 5. Run API Server

```bash
uvicorn src.api.main:app --reload --host 0.0.0.0 --port 8000
```

## Testing

### Run All Tests

```bash
# Run all tests
pytest

# Run with verbose output
pytest -v

# Run with coverage
pytest --cov=src --cov-report=html
```

### Run Specific Test Suites

```bash
# Unit tests only
pytest tests/unit/

# Property-based tests only
pytest tests/property/

# Integration tests only
pytest tests/integration/

# Specific test file
pytest tests/unit/test_etl_pipeline.py

# Specific test function
pytest tests/unit/test_etl_pipeline.py::test_schema_validation
```

### Property-Based Testing

```bash
# Run property tests with more examples
pytest tests/property/ --hypothesis-show-statistics

# Run with specific seed for reproducibility
pytest tests/property/ --hypothesis-seed=12345
```

## Troubleshooting

### Common Issues

#### 1. Services Won't Start

**Problem**: `docker-compose up` fails or services are unhealthy

**Solutions**:

```bash
# Check Docker is running
docker ps

# Check logs for errors
docker-compose logs

# Restart services
docker-compose down
docker-compose up -d

# Rebuild containers
docker-compose down
docker-compose build --no-cache
docker-compose up -d
```

#### 2. Database Connection Errors

**Problem**: Cannot connect to PostgreSQL

**Solutions**:

```bash
# Check PostgreSQL is running
docker-compose ps postgres

# Check PostgreSQL logs
docker-compose logs postgres

# Verify PostgreSQL is ready
docker-compose exec postgres pg_isready -U banking_user

# Test connection
psql -h localhost -p 5432 -U banking_user -d banking_dw
```

#### 3. Airflow Won't Start

**Problem**: Airflow webserver or scheduler fails

**Solutions**:

```bash
# Check Airflow logs
docker-compose logs airflow-webserver
docker-compose logs airflow-scheduler

# Verify Fernet key is set
echo $AIRFLOW_FERNET_KEY

# Reinitialize Airflow database
docker-compose exec airflow-webserver airflow db reset
docker-compose exec airflow-webserver airflow db init
```

#### 4. Port Already in Use

**Problem**: Port 5432, 8080, 8000, or 3000 is already in use

**Solutions**:

```bash
# Find process using port (Windows)
netstat -ano | findstr :8080

# Find process using port (Mac/Linux)
lsof -i :8080

# Kill process or change port in docker-compose.yml
# Example: Change "8080:8080" to "8081:8080"
```

#### 5. Out of Memory

**Problem**: Docker containers crash due to memory

**Solutions**:

1. Increase Docker memory limit:
   - Docker Desktop → Settings → Resources → Memory
   - Increase to at least 8GB
2. Reduce batch sizes in `.env`:
   ```
   ETL_BATCH_SIZE=500
   ```

#### 6. Data Not Loading

**Problem**: `run_initial_load.sh` fails

**Solutions**:

```bash
# Verify Dataset folder exists
ls -lh Dataset/

# Check required files
ls Dataset/customers.csv Dataset/accounts.csv Dataset/transactions.csv

# Check database is initialized
docker-compose exec postgres psql -U banking_user -d banking_dw -c "\dt"

# Run with verbose output
python scripts/load_all_data.py
```

### Getting Help

If you encounter issues not covered here:

1. Check the logs: `docker-compose logs -f`
2. Review [Configuration Guide](docs/CONFIGURATION.md)
3. Check [Airflow Troubleshooting](docs/AIRFLOW_SETUP_TROUBLESHOOTING.md)
4. Open an issue on GitHub with:
   - Error message
   - Steps to reproduce
   - Output of `docker-compose ps`
   - Relevant logs

## Documentation

### Getting Started
- [Quick Start Guide](README.md#quick-start) - Get running in 5 minutes
- [Configuration Guide](docs/CONFIGURATION.md) - Complete configuration reference

### Orchestration
- [Airflow Setup](docs/AIRFLOW_UI_BEGINNERS_GUIDE.md) - Airflow beginner's guide
- [Airflow Troubleshooting](docs/AIRFLOW_SETUP_TROUBLESHOOTING.md) - Common Airflow issues
- [Dataset Scheduling](docs/DATASET_SCHEDULING.md) - Data scheduling guide
- [Orchestration Testing](docs/orchestration_testing_guide.md) - Testing orchestration

### Analytics & Visualization
- [Power BI Quick Start](docs/POWERBI_QUICK_START.md) - Get dashboards running in 15 minutes
- [Power BI Setup Guide](docs/powerbi_setup.md) - Complete Power BI setup instructions
- [Power BI Dashboards](docs/powerbi_dashboards.md) - Dashboard specifications and DAX
- [Power BI Connection](docs/powerbi_connection.md) - Connection troubleshooting
- [Analytics Implementation](docs/analytics_implementation.md) - Analytics layer details

### Machine Learning
- [Feature Engineering](docs/feature_engineering.md) - ML feature engineering
- [ML Implementation](docs/ml_implementation.md) - Machine learning details

### Monitoring
- [Monitoring Implementation](docs/MONITORING_IMPLEMENTATION.md) - Monitoring and alerting setup

## Features

### Data Processing
- **Three-zone architecture** (Raw/Cleaned/Curated) ensuring data immutability and traceability
- **Comprehensive ETL pipelines** with schema validation, null handling, and duplicate removal
- **Incremental loading** with idempotency guarantees
- **Data quality enforcement** with 15+ business rule validations
- **Error handling** with detailed logging and rejected record tracking

### Data Warehouse
- **Star schema design** with fact and dimension tables optimized for analytics
- **SCD Type 2** for historical tracking of customer risk profiles
- **Partitioning and indexing** for query performance on large datasets
- **Referential integrity** enforcement across all tables
- **Surrogate keys** for dimension management

### Security & Governance
- **Role-based access control (RBAC)** with predefined roles (admin, analyst, data_engineer, auditor)
- **Data encryption** at rest using Fernet symmetric encryption
- **PII masking** for analytics views (email, phone, account numbers)
- **Complete audit trail** tracking all data access and modifications
- **Data lineage** from raw sources to curated records
- **Configurable retention policies** for compliance

### Machine Learning
- **Feature engineering** for behavioral analytics (velocity, spend patterns, geographic deviation)
- **Fraud detection models** using XGBoost and Random Forest
- **Customer risk scoring** with interpretable features
- **Loan default prediction** based on repayment history
- **Model monitoring** with performance tracking and drift detection
- **Batch scoring** for daily predictions

### Analytics & Visualization
- **Pre-aggregated views** for common queries (daily volume, high-risk customers, abnormal patterns)
- **Power BI dashboards** for interactive visualization
  - Transaction analytics with volume trends and channel distribution
  - Data quality metrics with violation tracking
  - Risk analytics with suspicious pattern detection
  - Model performance monitoring with accuracy trends
- **REST API** for programmatic access to all platform capabilities
- **Interactive web dashboard** for real-time monitoring

### Orchestration
- **Apache Airflow** for workflow management
- **Automated scheduling** with configurable intervals
- **Dependency management** ensuring proper task execution order
- **Retry policies** with exponential backoff
- **Manual triggers** for ad-hoc pipeline runs
- **Email alerts** for failures and critical violations

## Contributing

Contributions are welcome! Please follow these guidelines:

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Run tests: `pytest`
5. Submit a pull request

## License

[Your License Here]

## Support

For questions or support:
- Open an issue on GitHub
- Check documentation in `docs/` folder
- Review troubleshooting section above
