"""Unit tests for Raw Zone Storage component."""

import os
import shutil
import tempfile
from datetime import datetime, timedelta
from pathlib import Path
import pandas as pd
import pytest

from src.storage.raw_zone import RawZoneStorage


@pytest.fixture
def temp_raw_zone():
    """Create a temporary directory for raw zone testing."""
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


class TestRawZoneStorage:
    """Test suite for RawZoneStorage class."""
    
    def test_initialization_creates_directory(self, temp_raw_zone):
        """Test that initialization creates the base directory."""
        raw_zone_path = os.path.join(temp_raw_zone, "raw")
        storage = RawZoneStorage(base_path=raw_zone_path)
        
        assert os.path.exists(raw_zone_path)
        assert storage.base_path == Path(raw_zone_path)
    
    def test_write_raw_data_csv(self, temp_raw_zone, sample_dataframe):
        """Test writing data in CSV format."""
        storage = RawZoneStorage(base_path=os.path.join(temp_raw_zone, "raw"))
        timestamp = datetime(2024, 1, 15, 10, 30, 45)
        
        file_path = storage.write_raw_data(
            data=sample_dataframe,
            source="transactions",
            timestamp=timestamp,
            format="csv"
        )
        
        # Check file path format (normalize path separators)
        normalized_path = file_path.replace('\\', '/')
        assert "transactions/transactions_20240115_103045.csv" in normalized_path
        
        # Check file exists
        full_path = Path(temp_raw_zone) / file_path
        assert full_path.exists()
        
        # Verify content
        loaded_data = pd.read_csv(full_path)
        pd.testing.assert_frame_equal(loaded_data, sample_dataframe)
    
    def test_write_raw_data_parquet(self, temp_raw_zone, sample_dataframe):
        """Test writing data in Parquet format."""
        storage = RawZoneStorage(base_path=os.path.join(temp_raw_zone, "raw"))
        timestamp = datetime(2024, 1, 15, 10, 30, 45)
        
        file_path = storage.write_raw_data(
            data=sample_dataframe,
            source="customers",
            timestamp=timestamp,
            format="parquet"
        )
        
        # Check file path format (normalize path separators)
        normalized_path = file_path.replace('\\', '/')
        assert "customers/customers_20240115_103045.parquet" in normalized_path
        
        # Check file exists
        full_path = Path(temp_raw_zone) / file_path
        assert full_path.exists()
        
        # Verify content
        loaded_data = pd.read_parquet(full_path)
        pd.testing.assert_frame_equal(loaded_data, sample_dataframe)
    
    def test_write_raw_data_invalid_format(self, temp_raw_zone, sample_dataframe):
        """Test that invalid format raises ValueError."""
        storage = RawZoneStorage(base_path=os.path.join(temp_raw_zone, "raw"))
        timestamp = datetime(2024, 1, 15, 10, 30, 45)
        
        with pytest.raises(ValueError, match="Unsupported format"):
            storage.write_raw_data(
                data=sample_dataframe,
                source="test",
                timestamp=timestamp,
                format="json"
            )
    
    def test_read_raw_data_csv(self, temp_raw_zone, sample_dataframe):
        """Test reading CSV data from raw zone."""
        storage = RawZoneStorage(base_path=os.path.join(temp_raw_zone, "raw"))
        timestamp = datetime(2024, 1, 15, 10, 30, 45)
        
        # Write data first
        file_path = storage.write_raw_data(
            data=sample_dataframe,
            source="transactions",
            timestamp=timestamp,
            format="csv"
        )
        
        # Read it back
        loaded_data = storage.read_raw_data(file_path)
        
        pd.testing.assert_frame_equal(loaded_data, sample_dataframe)
    
    def test_read_raw_data_parquet(self, temp_raw_zone, sample_dataframe):
        """Test reading Parquet data from raw zone."""
        storage = RawZoneStorage(base_path=os.path.join(temp_raw_zone, "raw"))
        timestamp = datetime(2024, 1, 15, 10, 30, 45)
        
        # Write data first
        file_path = storage.write_raw_data(
            data=sample_dataframe,
            source="customers",
            timestamp=timestamp,
            format="parquet"
        )
        
        # Read it back
        loaded_data = storage.read_raw_data(file_path)
        
        pd.testing.assert_frame_equal(loaded_data, sample_dataframe)
    
    def test_read_raw_data_file_not_found(self, temp_raw_zone):
        """Test that reading non-existent file raises FileNotFoundError."""
        storage = RawZoneStorage(base_path=os.path.join(temp_raw_zone, "raw"))
        
        with pytest.raises(FileNotFoundError):
            storage.read_raw_data("nonexistent/file.csv")
    
    def test_read_raw_data_unsupported_format(self, temp_raw_zone):
        """Test that reading unsupported format raises ValueError."""
        storage = RawZoneStorage(base_path=os.path.join(temp_raw_zone, "raw"))
        
        # Create a file with unsupported extension
        test_file = Path(temp_raw_zone) / "raw" / "test" / "test.txt"
        test_file.parent.mkdir(parents=True, exist_ok=True)
        test_file.write_text("test data")
        
        with pytest.raises(ValueError, match="Unsupported file format"):
            storage.read_raw_data(str(test_file))
    
    def test_list_raw_files_no_filters(self, temp_raw_zone, sample_dataframe):
        """Test listing all files for a source without date filters."""
        storage = RawZoneStorage(base_path=os.path.join(temp_raw_zone, "raw"))
        
        # Write multiple files
        timestamps = [
            datetime(2024, 1, 15, 10, 0, 0),
            datetime(2024, 1, 16, 10, 0, 0),
            datetime(2024, 1, 17, 10, 0, 0)
        ]
        
        for ts in timestamps:
            storage.write_raw_data(
                data=sample_dataframe,
                source="transactions",
                timestamp=ts,
                format="csv"
            )
        
        # List all files
        files = storage.list_raw_files(source="transactions")
        
        assert len(files) == 3
        # Check files are sorted by timestamp
        assert "20240115_100000" in files[0]
        assert "20240116_100000" in files[1]
        assert "20240117_100000" in files[2]
    
    def test_list_raw_files_with_date_range(self, temp_raw_zone, sample_dataframe):
        """Test listing files with date range filter."""
        storage = RawZoneStorage(base_path=os.path.join(temp_raw_zone, "raw"))
        
        # Write multiple files
        timestamps = [
            datetime(2024, 1, 15, 10, 0, 0),
            datetime(2024, 1, 16, 10, 0, 0),
            datetime(2024, 1, 17, 10, 0, 0),
            datetime(2024, 1, 18, 10, 0, 0)
        ]
        
        for ts in timestamps:
            storage.write_raw_data(
                data=sample_dataframe,
                source="transactions",
                timestamp=ts,
                format="csv"
            )
        
        # List files in date range
        files = storage.list_raw_files(
            source="transactions",
            start_date=datetime(2024, 1, 16, 0, 0, 0),
            end_date=datetime(2024, 1, 17, 23, 59, 59)
        )
        
        assert len(files) == 2
        assert "20240116_100000" in files[0]
        assert "20240117_100000" in files[1]
    
    def test_list_raw_files_empty_source(self, temp_raw_zone):
        """Test listing files for non-existent source returns empty list."""
        storage = RawZoneStorage(base_path=os.path.join(temp_raw_zone, "raw"))
        
        files = storage.list_raw_files(source="nonexistent")
        
        assert files == []
    
    def test_list_raw_files_mixed_formats(self, temp_raw_zone, sample_dataframe):
        """Test listing files includes both CSV and Parquet formats."""
        storage = RawZoneStorage(base_path=os.path.join(temp_raw_zone, "raw"))
        
        # Write files in different formats
        storage.write_raw_data(
            data=sample_dataframe,
            source="transactions",
            timestamp=datetime(2024, 1, 15, 10, 0, 0),
            format="csv"
        )
        storage.write_raw_data(
            data=sample_dataframe,
            source="transactions",
            timestamp=datetime(2024, 1, 16, 10, 0, 0),
            format="parquet"
        )
        
        files = storage.list_raw_files(source="transactions")
        
        assert len(files) == 2
        assert any(".csv" in f for f in files)
        assert any(".parquet" in f for f in files)
    
    def test_immutability_separate_sources(self, temp_raw_zone, sample_dataframe):
        """Test that different sources are stored in separate directories."""
        storage = RawZoneStorage(base_path=os.path.join(temp_raw_zone, "raw"))
        timestamp = datetime(2024, 1, 15, 10, 0, 0)
        
        # Write to different sources
        path1 = storage.write_raw_data(
            data=sample_dataframe,
            source="transactions",
            timestamp=timestamp,
            format="csv"
        )
        path2 = storage.write_raw_data(
            data=sample_dataframe,
            source="customers",
            timestamp=timestamp,
            format="csv"
        )
        
        assert "transactions" in path1
        assert "customers" in path2
        assert path1 != path2
    
    def test_empty_dataframe(self, temp_raw_zone):
        """Test writing and reading empty DataFrame."""
        storage = RawZoneStorage(base_path=os.path.join(temp_raw_zone, "raw"))
        # Create empty DataFrame with columns
        empty_df = pd.DataFrame(columns=['id', 'name', 'amount'])
        timestamp = datetime(2024, 1, 15, 10, 0, 0)
        
        file_path = storage.write_raw_data(
            data=empty_df,
            source="test",
            timestamp=timestamp,
            format="csv"
        )
        
        loaded_data = storage.read_raw_data(file_path)
        assert len(loaded_data) == 0
        assert list(loaded_data.columns) == ['id', 'name', 'amount']
