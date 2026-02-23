# Banking Transaction Monitoring Platform - Test Suite

This directory contains the test suite for the Banking Transaction Monitoring Platform, including unit tests, property-based tests, and integration tests.

## Test Structure

```
tests/
├── unit/              # Unit tests for individual components
├── property/          # Property-based tests using Hypothesis
├── integration/       # End-to-end integration tests
├── conftest.py        # Shared pytest fixtures and configuration
└── README.md          # This file
```

## Running Tests

### Prerequisites

1. **Start the PostgreSQL database** (required for property tests that use the database):
   ```bash
   docker-compose up -d postgres
   ```

2. **Create a test database** (one-time setup):
   ```bash
   # Connect to PostgreSQL
   docker exec -it banking-postgres psql -U banking_user -d banking_dw
   
   # Create test database
   CREATE DATABASE banking_dw_test;
   \q
   ```

3. **Set environment variable** (optional, if using non-default connection):
   ```bash
   export TEST_DATABASE_URL="postgresql://banking_user:banking_pass@localhost:5432/banking_dw_test"
   ```

### Run All Tests

```bash
# Run all tests
pytest

# Run with verbose output
pytest -v

# Run with coverage
pytest --cov=src --cov-report=html
```

### Run Specific Test Categories

```bash
# Run only unit tests
pytest tests/unit/

# Run only property-based tests
pytest tests/property/

# Run only integration tests
pytest tests/integration/
```

### Run Specific Test Files

```bash
# Run storage property tests
pytest tests/property/test_storage_properties.py

# Run data warehouse unit tests
pytest tests/unit/test_data_warehouse.py
```

### Run Specific Test Functions

```bash
# Run a specific property test
pytest tests/property/test_storage_properties.py::test_referential_integrity_enforcement_database -v

# Run with hypothesis statistics
pytest tests/property/test_storage_properties.py::test_referential_integrity_enforcement_database -v --hypothesis-show-statistics
```

## Property-Based Testing

This project uses [Hypothesis](https://hypothesis.readthedocs.io/) for property-based testing. Property tests verify that certain properties hold true across a wide range of randomly generated inputs.

### Configuration

- **Default examples**: 100 iterations per property test
- **Deadline**: Disabled (tests can take as long as needed)
- **Database**: Tests requiring database access will be skipped if the database is unavailable

### Property Test Guidelines

Each property test includes:
- A comment tag identifying the feature and property number
- A docstring describing the property being tested
- A validation tag indicating which requirements are covered

Example:
```python
# Property 2: Referential integrity enforcement
# **Validates: Requirements 1.5, 4.4**
@given(...)
@settings(max_examples=100, deadline=None)
def test_referential_integrity_enforcement_database(...):
    """
    Property 2: Referential integrity enforcement
    
    For any transaction record, the customer, account, and channel references 
    must exist in their respective dimension tables, otherwise the database 
    should reject the insert.
    
    **Validates: Requirements 1.5, 4.4**
    """
    ...
```

## Test Database Setup

The test database schema is automatically initialized by the `setup_test_database` fixture in `conftest.py`. This fixture:

1. Connects to the test database
2. Executes all SQL schema files in order:
   - `01_create_dimensions.sql` - Dimension tables
   - `02_create_fact_table.sql` - Fact table (partitioned)
   - `03_create_metadata_tables.sql` - Metadata and audit tables
   - `04_create_ml_tables.sql` - ML feature and model tables
   - `05_add_foreign_keys.sql` - Foreign key constraints
3. Handles errors gracefully (skips tests if database unavailable)

The `clean_test_database` fixture runs before each test to ensure test isolation by truncating all tables.

## Troubleshooting

### Tests are being skipped

**Symptom**: Tests show "SKIPPED (Test database not available)"

**Solution**: 
1. Ensure PostgreSQL is running: `docker-compose up -d postgres`
2. Verify connection: `docker exec -it banking-postgres psql -U banking_user -d banking_dw_test -c "SELECT 1"`
3. Check environment variable: `echo $TEST_DATABASE_URL`

### Foreign key constraint errors

**Symptom**: Tests fail with "violates foreign key constraint"

**Solution**: This is expected behavior for the referential integrity test! The test verifies that the database properly rejects invalid inserts.

### Hypothesis finds a counterexample

**Symptom**: Property test fails with a specific counterexample

**Solution**: 
1. Review the counterexample in the test output
2. Determine if it's a bug in the code or an issue with the test
3. Fix the code or update the test strategy
4. Re-run the test to verify the fix

### Database connection timeout

**Symptom**: Tests hang or timeout when connecting to database

**Solution**:
1. Check if PostgreSQL is healthy: `docker ps | grep banking-postgres`
2. Check PostgreSQL logs: `docker logs banking-postgres`
3. Verify port 5432 is not blocked by firewall
4. Try connecting manually: `psql -h localhost -U banking_user -d banking_dw_test`

## Continuous Integration

For CI/CD pipelines, use the following approach:

```yaml
# Example GitHub Actions workflow
- name: Start PostgreSQL
  run: docker-compose up -d postgres

- name: Wait for PostgreSQL
  run: |
    until docker exec banking-postgres pg_isready -U banking_user; do
      sleep 1
    done

- name: Create test database
  run: |
    docker exec banking-postgres psql -U banking_user -d banking_dw -c "CREATE DATABASE banking_dw_test;"

- name: Run tests
  run: pytest -v --cov=src --cov-report=xml
  env:
    TEST_DATABASE_URL: postgresql://banking_user:banking_pass@localhost:5432/banking_dw_test
```

## Test Coverage

To generate a coverage report:

```bash
# Generate HTML coverage report
pytest --cov=src --cov-report=html

# Open the report
open htmlcov/index.html  # macOS
xdg-open htmlcov/index.html  # Linux
start htmlcov/index.html  # Windows
```

## Writing New Tests

### Unit Tests

Place unit tests in `tests/unit/` with the naming convention `test_<module_name>.py`.

```python
def test_my_function():
    """Test that my_function works correctly."""
    result = my_function(input_data)
    assert result == expected_output
```

### Property Tests

Place property tests in `tests/property/` with the naming convention `test_<feature>_properties.py`.

```python
from hypothesis import given, strategies as st, settings

@given(input_data=st.integers())
@settings(max_examples=100, deadline=None)
def test_my_property(input_data):
    """Test that my property holds for all inputs."""
    result = my_function(input_data)
    assert result >= 0  # Property: result is always non-negative
```

### Integration Tests

Place integration tests in `tests/integration/` with the naming convention `test_<workflow>_integration.py`.

```python
def test_end_to_end_pipeline():
    """Test complete ETL pipeline from raw to curated."""
    # Load raw data
    # Run ETL pipeline
    # Verify data in curated zone
    pass
```

## Additional Resources

- [Pytest Documentation](https://docs.pytest.org/)
- [Hypothesis Documentation](https://hypothesis.readthedocs.io/)
- [SQLAlchemy Testing](https://docs.sqlalchemy.org/en/20/core/testing.html)
- [Property-Based Testing Guide](https://hypothesis.works/articles/what-is-property-based-testing/)
