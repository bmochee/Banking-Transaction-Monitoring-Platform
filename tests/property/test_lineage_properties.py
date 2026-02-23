"""
Property-based tests for lineage tracking and audit trail.

Feature: banking-transaction-monitoring
"""

import pytest
import pandas as pd
from hypothesis import given, strategies as st, settings
from datetime import datetime
from pathlib import Path
import tempfile
import os

from src.storage.data_warehouse import DataWarehouse
from src.security.lineage_tracker import LineageTracker


# Test database connection string (use test database)
TEST_DB_CONNECTION = os.getenv(
    'TEST_DB_CONNECTION',
    'postgresql://postgres:postgres@localhost:5432/banking_test'
)


@st.composite
def file_path_strategy(draw):
    """Generate realistic file paths for lineage tracking."""
    zones = ['data/raw', 'data/cleaned', 'data/curated']
    sources = ['transactions', 'customers', 'accounts', 'loans']
    
    zone = draw(st.sampled_from(zones))
    source = draw(st.sampled_from(sources))
    
    # Generate timestamp-based filename
    timestamp = draw(st.datetimes(
        min_value=datetime(2024, 1, 1),
        max_value=datetime(2024, 12, 31)
    ))
    timestamp_str = timestamp.strftime("%Y%m%d_%H%M%S")
    
    extension = draw(st.sampled_from(['csv', 'parquet']))
    
    return f"{zone}/{source}/{source}_{timestamp_str}.{extension}"


@st.composite
def transformation_type_strategy(draw):
    """Generate transformation type names."""
    transformations = [
        'validation',
        'cleansing',
        'validation_and_cleansing',
        'dimensional_loading',
        'aggregation',
        'feature_engineering'
    ]
    return draw(st.sampled_from(transformations))


@st.composite
def execution_id_strategy(draw):
    """Generate execution IDs."""
    timestamp = draw(st.datetimes(
        min_value=datetime(2024, 1, 1),
        max_value=datetime(2024, 12, 31)
    ))
    timestamp_str = timestamp.strftime("%Y%m%d_%H%M%S")
    unique_id = draw(st.text(
        alphabet=st.characters(whitelist_categories=('Ll', 'Nd'), min_codepoint=ord('0'), max_codepoint=ord('z')),
        min_size=8,
        max_size=8
    ))
    return f"etl_{timestamp_str}_{unique_id}"


# Feature: banking-transaction-monitoring, Property 45: Transformation lineage recording
@pytest.mark.property
@pytest.mark.skipif(
    not os.getenv('TEST_DB_AVAILABLE', 'false').lower() == 'true',
    reason="Test database not available"
)
@settings(max_examples=100)
@given(
    source_path=file_path_strategy(),
    dest_path=file_path_strategy(),
    transformation=transformation_type_strategy(),
    execution_id=execution_id_strategy()
)
def test_property_45_transformation_lineage_recording(
    source_path,
    dest_path,
    transformation,
    execution_id
):
    """
    Property 45: Transformation lineage recording
    
    For any transformation from Raw_Zone to Cleaned_Zone or Cleaned_Zone to 
    Curated_Zone, a lineage record should be created with source_path, 
    destination_path, transformation_type, and execution_id.
    
    **Validates: Requirements 14.1**
    """
    # Skip if source and destination are the same
    if source_path == dest_path:
        return
    
    try:
        # Initialize components
        data_warehouse = DataWarehouse(TEST_DB_CONNECTION)
        lineage_tracker = LineageTracker(data_warehouse)
        
        # Record transformation
        lineage_id = lineage_tracker.record_transformation(
            source_path=source_path,
            destination_path=dest_path,
            transformation=transformation,
            execution_id=execution_id
        )
        
        # Property: Lineage record should be created
        assert lineage_id is not None, "Lineage record ID should not be None"
        assert isinstance(lineage_id, int), "Lineage record ID should be an integer"
        assert lineage_id > 0, "Lineage record ID should be positive"
        
        # Query lineage to verify it was recorded
        lineage_records = lineage_tracker.get_lineage(
            destination_path=dest_path,
            execution_id=execution_id
        )
        
        # Property: Lineage record should contain all required fields
        assert not lineage_records.empty, "Lineage record should exist"
        assert len(lineage_records) >= 1, "At least one lineage record should exist"
        
        # Find the record we just created
        matching_records = lineage_records[
            (lineage_records['source_path'] == source_path) &
            (lineage_records['destination_path'] == dest_path) &
            (lineage_records['transformation_type'] == transformation) &
            (lineage_records['execution_id'] == execution_id)
        ]
        
        assert len(matching_records) >= 1, "Lineage record with matching fields should exist"
        
        record = matching_records.iloc[0]
        
        # Property: All required fields should be present and correct
        assert record['source_path'] == source_path, "Source path should match"
        assert record['destination_path'] == dest_path, "Destination path should match"
        assert record['transformation_type'] == transformation, "Transformation type should match"
        assert record['execution_id'] == execution_id, "Execution ID should match"
        assert 'created_at' in record, "Created timestamp should be present"
        assert record['created_at'] is not None, "Created timestamp should not be None"
        
    except Exception as e:
        # If database is not available, skip the test
        if 'could not connect' in str(e).lower() or 'connection refused' in str(e).lower():
            pytest.skip(f"Database not available: {e}")
        raise
    finally:
        # Cleanup
        try:
            data_warehouse.close()
        except:
            pass


