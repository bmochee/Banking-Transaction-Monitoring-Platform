"""Unit tests for IncrementalLoader and StateStore components.

Tests cover:
- State persistence and retrieval
- Incremental filtering logic
- Idempotency guarantees
- Error handling
"""

import pytest
import pandas as pd
import tempfile
from pathlib import Path
from datetime import datetime, timedelta
from src.etl.state_store import StateStore
from src.etl.incremental_loader import IncrementalLoader


class TestStateStore:
    """Unit tests for StateStore component."""
    
    def test_init_creates_directory(self):
        """Test that StateStore creates parent directory if it doesn't exist."""
        with tempfile.TemporaryDirectory() as temp_dir:
            state_path = Path(temp_dir) / "subdir" / "state.json"
            store = StateStore(str(state_path))
            
            assert state_path.parent.exists()
    
    def test_get_last_processed_timestamp_returns_none_for_new_source(self):
        """Test that get_last_processed_timestamp returns None for untracked source."""
        with tempfile.TemporaryDirectory() as temp_dir:
            state_path = Path(temp_dir) / "state.json"
            store = StateStore(str(state_path))
            
            result = store.get_last_processed_timestamp("new_source")
            assert result is None
    
    def test_mark_processed_and_retrieve(self):
        """Test marking a source as processed and retrieving the timestamp."""
        with tempfile.TemporaryDirectory() as temp_dir:
            state_path = Path(temp_dir) / "state.json"
            store = StateStore(str(state_path))
            
            timestamp = datetime(2024, 1, 15, 10, 30, 0)
            execution_id = "test_exec_001"
            
            store.mark_processed("transactions", timestamp, execution_id, records_processed=100)
            
            retrieved = store.get_last_processed_timestamp("transactions")
            assert retrieved == timestamp
            
            exec_id = store.get_execution_id("transactions")
            assert exec_id == execution_id
    
    def test_state_persists_across_instances(self):
        """Test that state persists to disk and can be loaded by new instance."""
        with tempfile.TemporaryDirectory() as temp_dir:
            state_path = Path(temp_dir) / "state.json"
            
            # First instance - write state
            store1 = StateStore(str(state_path))
            timestamp = datetime(2024, 1, 15, 10, 30, 0)
            store1.mark_processed("transactions", timestamp, "exec_001")
            
            # Second instance - read state
            store2 = StateStore(str(state_path))
            retrieved = store2.get_last_processed_timestamp("transactions")
            
            assert retrieved == timestamp
    
    def test_get_state_info(self):
        """Test retrieving complete state information for a source."""
        with tempfile.TemporaryDirectory() as temp_dir:
            state_path = Path(temp_dir) / "state.json"
            store = StateStore(str(state_path))
            
            timestamp = datetime(2024, 1, 15, 10, 30, 0)
            store.mark_processed("transactions", timestamp, "exec_001", records_processed=50)
            
            info = store.get_state_info("transactions")
            
            assert info is not None
            assert info['last_execution_id'] == "exec_001"
            assert info['records_processed'] == 50
            assert 'last_updated' in info
    
    def test_list_sources(self):
        """Test listing all tracked sources."""
        with tempfile.TemporaryDirectory() as temp_dir:
            state_path = Path(temp_dir) / "state.json"
            store = StateStore(str(state_path))
            
            store.mark_processed("transactions", datetime.now(), "exec_001")
            store.mark_processed("customers", datetime.now(), "exec_002")
            
            sources = store.list_sources()
            
            assert len(sources) == 2
            assert "transactions" in sources
            assert "customers" in sources
    
    def test_reset_source(self):
        """Test resetting state for a specific source."""
        with tempfile.TemporaryDirectory() as temp_dir:
            state_path = Path(temp_dir) / "state.json"
            store = StateStore(str(state_path))
            
            store.mark_processed("transactions", datetime.now(), "exec_001")
            store.mark_processed("customers", datetime.now(), "exec_002")
            
            store.reset_source("transactions")
            
            assert store.get_last_processed_timestamp("transactions") is None
            assert store.get_last_processed_timestamp("customers") is not None
    
    def test_reset_all(self):
        """Test resetting all state."""
        with tempfile.TemporaryDirectory() as temp_dir:
            state_path = Path(temp_dir) / "state.json"
            store = StateStore(str(state_path))
            
            store.mark_processed("transactions", datetime.now(), "exec_001")
            store.mark_processed("customers", datetime.now(), "exec_002")
            
            store.reset_all()
            
            assert len(store.list_sources()) == 0


