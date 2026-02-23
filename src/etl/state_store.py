"""State Store Component - Persists processing state for incremental loading.

This module implements state persistence for tracking ETL processing progress,
enabling incremental loading by recording the last successfully processed timestamp
for each data source.

Requirements: 3.6, 3.7
"""

import json
from pathlib import Path
from datetime import datetime
from typing import Optional, Dict, Any
import threading


class StateStore:
    """Persists processing state for incremental loading.
    
    The StateStore maintains a JSON file that tracks the last successfully
    processed timestamp for each data source, enabling idempotent incremental
    loading operations.
    
    Attributes:
        state_file_path: Path to the JSON state file
        _state: In-memory cache of state data
        _lock: Thread lock for concurrent access safety
    """
    
    def __init__(self, state_file_path: str):
        """Initialize StateStore with a state file path.
        
        Args:
            state_file_path: Path to JSON file for storing state
                If file doesn't exist, it will be created on first write
        """
        self.state_file_path = Path(state_file_path)
        self._state: Dict[str, Any] = {}
        self._lock = threading.Lock()
        
        # Create parent directory if it doesn't exist
        self.state_file_path.parent.mkdir(parents=True, exist_ok=True)
        
        # Load existing state if file exists
        if self.state_file_path.exists():
            self._load_state()
    
    def _load_state(self) -> None:
        """Load state from JSON file into memory.
        
        Raises:
            json.JSONDecodeError: If state file contains invalid JSON
            IOError: If state file cannot be read
        """
        try:
            with open(self.state_file_path, 'r') as f:
                self._state = json.load(f)
        except json.JSONDecodeError as e:
            raise json.JSONDecodeError(
                f"Invalid JSON in state file {self.state_file_path}: {e.msg}",
                e.doc,
                e.pos
            )
        except IOError as e:
            raise IOError(f"Failed to read state file {self.state_file_path}: {e}")
    
    def _save_state(self) -> None:
        """Save in-memory state to JSON file.
        
        Raises:
            IOError: If state file cannot be written
        """
        try:
            # Write to temporary file first, then rename for atomicity
            temp_path = self.state_file_path.with_suffix('.tmp')
            with open(temp_path, 'w') as f:
                json.dump(self._state, f, indent=2, default=str)
            
            # Atomic rename
            temp_path.replace(self.state_file_path)
        except IOError as e:
            raise IOError(f"Failed to write state file {self.state_file_path}: {e}")
    
    def get_last_processed_timestamp(self, source: str) -> Optional[datetime]:
        """Get the last successfully processed timestamp for a source.
        
        Args:
            source: Data source identifier (e.g., 'transactions', 'customers')
        
        Returns:
            Optional[datetime]: Last processed timestamp if exists, None otherwise
        """
        with self._lock:
            if source not in self._state:
                return None
            
            timestamp_str = self._state[source].get('last_processed_timestamp')
            if timestamp_str is None:
                return None
            
            # Parse ISO format timestamp
            try:
                return datetime.fromisoformat(timestamp_str)
            except (ValueError, TypeError):
                # If parsing fails, return None
                return None
    
    def mark_processed(
        self, 
        source: str, 
        timestamp: datetime, 
        execution_id: str,
        records_processed: Optional[int] = None
    ) -> None:
        """Record successful processing for a source.
        
        Updates the state with the latest successfully processed timestamp
        and execution metadata.
        
        Args:
            source: Data source identifier
            timestamp: Timestamp of the last successfully processed record
            execution_id: ETL execution identifier for traceability
            records_processed: Number of records processed (optional)
        
        Raises:
            IOError: If state cannot be persisted
        """
        with self._lock:
            # Initialize source entry if it doesn't exist
            if source not in self._state:
                self._state[source] = {}
            
            # Update state
            self._state[source]['last_processed_timestamp'] = timestamp.isoformat()
            self._state[source]['last_execution_id'] = execution_id
            self._state[source]['last_updated'] = datetime.now().isoformat()
            
            if records_processed is not None:
                self._state[source]['records_processed'] = records_processed
            
            # Persist to disk
            self._save_state()
    
    def get_execution_id(self, source: str) -> Optional[str]:
        """Get the last execution ID for a source.
        
        Args:
            source: Data source identifier
        
        Returns:
            Optional[str]: Last execution ID if exists, None otherwise
        """
        with self._lock:
            if source not in self._state:
                return None
            return self._state[source].get('last_execution_id')
    
    def get_state_info(self, source: str) -> Optional[Dict[str, Any]]:
        """Get complete state information for a source.
        
        Args:
            source: Data source identifier
        
        Returns:
            Optional[Dict]: State information including timestamp, execution_id,
                and metadata, or None if source not found
        """
        with self._lock:
            if source not in self._state:
                return None
            return self._state[source].copy()
    
    def list_sources(self) -> list:
        """List all sources tracked in the state store.
        
        Returns:
            list: List of source identifiers
        """
        with self._lock:
            return list(self._state.keys())
    
    def reset_source(self, source: str) -> None:
        """Reset state for a specific source.
        
        Removes all state information for the given source, forcing a full
        reload on next processing.
        
        Args:
            source: Data source identifier to reset
        
        Raises:
            IOError: If state cannot be persisted
        """
        with self._lock:
            if source in self._state:
                del self._state[source]
                self._save_state()
    
    def reset_all(self) -> None:
        """Reset all state information.
        
        Clears all state data, forcing full reloads for all sources.
        
        Raises:
            IOError: If state cannot be persisted
        """
        with self._lock:
            self._state = {}
            self._save_state()