# Feature: banking-transaction-monitoring, Property 45: Upstream source traceability
@pytest.mark.property
@pytest.mark.skipif(
    not os.getenv('TEST_DB_AVAILABLE', 'false').lower() == 'true',
    reason="Test database not available"
)
@settings(max_examples=50)
@given(
    num_transformations=st.integers(min_value=2, max_value=5),
    execution_id=execution_id_strategy()
)
def test_property_45_upstream_source_traceability(num_transformations, execution_id):
    """
    Property 45 (Extended): Upstream source traceability
    
    For any destination in the Curated_Zone, querying the lineage system should
    return at least one Raw_Zone source file path by tracing back through
    transformations.
    
    **Validates: Requirements 14.1, 14.3**
    """
    try:
        # Initialize components
        data_warehouse = DataWarehouse(TEST_DB_CONNECTION)
        lineage_tracker = LineageTracker(data_warehouse)
        
        # Create a chain of transformations: raw -> cleaned -> curated
        paths = []
        
        # Generate raw path
        raw_path = f"data/raw/transactions/transactions_{execution_id}.csv"
        paths.append(raw_path)
        
        # Generate intermediate paths
        for i in range(num_transformations - 1):
            if i == 0:
                path = f"data/cleaned/transactions/transactions_{execution_id}.parquet"
            else:
                path = f"data/curated/transactions/transactions_{execution_id}_stage{i}.parquet"
            paths.append(path)
        
        # Generate final curated path
        curated_path = f"curated/fact_transactions"
        paths.append(curated_path)
        
        # Record lineage chain
        for i in range(len(paths) - 1):
            lineage_tracker.record_transformation(
                source_path=paths[i],
                destination_path=paths[i + 1],
                transformation=f"transformation_stage_{i}",
                execution_id=execution_id
            )
        
        # Property: Should be able to trace back to raw source
        upstream_sources = lineage_tracker.get_upstream_sources(curated_path)
        
        assert len(upstream_sources) > 0, "Should have at least one upstream source"
        assert raw_path in upstream_sources, "Raw source should be in upstream sources"
        
        # Property: All intermediate paths should be in upstream sources
        for path in paths[:-1]:  # Exclude the final curated path
            assert path in upstream_sources, f"Path {path} should be in upstream sources"
        
    except Exception as e:
        # If database is not available, skip the test
        if 'could not connect' in str(e).lower() or 'connection refused' in str(e).lower():
            pytest.skip(f"Database not available: {e}")
        raise
    finally:
        # Cleanup
        try:
            data_warehouse.close()
        except:
            pass


# Feature: banking-transaction-monitoring, Property 45: Pipeline lineage recording
@pytest.mark.property
@pytest.mark.skipif(
    not os.getenv('TEST_DB_AVAILABLE', 'false').lower() == 'true',
    reason="Test database not available"
)
@settings(max_examples=100)
@given(
    execution_id=execution_id_strategy()
)
def test_property_45_pipeline_lineage_recording(execution_id):
    """
    Property 45 (Pipeline): Complete pipeline lineage recording
    
    For any complete ETL pipeline execution (Raw → Cleaned → Curated),
    the lineage tracker should record all transformation steps.
    
    **Validates: Requirements 14.1**
    """
    try:
        # Initialize components
        data_warehouse = DataWarehouse(TEST_DB_CONNECTION)
        lineage_tracker = LineageTracker(data_warehouse)
        
        # Define pipeline paths
        raw_path = f"data/raw/transactions/transactions_{execution_id}.csv"
        cleaned_path = f"data/cleaned/transactions/transactions_{execution_id}.parquet"
        curated_table = "fact_transactions"
        
        # Record complete pipeline lineage
        lineage_ids = lineage_tracker.record_pipeline_lineage(
            raw_path=raw_path,
            cleaned_path=cleaned_path,
            curated_table=curated_table,
            execution_id=execution_id
        )
        
        # Property: Should create lineage records for each transformation
        assert len(lineage_ids) == 2, "Should create 2 lineage records (raw->cleaned, cleaned->curated)"
        assert all(isinstance(lid, int) for lid in lineage_ids), "All lineage IDs should be integers"
        assert all(lid > 0 for lid in lineage_ids), "All lineage IDs should be positive"
        
        # Property: Should be able to query lineage for cleaned path
        cleaned_lineage = lineage_tracker.get_lineage(destination_path=cleaned_path)
        assert not cleaned_lineage.empty, "Cleaned path should have lineage records"
        assert any(cleaned_lineage['source_path'] == raw_path), "Raw path should be source for cleaned"
        
        # Property: Should be able to query lineage for curated table
        curated_lineage = lineage_tracker.get_lineage(destination_path=f"curated/{curated_table}")
        assert not curated_lineage.empty, "Curated table should have lineage records"
        assert any(curated_lineage['source_path'] == cleaned_path), "Cleaned path should be source for curated"
        
    except Exception as e:
        # If database is not available, skip the test
        if 'could not connect' in str(e).lower() or 'connection refused' in str(e).lower():
            pytest.skip(f"Database not available: {e}")
        raise
    finally:
        # Cleanup
        try:
            data_warehouse.close()
        except:
            pass
