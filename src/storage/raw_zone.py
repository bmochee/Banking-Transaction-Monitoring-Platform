"""Raw Zone Storage Component - Immutable storage for original data files.

This module implements the Raw Zone storage layer, which preserves original data
without modification. All data written to the Raw Zone includes timestamp and
source identifiers for traceability.

Requirements: 2.1, 2.4, 11.3
"""

import os
from datetime import datetime
from pathlib import Path
from typing import List, Optional
import pandas as pd


class RawZoneStorage:
    """Immutable storage for original data files.
    
    The Raw Zone stores data in its original format with timestamp and source
    identifiers. Data is never modified after writing, ensuring immutability
    and traceability.
    
    Attributes:
        base_path: Root directory for raw zone storage
    """
    
    def __init__(self, base_path: str = "data/raw"):
        """Initialize Raw Zone storage.
        
        Args:
            base_path: Root directory for raw zone storage (default: data/raw)
        """
        self.base_path = Path(base_path)
        self.base_path.mkdir(parents=True, exist_ok=True)
    
    def write_raw_data(
        self, 
        data: pd.DataFrame, 
        source: str, 
        timestamp: datetime,
        format: str = "csv"
    ) -> str:
        """Write data to raw zone with timestamp and source identifier.
        
        Creates a file path using the pattern: {source}/{source}_{timestamp}.{format}
        The data is written immutably - once written, files are never modified.
        
        Args:
            data: DataFrame to write to raw zone
            source: Source identifier (e.g., 'transactions', 'customers')
            timestamp: Timestamp for this data batch
            format: File format - 'csv' or 'parquet' (default: 'csv')
        
        Returns:
            str: Relative file path of stored data
            
        Raises:
            ValueError: If format is not 'csv' or 'parquet'
            IOError: If file write fails
        """
        if format not in ['csv', 'parquet']:
            raise ValueError(f"Unsupported format: {format}. Must be 'csv' or 'parquet'")
        
        # Create source subdirectory
        source_dir = self.base_path / source
        source_dir.mkdir(parents=True, exist_ok=True)
        
        # Generate filename with timestamp
        timestamp_str = timestamp.strftime("%Y%m%d_%H%M%S")
        filename = f"{source}_{timestamp_str}.{format}"
        file_path = source_dir / filename
        
        # Write data in specified format
        try:
            if format == 'csv':
                data.to_csv(file_path, index=False)
            elif format == 'parquet':
                data.to_parquet(file_path, index=False)
        except Exception as e:
            raise IOError(f"Failed to write data to {file_path}: {str(e)}")
        
        # Return relative path from base_path
        return str(file_path.relative_to(self.base_path.parent))
    
    def read_raw_data(self, file_path: str) -> pd.DataFrame:
        """Read data from raw zone.
        
        Args:
            file_path: Relative or absolute path to the raw data file
            
        Returns:
            pd.DataFrame: Data loaded from the file
            
        Raises:
            FileNotFoundError: If file does not exist
            ValueError: If file format is not supported
            IOError: If file read fails
        """
        # Convert to Path object and resolve
        path = Path(file_path)
        
        # If path is relative, resolve from parent of base_path
        if not path.is_absolute():
            path = self.base_path.parent / path
        
        if not path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")
        
        # Determine format from extension
        suffix = path.suffix.lower()
        
        try:
            if suffix == '.csv':
                return pd.read_csv(path)
            elif suffix == '.parquet':
                return pd.read_parquet(path)
            else:
                raise ValueError(f"Unsupported file format: {suffix}")
        except Exception as e:
            if isinstance(e, (FileNotFoundError, ValueError)):
                raise
            raise IOError(f"Failed to read data from {file_path}: {str(e)}")
    
    def list_raw_files(
        self, 
        source: str, 
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None
    ) -> List[str]:
        """List raw files for a source within date range.
        
        Args:
            source: Source identifier to filter files
            start_date: Optional start date (inclusive)
            end_date: Optional end date (inclusive)
            
        Returns:
            List[str]: List of relative file paths matching criteria, sorted by timestamp
        """
        source_dir = self.base_path / source
        
        if not source_dir.exists():
            return []
        
        # Get all files in source directory
        files = []
        for file_path in source_dir.iterdir():
            if file_path.is_file() and file_path.suffix.lower() in ['.csv', '.parquet']:
                # Extract timestamp from filename pattern: {source}_{timestamp}.{ext}
                try:
                    filename = file_path.stem  # filename without extension
                    # Expected format: {source}_{YYYYMMDD_HHMMSS}
                    # Remove the source prefix to get timestamp
                    if not filename.startswith(source + '_'):
                        continue
                    timestamp_str = filename[len(source) + 1:]  # Skip source and underscore
                    file_timestamp = datetime.strptime(timestamp_str, "%Y%m%d_%H%M%S")
                    
                    # Check date range
                    if start_date and file_timestamp < start_date:
                        continue
                    if end_date and file_timestamp > end_date:
                        continue
                    
                    # Add relative path from current working directory
                    try:
                        rel_path = str(file_path.relative_to(Path.cwd()))
                    except ValueError:
                        # If file is not relative to cwd, use absolute path
                        rel_path = str(file_path)
                    files.append((file_timestamp, rel_path))
                except (ValueError, IndexError):
                    # Skip files that don't match expected naming pattern
                    continue
        
        # Sort by timestamp and return paths only
        files.sort(key=lambda x: x[0])
        return [path for _, path in files]
