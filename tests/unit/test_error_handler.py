"""Unit tests for ErrorHandler component.

Tests error logging, categorization, rejected record management,
and error zone directory structure.
"""

import json
import logging
import pytest
import pandas as pd
from pathlib import Path
from datetime import datetime
from src.etl.error_handler import ErrorHandler, ErrorType, ErrorSeverity


@pytest.fixture
def temp_error_zone(tmp_path):
    """Create temporary error zone directory for testing."""
    error_zone = tmp_path / "error"
    return str(error_zone)


@pytest.fixture
def error_handler(temp_error_zone):
    """Create ErrorHandler instance with temporary error zone."""
    return ErrorHandler(error_zone_path=temp_error_zone, log_level=logging.DEBUG)



@pytest.fixture
def sample_record():
    """Create sample record for testing."""
    return pd.Series({
        "transaction_id": "TXN001",
        "account_id": "ACC123",
        "amount": 1000.00,
        "transaction_date": "2024-01-15"
    })


@pytest.fixture
def sample_dataframe():
    """Create sample DataFrame for testing."""
    return pd.DataFrame({
        "transaction_id": ["TXN001", "TXN002", "TXN003"],
        "account_id": ["ACC123", "ACC456", "ACC789"],
        "amount": [1000.00, 2000.00, 3000.00],
        "transaction_date": ["2024-01-15", "2024-01-16", "2024-01-17"]
    })


class TestErrorHandlerInitialization:
    """Test ErrorHandler initialization and setup."""
    
    def test_initialization_creates_error_zone(self, temp_error_zone):
        """Test that initialization creates error zone directory structure."""
        handler = ErrorHandler(error_zone_path=temp_error_zone)
        
        error_zone_path = Path(temp_error_zone)
        assert error_zone_path.exists()
        
        # Check subdirectories for each error type
        for error_type in ErrorType:
            assert (error_zone_path / error_type.value).exists()
    
    def test_initialization_creates_logger(self, error_handler):
        """Test that initialization creates logger with file handler."""
        assert error_handler.logger is not None
        assert len(error_handler.logger.handlers) > 0


class TestErrorLogging:
    """Test error logging functionality."""
    
    def test_log_error_basic(self, error_handler):
        """Test basic error logging."""
        execution_id = "exec_001"
        message = "Test error message"
        
        result = error_handler.log_error(
            error_type=ErrorType.DATA_ERROR,
            message=message,
            execution_id=execution_id
        )
        
        assert result["execution_id"] == execution_id
        assert result["message"] == message
        assert result["error_type"] == ErrorType.DATA_ERROR.value
        assert result["severity"] == ErrorSeverity.ERROR.value
        assert "timestamp" in result
        assert result["record_id"] is None
        assert result["stack_trace"] is None
    
    def test_log_error_with_record_id(self, error_handler):
        """Test error logging with record identifier."""
        execution_id = "exec_001"
        record_id = "REC123"
        
        result = error_handler.log_error(
            error_type=ErrorType.DATA_ERROR,
            message="Record validation failed",
            execution_id=execution_id,
            record_id=record_id
        )
        
        assert result["record_id"] == record_id
    
    def test_log_error_with_exception(self, error_handler):
        """Test error logging with exception and stack trace."""
        execution_id = "exec_001"
        
        try:
            raise ValueError("Test exception")
        except ValueError as e:
            result = error_handler.log_error(
                error_type=ErrorType.SYSTEM_ERROR,
                message="System error occurred",
                execution_id=execution_id,
                exception=e
            )
        
        assert result["stack_trace"] is not None
        assert len(result["stack_trace"]) > 0
        assert "ValueError" in str(result["stack_trace"])
    
    def test_log_error_with_context(self, error_handler):
        """Test error logging with additional context."""
        execution_id = "exec_001"
        context = {
            "source_file": "transactions.csv",
            "line_number": 42,
            "column": "amount"
        }
        
        result = error_handler.log_error(
            error_type=ErrorType.DATA_ERROR,
            message="Invalid data format",
            execution_id=execution_id,
            context=context
        )
        
        assert result["context"] == context
    
    def test_log_error_with_severity(self, error_handler):
        """Test error logging with different severity levels."""
        execution_id = "exec_001"
        
        # Test WARNING severity
        result_warning = error_handler.log_error(
            error_type=ErrorType.DATA_ERROR,
            message="Warning message",
            execution_id=execution_id,
            severity=ErrorSeverity.WARNING
        )
        assert result_warning["severity"] == ErrorSeverity.WARNING.value
        
        # Test CRITICAL severity
        result_critical = error_handler.log_error(
            error_type=ErrorType.SYSTEM_ERROR,
            message="Critical error",
            execution_id=execution_id,
            severity=ErrorSeverity.CRITICAL
        )
        assert result_critical["severity"] == ErrorSeverity.CRITICAL.value


