"""
Property-based tests for logging and monitoring components.

Feature: banking-transaction-monitoring
"""

import pytest
import os
from datetime import datetime, timedelta
from hypothesis import given, strategies as st, settings
from src.storage.data_warehouse import DataWarehouse


# Test database connection string (use test database)
TEST_DB_CONNECTION = os.getenv(
    'TEST_DB_CONNECTION',
    'postgresql://postgres:postgres@localhost:5432/banking_test'
)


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


@st.composite
def pipeline_name_strategy(draw):
    """Generate pipeline names."""
    pipelines = [
        'etl_pipeline',
        'transaction_pipeline',
        'customer_pipeline',
        'account_pipeline',
        'feature_engineering_pipeline',
        'ml_training_pipeline'
    ]
    return draw(st.sampled_from(pipelines))


# ============================================================================
# Property 35: ETL execution logging completeness
# **Validates: Requirements 12.1**
# ============================================================================

@pytest.mark.property
@pytest.mark.skipif(
    not os.getenv('TEST_DB_AVAILABLE', 'false').lower() == 'true',
    reason="Test database not available"
)
@settings(max_examples=100)
@given(
    execution_id=execution_id_strategy(),
    pipeline_name=pipeline_name_strategy(),
    records_processed=st.integers(min_value=0, max_value=100000),
    records_rejected=st.integers(min_value=0, max_value=1000)
)
def test_property_35_etl_execution_logging_completeness(
    execution_id,
    pipeline_name,
    records_processed,
    records_rejected
):
    """
    Property 35: ETL execution logging completeness
    
    For any ETL pipeline execution, the execution log should contain start_time,
    end_time, status, records_processed, and records_rejected.
    
    This property verifies that:
    1. Execution start is logged with start_time and status='running'
    2. Execution completion is logged with end_time and status='success'
    3. Records processed and rejected counts are logged
    4. All required fields are present and non-null
    5. Execution can be queried by execution_id
    
    **Validates: Requirements 12.1**
    """
    try:
        # Initialize data warehouse
        data_warehouse = DataWarehouse(TEST_DB_CONNECTION)
        
        # Log execution start
        start_time = datetime.now()
        data_warehouse.log_etl_execution(
            execution_id=execution_id,
            pipeline_name=pipeline_name,
            start_time=start_time,
            status='running'
        )
        
        # Simulate some processing time
        end_time = start_time + timedelta(seconds=5)
        
        # Log execution completion
        data_warehouse.log_etl_execution(
            execution_id=execution_id,
            pipeline_name=pipeline_name,
            start_time=start_time,
            end_time=end_time,
            status='success',
            records_processed=records_processed,
            records_rejected=records_rejected
        )
        
        # Property: Should be able to query execution by ID
        summary = data_warehouse.get_execution_summary(execution_id)
        
        assert summary is not None, \
            "Execution summary should exist"
        
        # Property: All required fields should be present
        required_fields = [
            'execution_id', 'pipeline_name', 'start_time', 'end_time',
            'status', 'records_processed', 'records_rejected'
        ]
        for field in required_fields:
            assert field in summary, \
                f"Required field '{field}' should be present in execution log"
        
        # Property: Execution ID should match
        assert summary['execution_id'] == execution_id, \
            "Execution ID should match"
        
        # Property: Pipeline name should match
        assert summary['pipeline_name'] == pipeline_name, \
            "Pipeline name should match"
        
        # Property: Start time should be present and non-null
        assert summary['start_time'] is not None, \
            "Start time should not be None"
        assert isinstance(summary['start_time'], datetime), \
            "Start time should be a datetime"
        
        # Property: End time should be present and non-null for completed execution
        assert summary['end_time'] is not None, \
            "End time should not be None for completed execution"
        assert isinstance(summary['end_time'], datetime), \
            "End time should be a datetime"
        
        # Property: End time should be after start time
        assert summary['end_time'] >= summary['start_time'], \
            "End time should be >= start time"
        
        # Property: Status should be 'success'
        assert summary['status'] == 'success', \
            "Status should be 'success' for completed execution"
        
        # Property: Records processed should match
        assert summary['records_processed'] == records_processed, \
            "Records processed count should match"
        
        # Property: Records rejected should match
        assert summary['records_rejected'] == records_rejected, \
            "Records rejected count should match"
        
        # Property: Records processed should be non-negative
        assert summary['records_processed'] >= 0, \
            "Records processed should be non-negative"
        
        # Property: Records rejected should be non-negative
        assert summary['records_rejected'] >= 0, \
            "Records rejected should be non-negative"
        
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


