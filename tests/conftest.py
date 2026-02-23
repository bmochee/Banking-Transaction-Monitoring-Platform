"""
Pytest configuration and fixtures for banking transaction monitoring tests.

This module provides shared fixtures and configuration for all tests,
including database setup for property-based tests.
"""

import os
import pytest
from sqlalchemy import create_engine, text
from pathlib import Path


@pytest.fixture(scope="session")
def test_database_url():
    """Provide test database connection URL.
    
    Returns the database URL from environment variable or default test database.
    """
    return os.getenv(
        'TEST_DATABASE_URL',
        'postgresql://banking_user:banking_pass@localhost:5432/banking_dw_test'
    )


@pytest.fixture(scope="session")
def setup_test_database(test_database_url):
    """Set up test database schema.
    
    Creates all necessary tables and constraints for testing.
    This fixture runs once per test session.
    """
    try:
        engine = create_engine(test_database_url)
        
        # Test connection
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        
        # Read and execute schema files in order
        schema_dir = Path(__file__).parent.parent / "config" / "schema"
        schema_files = [
            "01_create_dimensions.sql",
            "02_create_fact_table.sql",
            "03_create_metadata_tables.sql",
            "04_create_ml_tables.sql",
            "05_add_foreign_keys.sql"
        ]
        
        with engine.begin() as conn:
            for schema_file in schema_files:
                schema_path = schema_dir / schema_file
                if schema_path.exists():
                    with open(schema_path, 'r') as f:
                        sql = f.read()
                        # Execute each statement separately
                        for statement in sql.split(';'):
                            statement = statement.strip()
                            if statement:
                                try:
                                    conn.execute(text(statement))
                                except Exception as e:
                                    # Ignore errors for already existing objects
                                    if 'already exists' not in str(e).lower():
                                        print(f"Warning executing {schema_file}: {e}")
        
        engine.dispose()
        yield test_database_url
        
    except Exception as e:
        # If database is not available, tests will be skipped
        pytest.skip(f"Test database not available: {e}")


@pytest.fixture
def clean_test_database(test_database_url):
    """Clean test database before each test.
    
    Truncates all tables to ensure test isolation.
    """
    try:
        engine = create_engine(test_database_url)
        
        with engine.begin() as conn:
            # Truncate tables in reverse dependency order
            conn.execute(text("TRUNCATE TABLE fact_transactions CASCADE"))
            conn.execute(text("TRUNCATE TABLE dim_customer CASCADE"))
            conn.execute(text("TRUNCATE TABLE dim_account CASCADE"))
            conn.execute(text("TRUNCATE TABLE dim_channel CASCADE"))
            conn.execute(text("DELETE FROM dim_date WHERE date_sk >= 20200101"))
            conn.execute(text("TRUNCATE TABLE data_lineage CASCADE"))
            conn.execute(text("TRUNCATE TABLE data_quality_violations CASCADE"))
            conn.execute(text("TRUNCATE TABLE etl_execution_log CASCADE"))
            conn.execute(text("TRUNCATE TABLE audit_trail CASCADE"))
        
        engine.dispose()
        yield
        
    except Exception as e:
        pytest.skip(f"Could not clean test database: {e}")
