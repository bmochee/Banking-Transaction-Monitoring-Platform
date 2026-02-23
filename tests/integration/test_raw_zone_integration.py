"""Integration tests for Raw Zone Storage with real data."""

import os
import shutil
from datetime import datetime
from pathlib import Path
import pandas as pd
import pytest

from src.storage.raw_zone import RawZoneStorage


@pytest.fixture
def integration_raw_zone():
    """Create a temporary directory for integration testing."""
    test_dir = "data/test_raw"
    Path(test_dir).mkdir(parents=True, exist_ok=True)
    yield test_dir
    # Cleanup after test
    if os.path.exists(test_dir):
        shutil.rmtree(test_dir)


class TestRawZoneIntegration:
    """Integration tests for RawZoneStorage with realistic scenarios."""
    
    def test_store_and_retrieve_transaction_data(self, integration_raw_zone):
        """Test storing and retrieving realistic transaction data."""
        storage = RawZoneStorage(base_path=integration_raw_zone)
        
        # Create realistic transaction data
        transactions = pd.DataFrame({
            'transaction_id': ['TXN001', 'TXN002', 'TXN003'],
            'customer_id': ['CUST001', 'CUST002', 'CUST001'],
            'amount': [150.50, 2500.00, 75.25],
            'timestamp': ['2024-01-15 10:30:00', '2024-01-15 11:45:00', '2024-01-15 14:20:00'],
            'channel': ['ATM', 'Online', 'Branch']
        })
        
        # Write to raw zone
        timestamp = datetime(2024, 1, 15, 15, 0, 0)
        file_path = storage.write_raw_data(
            data=transactions,
            source="transactions",
            timestamp=timestamp,
            format="csv"
        )
        
        # Read back and verify
        loaded_data = storage.read_raw_data(file_path)
        pd.testing.assert_frame_equal(loaded_data, transactions)
    
    def test_multiple_batches_same_source(self, integration_raw_zone):
        """Test storing multiple batches from the same source."""
        storage = RawZoneStorage(base_path=integration_raw_zone)
        
        # Create multiple batches
        batch1 = pd.DataFrame({
            'id': [1, 2],
            'value': [100, 200]
        })
        batch2 = pd.DataFrame({
            'id': [3, 4],
            'value': [300, 400]
        })
        
        # Write both batches
        path1 = storage.write_raw_data(
            data=batch1,
            source="daily_data",
            timestamp=datetime(2024, 1, 15, 0, 0, 0),
            format="parquet"
        )
        path2 = storage.write_raw_data(
            data=batch2,
            source="daily_data",
            timestamp=datetime(2024, 1, 16, 0, 0, 0),
            format="parquet"
        )
        
        # List files
        files = storage.list_raw_files(source="daily_data")
        assert len(files) == 2
        
        # Verify both batches are intact
        data1 = storage.read_raw_data(path1)
        data2 = storage.read_raw_data(path2)
        pd.testing.assert_frame_equal(data1, batch1)
        pd.testing.assert_frame_equal(data2, batch2)
    
    def test_csv_and_parquet_formats(self, integration_raw_zone):
        """Test that both CSV and Parquet formats work correctly."""
        storage = RawZoneStorage(base_path=integration_raw_zone)
        
        data = pd.DataFrame({
            'col1': [1, 2, 3],
            'col2': ['a', 'b', 'c'],
            'col3': [1.1, 2.2, 3.3]
        })
        
        # Write in CSV
        csv_path = storage.write_raw_data(
            data=data,
            source="test",
            timestamp=datetime(2024, 1, 15, 10, 0, 0),
            format="csv"
        )
        
        # Write in Parquet
        parquet_path = storage.write_raw_data(
            data=data,
            source="test",
            timestamp=datetime(2024, 1, 15, 11, 0, 0),
            format="parquet"
        )
        
        # Read both and verify
        csv_data = storage.read_raw_data(csv_path)
        parquet_data = storage.read_raw_data(parquet_path)
        
        pd.testing.assert_frame_equal(csv_data, data)
        pd.testing.assert_frame_equal(parquet_data, data)
