"""
Unit tests for serialization utilities.

Tests cover JSON configuration, ML model, and DataFrame serialization/deserialization
with integrity validation.
"""

import pytest
import json
import tempfile
import shutil
from pathlib import Path
import pandas as pd
import numpy as np
from sklearn.ensemble import RandomForestClassifier

from src.utils.serialization import (
    serialize_config,
    deserialize_config,
    serialize_model,
    deserialize_model,
    serialize_dataframe,
    deserialize_dataframe,
    SerializationError,
    IntegrityError
)


@pytest.fixture
def temp_dir():
    """Create a temporary directory for test files."""
    temp_path = tempfile.mkdtemp()
    yield temp_path
    shutil.rmtree(temp_path)


class TestConfigSerialization:
    """Test JSON configuration serialization."""
    
    def test_serialize_deserialize_config_roundtrip(self, temp_dir):
        """Test that config serialization and deserialization produces identical config."""
        config = {
            "database": {
                "host": "localhost",
                "port": 5432,
                "name": "banking_db"
            },
            "etl": {
                "batch_size": 1000,
                "retry_count": 3
            },
            "features": ["velocity", "spend", "geo_deviation"]
        }
        
        file_path = Path(temp_dir) / "config.json"
        
        # Serialize
        saved_path = serialize_config(config, str(file_path))
        assert Path(saved_path).exists()
        
        # Deserialize
        loaded_config = deserialize_config(str(file_path))
        
        # Verify round-trip
        assert loaded_config == config
    
    def test_serialize_config_creates_checksum(self, temp_dir):
        """Test that serialization creates checksum file for integrity validation."""
        config = {"key": "value"}
        file_path = Path(temp_dir) / "config.json"
        
        serialize_config(config, str(file_path), validate_integrity=True)
        
        checksum_path = file_path.with_suffix('.json.checksum')
        assert checksum_path.exists()
    
    def test_deserialize_config_validates_integrity(self, temp_dir):
        """Test that deserialization detects corrupted config files."""
        config = {"key": "value"}
        file_path = Path(temp_dir) / "config.json"
        
        # Serialize with integrity validation
        serialize_config(config, str(file_path), validate_integrity=True)
        
        # Corrupt the file
        with open(file_path, 'w') as f:
            f.write('{"key": "corrupted"}')
        
        # Deserialization should detect corruption
        with pytest.raises(IntegrityError):
            deserialize_config(str(file_path), validate_integrity=True)
    
    def test_serialize_config_invalid_type(self, temp_dir):
        """Test that serializing non-dict raises TypeError."""
        file_path = Path(temp_dir) / "config.json"
        
        with pytest.raises(TypeError):
            serialize_config("not a dict", str(file_path))
    
    def test_deserialize_config_missing_file(self, temp_dir):
        """Test that deserializing missing file raises FileNotFoundError."""
        file_path = Path(temp_dir) / "missing.json"
        
        with pytest.raises(FileNotFoundError):
            deserialize_config(str(file_path))
    
    def test_serialize_config_non_json_serializable(self, temp_dir):
        """Test that non-JSON-serializable objects raise TypeError."""
        config = {"function": lambda x: x}  # Functions are not JSON serializable
        file_path = Path(temp_dir) / "config.json"
        
        with pytest.raises(TypeError):
            serialize_config(config, str(file_path))