@pytest.mark.property
@pytest.mark.skipif(
    not os.getenv('TEST_DB_AVAILABLE', 'false').lower() == 'true',
    reason="Test database not available"
)
@settings(max_examples=100)
@given(
    execution_id=execution_id_strategy(),
    pipeline_name=pipeline_name_strategy(),
    error_message=st.text(min_size=10, max_size=200)
)
def test_property_35_etl_execution_logging_failure(
    execution_id,
    pipeline_name,
    error_message
):
    """
    Property 35 (Failure case): ETL execution logging for failures
    
    For any failed ETL pipeline execution, the execution log should contain
    start_time, end_time, status='failed', and error_message.
    
    **Validates: Requirements 12.1**
    """
    try:
        # Initialize data warehouse
        data_warehouse = DataWarehouse(TEST_DB_CONNECTION)
        
        # Log execution start
        start_time = datetime.now()
        data_warehouse.log_etl_execution(
            execution_id=execution_id,
            pipeline_name=pipeline_name,
            start_time=start_time,
            status='running'
        )
        
        # Simulate failure
        end_time = start_time + timedelta(seconds=2)
        
        # Log execution failure
        data_warehouse.log_etl_execution(
            execution_id=execution_id,
            pipeline_name=pipeline_name,
            start_time=start_time,
            end_time=end_time,
            status='failed',
            error_message=error_message
        )
        
        # Property: Should be able to query failed execution
        summary = data_warehouse.get_execution_summary(execution_id)
        
        assert summary is not None, \
            "Execution summary should exist for failed execution"
        
        # Property: Status should be 'failed'
        assert summary['status'] == 'failed', \
            "Status should be 'failed' for failed execution"
        
        # Property: Error message should be present and match
        assert summary['error_message'] is not None, \
            "Error message should not be None for failed execution"
        assert summary['error_message'] == error_message, \
            "Error message should match"
        
        # Property: Start and end times should still be logged
        assert summary['start_time'] is not None, \
            "Start time should be logged even for failed execution"
        assert summary['end_time'] is not None, \
            "End time should be logged for failed execution"
        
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


# ============================================================================
# Property 38: Processing metrics calculation
# **Validates: Requirements 12.4**
# ============================================================================

@pytest.mark.property
@pytest.mark.skipif(
    not os.getenv('TEST_DB_AVAILABLE', 'false').lower() == 'true',
    reason="Test database not available"
)
@settings(max_examples=100)
@given(
    execution_id=execution_id_strategy(),
    pipeline_name=pipeline_name_strategy(),
    records_processed=st.integers(min_value=1, max_value=100000),
    records_rejected=st.integers(min_value=0, max_value=1000),
    processing_seconds=st.integers(min_value=1, max_value=3600)
)
def test_property_38_processing_metrics_calculation(
    execution_id,
    pipeline_name,
    records_processed,
    records_rejected,
    processing_seconds
):
    """
    Property 38: Processing metrics calculation
    
    For any ETL execution, the metrics should accurately reflect the count of
    records processed, records rejected, and processing duration in seconds.
    
    This property verifies that:
    1. Records processed count is accurate
    2. Records rejected count is accurate
    3. Processing duration can be calculated from start and end times
    4. Total records = processed + rejected
    5. Metrics are queryable and consistent
    
    **Validates: Requirements 12.4**
    """
    try:
        # Initialize data warehouse
        data_warehouse = DataWarehouse(TEST_DB_CONNECTION)
        
        # Log execution with metrics
        start_time = datetime.now()
        end_time = start_time + timedelta(seconds=processing_seconds)
        
        data_warehouse.log_etl_execution(
            execution_id=execution_id,
            pipeline_name=pipeline_name,
            start_time=start_time,
            end_time=end_time,
            status='success',
            records_processed=records_processed,
            records_rejected=records_rejected
        )
        
        # Query execution summary
        summary = data_warehouse.get_execution_summary(execution_id)
        
        # Property: Records processed should be accurate
        assert summary['records_processed'] == records_processed, \
            "Records processed count should be accurate"
        
        # Property: Records rejected should be accurate
        assert summary['records_rejected'] == records_rejected, \
            "Records rejected count should be accurate"
        
        # Property: Processing duration should be calculable
        actual_duration = (summary['end_time'] - summary['start_time']).total_seconds()
        
        # Allow small tolerance for timing precision
        assert abs(actual_duration - processing_seconds) <= 1, \
            f"Processing duration should be approximately {processing_seconds} seconds, got {actual_duration}"
        
        # Property: Total records = processed + rejected
        total_records = records_processed + records_rejected
        assert summary['records_processed'] + summary['records_rejected'] == total_records, \
            "Total records should equal processed + rejected"
        
        # Property: Metrics should be non-negative
        assert summary['records_processed'] >= 0, \
            "Records processed should be non-negative"
        assert summary['records_rejected'] >= 0, \
            "Records rejected should be non-negative"
        
        # Property: If records were processed, duration should be positive
        if records_processed > 0:
            assert actual_duration > 0, \
                "Processing duration should be positive when records were processed"
        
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
