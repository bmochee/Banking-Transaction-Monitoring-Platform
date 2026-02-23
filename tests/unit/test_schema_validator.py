"""Unit tests for SchemaValidator component.

Tests schema validation functionality including required columns,
data types, and nullable constraints.
"""

import json
import pytest
import pandas as pd
import numpy as np
from pathlib import Path
from src.etl.schema_validator import SchemaValidator


@pytest.fixture
def sample_schema():
    """Sample schema definition for testing."""
    return {
        "name": "test_transactions",
        "description": "Test transaction schema",
        "required_columns": ["transaction_id", "amount", "date"],
        "columns": {
            "transaction_id": {
                "type": "int64",
                "nullable": False,
                "description": "Transaction ID"
            },
            "amount": {
                "type": "float64",
                "nullable": False,
                "description": "Transaction amount"
            },
            "date": {
                "type": "datetime64",
                "nullable": False,
                "description": "Transaction date"
            },
            "description": {
                "type": "object",
                "nullable": True,
                "description": "Optional description"
            }
        }
    }


@pytest.fixture
def valid_dataframe():
    """Valid dataframe matching sample schema."""
    return pd.DataFrame({
        'transaction_id': [1, 2, 3],
        'amount': [100.50, 200.75, 300.00],
        'date': pd.to_datetime(['2024-01-01', '2024-01-02', '2024-01-03']),
        'description': ['Payment', 'Transfer', None]
    })


class TestSchemaValidatorInit:
    """Tests for SchemaValidator initialization."""
    
    def test_init_with_valid_schema(self, sample_schema):
        """Test initialization with valid schema."""
        validator = SchemaValidator(sample_schema)
        assert validator.schema == sample_schema
    
    def test_init_with_invalid_type(self):
        """Test initialization with non-dict schema raises ValueError."""
        with pytest.raises(ValueError, match="schema_definition must be a dictionary"):
            SchemaValidator("not a dict")
    
    def test_init_with_missing_keys(self):
        """Test initialization with missing required keys raises ValueError."""
        invalid_schema = {"name": "test"}
        with pytest.raises(ValueError, match="missing required keys"):
            SchemaValidator(invalid_schema)


class TestSchemaValidatorFromJsonFile:
    """Tests for loading schema from JSON file."""
    
    def test_from_json_file_success(self, tmp_path, sample_schema):
        """Test loading valid JSON schema file."""
        schema_file = tmp_path / "test_schema.json"
        with open(schema_file, 'w') as f:
            json.dump(sample_schema, f)
        
        validator = SchemaValidator.from_json_file(str(schema_file))
        assert validator.schema == sample_schema
    
    def test_from_json_file_not_found(self):
        """Test loading non-existent file raises FileNotFoundError."""
        with pytest.raises(FileNotFoundError):
            SchemaValidator.from_json_file("nonexistent.json")
    
    def test_from_json_file_invalid_json(self, tmp_path):
        """Test loading invalid JSON raises JSONDecodeError."""
        schema_file = tmp_path / "invalid.json"
        with open(schema_file, 'w') as f:
            f.write("{ invalid json }")
        
        with pytest.raises(json.JSONDecodeError):
            SchemaValidator.from_json_file(str(schema_file))


class TestCheckRequiredColumns:
    """Tests for required column checking."""
    
    def test_all_required_columns_present(self, sample_schema, valid_dataframe):
        """Test when all required columns are present."""
        validator = SchemaValidator(sample_schema)
        missing = validator.check_required_columns(valid_dataframe)
        assert missing == []
    
    def test_missing_required_columns(self, sample_schema):
        """Test detection of missing required columns."""
        validator = SchemaValidator(sample_schema)
        df = pd.DataFrame({
            'transaction_id': [1, 2],
            'amount': [100.0, 200.0]
            # 'date' is missing
        })
        missing = validator.check_required_columns(df)
        assert missing == ['date']
    
    def test_multiple_missing_columns(self, sample_schema):
        """Test detection of multiple missing columns."""
        validator = SchemaValidator(sample_schema)
        df = pd.DataFrame({
            'transaction_id': [1, 2]
            # 'amount' and 'date' are missing
        })
        missing = validator.check_required_columns(df)
        assert set(missing) == {'amount', 'date'}
    
    def test_extra_columns_allowed(self, sample_schema, valid_dataframe):
        """Test that extra columns don't cause validation failure."""
        validator = SchemaValidator(sample_schema)
        df = valid_dataframe.copy()
        df['extra_column'] = ['a', 'b', 'c']
        missing = validator.check_required_columns(df)
        assert missing == []


