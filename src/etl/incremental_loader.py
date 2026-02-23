"""Incremental Loader Component - Manages incremental data loading with idempotency.

This module implements incremental loading logic that filters data to only new
records since the last successful load, ensuring idempotent operations when
processing the same data multiple times.

Requirements: 3.6, 3.7
"""

from datetime import datetime
from typing import Optional
import pandas as pd
from src.etl.state_store import StateStore


class IncrementalLoader:
    """Manages incremental data loading with idempotency.
    
    The IncrementalLoader uses a StateStore to track processing progress and
    filters datasets to only include new records since the last successful load.
    This ensures that processing the same data multiple times produces identical
    results (idempotency).
    
    Attributes:
        state_store: StateStore instance for persisting processing state
    """
    
    def __init__(self, state_store: StateStore):
        """Initialize IncrementalLoader with a state store.
        
        Args:
            state_store: StateStore instance for tracking processing state
        """
        if not isinstance(state_store, StateStore):
            raise TypeError(
                f"state_store must be a StateStore instance, got {type(state_store)}"
            )
        self.state_store = state_store
    
    def get_last_processed_timestamp(self, source: str) -> Optional[datetime]:
        """Get timestamp of last successful load for a source.
        
        Retrieves the timestamp of the most recent record that was successfully
        processed in the previous load. This is used to determine which records
        are "new" in the current load.
        
        Args:
            source: Data source identifier (e.g., 'transactions', 'customers')
        
        Returns:
            Optional[datetime]: Last processed timestamp if exists, None if this
                is the first load for this source
        """
        return self.state_store.get_last_processed_timestamp(source)
    
    def mark_processed(
        self, 
        source: str, 
        timestamp: datetime, 
        execution_id: str,
        records_processed: Optional[int] = None
    ) -> None:
        """Record successful processing for a source.
        
        Updates the state to indicate that all records up to and including the
        given timestamp have been successfully processed. This timestamp will be
        used as the watermark for the next incremental load.
        
        Args:
            source: Data source identifier
            timestamp: Timestamp of the last successfully processed record
            execution_id: ETL execution identifier for traceability
            records_processed: Number of records processed in this execution (optional)
        
        Raises:
            ValueError: If timestamp is None or invalid
            IOError: If state cannot be persisted
        """
        if timestamp is None:
            raise ValueError("timestamp cannot be None")
        
        if not isinstance(timestamp, datetime):
            raise TypeError(
                f"timestamp must be a datetime instance, got {type(timestamp)}"
            )
        
        if not execution_id:
            raise ValueError("execution_id cannot be empty")
        
        self.state_store.mark_processed(
            source=source,
            timestamp=timestamp,
            execution_id=execution_id,
            records_processed=records_processed
        )
    
    def filter_new_records(
        self, 
        data: pd.DataFrame, 
        source: str,
        timestamp_column: str
    ) -> pd.DataFrame:
        """Filter to only new records since last load.
        
        Extracts records that have timestamps strictly greater than the last
        processed timestamp for the given source. If no previous load exists,
        returns all records (full load).
        
        This method ensures idempotency: if the same data is processed multiple
        times with the same state, the same records will be filtered each time.
        
        Args:
            data: DataFrame containing records to filter
            source: Data source identifier
            timestamp_column: Name of the column containing record timestamps
        
        Returns:
            pd.DataFrame: Filtered dataframe containing only new records
        
        Raises:
            ValueError: If timestamp_column doesn't exist in data or contains
                invalid timestamp values
        """
        if data.empty:
            return data
        
        # Validate timestamp column exists
        if timestamp_column not in data.columns:
            raise ValueError(
                f"Timestamp column '{timestamp_column}' not found in dataframe. "
                f"Available columns: {list(data.columns)}"
            )
        
        # Make a copy to avoid modifying original data
        data = data.copy()
        
        # Ensure timestamp column is datetime type
        if not pd.api.types.is_datetime64_any_dtype(data[timestamp_column]):
            try:
                data[timestamp_column] = pd.to_datetime(data[timestamp_column])
            except Exception as e:
                raise ValueError(
                    f"Failed to convert timestamp column '{timestamp_column}' to datetime: {e}"
                )
        
        # Get last processed timestamp
        last_timestamp = self.get_last_processed_timestamp(source)
        
        # If no previous load, return all records (full load)
        if last_timestamp is None:
            return data
        
        # Filter to records with timestamp > last_processed_timestamp
        # Using > (not >=) to avoid reprocessing the last record
        new_records = data[data[timestamp_column] > last_timestamp].copy()
        
        return new_records
    
    def get_max_timestamp(
        self, 
        data: pd.DataFrame, 
        timestamp_column: str
    ) -> Optional[datetime]:
        """Get the maximum timestamp from a dataframe.
        
        Helper method to find the latest timestamp in a dataset, typically used
        to determine what timestamp to mark as processed after a successful load.
        
        Args:
            data: DataFrame containing records
            timestamp_column: Name of the column containing record timestamps
        
        Returns:
            Optional[datetime]: Maximum timestamp if data is not empty and column
                exists, None otherwise
        
        Raises:
            ValueError: If timestamp_column doesn't exist in data
        """
        if data.empty:
            return None
        
        if timestamp_column not in data.columns:
            raise ValueError(
                f"Timestamp column '{timestamp_column}' not found in dataframe. "
                f"Available columns: {list(data.columns)}"
            )
        
        # Make a copy to avoid modifying original data
        data = data.copy()
        
        # Ensure timestamp column is datetime type
        if not pd.api.types.is_datetime64_any_dtype(data[timestamp_column]):
            try:
                data[timestamp_column] = pd.to_datetime(data[timestamp_column])
            except Exception as e:
                raise ValueError(
                    f"Failed to convert timestamp column '{timestamp_column}' to datetime: {e}"
                )
        
        # Get maximum timestamp, handling NaT values
        max_timestamp = data[timestamp_column].max()
        
        # Convert pandas Timestamp to datetime
        if pd.isna(max_timestamp):
            return None
        
        return max_timestamp.to_pydatetime()
    
    def process_incremental(
        self,
        data: pd.DataFrame,
        source: str,
        timestamp_column: str,
        execution_id: str
    ) -> pd.DataFrame:
        """Complete incremental processing workflow.
        
        Convenience method that combines filtering new records and marking them
        as processed in a single operation. This is the recommended way to use
        the IncrementalLoader for most use cases.
        
        Workflow:
        1. Filter data to only new records since last load
        2. If new records exist, mark the maximum timestamp as processed
        3. Return the filtered new records
        
        Args:
            data: DataFrame containing records to process
            source: Data source identifier
            timestamp_column: Name of the column containing record timestamps
            execution_id: ETL execution identifier for traceability
        
        Returns:
            pd.DataFrame: Filtered dataframe containing only new records
        
        Raises:
            ValueError: If timestamp_column doesn't exist or contains invalid values
            IOError: If state cannot be persisted
        """
        # Filter to new records
        new_records = self.filter_new_records(data, source, timestamp_column)
        
        # If we have new records, mark them as processed
        if not new_records.empty:
            max_timestamp = self.get_max_timestamp(new_records, timestamp_column)
            if max_timestamp is not None:
                self.mark_processed(
                    source=source,
                    timestamp=max_timestamp,
                    execution_id=execution_id,
                    records_processed=len(new_records)
                )
        
        return new_records
    
    def reset_source(self, source: str) -> None:
        """Reset processing state for a source.
        
        Clears the processing state for the given source, forcing a full load
        on the next processing run.
        
        Args:
            source: Data source identifier to reset
        
        Raises:
            IOError: If state cannot be persisted
        """
        self.state_store.reset_source(source)
    
    def get_source_info(self, source: str) -> Optional[dict]:
        """Get processing state information for a source.
        
        Args:
            source: Data source identifier
        
        Returns:
            Optional[dict]: State information including last processed timestamp,
                execution ID, and metadata, or None if source not found
        """
        return self.state_store.get_state_info(source)