class TestIncrementalLoader:
    """Unit tests for IncrementalLoader component."""
    
    def test_init_requires_state_store(self):
        """Test that IncrementalLoader requires a StateStore instance."""
        with pytest.raises(TypeError):
            IncrementalLoader("not_a_state_store")
    
    def test_get_last_processed_timestamp(self):
        """Test retrieving last processed timestamp through loader."""
        with tempfile.TemporaryDirectory() as temp_dir:
            state_path = Path(temp_dir) / "state.json"
            store = StateStore(str(state_path))
            loader = IncrementalLoader(store)
            
            timestamp = datetime(2024, 1, 15, 10, 30, 0)
            store.mark_processed("transactions", timestamp, "exec_001")
            
            retrieved = loader.get_last_processed_timestamp("transactions")
            assert retrieved == timestamp
    
    def test_mark_processed_validates_inputs(self):
        """Test that mark_processed validates input parameters."""
        with tempfile.TemporaryDirectory() as temp_dir:
            state_path = Path(temp_dir) / "state.json"
            store = StateStore(str(state_path))
            loader = IncrementalLoader(store)
            
            # Test None timestamp
            with pytest.raises(ValueError, match="timestamp cannot be None"):
                loader.mark_processed("source", None, "exec_001")
            
            # Test invalid timestamp type
            with pytest.raises(TypeError):
                loader.mark_processed("source", "2024-01-15", "exec_001")
            
            # Test empty execution_id
            with pytest.raises(ValueError, match="execution_id cannot be empty"):
                loader.mark_processed("source", datetime.now(), "")
    
    def test_filter_new_records_full_load(self):
        """Test that filter_new_records returns all records on first load."""
        with tempfile.TemporaryDirectory() as temp_dir:
            state_path = Path(temp_dir) / "state.json"
            store = StateStore(str(state_path))
            loader = IncrementalLoader(store)
            
            # Create test data
            data = pd.DataFrame({
                'id': [1, 2, 3],
                'timestamp': pd.to_datetime([
                    '2024-01-15 10:00:00',
                    '2024-01-15 11:00:00',
                    '2024-01-15 12:00:00'
                ]),
                'value': [100, 200, 300]
            })
            
            # First load - should return all records
            filtered = loader.filter_new_records(data, "transactions", "timestamp")
            
            assert len(filtered) == 3
            assert list(filtered['id']) == [1, 2, 3]
    
    def test_filter_new_records_incremental_load(self):
        """Test that filter_new_records returns only new records on subsequent loads."""
        with tempfile.TemporaryDirectory() as temp_dir:
            state_path = Path(temp_dir) / "state.json"
            store = StateStore(str(state_path))
            loader = IncrementalLoader(store)
            
            # Mark previous load
            last_timestamp = datetime(2024, 1, 15, 11, 0, 0)
            store.mark_processed("transactions", last_timestamp, "exec_001")
            
            # Create test data with mix of old and new records
            data = pd.DataFrame({
                'id': [1, 2, 3, 4],
                'timestamp': pd.to_datetime([
                    '2024-01-15 10:00:00',  # Old
                    '2024-01-15 11:00:00',  # Old (equal to last_timestamp)
                    '2024-01-15 12:00:00',  # New
                    '2024-01-15 13:00:00'   # New
                ]),
                'value': [100, 200, 300, 400]
            })
            
            # Incremental load - should return only records after last_timestamp
            filtered = loader.filter_new_records(data, "transactions", "timestamp")
            
            assert len(filtered) == 2
            assert list(filtered['id']) == [3, 4]
    
    def test_filter_new_records_empty_dataframe(self):
        """Test that filter_new_records handles empty dataframes."""
        with tempfile.TemporaryDirectory() as temp_dir:
            state_path = Path(temp_dir) / "state.json"
            store = StateStore(str(state_path))
            loader = IncrementalLoader(store)
            
            data = pd.DataFrame(columns=['id', 'timestamp', 'value'])
            
            filtered = loader.filter_new_records(data, "transactions", "timestamp")
            
            assert filtered.empty
    
    def test_filter_new_records_missing_timestamp_column(self):
        """Test that filter_new_records raises error for missing timestamp column."""
        with tempfile.TemporaryDirectory() as temp_dir:
            state_path = Path(temp_dir) / "state.json"
            store = StateStore(str(state_path))
            loader = IncrementalLoader(store)
            
            data = pd.DataFrame({
                'id': [1, 2, 3],
                'value': [100, 200, 300]
            })
            
            with pytest.raises(ValueError, match="Timestamp column 'timestamp' not found"):
                loader.filter_new_records(data, "transactions", "timestamp")
    
    def test_filter_new_records_converts_timestamp_column(self):
        """Test that filter_new_records converts string timestamps to datetime."""
        with tempfile.TemporaryDirectory() as temp_dir:
            state_path = Path(temp_dir) / "state.json"
            store = StateStore(str(state_path))
            loader = IncrementalLoader(store)
            
            # Create data with string timestamps
            data = pd.DataFrame({
                'id': [1, 2, 3],
                'timestamp': [
                    '2024-01-15 10:00:00',
                    '2024-01-15 11:00:00',
                    '2024-01-15 12:00:00'
                ],
                'value': [100, 200, 300]
            })
            
            filtered = loader.filter_new_records(data, "transactions", "timestamp")
            
            assert len(filtered) == 3
            assert pd.api.types.is_datetime64_any_dtype(filtered['timestamp'])
    
    def test_get_max_timestamp(self):
        """Test getting maximum timestamp from dataframe."""
        with tempfile.TemporaryDirectory() as temp_dir:
            state_path = Path(temp_dir) / "state.json"
            store = StateStore(str(state_path))
            loader = IncrementalLoader(store)
            
            data = pd.DataFrame({
                'id': [1, 2, 3],
                'timestamp': pd.to_datetime([
                    '2024-01-15 10:00:00',
                    '2024-01-15 12:00:00',  # Maximum
                    '2024-01-15 11:00:00'
                ])
            })
            
            max_ts = loader.get_max_timestamp(data, "timestamp")
            
            assert max_ts == datetime(2024, 1, 15, 12, 0, 0)
    
    def test_get_max_timestamp_empty_dataframe(self):
        """Test that get_max_timestamp returns None for empty dataframe."""
        with tempfile.TemporaryDirectory() as temp_dir:
            state_path = Path(temp_dir) / "state.json"
            store = StateStore(str(state_path))
            loader = IncrementalLoader(store)
            
            data = pd.DataFrame(columns=['id', 'timestamp'])
            
            max_ts = loader.get_max_timestamp(data, "timestamp")
            
            assert max_ts is None
    
    def test_process_incremental_workflow(self):
        """Test complete incremental processing workflow."""
        with tempfile.TemporaryDirectory() as temp_dir:
            state_path = Path(temp_dir) / "state.json"
            store = StateStore(str(state_path))
            loader = IncrementalLoader(store)
            
            # First load
            data1 = pd.DataFrame({
                'id': [1, 2, 3],
                'timestamp': pd.to_datetime([
                    '2024-01-15 10:00:00',
                    '2024-01-15 11:00:00',
                    '2024-01-15 12:00:00'
                ]),
                'value': [100, 200, 300]
            })
            
            result1 = loader.process_incremental(data1, "transactions", "timestamp", "exec_001")
            
            assert len(result1) == 3  # All records on first load
            
            # Second load with new data
            data2 = pd.DataFrame({
                'id': [3, 4, 5],
                'timestamp': pd.to_datetime([
                    '2024-01-15 12:00:00',  # Duplicate from first load
                    '2024-01-15 13:00:00',  # New
                    '2024-01-15 14:00:00'   # New
                ]),
                'value': [300, 400, 500]
            })
            
            result2 = loader.process_incremental(data2, "transactions", "timestamp", "exec_002")
            
            assert len(result2) == 2  # Only new records
            assert list(result2['id']) == [4, 5]
            
            # Verify state was updated
            last_ts = loader.get_last_processed_timestamp("transactions")
            assert last_ts == datetime(2024, 1, 15, 14, 0, 0)
    
    def test_idempotency(self):
        """Test that processing the same data multiple times produces identical results."""
        with tempfile.TemporaryDirectory() as temp_dir:
            state_path = Path(temp_dir) / "state.json"
            store = StateStore(str(state_path))
            loader = IncrementalLoader(store)
            
            # Create test data
            data = pd.DataFrame({
                'id': [1, 2, 3],
                'timestamp': pd.to_datetime([
                    '2024-01-15 10:00:00',
                    '2024-01-15 11:00:00',
                    '2024-01-15 12:00:00'
                ]),
                'value': [100, 200, 300]
            })
            
            # First processing
            result1 = loader.process_incremental(data, "transactions", "timestamp", "exec_001")
            
            # Reset state to simulate reprocessing
            loader.reset_source("transactions")
            
            # Second processing with same data
            result2 = loader.process_incremental(data, "transactions", "timestamp", "exec_002")
            
            # Results should be identical
            pd.testing.assert_frame_equal(result1.reset_index(drop=True), result2.reset_index(drop=True))
    
    def test_reset_source(self):
        """Test resetting source state through loader."""
        with tempfile.TemporaryDirectory() as temp_dir:
            state_path = Path(temp_dir) / "state.json"
            store = StateStore(str(state_path))
            loader = IncrementalLoader(store)
            
            # Mark source as processed
            loader.mark_processed("transactions", datetime.now(), "exec_001")
            
            # Reset
            loader.reset_source("transactions")
            
            # Should return None after reset
            assert loader.get_last_processed_timestamp("transactions") is None
    
    def test_get_source_info(self):
        """Test retrieving source information through loader."""
        with tempfile.TemporaryDirectory() as temp_dir:
            state_path = Path(temp_dir) / "state.json"
            store = StateStore(str(state_path))
            loader = IncrementalLoader(store)
            
            timestamp = datetime(2024, 1, 15, 10, 30, 0)
            loader.mark_processed("transactions", timestamp, "exec_001", records_processed=100)
            
            info = loader.get_source_info("transactions")
            
            assert info is not None
            assert info['last_execution_id'] == "exec_001"
            assert info['records_processed'] == 100
