"""
Serialization Utilities for Banking Transaction Monitoring Platform

This module provides utilities for serializing and deserializing various data types
including JSON configurations, ML models, and tabular data. All serialization includes
integrity validation to detect corruption.

Requirements: 11.1, 11.2, 11.3, 11.4
"""

import json
import pickle
import hashlib
from pathlib import Path
from typing import Any, Dict, Optional
import pandas as pd
import joblib


class SerializationError(Exception):
    """Exception raised for serialization/deserialization errors."""
    pass


class IntegrityError(Exception):
    """Exception raised when data integrity validation fails."""
    pass


def _calculate_checksum(data: bytes) -> str:
    """Calculate SHA256 checksum for data integrity validation.
    
    Args:
        data: Bytes to calculate checksum for
        
    Returns:
        str: Hexadecimal checksum string
    """
    return hashlib.sha256(data).hexdigest()


def serialize_config(config: Dict, file_path: str, validate_integrity: bool = True) -> str:
    """
    Serialize configuration dictionary to JSON file.
    
    Saves configuration as JSON with optional integrity checksum for validation.
    
    Args:
        config: Configuration dictionary to serialize
        file_path: Path where JSON file will be saved
        validate_integrity: If True, save checksum for integrity validation
        
    Returns:
        str: Path to saved configuration file
        
    Raises:
        SerializationError: If serialization fails
        TypeError: If config contains non-JSON-serializable objects
        
    Requirements: 11.1
    """
    if not isinstance(config, dict):
        raise TypeError("config must be a dictionary")
    
    path = Path(file_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    
    try:
        # Serialize to JSON string first
        json_str = json.dumps(config, indent=2, sort_keys=True)
        json_bytes = json_str.encode('utf-8')
        
        # Write JSON file
        with open(path, 'w') as f:
            f.write(json_str)
        
        # Save checksum if integrity validation enabled
        if validate_integrity:
            checksum = _calculate_checksum(json_bytes)
            checksum_path = path.with_suffix(path.suffix + '.checksum')
            with open(checksum_path, 'w') as f:
                f.write(checksum)
        
        return str(path)
        
    except TypeError as e:
        raise TypeError(f"Configuration contains non-JSON-serializable objects: {str(e)}")
    except Exception as e:
        raise SerializationError(f"Failed to serialize configuration: {str(e)}")


def deserialize_config(file_path: str, validate_integrity: bool = True) -> Dict:
    """
    Deserialize configuration from JSON file.
    
    Loads configuration from JSON with optional integrity validation.
    
    Args:
        file_path: Path to JSON configuration file
        validate_integrity: If True, validate checksum for integrity
        
    Returns:
        Dict: Deserialized configuration dictionary
        
    Raises:
        FileNotFoundError: If configuration file does not exist
        IntegrityError: If integrity validation fails
        SerializationError: If deserialization fails
        
    Requirements: 11.1, 11.4
    """
    path = Path(file_path)
    
    if not path.exists():
        raise FileNotFoundError(f"Configuration file not found: {file_path}")
    
    try:
        # Read JSON file
        with open(path, 'r') as f:
            json_str = f.read()
        
        # Validate integrity if enabled
        if validate_integrity:
            checksum_path = path.with_suffix(path.suffix + '.checksum')
            if checksum_path.exists():
                with open(checksum_path, 'r') as f:
                    expected_checksum = f.read().strip()
                
                actual_checksum = _calculate_checksum(json_str.encode('utf-8'))
                
                if actual_checksum != expected_checksum:
                    raise IntegrityError(
                        f"Configuration file integrity check failed. "
                        f"Expected checksum: {expected_checksum}, "
                        f"Actual checksum: {actual_checksum}"
                    )
        
        # Deserialize JSON
        config = json.loads(json_str)
        
        if not isinstance(config, dict):
            raise SerializationError("Configuration file must contain a JSON object (dictionary)")
        
        return config
        
    except (FileNotFoundError, IntegrityError):
        raise
    except json.JSONDecodeError as e:
        raise SerializationError(f"Invalid JSON in configuration file: {str(e)}")
    except Exception as e:
        raise SerializationError(f"Failed to deserialize configuration: {str(e)}")


def serialize_model(
    model: Any,
    file_path: str,
    metadata: Optional[Dict] = None,
    validate_integrity: bool = True
) -> str:
    """
    Serialize ML model to disk using joblib.
    
    Saves model artifact with optional metadata and integrity checksum.
    
    Args:
        model: Trained model object to serialize
        file_path: Path where model will be saved
        metadata: Optional metadata dictionary (training metrics, version, etc.)
        validate_integrity: If True, save checksum for integrity validation
        
    Returns:
        str: Path to saved model file
        
    Raises:
        SerializationError: If serialization fails
        
    Requirements: 11.2
    """
    path = Path(file_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    
    try:
        # Serialize model using joblib
        joblib.dump(model, path)
        
        # Save metadata if provided
        if metadata is not None:
            metadata_path = path.with_suffix(path.suffix + '.metadata')
            joblib.dump(metadata, metadata_path)
        
        # Save checksum if integrity validation enabled
        if validate_integrity:
            with open(path, 'rb') as f:
                model_bytes = f.read()
            checksum = _calculate_checksum(model_bytes)
            checksum_path = path.with_suffix(path.suffix + '.checksum')
            with open(checksum_path, 'w') as f:
                f.write(checksum)
        
        return str(path)
        
    except Exception as e:
        raise SerializationError(f"Failed to serialize model: {str(e)}")


def deserialize_model(
    file_path: str,
    validate_integrity: bool = True,
    load_metadata: bool = True
) -> tuple[Any, Optional[Dict]]:
    """
    Deserialize ML model from disk.
    
    Loads model artifact with optional integrity validation and metadata.
    
    Args:
        file_path: Path to model file
        validate_integrity: If True, validate checksum for integrity
        load_metadata: If True, load metadata if available
        
    Returns:
        tuple: (model, metadata_dict or None)
        
    Raises:
        FileNotFoundError: If model file does not exist
        IntegrityError: If integrity validation fails
        SerializationError: If deserialization fails
        
    Requirements: 11.2, 11.4
    """
    path = Path(file_path)
    
    if not path.exists():
        raise FileNotFoundError(f"Model file not found: {file_path}")
    
    try:
        # Validate integrity if enabled
        if validate_integrity:
            checksum_path = path.with_suffix(path.suffix + '.checksum')
            if checksum_path.exists():
                with open(checksum_path, 'r') as f:
                    expected_checksum = f.read().strip()
                
                with open(path, 'rb') as f:
                    model_bytes = f.read()
                actual_checksum = _calculate_checksum(model_bytes)
                
                if actual_checksum != expected_checksum:
                    raise IntegrityError(
                        f"Model file integrity check failed. "
                        f"Expected checksum: {expected_checksum}, "
                        f"Actual checksum: {actual_checksum}"
                    )
        
        # Deserialize model
        model = joblib.load(path)
        
        # Load metadata if requested
        metadata = None
        if load_metadata:
            metadata_path = path.with_suffix(path.suffix + '.metadata')
            if metadata_path.exists():
                metadata = joblib.load(metadata_path)
        
        return model, metadata
        
    except (FileNotFoundError, IntegrityError):
        raise
    except Exception as e:
        raise SerializationError(f"Failed to deserialize model: {str(e)}")


def serialize_dataframe(
    data: pd.DataFrame,
    file_path: str,
    format: str = 'parquet',
    validate_integrity: bool = True
) -> str:
    """
    Serialize DataFrame to disk in CSV or Parquet format.
    
    Saves tabular data with optional integrity checksum for validation.
    
    Args:
        data: DataFrame to serialize
        file_path: Path where data will be saved
        format: File format - 'csv' or 'parquet' (default: 'parquet')
        validate_integrity: If True, save checksum for integrity validation
        
    Returns:
        str: Path to saved data file
        
    Raises:
        ValueError: If format is not 'csv' or 'parquet'
        SerializationError: If serialization fails
        
    Requirements: 11.3
    """
    if format not in ['csv', 'parquet']:
        raise ValueError(f"Unsupported format: {format}. Must be 'csv' or 'parquet'")
    
    if not isinstance(data, pd.DataFrame):
        raise TypeError("data must be a pandas DataFrame")
    
    path = Path(file_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    
    # Ensure file has correct extension
    if format == 'csv' and not path.suffix == '.csv':
        path = path.with_suffix('.csv')
    elif format == 'parquet' and not path.suffix == '.parquet':
        path = path.with_suffix('.parquet')
    
    try:
        # Serialize dataframe
        if format == 'csv':
            data.to_csv(path, index=False)
        elif format == 'parquet':
            data.to_parquet(path, index=False)
        
        # Save checksum if integrity validation enabled
        if validate_integrity:
            with open(path, 'rb') as f:
                data_bytes = f.read()
            checksum = _calculate_checksum(data_bytes)
            checksum_path = path.with_suffix(path.suffix + '.checksum')
            with open(checksum_path, 'w') as f:
                f.write(checksum)
        
        return str(path)
        
    except Exception as e:
        raise SerializationError(f"Failed to serialize dataframe: {str(e)}")


def deserialize_dataframe(
    file_path: str,
    format: Optional[str] = None,
    validate_integrity: bool = True
) -> pd.DataFrame:
    """
    Deserialize DataFrame from disk.
    
    Loads tabular data from CSV or Parquet with optional integrity validation.
    Format is auto-detected from file extension if not specified.
    
    Args:
        file_path: Path to data file
        format: Optional file format - 'csv' or 'parquet' (auto-detected if None)
        validate_integrity: If True, validate checksum for integrity
        
    Returns:
        pd.DataFrame: Deserialized dataframe
        
    Raises:
        FileNotFoundError: If data file does not exist
        ValueError: If format is invalid or cannot be detected
        IntegrityError: If integrity validation fails
        SerializationError: If deserialization fails
        
    Requirements: 11.3, 11.4
    """
    path = Path(file_path)
    
    if not path.exists():
        raise FileNotFoundError(f"Data file not found: {file_path}")
    
    # Auto-detect format from extension if not specified
    if format is None:
        suffix = path.suffix.lower()
        if suffix == '.csv':
            format = 'csv'
        elif suffix == '.parquet':
            format = 'parquet'
        else:
            raise ValueError(f"Cannot auto-detect format from extension: {suffix}")
    
    if format not in ['csv', 'parquet']:
        raise ValueError(f"Unsupported format: {format}. Must be 'csv' or 'parquet'")
    
    try:
        # Validate integrity if enabled
        if validate_integrity:
            checksum_path = path.with_suffix(path.suffix + '.checksum')
            if checksum_path.exists():
                with open(checksum_path, 'r') as f:
                    expected_checksum = f.read().strip()
                
                with open(path, 'rb') as f:
                    data_bytes = f.read()
                actual_checksum = _calculate_checksum(data_bytes)
                
                if actual_checksum != expected_checksum:
                    raise IntegrityError(
                        f"Data file integrity check failed. "
                        f"Expected checksum: {expected_checksum}, "
                        f"Actual checksum: {actual_checksum}"
                    )
        
        # Deserialize dataframe
        if format == 'csv':
            data = pd.read_csv(path)
        elif format == 'parquet':
            data = pd.read_parquet(path)
        
        return data
        
    except (FileNotFoundError, ValueError, IntegrityError):
        raise
    except Exception as e:
        raise SerializationError(f"Failed to deserialize dataframe: {str(e)}")
