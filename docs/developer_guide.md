# Banking Transaction Monitoring Platform - Developer Guide

## Table of Contents

- [Overview](#overview)
- [Code Structure and Organization](#code-structure-and-organization)
- [Development Environment Setup](#development-environment-setup)
- [Extending the Platform](#extending-the-platform)
- [Testing Strategy](#testing-strategy)
- [Code Style and Standards](#code-style-and-standards)
- [Contribution Guidelines](#contribution-guidelines)
- [Debugging and Troubleshooting](#debugging-and-troubleshooting)

## Overview

This developer guide provides comprehensive information for developers working on the Banking Transaction Monitoring Platform. It covers code organization, development setup, extension patterns, testing strategies, and contribution guidelines.

### Target Audience

- Software Engineers
- Data Engineers
- ML Engineers
- Contributors

### Prerequisites

- Python 3.10+ knowledge
- SQL and PostgreSQL experience
- Docker and containerization basics
- Git version control
- Understanding of ETL concepts

## Code Structure and Organization

### Project Layout

```
banking-transaction-monitoring/
├── src/                          # Source code
│   ├── storage/                  # Storage layer components
│   │   ├── raw_zone.py          # Raw zone storage
│   │   ├── cleaned_zone.py      # Cleaned zone storage
│   │   └── data_warehouse.py    # PostgreSQL warehouse
│   ├── etl/                      # ETL pipeline components
│   │   ├── schema_validator.py  # Schema validation
│   │   ├── data_cleanser.py     # Data cleansing
│   │   ├── incremental_loader.py # Incremental loading
│   │   ├── state_store.py       # State management
│   │   ├── error_handler.py     # Error handling
│   │   └── pipeline.py          # Main ETL orchestrator
│   ├── quality/                  # Data quality components
│   │   ├── business_rules.py    # Business rule validation
│   │   └── quality_reporter.py  # Quality reporting
│   ├── security/                 # Security components
│   │   ├── access_control.py    # RBAC implementation
│   │   ├── encryption.py        # Encryption utilities
│   │   ├── pii_masker.py        # PII masking
│   │   ├── audit_logger.py      # Audit logging
│   │   └── lineage_tracker.py   # Data lineage
│   ├── ml/                       # Machine learning components
│   │   ├── feature_engineer.py  # Feature engineering
│   │   ├── model_manager.py     # Model lifecycle
│   │   └── model_monitor.py     # Model monitoring
│   ├── analytics/                # Analytics components
│   │   └── view_refresher.py    # View refresh logic
│   ├── api/                      # REST API
│   │   └── main.py              # FastAPI application
│   ├── web/                      # Web dashboard
│   │   ├── index.html           # Dashboard UI
│   │   └── static/              # Static assets
│   ├── monitoring/               # Monitoring components
│   │   ├── metrics_collector.py # Metrics collection
│   │   └── alerting.py          # Alerting logic
│   └── utils/                    # Utility functions
│       ├── serialization.py     # Data serialization
│       └── logger.py            # Logging configuration
├── tests/                        # Test suite
│   ├── unit/                    # Unit tests
│   ├── property/                # Property-based tests
│   ├── integration/             # Integration tests
│   └── conftest.py              # Shared fixtures
├── dags/                         # Airflow DAG definitions
│   ├── etl_pipeline_dag.py      # ETL workflow
│   ├── feature_engineering_dag.py # Feature workflow
│   └── ml_pipeline_dag.py       # ML workflow
├── config/                       # Configuration files
│   ├── config.yaml              # Application config
│   ├── schema/                  # Database schemas
│   └── schemas/                 # Data validation schemas
├── scripts/                      # Utility scripts
│   ├── init_db.sh               # Database initialization
│   ├── generate_sample_data.sh  # Data generation
│   └── train_initial_models.py  # Model training
├── data/                         # Data storage
│   ├── raw/                     # Raw zone
│   ├── cleaned/                 # Cleaned zone
│   └── curated/                 # Curated zone (PostgreSQL)
├── models/                       # Trained ML models
├── logs/                         # Application logs
├── docs/                         # Documentation
├── docker-compose.yml            # Container orchestration
├── Dockerfile                    # Application container
├── requirements.txt              # Python dependencies
└── .env                          # Environment variables
```

### Module Responsibilities

#### Storage Layer (`src/storage/`)

**Purpose**: Manage data storage across three zones

**Key Classes**:
- `RawZoneStorage`: Immutable raw data storage
- `CleanedZoneStorage`: Validated data storage
- `DataWarehouse`: PostgreSQL warehouse operations

**Design Patterns**:
- Repository pattern for data access
- Factory pattern for storage creation
- Singleton for database connections

#### ETL Layer (`src/etl/`)

**Purpose**: Extract, transform, and load data

**Key Classes**:
- `SchemaValidator`: Validate data schemas
- `DataCleanser`: Clean and standardize data
- `IncrementalLoader`: Manage incremental loads
- `ETLPipeline`: Orchestrate ETL workflow

**Design Patterns**:
- Pipeline pattern for data flow
- Strategy pattern for null handling
- State pattern for incremental loading

#### Quality Layer (`src/quality/`)

**Purpose**: Enforce data quality and business rules

**Key Classes**:
- `BusinessRuleValidator`: Validate business rules
- `DataQualityReporter`: Generate quality reports

**Design Patterns**:
- Chain of responsibility for rule validation
- Observer pattern for violation reporting

#### Security Layer (`src/security/`)

**Purpose**: Implement security and governance

**Key Classes**:
- `AccessControlManager`: RBAC implementation
- `EncryptionManager`: Data encryption
- `PIIMasker`: PII masking
- `AuditLogger`: Audit trail logging
- `LineageTracker`: Data lineage tracking

**Design Patterns**:
- Decorator pattern for encryption
- Proxy pattern for access control
- Observer pattern for audit logging

#### ML Layer (`src/ml/`)

**Purpose**: Machine learning capabilities

**Key Classes**:
- `FeatureEngineer`: Calculate ML features
- `ModelManager`: Model lifecycle management
- `ModelMonitor`: Monitor model performance

**Design Patterns**:
- Factory pattern for model creation
- Strategy pattern for feature calculation
- Observer pattern for drift detection

#### API Layer (`src/api/`)

**Purpose**: REST API for platform access

**Key Components**:
- FastAPI application
- JWT authentication
- RBAC authorization
- OpenAPI documentation

**Design Patterns**:
- MVC pattern for API structure
- Dependency injection for services
- Middleware for authentication

### Coding Conventions

#### Naming Conventions

**Files and Modules**:
- Use snake_case: `data_warehouse.py`, `schema_validator.py`
- Descriptive names: `incremental_loader.py` not `loader.py`

**Classes**:
- Use PascalCase: `DataWarehouse`, `SchemaValidator`
- Noun-based names: `FeatureEngineer`, `ModelManager`

**Functions and Methods**:
- Use snake_case: `load_fact_transactions()`, `validate_schema()`
- Verb-based names: `calculate_velocity()`, `detect_drift()`

**Variables**:
- Use snake_case: `customer_id`, `transaction_count`
- Descriptive names: `execution_id` not `eid`

**Constants**:
- Use UPPER_SNAKE_CASE: `MAX_RETRIES`, `DEFAULT_BATCH_SIZE`

#### Type Hints

Always use type hints for function signatures:

```python
from typing import List, Dict, Optional, Tuple
from datetime import datetime
import pandas as pd

def load_transactions(
    customer_id: str,
    start_date: datetime,
    end_date: datetime,
    limit: Optional[int] = None
) -> pd.DataFrame:
    """Load transactions for a customer within date range."""
    pass

def calculate_metrics(
    data: pd.DataFrame
) -> Tuple[float, float, int]:
    """Calculate summary metrics from data."""
    pass
```

#### Docstrings

Use Google-style docstrings:

```python
def validate_schema(data: pd.DataFrame, schema: Dict) -> Tuple[bool, List[str]]:
    """Validate dataframe against schema definition.
    
    Args:
        data: DataFrame to validate
        schema: Schema definition with column specs
        
    Returns:
        Tuple of (is_valid, list of validation errors)
        
    Raises:
        ValueError: If schema is invalid
        
    Example:
        >>> schema = {"columns": {"customer_id": {"type": "string", "required": True}}}
        >>> is_valid, errors = validate_schema(df, schema)
        >>> if not is_valid:
        ...     print(f"Validation errors: {errors}")
    """
    pass
```


## Development Environment Setup

### Local Development Setup

#### 1. Clone Repository

```bash
git clone <repository-url>
cd banking-transaction-monitoring
```

#### 2. Create Virtual Environment

```bash
# Create virtual environment
python -m venv venv

# Activate virtual environment
# On Windows:
venv\Scripts\activate
# On Mac/Linux:
source venv/bin/activate
```

#### 3. Install Dependencies

```bash
# Install all dependencies
pip install -r requirements.txt

# Install development dependencies
pip install -r requirements-dev.txt
```

**requirements-dev.txt**:
```
# Testing
pytest==7.4.3
pytest-cov==4.1.0
pytest-mock==3.12.0
hypothesis==6.92.1

# Code Quality
black==23.12.1
flake8==7.0.0
mypy==1.8.0
isort==5.13.2
pylint==3.0.3

# Documentation
sphinx==7.2.6
sphinx-rtd-theme==2.0.0

# Debugging
ipython==8.19.0
ipdb==0.13.13
```

#### 4. Configure Environment

```bash
# Copy example environment file
cp .env.example .env

# Edit .env with your settings
nano .env
```

#### 5. Start Development Services

```bash
# Start only PostgreSQL for local development
docker-compose up -d postgres

# Or start all services
docker-compose up -d
```

#### 6. Initialize Database

```bash
bash scripts/init_db.sh
```

#### 7. Run Tests

```bash
# Run all tests
pytest

# Run with coverage
pytest --cov=src --cov-report=html
```

### IDE Setup

#### VS Code Configuration

**`.vscode/settings.json`**:
```json
{
  "python.defaultInterpreterPath": "${workspaceFolder}/venv/bin/python",
  "python.linting.enabled": true,
  "python.linting.pylintEnabled": true,
  "python.linting.flake8Enabled": true,
  "python.formatting.provider": "black",
  "python.formatting.blackArgs": ["--line-length", "100"],
  "python.testing.pytestEnabled": true,
  "python.testing.pytestArgs": ["tests"],
  "editor.formatOnSave": true,
  "editor.rulers": [100],
  "files.exclude": {
    "**/__pycache__": true,
    "**/*.pyc": true,
    ".pytest_cache": true,
    ".hypothesis": true
  }
}
```

**`.vscode/launch.json`** (for debugging):
```json
{
  "version": "0.2.0",
  "configurations": [
    {
      "name": "Python: Current File",
      "type": "python",
      "request": "launch",
      "program": "${file}",
      "console": "integratedTerminal",
      "env": {
        "PYTHONPATH": "${workspaceFolder}"
      }
    },
    {
      "name": "Python: ETL Pipeline",
      "type": "python",
      "request": "launch",
      "program": "${workspaceFolder}/scripts/run_full_etl.py",
      "console": "integratedTerminal",
      "env": {
        "PYTHONPATH": "${workspaceFolder}"
      }
    },
    {
      "name": "Python: Pytest",
      "type": "python",
      "request": "launch",
      "module": "pytest",
      "args": ["-v", "tests/"],
      "console": "integratedTerminal"
    }
  ]
}
```

#### PyCharm Configuration

1. **Interpreter**: Settings → Project → Python Interpreter → Add → Virtualenv Environment → Existing → Select `venv/bin/python`
2. **Code Style**: Settings → Editor → Code Style → Python → Set line length to 100
3. **Testing**: Settings → Tools → Python Integrated Tools → Default test runner → pytest
4. **Formatting**: Settings → Tools → Black → Enable Black formatter

### Pre-commit Hooks

Install pre-commit hooks to ensure code quality:

**`.pre-commit-config.yaml`**:
```yaml
repos:
  - repo: https://github.com/psf/black
    rev: 23.12.1
    hooks:
      - id: black
        args: [--line-length=100]
  
  - repo: https://github.com/pycqa/isort
    rev: 5.13.2
    hooks:
      - id: isort
        args: [--profile=black]
  
  - repo: https://github.com/pycqa/flake8
    rev: 7.0.0
    hooks:
      - id: flake8
        args: [--max-line-length=100, --extend-ignore=E203]
  
  - repo: https://github.com/pre-commit/mirrors-mypy
    rev: v1.8.0
    hooks:
      - id: mypy
        additional_dependencies: [types-all]
```

**Install hooks**:
```bash
pip install pre-commit
pre-commit install
```

## Extending the Platform

### Adding a New Data Source

#### Step 1: Define Schema

Create schema file in `config/schemas/new_source.json`:

```json
{
  "name": "new_source",
  "columns": {
    "record_id": {
      "type": "string",
      "required": true,
      "description": "Unique record identifier"
    },
    "timestamp": {
      "type": "datetime",
      "required": true,
      "description": "Record timestamp"
    },
    "amount": {
      "type": "float",
      "required": true,
      "description": "Transaction amount"
    }
  }
}
```

#### Step 2: Create Data Loader

Create `src/data_loading/new_source_loader.py`:

```python
from typing import Optional
import pandas as pd
from src.storage.raw_zone import RawZoneStorage
from src.etl.schema_validator import SchemaValidator

class NewSourceLoader:
    """Load data from new source."""
    
    def __init__(self, raw_zone: RawZoneStorage):
        self.raw_zone = raw_zone
        self.validator = SchemaValidator("config/schemas/new_source.json")
    
    def load_data(self, file_path: str) -> pd.DataFrame:
        """Load and validate data from source."""
        # Load data
        data = pd.read_csv(file_path)
        
        # Validate schema
        is_valid, errors = self.validator.validate(data)
        if not is_valid:
            raise ValueError(f"Schema validation failed: {errors}")
        
        # Write to raw zone
        raw_path = self.raw_zone.write_raw_data(
            data=data,
            source="new_source",
            timestamp=pd.Timestamp.now()
        )
        
        return data
```

#### Step 3: Add to ETL Pipeline

Update `src/etl/pipeline.py`:

```python
from src.data_loading.new_source_loader import NewSourceLoader

class ETLPipeline:
    def __init__(self):
        # ... existing code ...
        self.new_source_loader = NewSourceLoader(self.raw_zone)
    
    def extract_new_source(self, file_path: str):
        """Extract data from new source."""
        return self.new_source_loader.load_data(file_path)
```

#### Step 4: Create Airflow DAG

Create `dags/new_source_dag.py`:

```python
from airflow import DAG
from airflow.operators.python import PythonOperator
from datetime import datetime, timedelta

default_args = {
    'owner': 'data_team',
    'depends_on_past': False,
    'start_date': datetime(2024, 1, 1),
    'email_on_failure': True,
    'email_on_retry': False,
    'retries': 3,
    'retry_delay': timedelta(minutes=5),
}

dag = DAG(
    'new_source_pipeline',
    default_args=default_args,
    description='Load data from new source',
    schedule_interval='0 */6 * * *',  # Every 6 hours
    catchup=False,
)

def extract_new_source(**context):
    from src.etl.pipeline import ETLPipeline
    pipeline = ETLPipeline()
    pipeline.extract_new_source('/path/to/data.csv')

extract_task = PythonOperator(
    task_id='extract_new_source',
    python_callable=extract_new_source,
    dag=dag,
)
```

#### Step 5: Add Tests

Create `tests/unit/test_new_source_loader.py`:

```python
import pytest
import pandas as pd
from src.data_loading.new_source_loader import NewSourceLoader

def test_load_valid_data(raw_zone_storage):
    """Test loading valid data."""
    loader = NewSourceLoader(raw_zone_storage)
    
    # Create test data
    data = pd.DataFrame({
        'record_id': ['REC_001', 'REC_002'],
        'timestamp': ['2024-01-15 10:00:00', '2024-01-15 11:00:00'],
        'amount': [100.0, 200.0]
    })
    
    # Save to temp file
    temp_file = '/tmp/test_data.csv'
    data.to_csv(temp_file, index=False)
    
    # Load data
    result = loader.load_data(temp_file)
    
    assert len(result) == 2
    assert 'record_id' in result.columns

def test_load_invalid_schema(raw_zone_storage):
    """Test loading data with invalid schema."""
    loader = NewSourceLoader(raw_zone_storage)
    
    # Create invalid data (missing required column)
    data = pd.DataFrame({
        'record_id': ['REC_001'],
        'amount': [100.0]
        # Missing 'timestamp'
    })
    
    temp_file = '/tmp/invalid_data.csv'
    data.to_csv(temp_file, index=False)
    
    # Should raise ValueError
    with pytest.raises(ValueError, match="Schema validation failed"):
        loader.load_data(temp_file)
```

### Adding a New ML Model

#### Step 1: Define Model Class

Create `src/ml/new_model.py`:

```python
from typing import Dict, Any
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from src.ml.model_manager import ModelManager

class NewModel:
    """New ML model for specific prediction task."""
    
    def __init__(self, model_manager: ModelManager):
        self.model_manager = model_manager
        self.model = None
    
    def train(
        self,
        features: pd.DataFrame,
        labels: pd.Series,
        config: Dict[str, Any]
    ):
        """Train the model."""
        # Create model
        self.model = RandomForestClassifier(
            n_estimators=config.get('n_estimators', 100),
            max_depth=config.get('max_depth', 10),
            random_state=42
        )
        
        # Train
        self.model.fit(features, labels)
        
        # Save
        self.model_manager.save_model(
            model=self.model,
            model_type='new_model',
            version='1.0',
            metadata={
                'features': list(features.columns),
                'config': config
            }
        )
    
    def predict(self, features: pd.DataFrame) -> pd.Series:
        """Make predictions."""
        if self.model is None:
            self.model = self.model_manager.load_model('new_model', '1.0')
        
        return pd.Series(
            self.model.predict(features),
            index=features.index
        )
```

#### Step 2: Add Feature Engineering

Update `src/ml/feature_engineer.py`:

```python
def calculate_new_features(self, customer_id: str) -> Dict[str, float]:
    """Calculate new features for the model."""
    # Query data
    query = """
        SELECT 
            COUNT(*) as feature_1,
            AVG(amount) as feature_2,
            MAX(amount) as feature_3
        FROM fact_transactions
        WHERE customer_sk = (
            SELECT customer_sk FROM dim_customer 
            WHERE customer_id = %s AND is_current = TRUE
        )
    """
    
    result = self.dw.execute_query(query, (customer_id,))
    
    return {
        'feature_1': result[0][0],
        'feature_2': result[0][1],
        'feature_3': result[0][2]
    }
```

#### Step 3: Add Training Script

Create `scripts/train_new_model.py`:

```python
import pandas as pd
from src.ml.new_model import NewModel
from src.ml.model_manager import ModelManager
from src.ml.feature_engineer import FeatureEngineer

def main():
    # Initialize components
    model_manager = ModelManager()
    feature_engineer = FeatureEngineer()
    new_model = NewModel(model_manager)
    
    # Load training data
    features = feature_engineer.generate_feature_set(
        customer_ids=['CUST_001', 'CUST_002', ...],
        as_of_date=pd.Timestamp.now()
    )
    
    # Load labels
    labels = pd.read_csv('data/labels.csv')['label']
    
    # Train model
    config = {
        'n_estimators': 100,
        'max_depth': 10
    }
    new_model.train(features, labels, config)
    
    print("Model training complete!")

if __name__ == '__main__':
    main()
```

#### Step 4: Add to ML Pipeline DAG

Update `dags/ml_pipeline_dag.py`:

```python
def train_new_model(**context):
    from scripts.train_new_model import main
    main()

train_new_model_task = PythonOperator(
    task_id='train_new_model',
    python_callable=train_new_model,
    dag=dag,
)

# Add to task dependencies
train_fraud_model >> train_new_model_task
```

#### Step 5: Add Model Monitoring

Update `src/ml/model_monitor.py`:

```python
def monitor_new_model(self):
    """Monitor new model performance."""
    # Load model predictions
    predictions = self.load_predictions('new_model')
    actuals = self.load_actuals('new_model')
    
    # Calculate metrics
    metrics = self.calculate_performance_metrics(predictions, actuals)
    
    # Log metrics
    self.log_metrics('new_model', '1.0', metrics, pd.Timestamp.now())
    
    # Check for drift
    current_features = self.load_current_features()
    reference_features = self.load_reference_features('new_model')
    drift = self.detect_feature_drift(current_features, reference_features)
    
    if drift['is_significant']:
        self.alert('New model drift detected', drift)
```

### Adding a New API Endpoint

#### Step 1: Define Request/Response Models

Update `src/api/main.py`:

```python
from pydantic import BaseModel

class NewEndpointRequest(BaseModel):
    """Request model for new endpoint."""
    parameter1: str
    parameter2: int
    parameter3: Optional[float] = None

class NewEndpointResponse(BaseModel):
    """Response model for new endpoint."""
    result: str
    value: float
    timestamp: datetime
```

#### Step 2: Implement Endpoint

```python
@app.post("/api/v1/new-endpoint", response_model=NewEndpointResponse)
async def new_endpoint(
    request: NewEndpointRequest,
    current_user: User = Depends(get_current_active_user),
    dw: DataWarehouse = Depends(get_data_warehouse)
):
    """New API endpoint description.
    
    Args:
        request: Request parameters
        current_user: Authenticated user
        dw: Database connection
        
    Returns:
        NewEndpointResponse with results
        
    Raises:
        HTTPException: If operation fails
    """
    try:
        # Check permissions
        if not check_permission(current_user, 'new_endpoint', 'read'):
            raise HTTPException(status_code=403, detail="Insufficient permissions")
        
        # Perform operation
        result = perform_operation(request.parameter1, request.parameter2)
        
        # Log access
        audit_logger.log_access(
            user=current_user.username,
            resource='new_endpoint',
            action='read',
            timestamp=datetime.now()
        )
        
        return NewEndpointResponse(
            result=result,
            value=calculate_value(result),
            timestamp=datetime.now()
        )
    
    except Exception as e:
        logger.error(f"Error in new_endpoint: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error")
```

#### Step 3: Add Tests

Create `tests/unit/test_api_new_endpoint.py`:

```python
from fastapi.testclient import TestClient
from src.api.main import app

client = TestClient(app)

def test_new_endpoint_success(auth_token):
    """Test successful endpoint call."""
    response = client.post(
        "/api/v1/new-endpoint",
        headers={"Authorization": f"Bearer {auth_token}"},
        json={
            "parameter1": "test",
            "parameter2": 123,
            "parameter3": 45.67
        }
    )
    
    assert response.status_code == 200
    data = response.json()
    assert "result" in data
    assert "value" in data
    assert "timestamp" in data

def test_new_endpoint_unauthorized():
    """Test endpoint without authentication."""
    response = client.post(
        "/api/v1/new-endpoint",
        json={"parameter1": "test", "parameter2": 123}
    )
    
    assert response.status_code == 401

def test_new_endpoint_invalid_input(auth_token):
    """Test endpoint with invalid input."""
    response = client.post(
        "/api/v1/new-endpoint",
        headers={"Authorization": f"Bearer {auth_token}"},
        json={"parameter1": "test"}  # Missing parameter2
    )
    
    assert response.status_code == 422
```


## Testing Strategy

### Test Organization

The platform uses a three-tier testing approach:

1. **Unit Tests**: Test individual components in isolation
2. **Property-Based Tests**: Test universal properties across random inputs
3. **Integration Tests**: Test component interactions and end-to-end flows

### Unit Testing

#### Writing Unit Tests

**Location**: `tests/unit/`

**Example**: Testing Schema Validator

```python
# tests/unit/test_schema_validator.py
import pytest
import pandas as pd
from src.etl.schema_validator import SchemaValidator

@pytest.fixture
def sample_schema():
    """Sample schema for testing."""
    return {
        "columns": {
            "customer_id": {"type": "string", "required": True},
            "amount": {"type": "float", "required": True},
            "timestamp": {"type": "datetime", "required": True}
        }
    }

@pytest.fixture
def validator(sample_schema):
    """Create validator instance."""
    return SchemaValidator(sample_schema)

def test_validate_valid_data(validator):
    """Test validation of valid data."""
    data = pd.DataFrame({
        'customer_id': ['CUST_001', 'CUST_002'],
        'amount': [100.0, 200.0],
        'timestamp': pd.to_datetime(['2024-01-15', '2024-01-16'])
    })
    
    is_valid, errors = validator.validate(data)
    
    assert is_valid
    assert len(errors) == 0

def test_validate_missing_column(validator):
    """Test validation with missing required column."""
    data = pd.DataFrame({
        'customer_id': ['CUST_001'],
        'amount': [100.0]
        # Missing 'timestamp'
    })
    
    is_valid, errors = validator.validate(data)
    
    assert not is_valid
    assert any('timestamp' in error for error in errors)

def test_validate_wrong_type(validator):
    """Test validation with wrong data type."""
    data = pd.DataFrame({
        'customer_id': ['CUST_001'],
        'amount': ['not_a_number'],  # Should be float
        'timestamp': pd.to_datetime(['2024-01-15'])
    })
    
    is_valid, errors = validator.validate(data)
    
    assert not is_valid
    assert any('amount' in error for error in errors)
```

#### Running Unit Tests

```bash
# Run all unit tests
pytest tests/unit/

# Run specific test file
pytest tests/unit/test_schema_validator.py

# Run specific test
pytest tests/unit/test_schema_validator.py::test_validate_valid_data

# Run with verbose output
pytest tests/unit/ -v

# Run with coverage
pytest tests/unit/ --cov=src --cov-report=html
```

### Property-Based Testing

#### Writing Property Tests

**Location**: `tests/property/`

**Example**: Testing Idempotent Loading

```python
# tests/property/test_etl_properties.py
import pytest
from hypothesis import given, strategies as st
import pandas as pd
from src.etl.incremental_loader import IncrementalLoader

# Feature: banking-transaction-monitoring, Property 9: Idempotent incremental loading
@given(
    data=st.dataframes(
        columns={
            'transaction_id': st.text(min_size=5, max_size=10),
            'amount': st.floats(min_value=0.01, max_value=10000.0),
            'timestamp': st.datetimes(
                min_value=pd.Timestamp('2024-01-01'),
                max_value=pd.Timestamp('2024-12-31')
            )
        },
        rows=st.integers(min_value=1, max_value=100)
    )
)
def test_idempotent_loading(data, incremental_loader, cleaned_zone):
    """For any dataset, processing it multiple times should produce identical results."""
    # First load
    result1 = incremental_loader.load(data, 'test_source')
    
    # Second load (same data)
    result2 = incremental_loader.load(data, 'test_source')
    
    # Results should be identical
    assert len(result1) == len(result2)
    assert result1.equals(result2)
```

#### Custom Strategies

Create reusable data generators in `tests/conftest.py`:

```python
# tests/conftest.py
from hypothesis import strategies as st
import pandas as pd

@st.composite
def transaction_strategy(draw):
    """Generate realistic transaction data."""
    return {
        'transaction_id': draw(st.text(
            alphabet=st.characters(whitelist_categories=('Lu', 'Nd')),
            min_size=8,
            max_size=12
        )),
        'customer_id': draw(st.sampled_from([
            'CUST_001', 'CUST_002', 'CUST_003', 'CUST_004', 'CUST_005'
        ])),
        'amount': draw(st.floats(min_value=0.01, max_value=10000.0)),
        'channel': draw(st.sampled_from(['ATM', 'ONLINE', 'MOBILE', 'BRANCH', 'POS'])),
        'timestamp': draw(st.datetimes(
            min_value=pd.Timestamp('2024-01-01'),
            max_value=pd.Timestamp('2024-12-31')
        ))
    }

@st.composite
def customer_strategy(draw):
    """Generate realistic customer data."""
    return {
        'customer_id': draw(st.text(
            alphabet=st.characters(whitelist_categories=('Lu', 'Nd')),
            min_size=8,
            max_size=12
        )),
        'full_name': draw(st.text(min_size=5, max_size=50)),
        'income_bracket': draw(st.sampled_from(['LOW', 'MEDIUM', 'HIGH', 'VERY_HIGH'])),
        'risk_rating': draw(st.sampled_from(['LOW', 'MEDIUM', 'HIGH']))
    }
```

#### Running Property Tests

```bash
# Run all property tests
pytest tests/property/

# Run with more examples (default is 100)
pytest tests/property/ --hypothesis-show-statistics

# Run with specific seed for reproducibility
pytest tests/property/ --hypothesis-seed=12345

# Run with verbose hypothesis output
pytest tests/property/ -v --hypothesis-verbosity=verbose
```

### Integration Testing

#### Writing Integration Tests

**Location**: `tests/integration/`

**Example**: End-to-End ETL Test

```python
# tests/integration/test_end_to_end_pipeline.py
import pytest
import pandas as pd
from src.etl.pipeline import ETLPipeline
from src.storage.data_warehouse import DataWarehouse

def test_complete_etl_flow(raw_zone, cleaned_zone, data_warehouse):
    """Test complete ETL flow from raw to curated."""
    # Create test data
    transactions = pd.DataFrame({
        'transaction_id': ['TXN_001', 'TXN_002', 'TXN_003'],
        'customer_id': ['CUST_001', 'CUST_001', 'CUST_002'],
        'account_id': ['ACC_001', 'ACC_001', 'ACC_002'],
        'amount': [100.0, 200.0, 300.0],
        'channel': ['ATM', 'ONLINE', 'MOBILE'],
        'timestamp': pd.to_datetime([
            '2024-01-15 10:00:00',
            '2024-01-15 11:00:00',
            '2024-01-15 12:00:00'
        ])
    })
    
    # Write to raw zone
    raw_path = raw_zone.write_raw_data(
        data=transactions,
        source='test_transactions',
        timestamp=pd.Timestamp.now()
    )
    
    # Run ETL pipeline
    pipeline = ETLPipeline(raw_zone, cleaned_zone, data_warehouse)
    execution_id = pipeline.run(source='test_transactions')
    
    # Verify data in cleaned zone
    cleaned_files = cleaned_zone.list_files(execution_id=execution_id)
    assert len(cleaned_files) > 0
    
    # Verify data in warehouse
    result = data_warehouse.execute_query(
        "SELECT COUNT(*) FROM fact_transactions WHERE execution_id = %s",
        (execution_id,)
    )
    assert result[0][0] == 3
    
    # Verify lineage
    lineage = data_warehouse.execute_query(
        "SELECT * FROM data_lineage WHERE execution_id = %s",
        (execution_id,)
    )
    assert len(lineage) > 0
    
    # Verify audit trail
    audit = data_warehouse.execute_query(
        "SELECT * FROM audit_trail WHERE details->>'execution_id' = %s",
        (execution_id,)
    )
    assert len(audit) > 0
```

#### Running Integration Tests

```bash
# Run all integration tests
pytest tests/integration/

# Run with database cleanup
pytest tests/integration/ --cleanup

# Run specific integration test
pytest tests/integration/test_end_to_end_pipeline.py
```

### Test Fixtures

**Shared Fixtures** in `tests/conftest.py`:

```python
# tests/conftest.py
import pytest
from src.storage.raw_zone import RawZoneStorage
from src.storage.cleaned_zone import CleanedZoneStorage
from src.storage.data_warehouse import DataWarehouse

@pytest.fixture
def raw_zone_storage(tmp_path):
    """Create temporary raw zone storage."""
    return RawZoneStorage(base_path=str(tmp_path / 'raw'))

@pytest.fixture
def cleaned_zone_storage(tmp_path):
    """Create temporary cleaned zone storage."""
    return CleanedZoneStorage(base_path=str(tmp_path / 'cleaned'))

@pytest.fixture
def data_warehouse():
    """Create test database connection."""
    dw = DataWarehouse(connection_string='postgresql://test_user:test_pass@localhost:5432/test_db')
    
    # Setup: Create tables
    dw.execute_script('config/schema/create_tables.sql')
    
    yield dw
    
    # Teardown: Drop tables
    dw.execute_query("DROP SCHEMA public CASCADE; CREATE SCHEMA public;")
    dw.close()

@pytest.fixture
def auth_token():
    """Get authentication token for API tests."""
    from fastapi.testclient import TestClient
    from src.api.main import app
    
    client = TestClient(app)
    response = client.post(
        "/auth/token",
        data={"username": "admin", "password": "admin"}
    )
    return response.json()["access_token"]
```

### Test Coverage

#### Measure Coverage

```bash
# Run tests with coverage
pytest --cov=src --cov-report=html --cov-report=term

# View coverage report
open htmlcov/index.html  # Mac
xdg-open htmlcov/index.html  # Linux
start htmlcov/index.html  # Windows
```

#### Coverage Goals

- **Overall**: >80% code coverage
- **Critical Paths**: >95% coverage (ETL, security, data quality)
- **New Code**: 100% coverage required

## Code Style and Standards

### Code Formatting

Use **Black** for consistent code formatting:

```bash
# Format all code
black src/ tests/

# Check formatting without changes
black --check src/ tests/

# Format specific file
black src/etl/pipeline.py
```

### Import Sorting

Use **isort** for consistent import ordering:

```bash
# Sort imports
isort src/ tests/

# Check import sorting
isort --check-only src/ tests/
```

### Linting

Use **flake8** for code linting:

```bash
# Lint all code
flake8 src/ tests/

# Lint specific file
flake8 src/etl/pipeline.py

# Ignore specific errors
flake8 --extend-ignore=E203,W503 src/
```

### Type Checking

Use **mypy** for static type checking:

```bash
# Type check all code
mypy src/

# Type check specific file
mypy src/etl/pipeline.py

# Strict mode
mypy --strict src/
```

### Code Quality Checklist

Before committing code, ensure:

- [ ] All tests pass (`pytest`)
- [ ] Code is formatted (`black`)
- [ ] Imports are sorted (`isort`)
- [ ] No linting errors (`flake8`)
- [ ] Type hints are correct (`mypy`)
- [ ] Coverage is adequate (`pytest --cov`)
- [ ] Documentation is updated
- [ ] Commit message is descriptive

## Contribution Guidelines

### Git Workflow

#### Branch Naming

- **Feature**: `feature/add-new-model`
- **Bugfix**: `bugfix/fix-schema-validation`
- **Hotfix**: `hotfix/critical-security-fix`
- **Refactor**: `refactor/improve-etl-performance`

#### Commit Messages

Follow conventional commits format:

```
<type>(<scope>): <subject>

<body>

<footer>
```

**Types**:
- `feat`: New feature
- `fix`: Bug fix
- `docs`: Documentation changes
- `style`: Code style changes (formatting)
- `refactor`: Code refactoring
- `test`: Adding or updating tests
- `chore`: Maintenance tasks

**Examples**:
```
feat(etl): add support for incremental loading

Implement incremental loader with state management to support
efficient processing of only new records since last execution.

Closes #123
```

```
fix(api): correct authentication token expiration

Fix issue where tokens were expiring too quickly due to
incorrect timezone handling.

Fixes #456
```

### Pull Request Process

1. **Create Branch**
   ```bash
   git checkout -b feature/my-new-feature
   ```

2. **Make Changes**
   - Write code
   - Add tests
   - Update documentation

3. **Run Tests**
   ```bash
   pytest
   black src/ tests/
   flake8 src/ tests/
   mypy src/
   ```

4. **Commit Changes**
   ```bash
   git add .
   git commit -m "feat(scope): description"
   ```

5. **Push Branch**
   ```bash
   git push origin feature/my-new-feature
   ```

6. **Create Pull Request**
   - Provide clear description
   - Reference related issues
   - Add screenshots if applicable
   - Request reviewers

7. **Address Review Comments**
   - Make requested changes
   - Push updates
   - Re-request review

8. **Merge**
   - Squash and merge
   - Delete branch after merge

### Code Review Guidelines

**As a Reviewer**:
- Review within 24 hours
- Provide constructive feedback
- Check for:
  - Correctness
  - Test coverage
  - Code style
  - Documentation
  - Performance implications
  - Security concerns

**As an Author**:
- Respond to all comments
- Make requested changes
- Explain design decisions
- Keep PRs small and focused

## Debugging and Troubleshooting

### Debugging Techniques

#### Using Python Debugger (pdb)

```python
import pdb

def problematic_function(data):
    # Set breakpoint
    pdb.set_trace()
    
    # Code execution will pause here
    result = process_data(data)
    return result
```

**pdb Commands**:
- `n` (next): Execute next line
- `s` (step): Step into function
- `c` (continue): Continue execution
- `p variable`: Print variable value
- `l`: List source code
- `q`: Quit debugger

#### Using ipdb (Enhanced pdb)

```python
import ipdb

def problematic_function(data):
    ipdb.set_trace()
    result = process_data(data)
    return result
```

#### Logging for Debugging

```python
import logging

logger = logging.getLogger(__name__)
logger.setLevel(logging.DEBUG)

def process_data(data):
    logger.debug(f"Processing {len(data)} records")
    logger.debug(f"Data columns: {data.columns.tolist()}")
    
    result = transform(data)
    
    logger.debug(f"Result shape: {result.shape}")
    return result
```

### Common Issues and Solutions

#### Issue: Import Errors

**Problem**: `ModuleNotFoundError: No module named 'src'`

**Solution**:
```bash
# Set PYTHONPATH
export PYTHONPATH="${PYTHONPATH}:$(pwd)"

# Or add to .env
echo "PYTHONPATH=$(pwd)" >> .env
```

#### Issue: Database Connection Errors

**Problem**: `psycopg2.OperationalError: could not connect to server`

**Solution**:
```bash
# Check PostgreSQL is running
docker-compose ps postgres

# Check connection string
echo $DATABASE_URL

# Test connection
docker-compose exec postgres psql -U banking_user -d banking_dw -c "SELECT 1;"
```

#### Issue: Test Failures

**Problem**: Tests fail locally but pass in CI

**Solution**:
```bash
# Clean test cache
rm -rf .pytest_cache .hypothesis

# Reinstall dependencies
pip install -r requirements.txt --force-reinstall

# Run tests with verbose output
pytest -vv
```

### Performance Profiling

#### Using cProfile

```python
import cProfile
import pstats

def profile_function():
    profiler = cProfile.Profile()
    profiler.enable()
    
    # Code to profile
    result = expensive_operation()
    
    profiler.disable()
    stats = pstats.Stats(profiler)
    stats.sort_stats('cumulative')
    stats.print_stats(10)  # Top 10 functions
    
    return result
```

#### Using line_profiler

```bash
# Install
pip install line_profiler

# Add @profile decorator to function
# Run profiler
kernprof -l -v script.py
```

---

## Summary

This developer guide covers:

- **Code Structure**: Organized by layer with clear responsibilities
- **Development Setup**: Local environment configuration
- **Extending Platform**: Adding data sources, models, and endpoints
- **Testing**: Unit, property-based, and integration testing
- **Code Quality**: Formatting, linting, and type checking
- **Contribution**: Git workflow and PR process
- **Debugging**: Tools and techniques for troubleshooting

For additional resources:
- [README](../README.md) - Quick start guide
- [Architecture Documentation](architecture.md) - System design
- [API Documentation](api_documentation.md) - API reference
- [Operations Guide](operations_guide.md) - Platform operations

**Last Updated**: 2024-01-15  
**Version**: 1.0.0
