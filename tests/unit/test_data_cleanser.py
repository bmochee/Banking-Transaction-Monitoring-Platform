"""Unit tests for DataCleanser component.

Tests data cleansing functionality including null handling,
duplicate removal, and financial field standardization.
"""

import pytest
import pandas as pd
import numpy as np
from datetime import datetime
from src.etl.data_cleanser import DataCleanser


@pytest.fixture
def cleanser():
    """DataCleanser instance for testing."""
    return DataCleanser()


@pytest.fixture
def sample_dataframe():
    """Sample dataframe with various data quality issues."""
    return pd.DataFrame({
        'customer_id': [1, 2, None, 4, 5],
        'amount': [100.555, 200.777, 300.999, None, 500.123],
        'transaction_date': ['2024-01-01', '2024-01-02', '2024-01-03', '2024-01-04', '2024-01-05'],
        'currency': ['usd', 'EUR ', ' gbp', None, 'JPY'],
        'notes': ['Note 1', None, 'Note 3', None, 'Note 5']
    })


class TestHandleNulls:
    """Tests for null handling functionality."""
    
    def test_drop_strategy(self, cleanser):
        """Test drop strategy removes rows with nulls."""
        df = pd.DataFrame({
            'id': [1, 2, 3, 4],
            'value': [10, None, 30, 40]
        })
        
        null_strategy = {
            'value': {'strategy': 'drop'}
        }
        
        result = cleanser.handle_nulls(df, null_strategy)
        
        assert len(result) == 3
        assert result['value'].isna().sum() == 0
        assert list(result['id']) == [1, 3, 4]
    
    def test_fill_strategy_with_value(self, cleanser):
        """Test fill strategy replaces nulls with specified value."""
        df = pd.DataFrame({
            'id': [1, 2, 3, 4],
            'value': [10.0, None, 30.0, None]
        })
        
        null_strategy = {
            'value': {'strategy': 'fill', 'fill_value': 0.0}
        }
        
        result = cleanser.handle_nulls(df, null_strategy)
        
        assert len(result) == 4
        assert result['value'].isna().sum() == 0
        assert list(result['value']) == [10.0, 0.0, 30.0, 0.0]
    
    def test_fill_strategy_with_string(self, cleanser):
        """Test fill strategy with string value."""
        df = pd.DataFrame({
            'id': [1, 2, 3],
            'name': ['Alice', None, 'Charlie']
        })
        
        null_strategy = {
            'name': {'strategy': 'fill', 'fill_value': 'Unknown'}
        }
        
        result = cleanser.handle_nulls(df, null_strategy)
        
        assert list(result['name']) == ['Alice', 'Unknown', 'Charlie']
    
    def test_keep_strategy(self, cleanser):
        """Test keep strategy leaves nulls unchanged."""
        df = pd.DataFrame({
            'id': [1, 2, 3, 4],
            'notes': ['A', None, 'C', None]
        })
        
        null_strategy = {
            'notes': {'strategy': 'keep'}
        }
        
        result = cleanser.handle_nulls(df, null_strategy)
        
        assert len(result) == 4
        assert result['notes'].isna().sum() == 2
    
    def test_multiple_columns_different_strategies(self, cleanser, sample_dataframe):
        """Test applying different strategies to multiple columns."""
        null_strategy = {
            'customer_id': {'strategy': 'drop'},
            'amount': {'strategy': 'fill', 'fill_value': 0.0},
            'notes': {'strategy': 'keep'}
        }
        
        result = cleanser.handle_nulls(sample_dataframe, null_strategy)
        
        # customer_id null row should be dropped
        assert len(result) == 4
        # amount nulls should be filled
        assert result['amount'].isna().sum() == 0
        # notes nulls should be kept
        assert result['notes'].isna().sum() == 2
    
    def test_fill_without_fill_value_raises_error(self, cleanser):
        """Test that fill strategy without fill_value raises ValueError."""
        df = pd.DataFrame({'value': [1, None, 3]})
        
        null_strategy = {
            'value': {'strategy': 'fill'}  # Missing fill_value
        }
        
        with pytest.raises(ValueError, match="no 'fill_value' specified"):
            cleanser.handle_nulls(df, null_strategy)
    
    def test_invalid_strategy_raises_error(self, cleanser):
        """Test that invalid strategy raises ValueError."""
        df = pd.DataFrame({'value': [1, None, 3]})
        
        null_strategy = {
            'value': {'strategy': 'invalid_strategy'}
        }
        
        with pytest.raises(ValueError, match="Invalid null handling strategy"):
            cleanser.handle_nulls(df, null_strategy)
    
    def test_column_not_in_dataframe_skipped(self, cleanser):
        """Test that strategies for non-existent columns are skipped."""
        df = pd.DataFrame({'id': [1, 2, 3]})
        
        null_strategy = {
            'nonexistent_column': {'strategy': 'drop'}
        }
        
        # Should not raise error, just skip the column
        result = cleanser.handle_nulls(df, null_strategy)
        assert len(result) == 3
    
    def test_empty_strategy_dict(self, cleanser):
        """Test with empty strategy dictionary."""
        df = pd.DataFrame({'value': [1, None, 3]})
        
        result = cleanser.handle_nulls(df, {})
        
        # Should return unchanged dataframe
        assert len(result) == 3
        assert result['value'].isna().sum() == 1


