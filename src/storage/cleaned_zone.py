"""Cleaned Zone Storage Component - Storage for validated and standardized data.

This module implements the Cleaned Zone storage layer, which stores data that has
been validated, cleansed, and standardized. All data includes execution tracking
for lineage and audit purposes.

Requirements: 2.2, 2.5
"""

from datetime import datetime
from pathlib import Path
from typing import Optional
import pandas as pd


class CleanedZoneStorage:
    """Storage for validated and standardized data.
    
    The Cleaned Zone stores data that has passed validation and cleansing steps.
    All data is stored in Parquet format for efficient storage and retrieval,
    with execution tracking for lineage.
    
    Attributes:
        base_path: Root directory for cleaned zone storage
    """
    
    def __init__(self, base_path: str = "data/cleaned"):
        """Initialize Cleaned Zone storage.
        
        Args:
            base_path: Root directory for cleaned zone storage (default: data/cleaned)
        """
        self.base_path = Path(base_path)
        self.base_path.mkdir(parents=True, exist_ok=True)
    
    def write_cleaned_data(
        self, 
        data: pd.DataFrame, 
        source: str, 
        execution_id: str
    ) -> str:
        """Write cleaned data with execution tracking.
        
        Creates a file path using the pattern: {source}/{source}_{execution_id}.parquet
        The execution_id enables traceability from cleaned data back to the ETL
        execution that produced it.
        
        Args:
            data: DataFrame to write to cleaned zone
            source: Source identifier (e.g., 'transactions', 'customers')
            execution_id: Unique identifier for the ETL execution
        
        Returns:
            str: Relative file path of stored data
            
        Raises:
            ValueError: If data is empty or execution_id is empty
            IOError: If file write fails
        """
        if data.empty:
            raise ValueError("Cannot write empty DataFrame to cleaned zone")
        
        if not execution_id or not execution_id.strip():
            raise ValueError("execution_id cannot be empty")
        
        # Create source subdirectory
        source_dir = self.base_path / source
        source_dir.mkdir(parents=True, exist_ok=True)
        
        # Generate filename with execution_id
        filename = f"{source}_{execution_id}.parquet"
        file_path = source_dir / filename
        
        # Write data in Parquet format
        try:
            data.to_parquet(file_path, index=False)
        except Exception as e:
            raise IOError(f"Failed to write data to {file_path}: {str(e)}")
        
        # Return relative path from base_path
        return str(file_path.relative_to(self.base_path.parent))
    
    def read_cleaned_data(self, file_path: str) -> pd.DataFrame:
        """Read cleaned data.
        
        Args:
            file_path: Relative or absolute path to the cleaned data file
            
        Returns:
            pd.DataFrame: Data loaded from the file
            
        Raises:
            FileNotFoundError: If file does not exist
            ValueError: If file format is not Parquet
            IOError: If file read fails
        """
        # Convert to Path object and resolve
        path = Path(file_path)
        
        # If path is relative, resolve from parent of base_path
        if not path.is_absolute():
            path = self.base_path.parent / path
        
        if not path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")
        
        # Verify it's a Parquet file
        if path.suffix.lower() != '.parquet':
            raise ValueError(f"Cleaned zone only supports Parquet format, got: {path.suffix}")
        
        try:
            return pd.read_parquet(path)
        except Exception as e:
            if isinstance(e, (FileNotFoundError, ValueError)):
                raise
            raise IOError(f"Failed to read data from {file_path}: {str(e)}")
