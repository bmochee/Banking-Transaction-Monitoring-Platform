"""Integration tests for SchemaValidator with actual dataset files.

Tests schema validation against real CSV data from the Dataset folder.
"""

import pytest
import pandas as pd
from pathlib import Path
from src.etl.schema_validator import SchemaValidator


class TestSchemaValidatorWithRealData:
    """Integration tests using actual dataset files."""
    
    def test_validate_transactions_data(self):
        """Test validation of actual transactions data."""
        # Load schema
        schema_path = "config/schemas/transactions_schema.json"
        if not Path(schema_path).exists():
            pytest.skip("Transactions schema file not found")
        
        validator = SchemaValidator.from_json_file(schema_path)
        
        # Load actual data
        data_path = "Dataset/transactions.csv"
        if not Path(data_path).exists():
            pytest.skip("Transactions data file not found")
        
        df = pd.read_csv(data_path)
        
        # Validate
        is_valid, errors = validator.validate(df)
        
        # The data may have quality issues, but we should get meaningful errors
        if not is_valid:
            print(f"\nValidation errors found (expected for raw data):")
            for error in errors[:5]:  # Print first 5 errors
                print(f"  - {error}")
        
        # Check that validator ran without crashing
        assert isinstance(is_valid, bool)
        assert isinstance(errors, list)
    
    def test_validate_customers_data(self):
        """Test validation of actual customers data."""
        # Load schema
        schema_path = "config/schemas/customers_schema.json"
        if not Path(schema_path).exists():
            pytest.skip("Customers schema file not found")
        
        validator = SchemaValidator.from_json_file(schema_path)
        
        # Load actual data
        data_path = "Dataset/customers.csv"
        if not Path(data_path).exists():
            pytest.skip("Customers data file not found")
        
        df = pd.read_csv(data_path)
        
        # Validate
        is_valid, errors = validator.validate(df)
        
        # Check that validator ran without crashing
        assert isinstance(is_valid, bool)
        assert isinstance(errors, list)
    
    def test_validate_accounts_data(self):
        """Test validation of actual accounts data."""
        # Load schema
        schema_path = "config/schemas/accounts_schema.json"
        if not Path(schema_path).exists():
            pytest.skip("Accounts schema file not found")
        
        validator = SchemaValidator.from_json_file(schema_path)
        
        # Load actual data
        data_path = "Dataset/accounts.csv"
        if not Path(data_path).exists():
            pytest.skip("Accounts data file not found")
        
        df = pd.read_csv(data_path)
        
        # Validate
        is_valid, errors = validator.validate(df)
        
        # Check that validator ran without crashing
        assert isinstance(is_valid, bool)
        assert isinstance(errors, list)
    
    def test_schema_validator_detects_missing_columns(self):
        """Test that validator detects missing columns in subset of data."""
        schema_path = "config/schemas/transactions_schema.json"
        if not Path(schema_path).exists():
            pytest.skip("Transactions schema file not found")
        
        validator = SchemaValidator.from_json_file(schema_path)
        
        # Create dataframe with only some columns
        df = pd.DataFrame({
            'TransactionID': [1, 2, 3],
            'Amount': [100.0, 200.0, 300.0]
            # Missing other required columns
        })
        
        is_valid, errors = validator.validate(df)
        
        assert not is_valid
        assert len(errors) > 0
        # Should detect missing required columns
        assert any('Missing required column' in error for error in errors)