class TestRemoveDuplicates:
    """Tests for duplicate removal functionality."""
    
    def test_remove_duplicates_single_column(self, cleanser):
        """Test removing duplicates based on single column."""
        df = pd.DataFrame({
            'id': [1, 2, 2, 3, 3, 3],
            'value': ['a', 'b', 'c', 'd', 'e', 'f']
        })
        
        result = cleanser.remove_duplicates(df, subset=['id'])
        
        assert len(result) == 3
        assert list(result['id']) == [1, 2, 3]
        # Should keep first occurrence
        assert list(result['value']) == ['a', 'b', 'd']
    
    def test_remove_duplicates_multiple_columns(self, cleanser):
        """Test removing duplicates based on multiple columns."""
        df = pd.DataFrame({
            'customer_id': [1, 1, 2, 2, 3],
            'product_id': ['A', 'B', 'A', 'A', 'A'],
            'amount': [100, 200, 300, 400, 500]
        })
        
        result = cleanser.remove_duplicates(df, subset=['customer_id', 'product_id'])
        
        assert len(result) == 4
        # (1, A), (1, B), (2, A), (3, A) - second (2, A) removed
    
    def test_no_duplicates(self, cleanser):
        """Test with dataframe that has no duplicates."""
        df = pd.DataFrame({
            'id': [1, 2, 3, 4],
            'value': ['a', 'b', 'c', 'd']
        })
        
        result = cleanser.remove_duplicates(df, subset=['id'])
        
        assert len(result) == 4
    
    def test_all_duplicates(self, cleanser):
        """Test with dataframe where all rows are duplicates."""
        df = pd.DataFrame({
            'id': [1, 1, 1, 1],
            'value': ['a', 'b', 'c', 'd']
        })
        
        result = cleanser.remove_duplicates(df, subset=['id'])
        
        assert len(result) == 1
        assert result['value'].iloc[0] == 'a'  # First occurrence kept
    
    def test_missing_column_raises_error(self, cleanser):
        """Test that missing column in subset raises ValueError."""
        df = pd.DataFrame({
            'id': [1, 2, 3],
            'value': ['a', 'b', 'c']
        })
        
        with pytest.raises(ValueError, match="columns not found"):
            cleanser.remove_duplicates(df, subset=['nonexistent_column'])
    
    def test_empty_dataframe(self, cleanser):
        """Test removing duplicates from empty dataframe."""
        df = pd.DataFrame({'id': [], 'value': []})
        
        result = cleanser.remove_duplicates(df, subset=['id'])
        
        assert len(result) == 0


