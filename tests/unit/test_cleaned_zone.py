"""Unit tests for Cleaned Zone Storage component."""

import os
import shutil
import tempfile
from pathlib import Path
import pandas as pd
import pytest

from src.storage.cleaned_zone import CleanedZoneStorage


@pytest.fixture
def temp_cleaned_zone():
    """Create a temporary directory for cleaned zone testing."""
    temp_dir = tempfile.mkdtemp()
    yield temp_dir
    # Cleanup after test
    shutil.rmtree(temp_dir)


@pytest.fixture
def sample_dataframe():
    """Create a sample DataFrame for testing."""
    return pd.DataFrame({
        'id': [1, 2, 3],
        'name': ['Alice', 'Bob', 'Charlie'],
        'amount': [100.50, 200.75, 300.25]
    })


class TestCleanedZoneStorage:
    """Test suite for CleanedZoneStorage class."""
    
    def test_initialization_creates_directory(self, temp_cleaned_zone):
        """Test that initialization creates the base directory."""
        cleaned_zone_path = os.path.join(temp_cleaned_zone, "cleaned")
        storage = CleanedZoneStorage(base_path=cleaned_zone_path)
        
        assert os.path.exists(cleaned_zone_path)
        assert storage.base_path == Path(cleaned_zone_path)
    
    def test_write_cleaned_data(self, temp_cleaned_zone, sample_dataframe):
        """Test writing cleaned data with execution tracking."""
        storage = CleanedZoneStorage(base_path=os.path.join(temp_cleaned_zone, "cleaned"))
        execution_id = "etl_20240115_103045"
        
        file_path = storage.write_cleaned_data(
            data=sample_dataframe,
            source="transactions",
            execution_id=execution_id
        )
        
        # Check file path format (normalize path separators)
        normalized_path = file_path.replace('\\', '/')
        assert "transactions/transactions_etl_20240115_103045.parquet" in normalized_path
        
        # Check file exists
        full_path = Path(temp_cleaned_zone) / file_path
        assert full_path.exists()
        
        # Verify content
        loaded_data = pd.read_parquet(full_path)
        pd.testing.assert_frame_equal(loaded_data, sample_dataframe)
    
    def test_write_cleaned_data_creates_source_directory(self, temp_cleaned_zone, sample_dataframe):
        """Test that writing data creates source subdirectory if it doesn't exist."""
        storage = CleanedZoneStorage(base_path=os.path.join(temp_cleaned_zone, "cleaned"))
        execution_id = "etl_20240115_103045"
        
        file_path = storage.write_cleaned_data(
            data=sample_dataframe,
            source="new_source",
            execution_id=execution_id
        )
        
        # Check source directory was created
        source_dir = Path(temp_cleaned_zone) / "cleaned" / "new_source"
        assert source_dir.exists()
        assert source_dir.is_dir()
    
    def test_write_cleaned_data_empty_dataframe(self, temp_cleaned_zone):
        """Test that writing empty DataFrame raises ValueError."""
        storage = CleanedZoneStorage(base_path=os.path.join(temp_cleaned_zone, "cleaned"))
        empty_df = pd.DataFrame()
        
        with pytest.raises(ValueError, match="Cannot write empty DataFrame"):
            storage.write_cleaned_data(
                data=empty_df,
                source="test",
                execution_id="etl_test"
            )
    
    def test_write_cleaned_data_empty_execution_id(self, temp_cleaned_zone, sample_dataframe):
        """Test that empty execution_id raises ValueError."""
        storage = CleanedZoneStorage(base_path=os.path.join(temp_cleaned_zone, "cleaned"))
        
        with pytest.raises(ValueError, match="execution_id cannot be empty"):
            storage.write_cleaned_data(
                data=sample_dataframe,
                source="test",
                execution_id=""
            )
    
    def test_write_cleaned_data_whitespace_execution_id(self, temp_cleaned_zone, sample_dataframe):
        """Test that whitespace-only execution_id raises ValueError."""
        storage = CleanedZoneStorage(base_path=os.path.join(temp_cleaned_zone, "cleaned"))
        
        with pytest.raises(ValueError, match="execution_id cannot be empty"):
            storage.write_cleaned_data(
                data=sample_dataframe,
                source="test",
                execution_id="   "
            )
    
    def test_read_cleaned_data(self, temp_cleaned_zone, sample_dataframe):
        """Test reading cleaned data."""
        storage = CleanedZoneStorage(base_path=os.path.join(temp_cleaned_zone, "cleaned"))
        execution_id = "etl_20240115_103045"
        
        # Write data first
        file_path = storage.write_cleaned_data(
            data=sample_dataframe,
            source="transactions",
            execution_id=execution_id
        )
        
        # Read it back
        loaded_data = storage.read_cleaned_data(file_path)
        
        pd.testing.assert_frame_equal(loaded_data, sample_dataframe)
    
    def test_read_cleaned_data_file_not_found(self, temp_cleaned_zone):
        """Test that reading non-existent file raises FileNotFoundError."""
        storage = CleanedZoneStorage(base_path=os.path.join(temp_cleaned_zone, "cleaned"))
        
        with pytest.raises(FileNotFoundError):
            storage.read_cleaned_data("nonexistent/file.parquet")
    
    def test_read_cleaned_data_non_parquet_format(self, temp_cleaned_zone):
        """Test that reading non-Parquet file raises ValueError."""
        storage = CleanedZoneStorage(base_path=os.path.join(temp_cleaned_zone, "cleaned"))
        
        # Create a CSV file in cleaned zone
        test_file = Path(temp_cleaned_zone) / "cleaned" / "test" / "test.csv"
        test_file.parent.mkdir(parents=True, exist_ok=True)
        test_file.write_text("id,name\n1,test")
        
        with pytest.raises(ValueError, match="Cleaned zone only supports Parquet format"):
            storage.read_cleaned_data(str(test_file))
    
    def test_multiple_executions_same_source(self, temp_cleaned_zone, sample_dataframe):
        """Test writing multiple executions for the same source."""
        storage = CleanedZoneStorage(base_path=os.path.join(temp_cleaned_zone, "cleaned"))
        
        # Write multiple executions
        execution_ids = ["etl_20240115_100000", "etl_20240115_110000", "etl_20240115_120000"]
        file_paths = []
        
        for exec_id in execution_ids:
            file_path = storage.write_cleaned_data(
                data=sample_dataframe,
                source="transactions",
                execution_id=exec_id
            )
            file_paths.append(file_path)
        
        # Verify all files exist and are different
        assert len(set(file_paths)) == 3
        for file_path in file_paths:
            full_path = Path(temp_cleaned_zone) / file_path
            assert full_path.exists()
    
    def test_execution_tracking_in_filename(self, temp_cleaned_zone, sample_dataframe):
        """Test that execution_id is properly embedded in filename."""
        storage = CleanedZoneStorage(base_path=os.path.join(temp_cleaned_zone, "cleaned"))
        execution_id = "etl_20240115_103045_abc123"
        
        file_path = storage.write_cleaned_data(
            data=sample_dataframe,
            source="customers",
            execution_id=execution_id
        )
        
        # Verify execution_id is in the filename
        assert execution_id in file_path
        assert file_path.endswith(".parquet")
    
    def test_different_sources_separate_directories(self, temp_cleaned_zone, sample_dataframe):
        """Test that different sources are stored in separate directories."""
        storage = CleanedZoneStorage(base_path=os.path.join(temp_cleaned_zone, "cleaned"))
        execution_id = "etl_20240115_103045"
        
        # Write to different sources
        path1 = storage.write_cleaned_data(
            data=sample_dataframe,
            source="transactions",
            execution_id=execution_id
        )
        path2 = storage.write_cleaned_data(
            data=sample_dataframe,
            source="customers",
            execution_id=execution_id
        )
        
        assert "transactions" in path1
        assert "customers" in path2
        assert path1 != path2
    
    def test_parquet_format_efficiency(self, temp_cleaned_zone):
        """Test that Parquet format is used for efficient storage."""
        storage = CleanedZoneStorage(base_path=os.path.join(temp_cleaned_zone, "cleaned"))
        
        # Create a larger DataFrame to test compression
        large_df = pd.DataFrame({
            'id': range(1000),
            'value': [f"value_{i}" for i in range(1000)],
            'amount': [100.50 + i for i in range(1000)]
        })
        
        file_path = storage.write_cleaned_data(
            data=large_df,
            source="test",
            execution_id="etl_test"
        )
        
        # Verify it's a Parquet file
        assert file_path.endswith(".parquet")
        
        # Read back and verify data integrity
        loaded_data = storage.read_cleaned_data(file_path)
        pd.testing.assert_frame_equal(loaded_data, large_df)
    
    def test_read_with_absolute_path(self, temp_cleaned_zone, sample_dataframe):
        """Test reading cleaned data using absolute path."""
        storage = CleanedZoneStorage(base_path=os.path.join(temp_cleaned_zone, "cleaned"))
        execution_id = "etl_20240115_103045"
        
        # Write data
        file_path = storage.write_cleaned_data(
            data=sample_dataframe,
            source="transactions",
            execution_id=execution_id
        )
        
        # Convert to absolute path
        abs_path = str((Path(temp_cleaned_zone) / file_path).resolve())
        
        # Read using absolute path
        loaded_data = storage.read_cleaned_data(abs_path)
        
        pd.testing.assert_frame_equal(loaded_data, sample_dataframe)
    
    def test_dataframe_with_various_dtypes(self, temp_cleaned_zone):
        """Test writing and reading DataFrame with various data types."""
        storage = CleanedZoneStorage(base_path=os.path.join(temp_cleaned_zone, "cleaned"))
        
        # Create DataFrame with various types
        df = pd.DataFrame({
            'int_col': [1, 2, 3],
            'float_col': [1.1, 2.2, 3.3],
            'str_col': ['a', 'b', 'c'],
            'bool_col': [True, False, True],
            'datetime_col': pd.date_range('2024-01-01', periods=3)
        })
        
        file_path = storage.write_cleaned_data(
            data=df,
            source="test",
            execution_id="etl_test"
        )
        
        loaded_data = storage.read_cleaned_data(file_path)
        pd.testing.assert_frame_equal(loaded_data, df)
