"""Lineage Tracker Component - Tracks data lineage from source to destination.

This module implements data lineage tracking for traceability and compliance.
Records transformation steps and enables querying of complete lineage graphs.

Requirements: 14.1, 14.3, 14.7
"""

from typing import List, Dict, Optional
import pandas as pd

from src.storage.data_warehouse import DataWarehouse


class LineageTracker:
    """Tracks data lineage from source to destination.
    
    Records transformation steps in the data_lineage table and provides
    methods to query lineage information for traceability and compliance.
    
    Attributes:
        data_warehouse: Data warehouse component for lineage storage
    """
    
    def __init__(self, data_warehouse: DataWarehouse):
        """Initialize Lineage Tracker.
        
        Args:
            data_warehouse: Data warehouse component
        """
        self.data_warehouse = data_warehouse
    
    def record_transformation(
        self,
        source_path: str,
        destination_path: str,
        transformation: str,
        execution_id: str
    ) -> int:
        """Record a transformation step in the lineage.
        
        Logs a single transformation from source to destination with the
        type of transformation applied.
        
        Args:
            source_path: Path to source data (e.g., 'data/raw/transactions.csv')
            destination_path: Path to destination data (e.g., 'data/cleaned/transactions.parquet')
            transformation: Type of transformation (e.g., 'validation', 'cleansing', 'loading')
            execution_id: ETL execution identifier for traceability
        
        Returns:
            int: Lineage record ID
            
        Raises:
            ValueError: If any parameter is empty
            SQLAlchemyError: If database operation fails
        """
        if not source_path:
            raise ValueError("source_path cannot be empty")
        if not destination_path:
            raise ValueError("destination_path cannot be empty")
        if not transformation:
            raise ValueError("transformation cannot be empty")
        if not execution_id:
            raise ValueError("execution_id cannot be empty")
        
        lineage_id = self.data_warehouse.record_lineage(
            source_path=source_path,
            destination_path=destination_path,
            transformation_type=transformation,
            execution_id=execution_id
        )
        
        return lineage_id
    
    def get_lineage(
        self,
        destination_path: Optional[str] = None,
        execution_id: Optional[str] = None
    ) -> pd.DataFrame:
        """Get lineage records with optional filtering.
        
        Retrieves lineage information for tracing data flow. Can filter by
        destination path or execution ID.
        
        Args:
            destination_path: Filter by destination path (optional)
            execution_id: Filter by execution ID (optional)
        
        Returns:
            DataFrame with lineage records containing:
                - lineage_id: Unique lineage record ID
                - source_path: Source data path
                - destination_path: Destination data path
                - transformation_type: Type of transformation applied
                - execution_id: ETL execution identifier
                - created_at: Timestamp when lineage was recorded
                
        Raises:
            SQLAlchemyError: If database query fails
        """
        return self.data_warehouse.get_lineage(
            destination_path=destination_path,
            execution_id=execution_id
        )
    
    def get_upstream_sources(
        self,
        destination_path: str,
        max_depth: int = 10
    ) -> List[str]:
        """Get all upstream sources for a destination.
        
        Traces back through the lineage graph to find all original source
        files that contributed to the destination data.
        
        Args:
            destination_path: Path to destination data
            max_depth: Maximum depth to traverse (prevents infinite loops)
        
        Returns:
            List[str]: List of upstream source paths in order from most recent
                to original sources
                
        Raises:
            SQLAlchemyError: If database query fails
        """
        if not destination_path:
            raise ValueError("destination_path cannot be empty")
        
        sources = []
        current_destinations = [destination_path]
        visited = set()
        depth = 0
        
        while current_destinations and depth < max_depth:
            next_destinations = []
            
            for dest in current_destinations:
                if dest in visited:
                    continue
                visited.add(dest)
                
                # Get lineage records for this destination
                lineage = self.get_lineage(destination_path=dest)
                
                if not lineage.empty:
                    for _, record in lineage.iterrows():
                        source = record['source_path']
                        if source not in sources:
                            sources.append(source)
                        # Add source as next destination to trace further back
                        if source not in visited:
                            next_destinations.append(source)
            
            current_destinations = next_destinations
            depth += 1
        
        return sources
    
    def get_downstream_destinations(
        self,
        source_path: str,
        max_depth: int = 10
    ) -> List[str]:
        """Get all downstream destinations for a source.
        
        Traces forward through the lineage graph to find all destination
        files that were derived from the source data.
        
        Args:
            source_path: Path to source data
            max_depth: Maximum depth to traverse (prevents infinite loops)
        
        Returns:
            List[str]: List of downstream destination paths
                
        Raises:
            SQLAlchemyError: If database query fails
        """
        if not source_path:
            raise ValueError("source_path cannot be empty")
        
        destinations = []
        current_sources = [source_path]
        visited = set()
        depth = 0
        
        while current_sources and depth < max_depth:
            next_sources = []
            
            for src in current_sources:
                if src in visited:
                    continue
                visited.add(src)
                
                # Query lineage where this is the source
                lineage = self.data_warehouse.get_lineage()
                
                if not lineage.empty:
                    # Filter to records where source_path matches
                    matching = lineage[lineage['source_path'] == src]
                    
                    for _, record in matching.iterrows():
                        dest = record['destination_path']
                        if dest not in destinations:
                            destinations.append(dest)
                        # Add destination as next source to trace further forward
                        if dest not in visited:
                            next_sources.append(dest)
            
            current_sources = next_sources
            depth += 1
        
        return destinations
    
    def get_lineage_graph(
        self,
        path: str,
        direction: str = 'both',
        max_depth: int = 10
    ) -> Dict[str, any]:
        """Get complete lineage graph for a path.
        
        Builds a lineage graph showing both upstream sources and downstream
        destinations for the given path.
        
        Args:
            path: Data path to build graph for
            direction: Direction to trace - 'upstream', 'downstream', or 'both' (default: 'both')
            max_depth: Maximum depth to traverse in each direction
        
        Returns:
            Dict containing:
                - path: The queried path
                - upstream_sources: List of upstream source paths
                - downstream_destinations: List of downstream destination paths
                - direct_lineage: DataFrame of direct lineage records for this path
                
        Raises:
            ValueError: If direction is invalid
            SQLAlchemyError: If database query fails
        """
        if direction not in ['upstream', 'downstream', 'both']:
            raise ValueError(f"Invalid direction: {direction}. Must be 'upstream', 'downstream', or 'both'")
        
        result = {
            'path': path,
            'upstream_sources': [],
            'downstream_destinations': [],
            'direct_lineage': pd.DataFrame()
        }
        
        # Get direct lineage records
        result['direct_lineage'] = self.get_lineage(destination_path=path)
        
        # Get upstream sources
        if direction in ['upstream', 'both']:
            result['upstream_sources'] = self.get_upstream_sources(path, max_depth)
        
        # Get downstream destinations
        if direction in ['downstream', 'both']:
            result['downstream_destinations'] = self.get_downstream_destinations(path, max_depth)
        
        return result
    
    def record_pipeline_lineage(
        self,
        raw_path: str,
        cleaned_path: str,
        curated_table: Optional[str],
        execution_id: str
    ) -> List[int]:
        """Record complete pipeline lineage for a data flow.
        
        Convenience method to record the typical ETL pipeline lineage:
        Raw → Cleaned → Curated
        
        Args:
            raw_path: Path to raw zone data
            cleaned_path: Path to cleaned zone data
            curated_table: Name of curated zone table (optional, e.g., 'fact_transactions')
            execution_id: ETL execution identifier
        
        Returns:
            List[int]: List of lineage record IDs created
            
        Raises:
            ValueError: If required parameters are empty
            SQLAlchemyError: If database operation fails
        """
        lineage_ids = []
        
        # Record Raw → Cleaned transformation
        lineage_id = self.record_transformation(
            source_path=raw_path,
            destination_path=cleaned_path,
            transformation='validation_and_cleansing',
            execution_id=execution_id
        )
        lineage_ids.append(lineage_id)
        
        # Record Cleaned → Curated transformation if curated table specified
        if curated_table:
            lineage_id = self.record_transformation(
                source_path=cleaned_path,
                destination_path=f"curated/{curated_table}",
                transformation='dimensional_loading',
                execution_id=execution_id
            )
            lineage_ids.append(lineage_id)
        
        return lineage_ids