class TestCheckDataTypes:
    """Tests for data type checking."""
    
    def test_correct_data_types(self, sample_schema, valid_dataframe):
        """Test when all data types are correct."""
        validator = SchemaValidator(sample_schema)
        errors = validator.check_data_types(valid_dataframe)
        assert errors == []
    
    def test_incorrect_integer_type(self, sample_schema):
        """Test detection of incorrect integer type."""
        validator = SchemaValidator(sample_schema)
        df = pd.DataFrame({
            'transaction_id': ['1', '2', '3'],  # String instead of int
            'amount': [100.0, 200.0, 300.0],
            'date': pd.to_datetime(['2024-01-01', '2024-01-02', '2024-01-03'])
        })
        errors = validator.check_data_types(df)
        assert len(errors) == 1
        assert 'transaction_id' in errors[0]
        assert 'int64' in errors[0]
    
    def test_incorrect_float_type(self, sample_schema):
        """Test detection of incorrect float type."""
        validator = SchemaValidator(sample_schema)
        df = pd.DataFrame({
            'transaction_id': [1, 2, 3],
            'amount': ['100', '200', '300'],  # String instead of float
            'date': pd.to_datetime(['2024-01-01', '2024-01-02', '2024-01-03'])
        })
        errors = validator.check_data_types(df)
        assert len(errors) == 1
        assert 'amount' in errors[0]
        assert 'float64' in errors[0]
    
    def test_incorrect_datetime_type(self, sample_schema):
        """Test detection of incorrect datetime type."""
        validator = SchemaValidator(sample_schema)
        df = pd.DataFrame({
            'transaction_id': [1, 2, 3],
            'amount': [100.0, 200.0, 300.0],
            'date': ['2024-01-01', '2024-01-02', '2024-01-03']  # String instead of datetime
        })
        errors = validator.check_data_types(df)
        assert len(errors) == 1
        assert 'date' in errors[0]
        assert 'datetime64' in errors[0]
    
    def test_multiple_type_errors(self, sample_schema):
        """Test detection of multiple type errors."""
        validator = SchemaValidator(sample_schema)
        df = pd.DataFrame({
            'transaction_id': ['1', '2', '3'],  # Wrong type
            'amount': ['100', '200', '300'],  # Wrong type
            'date': pd.to_datetime(['2024-01-01', '2024-01-02', '2024-01-03'])
        })
        errors = validator.check_data_types(df)
        assert len(errors) == 2


class TestNullableConstraints:
    """Tests for nullable constraint checking."""
    
    def test_nullable_column_with_nulls(self, sample_schema, valid_dataframe):
        """Test that nullable columns can contain nulls."""
        validator = SchemaValidator(sample_schema)
        is_valid, errors = validator.validate(valid_dataframe)
        assert is_valid
        assert errors == []
    
    def test_non_nullable_column_with_nulls(self, sample_schema):
        """Test detection of nulls in non-nullable column."""
        validator = SchemaValidator(sample_schema)
        df = pd.DataFrame({
            'transaction_id': [1, 2, None],  # Null in non-nullable column
            'amount': [100.0, 200.0, 300.0],
            'date': pd.to_datetime(['2024-01-01', '2024-01-02', '2024-01-03'])
        })
        is_valid, errors = validator.validate(df)
        assert not is_valid
        assert any('transaction_id' in error and 'null' in error.lower() for error in errors)
    
    def test_multiple_nullable_violations(self, sample_schema):
        """Test detection of multiple nullable violations."""
        validator = SchemaValidator(sample_schema)
        df = pd.DataFrame({
            'transaction_id': [1, None, 3],  # Null in non-nullable
            'amount': [100.0, None, 300.0],  # Null in non-nullable
            'date': pd.to_datetime(['2024-01-01', '2024-01-02', '2024-01-03'])
        })
        is_valid, errors = validator.validate(df)
        assert not is_valid
        # Should have errors for both transaction_id and amount
        assert len([e for e in errors if 'null' in e.lower()]) == 2


class TestValidate:
    """Tests for complete validation."""
    
    def test_validate_success(self, sample_schema, valid_dataframe):
        """Test successful validation of valid dataframe."""
        validator = SchemaValidator(sample_schema)
        is_valid, errors = validator.validate(valid_dataframe)
        assert is_valid
        assert errors == []
    
    def test_validate_with_all_error_types(self, sample_schema):
        """Test validation with missing columns, type errors, and nullable violations."""
        validator = SchemaValidator(sample_schema)
        df = pd.DataFrame({
            'transaction_id': ['1', None, '3'],  # Wrong type + null
            'amount': [100.0, 200.0, 300.0]
            # 'date' is missing
        })
        is_valid, errors = validator.validate(df)
        assert not is_valid
        assert len(errors) >= 3  # Missing column + type error + nullable violation
    
    def test_validate_empty_dataframe(self, sample_schema):
        """Test validation of empty dataframe."""
        validator = SchemaValidator(sample_schema)
        df = pd.DataFrame()
        is_valid, errors = validator.validate(df)
        assert not is_valid
        assert len(errors) == 3  # All required columns missing


class TestGetSchemaInfo:
    """Tests for schema information retrieval."""
    
    def test_get_schema_info(self, sample_schema):
        """Test retrieval of schema information."""
        validator = SchemaValidator(sample_schema)
        info = validator.get_schema_info()
        
        assert info['name'] == 'test_transactions'
        assert info['description'] == 'Test transaction schema'
        assert info['required_columns'] == ['transaction_id', 'amount', 'date']
        assert info['total_columns'] == 4
        assert 'columns' in info


class TestRealSchemaFiles:
    """Tests using actual schema files from config/schemas/."""
    
    def test_load_transactions_schema(self):
        """Test loading actual transactions schema file."""
        schema_path = "config/schemas/transactions_schema.json"
        if Path(schema_path).exists():
            validator = SchemaValidator.from_json_file(schema_path)
            assert validator.schema['name'] == 'transactions'
            assert 'TransactionID' in validator.schema['required_columns']
    
    def test_load_customers_schema(self):
        """Test loading actual customers schema file."""
        schema_path = "config/schemas/customers_schema.json"
        if Path(schema_path).exists():
            validator = SchemaValidator.from_json_file(schema_path)
            assert validator.schema['name'] == 'customers'
            assert 'CustomerID' in validator.schema['required_columns']
