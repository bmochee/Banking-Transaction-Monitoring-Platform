"""Error Handler Component - Structured error logging and handling.

This module implements comprehensive error handling for the ETL pipeline,
including error categorization, structured logging, and rejected record management.

Requirements: 3.5, 12.2, 12.3
"""

import json
import logging
import traceback
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any, Dict, Optional
import pandas as pd


class ErrorType(Enum):
    """Error type categories for classification."""
    DATA_ERROR = "data_error"
    BUSINESS_RULE_VIOLATION = "business_rule_violation"
    SYSTEM_ERROR = "system_error"
    SECURITY_ERROR = "security_error"


class ErrorSeverity(Enum):
    """Error severity levels."""
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"


class ErrorHandler:
    """Handles error logging and rejected record management.
    
    The ErrorHandler provides structured error logging with categorization,
    severity levels, and full context tracking. It also manages an error zone
    for storing rejected records for later analysis.
    
    Attributes:
        error_zone_path: Path to error zone directory
        logger: Python logger instance for error logging
    """
    
    def __init__(self, error_zone_path: str = "data/error", log_level: int = logging.INFO):
        """Initialize ErrorHandler with error zone path and logging configuration.
        
        Args:
            error_zone_path: Path to error zone directory for rejected records
            log_level: Logging level (default: logging.INFO)
        """
        self.error_zone_path = Path(error_zone_path)
        self._ensure_error_zone_exists()
        
        # Configure logger
        self.logger = logging.getLogger(__name__)
        self.logger.setLevel(log_level)
        
        # Add file handler if not already present
        if not self.logger.handlers:
            log_file = self.error_zone_path / "error_log.json"
            handler = logging.FileHandler(log_file)
            handler.setLevel(log_level)
            formatter = logging.Formatter('%(message)s')
            handler.setFormatter(formatter)
            self.logger.addHandler(handler)
    
    def _ensure_error_zone_exists(self):
        """Create error zone directory structure if it doesn't exist."""
        self.error_zone_path.mkdir(parents=True, exist_ok=True)
        
        # Create subdirectories for each error type
        for error_type in ErrorType:
            (self.error_zone_path / error_type.value).mkdir(exist_ok=True)
    
    def log_error(
        self,
        error_type: ErrorType,
        message: str,
        execution_id: str,
        record_id: Optional[str] = None,
        severity: ErrorSeverity = ErrorSeverity.ERROR,
        exception: Optional[Exception] = None,
        context: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """Log an error with full context and structured format.
        
        Creates a structured error log entry with timestamp, execution ID,
        record identifier, error type, severity, message, and optional
        stack trace and context information.
        
        Args:
            error_type: Category of error (data, business rule, system, security)
            message: Human-readable error message
            execution_id: Unique identifier for the ETL execution
            record_id: Identifier for the specific record that caused the error (optional)
            severity: Error severity level (warning, error, critical)
            exception: Python exception object for stack trace extraction (optional)
            context: Additional context information as key-value pairs (optional)
        
        Returns:
            Dict[str, Any]: The structured error log entry
        """
        # Build structured error log entry
        error_entry = {
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "execution_id": execution_id,
            "error_type": error_type.value,
            "severity": severity.value,
            "message": message,
            "record_id": record_id,
            "stack_trace": None,
            "context": context or {}
        }
        
        # Add stack trace if exception provided
        if exception:
            error_entry["stack_trace"] = traceback.format_exception(
                type(exception),
                exception,
                exception.__traceback__
            )
        
        # Log the error as JSON
        self.logger.error(json.dumps(error_entry))
        
        return error_entry

    
    def log_data_error(
        self,
        message: str,
        execution_id: str,
        record_id: Optional[str] = None,
        severity: ErrorSeverity = ErrorSeverity.ERROR,
        context: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """Log a data error (schema violations, null values, duplicates, invalid formats).
        
        Args:
            message: Error message
            execution_id: ETL execution identifier
            record_id: Record identifier (optional)
            severity: Error severity level
            context: Additional context (optional)
        
        Returns:
            Dict[str, Any]: The structured error log entry
        """
        return self.log_error(
            error_type=ErrorType.DATA_ERROR,
            message=message,
            execution_id=execution_id,
            record_id=record_id,
            severity=severity,
            context=context
        )
    
    def log_business_rule_violation(
        self,
        rule_name: str,
        message: str,
        execution_id: str,
        record_id: Optional[str] = None,
        severity: ErrorSeverity = ErrorSeverity.ERROR,
        context: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """Log a business rule violation.
        
        Args:
            rule_name: Name of the violated business rule
            message: Violation message
            execution_id: ETL execution identifier
            record_id: Record identifier (optional)
            severity: Error severity level
            context: Additional context (optional)
        
        Returns:
            Dict[str, Any]: The structured error log entry
        """
        violation_context = context or {}
        violation_context["rule_name"] = rule_name
        
        return self.log_error(
            error_type=ErrorType.BUSINESS_RULE_VIOLATION,
            message=message,
            execution_id=execution_id,
            record_id=record_id,
            severity=severity,
            context=violation_context
        )
    
    def log_system_error(
        self,
        message: str,
        execution_id: str,
        exception: Optional[Exception] = None,
        severity: ErrorSeverity = ErrorSeverity.CRITICAL,
        context: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """Log a system error (database failures, I/O errors, network timeouts).
        
        Args:
            message: Error message
            execution_id: ETL execution identifier
            exception: Python exception object (optional)
            severity: Error severity level
            context: Additional context (optional)
        
        Returns:
            Dict[str, Any]: The structured error log entry
        """
        return self.log_error(
            error_type=ErrorType.SYSTEM_ERROR,
            message=message,
            execution_id=execution_id,
            severity=severity,
            exception=exception,
            context=context
        )
    
    def log_security_error(
        self,
        message: str,
        execution_id: str,
        user_id: Optional[str] = None,
        severity: ErrorSeverity = ErrorSeverity.CRITICAL,
        context: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """Log a security error (unauthorized access, authentication failures).
        
        Args:
            message: Error message
            execution_id: ETL execution identifier
            user_id: User identifier involved in security event (optional)
            severity: Error severity level
            context: Additional context (optional)
        
        Returns:
            Dict[str, Any]: The structured error log entry
        """
        security_context = context or {}
        if user_id:
            security_context["user_id"] = user_id
        
        return self.log_error(
            error_type=ErrorType.SECURITY_ERROR,
            message=message,
            execution_id=execution_id,
            severity=severity,
            context=security_context
        )
    
    def save_rejected_record(
        self,
        record: pd.Series,
        error_type: ErrorType,
        execution_id: str,
        error_message: str
    ) -> str:
        """Save a rejected record to the error zone.
        
        Stores rejected records in the error zone directory, organized by
        error type and execution ID for later analysis and reprocessing.
        
        Args:
            record: Pandas Series representing the rejected record
            error_type: Category of error that caused rejection
            execution_id: ETL execution identifier
            error_message: Description of why the record was rejected
        
        Returns:
            str: Path to the saved rejected record file
        """
        # Create subdirectory for this execution
        error_type_dir = self.error_zone_path / error_type.value
        execution_dir = error_type_dir / execution_id
        execution_dir.mkdir(parents=True, exist_ok=True)
        
        # Generate filename with timestamp
        timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S_%f")
        filename = f"rejected_record_{timestamp}.json"
        file_path = execution_dir / filename
        
        # Prepare record data with error metadata
        record_data = {
            "record": record.to_dict(),
            "error_type": error_type.value,
            "error_message": error_message,
            "execution_id": execution_id,
            "timestamp": datetime.utcnow().isoformat() + "Z"
        }
        
        # Save to JSON file
        with open(file_path, 'w') as f:
            json.dump(record_data, f, indent=2, default=str)
        
        return str(file_path)
    
    def save_rejected_records_batch(
        self,
        records: pd.DataFrame,
        error_type: ErrorType,
        execution_id: str,
        error_message: str
    ) -> str:
        """Save a batch of rejected records to the error zone.
        
        Stores multiple rejected records in a single CSV file in the error zone,
        organized by error type and execution ID.
        
        Args:
            records: DataFrame containing rejected records
            error_type: Category of error that caused rejection
            execution_id: ETL execution identifier
            error_message: Description of why the records were rejected
        
        Returns:
            str: Path to the saved rejected records file
        """
        # Create subdirectory for this execution
        error_type_dir = self.error_zone_path / error_type.value
        execution_dir = error_type_dir / execution_id
        execution_dir.mkdir(parents=True, exist_ok=True)
        
        # Generate filename with timestamp
        timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
        filename = f"rejected_records_{timestamp}.csv"
        file_path = execution_dir / filename
        
        # Save records to CSV
        records.to_csv(file_path, index=False)
        
        # Save metadata file
        metadata = {
            "error_type": error_type.value,
            "error_message": error_message,
            "execution_id": execution_id,
            "record_count": len(records),
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "data_file": filename
        }
        
        metadata_file = execution_dir / f"rejected_records_{timestamp}_metadata.json"
        with open(metadata_file, 'w') as f:
            json.dump(metadata, f, indent=2)
        
        return str(file_path)
    
    def get_error_summary(self, execution_id: str) -> Dict[str, Any]:
        """Get summary of errors for a specific execution.
        
        Analyzes the error log to provide statistics on errors that occurred
        during a specific ETL execution.
        
        Args:
            execution_id: ETL execution identifier
        
        Returns:
            Dict[str, Any]: Error summary with counts by type and severity
        """
        summary = {
            "execution_id": execution_id,
            "total_errors": 0,
            "by_type": {et.value: 0 for et in ErrorType},
            "by_severity": {es.value: 0 for es in ErrorSeverity},
            "errors": []
        }
        
        # Read error log file
        log_file = self.error_zone_path / "error_log.json"
        if not log_file.exists():
            return summary
        
        # Parse log entries for this execution
        with open(log_file, 'r') as f:
            for line in f:
                try:
                    entry = json.loads(line.strip())
                    if entry.get("execution_id") == execution_id:
                        summary["total_errors"] += 1
                        summary["by_type"][entry["error_type"]] += 1
                        summary["by_severity"][entry["severity"]] += 1
                        summary["errors"].append(entry)
                except json.JSONDecodeError:
                    continue
        
        return summary
    
    def clear_error_zone(self, execution_id: Optional[str] = None):
        """Clear error zone directory.
        
        Removes rejected records and optionally filters by execution ID.
        Use with caution in production environments.
        
        Args:
            execution_id: If provided, only clear errors for this execution.
                         If None, clear entire error zone.
        """
        if execution_id:
            # Clear only specific execution
            for error_type in ErrorType:
                execution_dir = self.error_zone_path / error_type.value / execution_id
                if execution_dir.exists():
                    for file in execution_dir.iterdir():
                        file.unlink()
                    execution_dir.rmdir()
        else:
            # Clear entire error zone (except log file)
            log_file = self.error_zone_path / "error_log.json"
            for item in self.error_zone_path.rglob("*"):
                if item.is_file() and item != log_file:
                    item.unlink()
            
            # Remove empty directories
            for error_type in ErrorType:
                error_type_dir = self.error_zone_path / error_type.value
                if error_type_dir.exists():
                    for execution_dir in error_type_dir.iterdir():
                        if execution_dir.is_dir() and not any(execution_dir.iterdir()):
                            execution_dir.rmdir()