class TestErrorCategories:
    """Test error categorization methods."""
    
    def test_log_data_error(self, error_handler):
        """Test data error logging."""
        result = error_handler.log_data_error(
            message="Invalid data format",
            execution_id="exec_001",
            record_id="REC123"
        )
        
        assert result["error_type"] == ErrorType.DATA_ERROR.value
        assert result["message"] == "Invalid data format"
    
    def test_log_business_rule_violation(self, error_handler):
        """Test business rule violation logging."""
        result = error_handler.log_business_rule_violation(
            rule_name="non_negative_amount",
            message="Transaction amount must be non-negative",
            execution_id="exec_001",
            record_id="REC123"
        )
        
        assert result["error_type"] == ErrorType.BUSINESS_RULE_VIOLATION.value
        assert result["context"]["rule_name"] == "non_negative_amount"
    
    def test_log_system_error(self, error_handler):
        """Test system error logging."""
        try:
            raise ConnectionError("Database connection failed")
        except ConnectionError as e:
            result = error_handler.log_system_error(
                message="Failed to connect to database",
                execution_id="exec_001",
                exception=e
            )
        
        assert result["error_type"] == ErrorType.SYSTEM_ERROR.value
        assert result["severity"] == ErrorSeverity.CRITICAL.value
        assert result["stack_trace"] is not None
    
    def test_log_security_error(self, error_handler):
        """Test security error logging."""
        result = error_handler.log_security_error(
            message="Unauthorized access attempt",
            execution_id="exec_001",
            user_id="user123"
        )
        
        assert result["error_type"] == ErrorType.SECURITY_ERROR.value
        assert result["severity"] == ErrorSeverity.CRITICAL.value
        assert result["context"]["user_id"] == "user123"


class TestRejectedRecords:
    """Test rejected record management."""
    
    def test_save_rejected_record(self, error_handler, sample_record, temp_error_zone):
        """Test saving a single rejected record."""
        execution_id = "exec_001"
        error_message = "Invalid transaction amount"
        
        file_path = error_handler.save_rejected_record(
            record=sample_record,
            error_type=ErrorType.DATA_ERROR,
            execution_id=execution_id,
            error_message=error_message
        )
        
        # Verify file was created
        assert Path(file_path).exists()
        
        # Verify file content
        with open(file_path, 'r') as f:
            data = json.load(f)
        
        assert data["execution_id"] == execution_id
        assert data["error_type"] == ErrorType.DATA_ERROR.value
        assert data["error_message"] == error_message
        assert data["record"]["transaction_id"] == "TXN001"
        assert "timestamp" in data
    
    def test_save_rejected_records_batch(self, error_handler, sample_dataframe, temp_error_zone):
        """Test saving a batch of rejected records."""
        execution_id = "exec_001"
        error_message = "Schema validation failed"
        
        file_path = error_handler.save_rejected_records_batch(
            records=sample_dataframe,
            error_type=ErrorType.DATA_ERROR,
            execution_id=execution_id,
            error_message=error_message
        )
        
        # Verify CSV file was created
        assert Path(file_path).exists()
        
        # Verify CSV content
        loaded_df = pd.read_csv(file_path)
        assert len(loaded_df) == len(sample_dataframe)
        assert list(loaded_df.columns) == list(sample_dataframe.columns)
        
        # Verify metadata file was created
        metadata_file = Path(file_path).parent / (Path(file_path).stem + "_metadata.json")
        assert metadata_file.exists()
        
        with open(metadata_file, 'r') as f:
            metadata = json.load(f)
        
        assert metadata["execution_id"] == execution_id
        assert metadata["error_type"] == ErrorType.DATA_ERROR.value
        assert metadata["record_count"] == len(sample_dataframe)
    
    def test_rejected_records_organized_by_error_type(self, error_handler, sample_record, temp_error_zone):
        """Test that rejected records are organized by error type."""
        execution_id = "exec_001"
        
        # Save records with different error types
        file_path_data = error_handler.save_rejected_record(
            record=sample_record,
            error_type=ErrorType.DATA_ERROR,
            execution_id=execution_id,
            error_message="Data error"
        )
        
        file_path_business = error_handler.save_rejected_record(
            record=sample_record,
            error_type=ErrorType.BUSINESS_RULE_VIOLATION,
            execution_id=execution_id,
            error_message="Business rule violation"
        )
        
        # Verify files are in different directories
        assert ErrorType.DATA_ERROR.value in file_path_data
        assert ErrorType.BUSINESS_RULE_VIOLATION.value in file_path_business
        assert file_path_data != file_path_business


