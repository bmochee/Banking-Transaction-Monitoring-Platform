"""Structured Logging Configuration - Centralized logging setup for the platform.

This module provides structured logging configuration with JSON formatting,
log rotation, retention policies, and multiple log levels for different components.

Requirements: 12.1, 12.2, 12.3
"""

import json
import logging
import logging.handlers
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Optional


class JSONFormatter(logging.Formatter):
    """Custom formatter that outputs logs as JSON for easy parsing."""
    
    def format(self, record: logging.LogRecord) -> str:
        """Format log record as JSON.
        
        Args:
            record: Log record to format
            
        Returns:
            str: JSON-formatted log entry
        """
        log_entry = {
            "timestamp": datetime.utcfromtimestamp(record.created).isoformat() + "Z",
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "module": record.module,
            "function": record.funcName,
            "line": record.lineno
        }
        
        # Add exception info if present
        if record.exc_info:
            log_entry["exception"] = self.formatException(record.exc_info)
        
        # Add extra fields if present
        if hasattr(record, "execution_id"):
            log_entry["execution_id"] = record.execution_id
        if hasattr(record, "user_id"):
            log_entry["user_id"] = record.user_id
        if hasattr(record, "context"):
            log_entry["context"] = record.context
        
        return json.dumps(log_entry)


class StructuredLogger:
    """Centralized logging configuration with structured output.
    
    Provides consistent logging setup across all platform components with:
    - JSON formatting for easy parsing
    - Log rotation to manage disk space
    - Retention policies for compliance
    - Multiple log levels (DEBUG, INFO, WARNING, ERROR, CRITICAL)
    - Separate log files for different components
    
    Attributes:
        log_dir: Directory for log files
        retention_days: Number of days to retain logs
        max_bytes: Maximum size of each log file before rotation
        backup_count: Number of backup log files to keep
    """
    
    def __init__(
        self,
        log_dir: str = "logs",
        retention_days: int = 90,
        max_bytes: int = 10 * 1024 * 1024,  # 10 MB
        backup_count: int = 10
    ):
        """Initialize structured logger configuration.
        
        Args:
            log_dir: Directory for log files
            retention_days: Number of days to retain logs (default: 90)
            max_bytes: Maximum size of each log file before rotation (default: 10MB)
            backup_count: Number of backup log files to keep (default: 10)
        """
        self.log_dir = Path(log_dir)
        self.retention_days = retention_days
        self.max_bytes = max_bytes
        self.backup_count = backup_count
        
        # Create log directory if it doesn't exist
        self.log_dir.mkdir(parents=True, exist_ok=True)
        
        # Configure root logger
        self._configure_root_logger()
    
    def _configure_root_logger(self):
        """Configure the root logger with console and file handlers."""
        root_logger = logging.getLogger()
        root_logger.setLevel(logging.DEBUG)
        
        # Remove existing handlers to avoid duplicates
        root_logger.handlers.clear()
        
        # Console handler with INFO level
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setLevel(logging.INFO)
        console_formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        )
        console_handler.setFormatter(console_formatter)
        root_logger.addHandler(console_handler)
        
        # File handler with JSON formatting and rotation
        log_file = self.log_dir / "platform.log"
        file_handler = logging.handlers.RotatingFileHandler(
            log_file,
            maxBytes=self.max_bytes,
            backupCount=self.backup_count
        )
        file_handler.setLevel(logging.DEBUG)
        file_handler.setFormatter(JSONFormatter())
        root_logger.addHandler(file_handler)
    
    def get_logger(
        self,
        name: str,
        level: int = logging.INFO,
        log_file: Optional[str] = None
    ) -> logging.Logger:
        """Get a logger instance with optional dedicated log file.
        
        Args:
            name: Logger name (typically __name__ of the module)
            level: Logging level (default: INFO)
            log_file: Optional dedicated log file name (without path)
            
        Returns:
            logging.Logger: Configured logger instance
        """
        logger = logging.getLogger(name)
        logger.setLevel(level)
        
        # Add dedicated file handler if specified
        if log_file:
            file_path = self.log_dir / log_file
            file_handler = logging.handlers.RotatingFileHandler(
                file_path,
                maxBytes=self.max_bytes,
                backupCount=self.backup_count
            )
            file_handler.setLevel(level)
            file_handler.setFormatter(JSONFormatter())
            logger.addHandler(file_handler)
        
        return logger
    
    def log_with_context(
        self,
        logger: logging.Logger,
        level: int,
        message: str,
        execution_id: Optional[str] = None,
        user_id: Optional[str] = None,
        context: Optional[Dict[str, Any]] = None
    ):
        """Log a message with additional context fields.
        
        Args:
            logger: Logger instance to use
            level: Log level (logging.DEBUG, INFO, WARNING, ERROR, CRITICAL)
            message: Log message
            execution_id: ETL execution identifier (optional)
            user_id: User identifier (optional)
            context: Additional context as key-value pairs (optional)
        """
        extra = {}
        if execution_id:
            extra["execution_id"] = execution_id
        if user_id:
            extra["user_id"] = user_id
        if context:
            extra["context"] = context
        
        logger.log(level, message, extra=extra)
    
    def cleanup_old_logs(self):
        """Remove log files older than retention period.
        
        Implements log retention policy by deleting files older than
        the configured retention_days threshold.
        """
        from datetime import timedelta
        
        cutoff_time = datetime.now() - timedelta(days=self.retention_days)
        
        for log_file in self.log_dir.glob("*.log*"):
            if log_file.is_file():
                file_mtime = datetime.fromtimestamp(log_file.stat().st_mtime)
                if file_mtime < cutoff_time:
                    try:
                        log_file.unlink()
                        print(f"Deleted old log file: {log_file}")
                    except Exception as e:
                        print(f"Failed to delete log file {log_file}: {e}")