class TestModelSerialization:
    """Test ML model serialization."""
    
    def test_serialize_deserialize_model_roundtrip(self, temp_dir):
        """Test that model serialization and deserialization produces identical predictions."""
        # Train a simple model
        X = np.random.rand(100, 5)
        y = np.random.randint(0, 2, 100)
        model = RandomForestClassifier(n_estimators=10, random_state=42)
        model.fit(X, y)
        
        file_path = Path(temp_dir) / "model.joblib"
        
        # Serialize
        saved_path = serialize_model(model, str(file_path))
        assert Path(saved_path).exists()
        
        # Deserialize
        loaded_model, _ = deserialize_model(str(file_path), load_metadata=False)
        
        # Verify predictions are identical
        test_X = np.random.rand(10, 5)
        original_pred = model.predict(test_X)
        loaded_pred = loaded_model.predict(test_X)
        
        np.testing.assert_array_equal(original_pred, loaded_pred)
    
    def test_serialize_model_with_metadata(self, temp_dir):
        """Test that model metadata is saved and loaded correctly."""
        model = RandomForestClassifier(n_estimators=10, random_state=42)
        X = np.random.rand(50, 3)
        y = np.random.randint(0, 2, 50)
        model.fit(X, y)
        
        metadata = {
            "version": "1.0",
            "accuracy": 0.95,
            "trained_at": "2024-01-15"
        }
        
        file_path = Path(temp_dir) / "model.joblib"
        
        # Serialize with metadata
        serialize_model(model, str(file_path), metadata=metadata)
        
        # Deserialize with metadata
        loaded_model, loaded_metadata = deserialize_model(str(file_path), load_metadata=True)
        
        assert loaded_metadata == metadata
    
    def test_serialize_model_creates_checksum(self, temp_dir):
        """Test that model serialization creates checksum file."""
        model = RandomForestClassifier(n_estimators=5, random_state=42)
        X = np.random.rand(20, 2)
        y = np.random.randint(0, 2, 20)
        model.fit(X, y)
        
        file_path = Path(temp_dir) / "model.joblib"
        
        serialize_model(model, str(file_path), validate_integrity=True)
        
        checksum_path = file_path.with_suffix('.joblib.checksum')
        assert checksum_path.exists()
    
    def test_deserialize_model_validates_integrity(self, temp_dir):
        """Test that model deserialization detects corruption."""
        model = RandomForestClassifier(n_estimators=5, random_state=42)
        X = np.random.rand(20, 2)
        y = np.random.randint(0, 2, 20)
        model.fit(X, y)
        
        file_path = Path(temp_dir) / "model.joblib"
        
        # Serialize with integrity validation
        serialize_model(model, str(file_path), validate_integrity=True)
        
        # Corrupt the file
        with open(file_path, 'wb') as f:
            f.write(b'corrupted data')
        
        # Deserialization should detect corruption
        with pytest.raises(IntegrityError):
            deserialize_model(str(file_path), validate_integrity=True)
    
    def test_deserialize_model_missing_file(self, temp_dir):
        """Test that deserializing missing model raises FileNotFoundError."""
        file_path = Path(temp_dir) / "missing.joblib"
        
        with pytest.raises(FileNotFoundError):
            deserialize_model(str(file_path))