class TestErrorSummary:
    """Test error summary and reporting."""
    
    def test_get_error_summary_empty(self, error_handler):
        """Test error summary for execution with no errors."""
        summary = error_handler.get_error_summary("exec_999")
        
        assert summary["execution_id"] == "exec_999"
        assert summary["total_errors"] == 0
        assert all(count == 0 for count in summary["by_type"].values())
        assert all(count == 0 for count in summary["by_severity"].values())
    
    def test_get_error_summary_with_errors(self, error_handler):
        """Test error summary for execution with multiple errors."""
        execution_id = "exec_001"
        
        # Log multiple errors
        error_handler.log_data_error(
            message="Error 1",
            execution_id=execution_id,
            severity=ErrorSeverity.WARNING
        )
        error_handler.log_data_error(
            message="Error 2",
            execution_id=execution_id,
            severity=ErrorSeverity.ERROR
        )
        error_handler.log_business_rule_violation(
            rule_name="test_rule",
            message="Error 3",
            execution_id=execution_id,
            severity=ErrorSeverity.ERROR
        )
        
        summary = error_handler.get_error_summary(execution_id)
        
        assert summary["execution_id"] == execution_id
        assert summary["total_errors"] == 3
        assert summary["by_type"][ErrorType.DATA_ERROR.value] == 2
        assert summary["by_type"][ErrorType.BUSINESS_RULE_VIOLATION.value] == 1
        assert summary["by_severity"][ErrorSeverity.WARNING.value] == 1
        assert summary["by_severity"][ErrorSeverity.ERROR.value] == 2
        assert len(summary["errors"]) == 3


class TestErrorZoneManagement:
    """Test error zone cleanup and management."""
    
    def test_clear_error_zone_specific_execution(self, error_handler, sample_record, temp_error_zone):
        """Test clearing error zone for specific execution."""
        execution_id_1 = "exec_001"
        execution_id_2 = "exec_002"
        
        # Save records for two different executions
        file_path_1 = error_handler.save_rejected_record(
            record=sample_record,
            error_type=ErrorType.DATA_ERROR,
            execution_id=execution_id_1,
            error_message="Error 1"
        )
        
        file_path_2 = error_handler.save_rejected_record(
            record=sample_record,
            error_type=ErrorType.DATA_ERROR,
            execution_id=execution_id_2,
            error_message="Error 2"
        )
        
        # Clear only execution_id_1
        error_handler.clear_error_zone(execution_id=execution_id_1)
        
        # Verify execution_id_1 files are deleted
        assert not Path(file_path_1).exists()
        
        # Verify execution_id_2 files still exist
        assert Path(file_path_2).exists()
    
    def test_clear_error_zone_all(self, error_handler, sample_record, temp_error_zone):
        """Test clearing entire error zone."""
        execution_id = "exec_001"
        
        # Save some records
        file_path = error_handler.save_rejected_record(
            record=sample_record,
            error_type=ErrorType.DATA_ERROR,
            execution_id=execution_id,
            error_message="Error"
        )
        
        # Clear entire error zone
        error_handler.clear_error_zone()
        
        # Verify files are deleted
        assert not Path(file_path).exists()
        
        # Verify error zone directory still exists
        assert Path(temp_error_zone).exists()


class TestErrorLogPersistence:
    """Test error log file persistence."""
    
    def test_error_log_file_created(self, error_handler, temp_error_zone):
        """Test that error log file is created."""
        log_file = Path(temp_error_zone) / "error_log.json"
        
        # Log an error
        error_handler.log_data_error(
            message="Test error",
            execution_id="exec_001"
        )
        
        # Verify log file exists
        assert log_file.exists()
    
    def test_error_log_format(self, error_handler, temp_error_zone):
        """Test that error log entries are in JSON format."""
        execution_id = "exec_001"
        message = "Test error message"
        
        error_handler.log_data_error(
            message=message,
            execution_id=execution_id
        )
        
        log_file = Path(temp_error_zone) / "error_log.json"
        
        # Read and parse log file
        with open(log_file, 'r') as f:
            lines = f.readlines()
        
        assert len(lines) > 0
        
        # Parse first line as JSON
        entry = json.loads(lines[0])
        assert entry["execution_id"] == execution_id
        assert entry["message"] == message
        assert "timestamp" in entry
