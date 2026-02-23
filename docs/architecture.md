# Banking Transaction Monitoring Platform - Architecture Documentation

## Table of Contents

- [Overview](#overview)
- [High-Level Architecture](#high-level-architecture)
- [Data Flow](#data-flow)
- [Three-Zone Architecture](#three-zone-architecture)
- [Star Schema Design](#star-schema-design)
- [Component Architecture](#component-architecture)
- [Security and Governance Architecture](#security-and-governance-architecture)
- [Technology Stack](#technology-stack)
- [Deployment Architecture](#deployment-architecture)
- [Scalability Considerations](#scalability-considerations)

## Overview

The Banking Transaction Monitoring Platform is a production-grade data engineering system built on modern architectural principles. The platform processes banking transaction data through a layered architecture with clear separation of concerns, ensuring data quality, security, and traceability at every stage.

### Key Architectural Principles

1. **Immutability**: Raw data is never modified, ensuring complete audit trail
2. **Separation of Concerns**: Clear boundaries between storage, processing, and serving layers
3. **Idempotency**: All operations can be safely retried without side effects
4. **Security by Design**: RBAC, encryption, and audit logging integrated throughout
5. **Observability**: Comprehensive logging, monitoring, and alerting at all levels
6. **Scalability**: Designed for horizontal scaling and performance optimization

## High-Level Architecture

The platform consists of six major layers:

```
┌─────────────────────────────────────────────────────────────────┐
│                        Data Sources                              │
│  (Transaction Data, Customer Data, Loan Data, Reference Data)   │
└────────────────────────┬────────────────────────────────────────┘
                         │
┌────────────────────────▼────────────────────────────────────────┐
│                    Storage Layer                                 │
│  ┌──────────┐    ┌──────────┐    ┌──────────────────┐         │
│  │ Raw Zone │───▶│Cleaned   │───▶│ Curated Zone     │         │
│  │(CSV/Parq)│    │Zone      │    │(PostgreSQL DW)   │         │
│  │Immutable │    │(Parquet) │    │(Star Schema)     │         │
│  └──────────┘    └──────────┘    └──────────────────┘         │
└────────────────────────┬────────────────────────────────────────┘
                         │
┌────────────────────────▼────────────────────────────────────────┐
│                   Processing Layer                               │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐       │
│  │   ETL    │  │  Data    │  │ Feature  │  │   ML     │       │
│  │ Pipeline │  │ Quality  │  │Engineer  │  │ Models   │       │
│  └──────────┘  └──────────┘  └──────────┘  └──────────┘       │
└────────────────────────┬────────────────────────────────────────┘
                         │
┌────────────────────────▼────────────────────────────────────────┐
│                 Orchestration Layer                              │
│              (Apache Airflow - Scheduling & Dependencies)        │
└────────────────────────┬────────────────────────────────────────┘
                         │
┌────────────────────────▼────────────────────────────────────────┐
│                   Analytics & Serving Layer                      │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐       │
│  │Aggregated│  │ FastAPI  │  │   Web    │  │ Power BI │       │
│  │  Views   │  │   API    │  │Dashboard │  │Dashboards│       │
│  └──────────┘  └──────────┘  └──────────┘  └──────────┘       │
└────────────────────────┬────────────────────────────────────────┘
                         │
┌────────────────────────▼────────────────────────────────────────┐
│              Security & Governance Layer                         │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐       │
│  │   RBAC   │  │Encryption│  │  Audit   │  │  Data    │       │
│  │          │  │          │  │  Trail   │  │ Lineage  │       │
│  └──────────┘  └──────────┘  └──────────┘  └──────────┘       │
└─────────────────────────────────────────────────────────────────┘
```

## Data Flow

### End-to-End Data Journey

1. **Ingestion** (Raw Zone)
   - Source data lands in Raw Zone as CSV or Parquet files
   - Data is timestamped and tagged with source identifier
   - Original data remains immutable for audit purposes
   - Lineage tracking begins at ingestion

2. **Validation** (Raw → Cleaned)
   - Schema validation checks column presence and data types
   - Null handling applies field-specific strategies
   - Duplicate detection removes redundant records
   - Business rule validation enforces banking constraints
   - Rejected records written to error zone with detailed logs

3. **Transformation** (Cleaned Zone)
   - Financial fields standardized to consistent precision
   - Dates normalized to UTC timezone
   - Categorical values mapped to standard codes
   - Data enrichment with reference data
   - Execution metadata attached to all records

4. **Loading** (Cleaned → Curated)
   - Dimension tables populated with SCD Type 2 logic
   - Surrogate keys generated for all dimensions
   - Fact table loaded with foreign key resolution
   - Referential integrity enforced by database constraints
   - Partitioning applied for query performance

5. **Aggregation** (Curated → Analytics)
   - Pre-computed views for common queries
   - Daily transaction volumes by channel
   - High-risk customer identification
   - Abnormal transaction frequency detection
   - Materialized views refreshed after ETL completion

6. **Feature Engineering** (Curated → ML Features)
   - Behavioral features calculated per customer
   - Transaction velocity (7-day, 30-day windows)
   - Average spend patterns
   - Geographic deviation metrics
   - Repayment behavior indicators
   - Features stored with as-of dates to prevent data leakage

7. **Model Training & Scoring** (ML Features → Predictions)
   - Models trained with time-based validation splits
   - Fraud detection, risk scoring, default prediction
   - Batch scoring for daily predictions
   - Model performance monitoring and drift detection
   - Predictions stored with model version tracking

8. **Serving** (Analytics → Users)
   - REST API exposes platform capabilities
   - Web dashboard provides real-time monitoring
   - Power BI dashboards for interactive analytics
   - Query optimization with indexes and partitions

### Data Flow Diagram

```
Raw Data → Schema Validation → Null Handling → Duplicate Removal
    ↓
Business Rules → Standardization → Enrichment → Cleaned Zone
    ↓
Dimension Loading (SCD Type 2) → Fact Loading → Curated Zone
    ↓
    ├─→ Aggregated Views → Analytics
    ├─→ Feature Engineering → ML Models → Predictions
    └─→ Audit Trail & Lineage Tracking
```

## Three-Zone Architecture

### Raw Zone

**Purpose**: Immutable storage for original source data

**Characteristics**:
- Data stored exactly as received from source systems
- No transformations or modifications applied
- Timestamped with ingestion time
- Tagged with source system identifier
- Supports CSV and Parquet formats
- Serves as single source of truth for audit and reprocessing

**Directory Structure**:
```
data/raw/
├── transactions/
│   ├── transactions_20240115_103045.csv
│   ├── transactions_20240116_103045.csv
│   └── ...
├── customers/
│   ├── customers_20240115_103045.csv
│   └── ...
├── accounts/
│   └── accounts_20240115_103045.csv
└── loans/
    └── loans_20240115_103045.csv
```

**Operations**:
- Write: Append-only, never update or delete
- Read: Full file reads for ETL processing
- Retention: Configurable (default 90 days)

### Cleaned Zone

**Purpose**: Validated and standardized data ready for warehouse loading

**Characteristics**:
- Schema validated against defined specifications
- Null values handled per field-specific rules
- Duplicates removed based on business keys
- Financial fields standardized to consistent precision
- Business rules validated and violations logged
- Execution ID attached for traceability
- Stored in Parquet format for efficiency

**Directory Structure**:
```
data/cleaned/
├── transactions/
│   ├── transactions_exec_20240115_103045.parquet
│   └── ...
├── customers/
│   └── customers_exec_20240115_103045.parquet
├── accounts/
│   └── accounts_exec_20240115_103045.parquet
└── loans/
    └── loans_exec_20240115_103045.parquet
```

**Operations**:
- Write: One file per execution
- Read: Incremental reads based on execution ID
- Retention: Configurable (default 30 days)

### Curated Zone (Data Warehouse)

**Purpose**: Business-ready dimensional model optimized for analytics

**Characteristics**:
- PostgreSQL relational database
- Star schema with fact and dimension tables
- Surrogate keys for all dimensions
- SCD Type 2 for historical tracking
- Referential integrity enforced
- Partitioned by date for performance
- Indexed on frequently queried columns

**Schema Overview**:
```
Fact Tables:
- fact_transactions (partitioned by date_sk)

Dimension Tables:
- dim_customer (SCD Type 2)
- dim_account
- dim_date
- dim_channel

Metadata Tables:
- etl_execution_log
- data_lineage
- audit_trail
- data_quality_violations

ML Tables:
- ml_features
- model_performance_log
- model_drift_log
```

**Operations**:
- Write: Upserts for dimensions, inserts for facts
- Read: Optimized queries with indexes and partitions
- Retention: Indefinite with archival strategy


## Star Schema Design

### Overview

The data warehouse implements a star schema optimized for analytical queries. The design centers around a fact table for transactions with dimension tables for customers, accounts, dates, and channels.

### Fact Table: fact_transactions

**Purpose**: Central table storing all transaction events

**Key Columns**:
- `transaction_sk`: Surrogate key (primary key)
- `transaction_id`: Natural key from source system
- `customer_sk`: Foreign key to dim_customer
- `account_sk`: Foreign key to dim_account
- `date_sk`: Foreign key to dim_date
- `channel_sk`: Foreign key to dim_channel
- `amount`: Transaction amount (NUMERIC(15,2))
- `merchant_category`: Merchant category code
- `location_latitude`, `location_longitude`: Geographic coordinates
- `execution_id`: ETL execution identifier for lineage
- `created_at`: Record creation timestamp

**Partitioning Strategy**:
- Partitioned by `date_sk` for query performance
- Monthly partitions created automatically
- Old partitions can be archived or dropped

**Indexes**:
- Primary key on `transaction_sk`
- Index on `customer_sk` for customer queries
- Index on `date_sk` for time-based queries
- Index on `amount` for threshold queries
- Index on `execution_id` for lineage tracking

**Typical Row Count**: Millions to billions of records

### Dimension Table: dim_customer (SCD Type 2)

**Purpose**: Customer master data with historical tracking

**Key Columns**:
- `customer_sk`: Surrogate key (primary key)
- `customer_id`: Natural key from source system
- `full_name`: Customer name
- `date_of_birth`: Birth date
- `income_bracket`: Income category
- `risk_rating`: Current risk assessment (LOW, MEDIUM, HIGH)
- `kyc_status`: KYC verification status
- `effective_date`: Start date for this version
- `expiration_date`: End date for this version (NULL for current)
- `is_current`: Boolean flag for current record
- `created_at`, `updated_at`: Audit timestamps

**SCD Type 2 Logic**:
- When customer risk rating changes, old record is expired
- New record created with new effective_date
- `is_current` flag updated (old=FALSE, new=TRUE)
- Historical queries can reconstruct state at any point in time

**Indexes**:
- Primary key on `customer_sk`
- Index on `customer_id` for natural key lookups
- Composite index on `(customer_id, is_current)` for current record queries

**Typical Row Count**: Hundreds of thousands to millions

### Dimension Table: dim_account

**Purpose**: Account master data

**Key Columns**:
- `account_sk`: Surrogate key (primary key)
- `account_id`: Natural key from source system
- `account_type`: Account type (CHECKING, SAVINGS, CREDIT)
- `account_status`: Status (ACTIVE, CLOSED, SUSPENDED)
- `opening_date`: Account opening date
- `customer_id`: Link to customer (denormalized for convenience)
- `created_at`: Record creation timestamp

**Indexes**:
- Primary key on `account_sk`
- Unique index on `account_id`
- Index on `customer_id` for customer account queries

**Typical Row Count**: Hundreds of thousands to millions

### Dimension Table: dim_date

**Purpose**: Date dimension for time-based analytics

**Key Columns**:
- `date_sk`: Surrogate key (YYYYMMDD format, e.g., 20240115)
- `full_date`: Actual date value
- `day_of_week`: 1-7 (Monday-Sunday)
- `day_of_month`: 1-31
- `day_of_year`: 1-366
- `week_of_year`: 1-53
- `month`: 1-12
- `quarter`: 1-4
- `year`: YYYY
- `is_weekend`: Boolean flag
- `is_holiday`: Boolean flag for banking holidays

**Pre-population**:
- Populated with 10+ years of dates
- Includes past dates for historical data
- Includes future dates for forecasting

**Typical Row Count**: ~3,650 records (10 years)

### Dimension Table: dim_channel

**Purpose**: Transaction channel reference data

**Key Columns**:
- `channel_sk`: Surrogate key (primary key)
- `channel_id`: Natural key (ATM, ONLINE, MOBILE, BRANCH, POS)
- `channel_name`: Display name
- `channel_type`: Category (DIGITAL, PHYSICAL)
- `created_at`: Record creation timestamp

**Typical Row Count**: <100 records

### Star Schema Benefits

1. **Query Performance**:
   - Denormalized structure reduces joins
   - Indexes on foreign keys optimize join performance
   - Partitioning enables partition pruning

2. **Simplicity**:
   - Easy to understand for business users
   - Straightforward SQL queries
   - Clear relationships between entities

3. **Flexibility**:
   - Easy to add new dimensions
   - Supports drill-down and roll-up operations
   - Compatible with BI tools (Power BI, Tableau)

4. **Historical Tracking**:
   - SCD Type 2 preserves history
   - Point-in-time queries possible
   - Audit trail for regulatory compliance

### Example Queries

**Daily transaction volume by channel**:
```sql
SELECT 
    d.full_date,
    c.channel_name,
    COUNT(*) as transaction_count,
    SUM(f.amount) as total_amount
FROM fact_transactions f
JOIN dim_date d ON f.date_sk = d.date_sk
JOIN dim_channel c ON f.channel_sk = c.channel_sk
WHERE d.year = 2024 AND d.month = 1
GROUP BY d.full_date, c.channel_name
ORDER BY d.full_date, c.channel_name;
```

**High-risk customer transactions**:
```sql
SELECT 
    cust.customer_id,
    cust.full_name,
    cust.risk_rating,
    COUNT(*) as transaction_count,
    SUM(f.amount) as total_amount
FROM fact_transactions f
JOIN dim_customer cust ON f.customer_sk = cust.customer_sk
WHERE cust.is_current = TRUE
  AND cust.risk_rating = 'HIGH'
GROUP BY cust.customer_id, cust.full_name, cust.risk_rating
ORDER BY total_amount DESC;
```

**Historical risk rating changes**:
```sql
SELECT 
    customer_id,
    full_name,
    risk_rating,
    effective_date,
    expiration_date,
    is_current
FROM dim_customer
WHERE customer_id = 'CUST_12345'
ORDER BY effective_date;
```

## Component Architecture

### Storage Components

**RawZoneStorage**
- Manages immutable raw data files
- Supports CSV and Parquet formats
- Provides file listing and filtering by date range
- Ensures data integrity with checksums

**CleanedZoneStorage**
- Manages validated and standardized data
- Uses Parquet format for efficiency
- Tracks execution IDs for lineage
- Supports incremental reads

**DataWarehouse**
- PostgreSQL connection management
- Dimension upsert with SCD Type 2 support
- Fact table loading with foreign key resolution
- Surrogate key generation and lookup
- Transaction management for atomicity

### ETL Components

**SchemaValidator**
- Validates dataframes against JSON schema definitions
- Checks required columns and data types
- Reports detailed validation errors
- Configurable validation rules

**DataCleanser**
- Null handling with field-specific strategies (drop, fill, keep)
- Duplicate removal based on business keys
- Financial field standardization (precision, format)
- Date normalization to UTC

**IncrementalLoader**
- State management for incremental processing
- Timestamp-based filtering for new records
- Idempotent operations for safe retries
- Execution tracking for audit

**ErrorHandler**
- Structured error logging with context
- Error categorization (data, business, system, security)
- Rejected record tracking in error zone
- Stack trace capture for debugging

### Data Quality Components

**BusinessRuleValidator**
- Non-negative transaction amount validation
- Account relationship existence checks
- Transaction threshold monitoring
- Structuring pattern detection (multiple transactions below threshold)
- Rapid transfer detection (high velocity)

**DataQualityReporter**
- Violation logging with severity levels
- Quality report generation with metrics
- Violation aggregation by rule and execution
- Trend analysis over time

### Security Components

**AccessControlManager**
- Role-based access control (RBAC)
- Permission checking for resources and actions
- Role assignment and revocation
- Integration with PostgreSQL row-level security

**EncryptionManager**
- File encryption at rest using Fernet
- Column-level encryption for sensitive data
- Key management and rotation
- Secure key storage in environment variables

**PIIMasker**
- Email masking (j***@example.com)
- Phone masking (***-***-1234)
- Account number masking (****5678)
- Configurable masking rules per field

**AuditLogger**
- Access event logging (who, what, when)
- Modification event logging with affected rows
- Security event logging for violations
- Queryable audit trail for compliance

**LineageTracker**
- Transformation step recording
- Complete lineage graph construction
- Upstream source tracing
- Lineage visualization support

### ML Components

**FeatureEngineer**
- Transaction velocity calculation (7d, 30d windows)
- Average spend pattern calculation
- Geographic deviation from typical locations
- Repayment behavior metrics
- Point-in-time feature generation (no data leakage)

**ModelManager**
- Model training with time-based validation
- Model serialization with versioning (joblib)
- Model loading by version
- Batch prediction for scoring
- Support for multiple model types (fraud, risk, default)

**ModelMonitor**
- Performance metric calculation (accuracy, precision, recall, F1)
- Feature drift detection (KS test, PSI)
- Prediction drift detection (concept drift)
- Metric logging for trend analysis
- Alert generation on degradation

### API Components

**BankingAPI (FastAPI)**
- Transaction summary endpoints
- Risk score retrieval
- Fraud prediction API
- Data quality metrics
- Pipeline status monitoring
- JWT authentication
- OpenAPI documentation

**DashboardServer**
- Web dashboard serving
- Real-time metrics aggregation
- Chart data preparation
- WebSocket support for live updates


## Security and Governance Architecture

### Security Layers

The platform implements defense-in-depth with multiple security layers:

```
┌─────────────────────────────────────────────────────────────┐
│                    Application Layer                         │
│  - JWT Authentication                                        │
│  - API Rate Limiting                                         │
│  - Input Validation                                          │
└────────────────────┬────────────────────────────────────────┘
                     │
┌────────────────────▼────────────────────────────────────────┐
│                  Authorization Layer                         │
│  - Role-Based Access Control (RBAC)                         │
│  - Resource-Level Permissions                               │
│  - Row-Level Security (PostgreSQL)                          │
└────────────────────┬────────────────────────────────────────┘
                     │
┌────────────────────▼────────────────────────────────────────┐
│                   Encryption Layer                           │
│  - Data at Rest: Fernet Symmetric Encryption                │
│  - Data in Transit: TLS/SSL                                 │
│  - Column-Level Encryption for PII                          │
└────────────────────┬────────────────────────────────────────┘
                     │
┌────────────────────▼────────────────────────────────────────┐
│                    Audit Layer                               │
│  - All Access Logged                                        │
│  - All Modifications Logged                                 │
│  - Security Events Logged                                   │
│  - Immutable Audit Trail                                    │
└─────────────────────────────────────────────────────────────┘
```

### Role-Based Access Control (RBAC)

**Predefined Roles**:

1. **Admin**
   - Full access to all resources
   - User and role management
   - System configuration
   - Security settings

2. **Data Engineer**
   - Read/write access to all zones
   - ETL pipeline execution
   - Schema modifications
   - No access to security settings

3. **Analyst**
   - Read access to curated zone
   - Read access to aggregated views
   - No access to raw/cleaned zones
   - No write permissions

4. **Auditor**
   - Read-only access to all zones
   - Full access to audit trail
   - Full access to lineage data
   - No write permissions

**Permission Matrix**:

| Resource | Admin | Data Engineer | Analyst | Auditor |
|----------|-------|---------------|---------|---------|
| Raw Zone | RW | RW | - | R |
| Cleaned Zone | RW | RW | - | R |
| Curated Zone | RW | RW | R | R |
| Aggregated Views | RW | RW | R | R |
| ETL Pipelines | RWX | RWX | - | R |
| ML Models | RW | RW | R | R |
| Audit Trail | R | R | - | R |
| User Management | RW | - | - | - |

### Data Encryption

**At Rest**:
- All files in Raw and Cleaned zones encrypted with Fernet
- PostgreSQL transparent data encryption (TDE) for Curated zone
- Encryption keys stored in environment variables or key management service
- Key rotation supported with re-encryption

**In Transit**:
- TLS/SSL for all database connections
- HTTPS for all API endpoints
- Encrypted connections between Docker containers

**Column-Level Encryption**:
- PII fields encrypted in database (email, phone, SSN)
- Encryption transparent to authorized users
- Decryption only for users with appropriate role

### PII Masking

**Masking Rules**:
- Email: `john.doe@example.com` → `j***@example.com`
- Phone: `555-123-4567` → `***-***-4567`
- Account: `1234567890` → `******7890`
- SSN: `123-45-6789` → `***-**-6789`

**Masked Views**:
- `vw_customers_masked`: Customer data with PII masked
- `vw_transactions_masked`: Transactions with account numbers masked
- Used for analytics and non-production environments

### Audit Trail

**Logged Events**:
1. **Access Events**
   - User ID, timestamp, resource type, resource ID, action
   - IP address, user agent
   - Query executed (for database access)

2. **Modification Events**
   - User ID, timestamp, table, operation (INSERT/UPDATE/DELETE)
   - Affected row count
   - Before/after values (for sensitive tables)

3. **Security Events**
   - Failed authentication attempts
   - Unauthorized access attempts
   - Permission changes
   - Encryption key access

4. **Schema Changes**
   - Table creation/modification/deletion
   - Column additions/modifications
   - Index changes
   - Constraint modifications

**Audit Trail Retention**:
- Minimum 7 years for regulatory compliance
- Immutable storage (append-only)
- Archived to cold storage after 1 year
- Queryable through dedicated API

### Data Lineage

**Lineage Tracking**:
- Every record in Curated zone linked to source in Raw zone
- Transformation steps recorded with execution ID
- Complete lineage graph from source to destination
- Supports impact analysis for data changes

**Lineage Metadata**:
```json
{
  "record_id": "TXN_12345",
  "table": "fact_transactions",
  "lineage": [
    {
      "step": 1,
      "source": "data/raw/transactions/transactions_20240115.csv",
      "transformation": "schema_validation",
      "execution_id": "etl_20240115_103045"
    },
    {
      "step": 2,
      "source": "data/cleaned/transactions/transactions_exec_20240115.parquet",
      "transformation": "dimension_lookup",
      "execution_id": "etl_20240115_103045"
    }
  ]
}
```

### Data Retention Policies

**Configurable Retention**:
- Raw Zone: 90 days (configurable)
- Cleaned Zone: 30 days (configurable)
- Curated Zone: Indefinite with archival
- Audit Trail: 7 years (regulatory requirement)
- Error Zone: 30 days

**Automated Cleanup**:
- Scheduled job runs daily
- Deletes expired data based on retention policy
- Logs all deletions in audit trail
- Supports manual override for specific records

## Technology Stack

### Core Technologies

**Programming Language**:
- Python 3.10+ (primary language)
- SQL (PostgreSQL dialect)
- Bash (scripting)

**Data Processing**:
- Pandas 2.0+ (dataframe operations)
- NumPy (numerical computations)
- SQLAlchemy 2.0+ (ORM and database abstraction)

**Database**:
- PostgreSQL 15+ (data warehouse)
- psycopg2-binary (PostgreSQL driver)

**Orchestration**:
- Apache Airflow 2.7+ (workflow management)
- Celery (distributed task queue)
- Redis (Airflow backend)

**Machine Learning**:
- Scikit-learn 1.3+ (classical ML algorithms)
- XGBoost 2.0+ (gradient boosting)
- Hypothesis (property-based testing)

**API & Web**:
- FastAPI 0.104+ (REST API framework)
- Uvicorn (ASGI server)
- Pydantic (data validation)
- Jinja2 (templating)

**Security**:
- Cryptography (encryption library)
- PyJWT (JWT tokens)
- Passlib (password hashing)

**Testing**:
- Pytest 7.4+ (test framework)
- Hypothesis 6.92+ (property-based testing)
- pytest-cov (coverage reporting)

**Containerization**:
- Docker 24+ (containerization)
- Docker Compose 2.0+ (multi-container orchestration)

**Visualization**:
- Power BI Desktop (dashboards)
- Chart.js (web dashboard charts)

### Development Tools

**Code Quality**:
- Black (code formatting)
- Flake8 (linting)
- MyPy (type checking)
- isort (import sorting)

**Version Control**:
- Git (source control)
- GitHub (repository hosting)

**Documentation**:
- Markdown (documentation format)
- Sphinx (API documentation generation)

## Deployment Architecture

### Docker Compose Services

The platform runs as a multi-container application:

```yaml
services:
  postgres:          # Data warehouse
  postgres-airflow:  # Airflow metadata database
  airflow-webserver: # Airflow UI
  airflow-scheduler: # Airflow task scheduler
  api:              # FastAPI server
  web:              # Web dashboard
```

### Container Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                      Docker Host                             │
│                                                              │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐     │
│  │  PostgreSQL  │  │   Airflow    │  │   FastAPI    │     │
│  │  Container   │  │  Webserver   │  │  Container   │     │
│  │  Port: 5432  │  │  Port: 8080  │  │  Port: 8000  │     │
│  └──────┬───────┘  └──────┬───────┘  └──────┬───────┘     │
│         │                  │                  │              │
│  ┌──────▼──────────────────▼──────────────────▼───────┐    │
│  │              Docker Network (bridge)               │    │
│  └────────────────────────────────────────────────────┘    │
│                                                              │
│  ┌──────────────┐  ┌──────────────┐                        │
│  │   Airflow    │  │     Web      │                        │
│  │  Scheduler   │  │  Dashboard   │                        │
│  │  Container   │  │  Port: 3000  │                        │
│  └──────────────┘  └──────────────┘                        │
│                                                              │
│  ┌──────────────────────────────────────────────────────┐  │
│  │              Shared Volumes                          │  │
│  │  - data/raw/                                         │  │
│  │  - data/cleaned/                                     │  │
│  │  - models/                                           │  │
│  │  - logs/                                             │  │
│  │  - dags/                                             │  │
│  └──────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────┘
```

### Volume Mounts

**Persistent Data**:
- `postgres-data`: PostgreSQL database files
- `postgres-airflow-data`: Airflow metadata database

**Shared Application Data**:
- `./data/raw`: Raw zone files (read/write)
- `./data/cleaned`: Cleaned zone files (read/write)
- `./models`: ML model files (read/write)
- `./logs`: Application logs (write)
- `./dags`: Airflow DAG definitions (read)
- `./config`: Configuration files (read)

### Network Configuration

**Internal Network**:
- All containers on same Docker bridge network
- Service discovery by container name
- No external exposure except mapped ports

**External Ports**:
- 5432: PostgreSQL (data warehouse)
- 8080: Airflow webserver
- 8000: FastAPI server
- 3000: Web dashboard

### Environment Configuration

**Environment Variables**:
- Database credentials
- Encryption keys
- API secrets
- Feature flags
- Logging levels
- Retention policies

**Configuration Files**:
- `config/config.yaml`: Application configuration
- `config/schema/*.sql`: Database schemas
- `config/schemas/*.json`: Data validation schemas
- `.env`: Environment-specific settings

## Scalability Considerations

### Horizontal Scaling

**ETL Pipeline**:
- Partition data by date or customer segment
- Run multiple Airflow workers for parallel execution
- Use Celery executor for distributed task processing
- Scale workers based on queue depth

**Database**:
- Read replicas for analytics queries
- Partitioning for large fact tables
- Sharding by customer ID or date range
- Connection pooling for efficient resource usage

**API**:
- Multiple API container instances behind load balancer
- Stateless design for easy scaling
- Caching layer (Redis) for frequent queries
- Rate limiting per client

### Vertical Scaling

**Database Optimization**:
- Increase PostgreSQL memory (shared_buffers, work_mem)
- Add more CPU cores for parallel query execution
- Faster storage (SSD/NVMe) for I/O-bound workloads

**ETL Optimization**:
- Increase batch sizes for bulk operations
- Use vectorized operations (Pandas, NumPy)
- Optimize SQL queries with EXPLAIN ANALYZE
- Add indexes on frequently queried columns

### Performance Optimization

**Query Optimization**:
- Materialized views for expensive aggregations
- Covering indexes for common query patterns
- Partition pruning for time-based queries
- Query result caching

**Data Loading**:
- Bulk inserts instead of row-by-row
- Disable indexes during bulk load, rebuild after
- Use COPY command for CSV imports
- Parallel loading of independent tables

**ML Pipeline**:
- Feature caching to avoid recomputation
- Incremental model training on new data
- Model serving with batch prediction
- GPU acceleration for deep learning models

### Monitoring and Alerting

**Metrics to Monitor**:
- ETL pipeline execution time and success rate
- Database query performance and connection pool usage
- API response time and error rate
- Data quality violation trends
- Model performance degradation
- Disk space usage in all zones

**Alerting Thresholds**:
- Pipeline failure: Immediate alert
- Data quality violations >5%: Warning
- API error rate >1%: Warning
- Model accuracy drop >5%: Alert
- Disk space <10% free: Warning

### Disaster Recovery

**Backup Strategy**:
- Daily full backup of PostgreSQL database
- Incremental backups every 6 hours
- Raw zone files retained for 90 days
- Backup retention: 30 days

**Recovery Procedures**:
- Database restore from backup
- Replay ETL from Raw zone for recent data
- Model retraining from feature store
- Audit trail verification after recovery

**High Availability**:
- PostgreSQL streaming replication for failover
- Airflow with multiple schedulers (HA mode)
- API load balancing across multiple instances
- Health checks and automatic container restart

---

## Summary

The Banking Transaction Monitoring Platform architecture is designed for:

- **Reliability**: Immutable raw data, idempotent operations, comprehensive error handling
- **Security**: Multi-layer security, encryption, RBAC, audit trail
- **Scalability**: Horizontal and vertical scaling, partitioning, caching
- **Maintainability**: Clear separation of concerns, modular components, comprehensive logging
- **Compliance**: Audit trail, data lineage, retention policies, PII protection

The architecture supports the platform's mission to provide a production-grade data engineering solution for banking transaction monitoring with fraud detection, risk scoring, and comprehensive analytics capabilities.