class TestDataFrameSerialization:
    """Test DataFrame serialization."""
    
    def test_serialize_deserialize_dataframe_csv_roundtrip(self, temp_dir):
        """Test CSV DataFrame serialization round-trip."""
        data = pd.DataFrame({
            'customer_id': ['C001', 'C002', 'C003'],
            'amount': [100.50, 250.75, 500.00],
            'transaction_count': [5, 10, 15]
        })
        
        file_path = Path(temp_dir) / "data.csv"
        
        # Serialize
        saved_path = serialize_dataframe(data, str(file_path), format='csv')
        assert Path(saved_path).exists()
        
        # Deserialize
        loaded_data = deserialize_dataframe(str(file_path), format='csv')
        
        # Verify round-trip
        pd.testing.assert_frame_equal(loaded_data, data)
    
    def test_serialize_deserialize_dataframe_parquet_roundtrip(self, temp_dir):
        """Test Parquet DataFrame serialization round-trip."""
        data = pd.DataFrame({
            'customer_id': ['C001', 'C002', 'C003'],
            'amount': [100.50, 250.75, 500.00],
            'transaction_count': [5, 10, 15],
            'timestamp': pd.to_datetime(['2024-01-01', '2024-01-02', '2024-01-03'])
        })
        
        file_path = Path(temp_dir) / "data.parquet"
        
        # Serialize
        saved_path = serialize_dataframe(data, str(file_path), format='parquet')
        assert Path(saved_path).exists()
        
        # Deserialize
        loaded_data = deserialize_dataframe(str(file_path), format='parquet')
        
        # Verify round-trip
        pd.testing.assert_frame_equal(loaded_data, data)
    
    def test_serialize_dataframe_auto_extension(self, temp_dir):
        """Test that serialization adds correct file extension."""
        data = pd.DataFrame({'col': [1, 2, 3]})
        file_path = Path(temp_dir) / "data"
        
        # Serialize as CSV
        saved_path = serialize_dataframe(data, str(file_path), format='csv')
        assert saved_path.endswith('.csv')
        
        # Serialize as Parquet
        file_path2 = Path(temp_dir) / "data2"
        saved_path2 = serialize_dataframe(data, str(file_path2), format='parquet')
        assert saved_path2.endswith('.parquet')
    
    def test_deserialize_dataframe_auto_detect_format(self, temp_dir):
        """Test that deserialization auto-detects format from extension."""
        data = pd.DataFrame({'col': [1, 2, 3]})
        
        # CSV
        csv_path = Path(temp_dir) / "data.csv"
        serialize_dataframe(data, str(csv_path), format='csv')
        loaded_csv = deserialize_dataframe(str(csv_path))  # No format specified
        pd.testing.assert_frame_equal(loaded_csv, data)
        
        # Parquet
        parquet_path = Path(temp_dir) / "data.parquet"
        serialize_dataframe(data, str(parquet_path), format='parquet')
        loaded_parquet = deserialize_dataframe(str(parquet_path))  # No format specified
        pd.testing.assert_frame_equal(loaded_parquet, data)
    
    def test_serialize_dataframe_creates_checksum(self, temp_dir):
        """Test that DataFrame serialization creates checksum file."""
        data = pd.DataFrame({'col': [1, 2, 3]})
        file_path = Path(temp_dir) / "data.csv"
        
        serialize_dataframe(data, str(file_path), format='csv', validate_integrity=True)
        
        checksum_path = file_path.with_suffix('.csv.checksum')
        assert checksum_path.exists()
    
    def test_deserialize_dataframe_validates_integrity(self, temp_dir):
        """Test that DataFrame deserialization detects corruption."""
        data = pd.DataFrame({'col': [1, 2, 3]})
        file_path = Path(temp_dir) / "data.csv"
        
        # Serialize with integrity validation
        serialize_dataframe(data, str(file_path), format='csv', validate_integrity=True)
        
        # Corrupt the file
        with open(file_path, 'w') as f:
            f.write('corrupted,data\n1,2')
        
        # Deserialization should detect corruption
        with pytest.raises(IntegrityError):
            deserialize_dataframe(str(file_path), format='csv', validate_integrity=True)
    
    def test_serialize_dataframe_invalid_format(self, temp_dir):
        """Test that invalid format raises ValueError."""
        data = pd.DataFrame({'col': [1, 2, 3]})
        file_path = Path(temp_dir) / "data.txt"
        
        with pytest.raises(ValueError):
            serialize_dataframe(data, str(file_path), format='txt')
    
    def test_serialize_dataframe_invalid_type(self, temp_dir):
        """Test that serializing non-DataFrame raises TypeError."""
        file_path = Path(temp_dir) / "data.csv"
        
        with pytest.raises(TypeError):
            serialize_dataframe("not a dataframe", str(file_path))
    
    def test_deserialize_dataframe_missing_file(self, temp_dir):
        """Test that deserializing missing file raises FileNotFoundError."""
        file_path = Path(temp_dir) / "missing.csv"
        
        with pytest.raises(FileNotFoundError):
            deserialize_dataframe(str(file_path))
    
    def test_deserialize_dataframe_invalid_extension(self, temp_dir):
        """Test that auto-detection fails for unsupported extensions."""
        # Create a file with unsupported extension
        file_path = Path(temp_dir) / "data.txt"
        file_path.write_text("some data")
        
        with pytest.raises(ValueError):
            deserialize_dataframe(str(file_path))  # No format specified, auto-detect should fail


class TestEdgeCases:
    """Test edge cases and error conditions."""
    
    def test_empty_dataframe_serialization(self, temp_dir):
        """Test serialization of empty DataFrame with columns."""
        # Empty DataFrame with columns (pandas can handle this)
        data = pd.DataFrame(columns=['col1', 'col2'])
        file_path = Path(temp_dir) / "empty.csv"
        
        serialize_dataframe(data, str(file_path), format='csv')
        loaded_data = deserialize_dataframe(str(file_path), format='csv')
        
        assert loaded_data.empty
        assert list(loaded_data.columns) == ['col1', 'col2']
    
    def test_dataframe_with_nulls(self, temp_dir):
        """Test serialization of DataFrame with null values."""
        data = pd.DataFrame({
            'col1': [1, None, 3],
            'col2': ['a', 'b', None]
        })
        
        file_path = Path(temp_dir) / "nulls.parquet"
        
        serialize_dataframe(data, str(file_path), format='parquet')
        loaded_data = deserialize_dataframe(str(file_path), format='parquet')
        
        pd.testing.assert_frame_equal(loaded_data, data)
    
    def test_config_without_integrity_validation(self, temp_dir):
        """Test that serialization works without integrity validation."""
        config = {"key": "value"}
        file_path = Path(temp_dir) / "config.json"
        
        serialize_config(config, str(file_path), validate_integrity=False)
        
        # Checksum should not be created
        checksum_path = file_path.with_suffix('.json.checksum')
        assert not checksum_path.exists()
        
        # Deserialization should still work
        loaded_config = deserialize_config(str(file_path), validate_integrity=False)
        assert loaded_config == config