# Global logger instance
_structured_logger: Optional[StructuredLogger] = None


def get_structured_logger(
    log_dir: str = "logs",
    retention_days: int = 90,
    max_bytes: int = 10 * 1024 * 1024,
    backup_count: int = 10
) -> StructuredLogger:
    """Get or create the global structured logger instance.
    
    Args:
        log_dir: Directory for log files
        retention_days: Number of days to retain logs
        max_bytes: Maximum size of each log file before rotation
        backup_count: Number of backup log files to keep
        
    Returns:
        StructuredLogger: Global structured logger instance
    """
    global _structured_logger
    
    if _structured_logger is None:
        _structured_logger = StructuredLogger(
            log_dir=log_dir,
            retention_days=retention_days,
            max_bytes=max_bytes,
            backup_count=backup_count
        )
    
    return _structured_logger


def get_component_logger(
    component_name: str,
    level: int = logging.INFO,
    dedicated_file: bool = False
) -> logging.Logger:
    """Get a logger for a specific platform component.
    
    Convenience function to get a properly configured logger for
    different platform components (ETL, API, ML, etc.).
    
    Args:
        component_name: Name of the component (e.g., "etl", "api", "ml")
        level: Logging level (default: INFO)
        dedicated_file: Whether to create a dedicated log file (default: False)
        
    Returns:
        logging.Logger: Configured logger instance
    """
    structured_logger = get_structured_logger()
    
    log_file = None
    if dedicated_file:
        log_file = f"{component_name}.log"
    
    return structured_logger.get_logger(
        name=f"banking_platform.{component_name}",
        level=level,
        log_file=log_file
    )


# Convenience functions for common logging patterns
def log_etl_event(
    message: str,
    execution_id: str,
    level: int = logging.INFO,
    context: Optional[Dict[str, Any]] = None
):
    """Log an ETL pipeline event with execution context.
    
    Args:
        message: Log message
        execution_id: ETL execution identifier
        level: Log level (default: INFO)
        context: Additional context (optional)
    """
    logger = get_component_logger("etl")
    structured_logger = get_structured_logger()
    structured_logger.log_with_context(
        logger=logger,
        level=level,
        message=message,
        execution_id=execution_id,
        context=context
    )


def log_api_event(
    message: str,
    user_id: Optional[str] = None,
    level: int = logging.INFO,
    context: Optional[Dict[str, Any]] = None
):
    """Log an API event with user context.
    
    Args:
        message: Log message
        user_id: User identifier (optional)
        level: Log level (default: INFO)
        context: Additional context (optional)
    """
    logger = get_component_logger("api")
    structured_logger = get_structured_logger()
    structured_logger.log_with_context(
        logger=logger,
        level=level,
        message=message,
        user_id=user_id,
        context=context
    )


def log_ml_event(
    message: str,
    level: int = logging.INFO,
    context: Optional[Dict[str, Any]] = None
):
    """Log a machine learning event.
    
    Args:
        message: Log message
        level: Log level (default: INFO)
        context: Additional context (optional)
    """
    logger = get_component_logger("ml")
    structured_logger = get_structured_logger()
    structured_logger.log_with_context(
        logger=logger,
        level=level,
        message=message,
        context=context
    )


def log_security_event(
    message: str,
    user_id: Optional[str] = None,
    level: int = logging.WARNING,
    context: Optional[Dict[str, Any]] = None
):
    """Log a security event with user context.
    
    Args:
        message: Log message
        user_id: User identifier (optional)
        level: Log level (default: WARNING)
        context: Additional context (optional)
    """
    logger = get_component_logger("security")
    structured_logger = get_structured_logger()
    structured_logger.log_with_context(
        logger=logger,
        level=level,
        message=message,
        user_id=user_id,
        context=context
    )