class TestStandardizeFinancialFields:
    """Tests for financial field standardization."""
    
    def test_standardize_amount_fields(self, cleanser):
        """Test standardization of amount fields to 2 decimal places."""
        df = pd.DataFrame({
            'transaction_amount': [100.555, 200.777, 300.999],
            'fee_amount': [1.111, 2.222, 3.333]
        })
        
        result = cleanser.standardize_financial_fields(df)
        
        assert list(result['transaction_amount']) == [100.56, 200.78, 301.0]
        assert list(result['fee_amount']) == [1.11, 2.22, 3.33]
    
    def test_standardize_date_fields(self, cleanser):
        """Test standardization of date fields to datetime64."""
        df = pd.DataFrame({
            'transaction_date': ['2024-01-01', '2024-01-02', '2024-01-03'],
            'created_timestamp': ['2024-01-01 10:30:00', '2024-01-02 11:45:00', '2024-01-03 12:00:00']
        })
        
        result = cleanser.standardize_financial_fields(df)
        
        assert pd.api.types.is_datetime64_any_dtype(result['transaction_date'])
        assert pd.api.types.is_datetime64_any_dtype(result['created_timestamp'])
    
    def test_standardize_currency_fields(self, cleanser):
        """Test standardization of currency fields to uppercase."""
        df = pd.DataFrame({
            'currency': ['usd', 'EUR', ' gbp ', 'jpy'],
            'base_currency': ['USD', 'eur', 'GBP', ' chf ']
        })
        
        result = cleanser.standardize_financial_fields(df)
        
        assert list(result['currency']) == ['USD', 'EUR', 'GBP', 'JPY']
        assert list(result['base_currency']) == ['USD', 'EUR', 'GBP', 'CHF']
    
    def test_standardize_all_field_types(self, cleanser, sample_dataframe):
        """Test standardization of all field types together."""
        result = cleanser.standardize_financial_fields(sample_dataframe)
        
        # Check amounts are rounded to 2 decimals
        assert result['amount'].iloc[0] == 100.56
        assert result['amount'].iloc[1] == 200.78
        
        # Check dates are datetime64
        assert pd.api.types.is_datetime64_any_dtype(result['transaction_date'])
        
        # Check currencies are uppercase and stripped
        assert result['currency'].iloc[0] == 'USD'
        assert result['currency'].iloc[1] == 'EUR'
        assert result['currency'].iloc[2] == 'GBP'
    
    def test_amount_with_invalid_values(self, cleanser):
        """Test amount standardization with invalid values."""
        df = pd.DataFrame({
            'amount': [100.5, 'invalid', None, 300.7]
        })
        
        result = cleanser.standardize_financial_fields(df)
        
        # Invalid values should become NaN
        assert result['amount'].iloc[0] == 100.5
        assert pd.isna(result['amount'].iloc[1])
        assert pd.isna(result['amount'].iloc[2])
        assert result['amount'].iloc[3] == 300.7
    
    def test_date_with_invalid_values(self, cleanser):
        """Test date standardization with invalid values."""
        df = pd.DataFrame({
            'transaction_date': ['2024-01-01', 'invalid-date', None, '2024-01-03']
        })
        
        result = cleanser.standardize_financial_fields(df)
        
        # Invalid dates should become NaT
        assert pd.notna(result['transaction_date'].iloc[0])
        assert pd.isna(result['transaction_date'].iloc[1])
        assert pd.isna(result['transaction_date'].iloc[2])
        assert pd.notna(result['transaction_date'].iloc[3])
    
    def test_currency_with_null_values(self, cleanser):
        """Test currency standardization with null values."""
        df = pd.DataFrame({
            'currency': ['usd', None, 'eur', np.nan]
        })
        
        result = cleanser.standardize_financial_fields(df)
        
        assert result['currency'].iloc[0] == 'USD'
        assert pd.isna(result['currency'].iloc[1])
        assert result['currency'].iloc[2] == 'EUR'
        assert pd.isna(result['currency'].iloc[3])
    
    def test_no_financial_fields(self, cleanser):
        """Test with dataframe that has no financial fields."""
        df = pd.DataFrame({
            'id': [1, 2, 3],
            'name': ['Alice', 'Bob', 'Charlie']
        })
        
        result = cleanser.standardize_financial_fields(df)
        
        # Should return unchanged dataframe
        assert result.equals(df)
    
    def test_case_insensitive_field_detection(self, cleanser):
        """Test that field detection is case-insensitive."""
        df = pd.DataFrame({
            'AMOUNT': [100.555, 200.777],
            'Transaction_Date': ['2024-01-01', '2024-01-02'],
            'CURRENCY': ['usd', 'eur']
        })
        
        result = cleanser.standardize_financial_fields(df)
        
        # Should detect and standardize despite case differences
        assert result['AMOUNT'].iloc[0] == 100.56
        assert pd.api.types.is_datetime64_any_dtype(result['Transaction_Date'])
        assert result['CURRENCY'].iloc[0] == 'USD'


class TestIntegration:
    """Integration tests combining multiple cleansing operations."""
    
    def test_complete_cleansing_pipeline(self, cleanser):
        """Test complete cleansing pipeline with all operations."""
        df = pd.DataFrame({
            'transaction_id': [1, 2, 2, 3, None],
            'amount': [100.555, 200.777, 200.777, 300.999, 400.123],
            'transaction_date': ['2024-01-01', '2024-01-02', '2024-01-02', '2024-01-03', '2024-01-04'],
            'currency': ['usd', 'EUR', 'EUR', ' gbp', 'jpy'],
            'notes': ['Note 1', None, None, 'Note 3', 'Note 4']
        })
        
        # Step 1: Handle nulls
        null_strategy = {
            'transaction_id': {'strategy': 'drop'},
            'notes': {'strategy': 'fill', 'fill_value': 'No notes'}
        }
        df = cleanser.handle_nulls(df, null_strategy)
        
        # Step 2: Remove duplicates
        df = cleanser.remove_duplicates(df, subset=['transaction_id', 'amount'])
        
        # Step 3: Standardize financial fields
        df = cleanser.standardize_financial_fields(df)
        
        # Verify results
        assert len(df) == 3  # One row dropped (null id), one duplicate removed
        assert df['notes'].isna().sum() == 0  # All nulls filled
        assert df['amount'].iloc[0] == 100.56  # Amounts rounded
        assert pd.api.types.is_datetime64_any_dtype(df['transaction_date'])  # Dates converted
        assert df['currency'].iloc[0] == 'USD'  # Currencies uppercase
    
    def test_order_independence(self, cleanser):
        """Test that operation order doesn't affect final result (where applicable)."""
        df1 = pd.DataFrame({
            'id': [1, 2, 2, 3],
            'amount': [100.555, 200.777, 200.777, 300.999]
        })
        df2 = df1.copy()
        
        # Order 1: Standardize then deduplicate
        result1 = cleanser.standardize_financial_fields(df1)
        result1 = cleanser.remove_duplicates(result1, subset=['id', 'amount'])
        
        # Order 2: Deduplicate then standardize
        result2 = cleanser.remove_duplicates(df2, subset=['id', 'amount'])
        result2 = cleanser.standardize_financial_fields(result2)
        
        # Results should be equivalent
        assert len(result1) == len(result2)
        assert result1['amount'].equals(result2['amount'])

