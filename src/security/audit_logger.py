"""Audit Logger Component - Logs all data access and modifications.

This module implements comprehensive audit logging for compliance and security monitoring.
Records data access events, modifications, and security violations in the audit_trail table.

Requirements: 13.5, 13.6, 14.4, 14.5
"""

from typing import Dict, Optional, List, Any
from datetime import datetime
import pandas as pd

from src.storage.data_warehouse import DataWarehouse


class AuditLogger:
    """Logs all data access and modifications for compliance.
    
    Provides high-level interface for audit logging with specific methods
    for different types of audit events: data access, modifications, and
    security violations.
    
    Attributes:
        data_warehouse: Data warehouse component for audit storage
    """
    
    def __init__(self, data_warehouse: DataWarehouse):
        """Initialize Audit Logger.
        
        Args:
            data_warehouse: Data warehouse component
        """
        self.data_warehouse = data_warehouse
    
    def log_access(
        self,
        user: str,
        resource: str,
        action: str,
        timestamp: Optional[datetime] = None,
        resource_id: Optional[str] = None,
        ip_address: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None
    ) -> int:
        """Log data access event.
        
        Records when users or systems access sensitive data for compliance
        and security monitoring.
        
        Args:
            user: User or system identifier performing the access
            resource: Resource type being accessed (e.g., 'dim_customer', 'fact_transactions')
            action: Action performed (e.g., 'read', 'query', 'export')
            timestamp: Event timestamp (optional, defaults to current time)
            resource_id: Specific resource identifier (e.g., customer_id, transaction_id)
            ip_address: IP address of the user (optional)
            details: Additional context as dictionary (optional)
            
        Returns:
            int: Audit record ID
            
        Raises:
            ValueError: If required parameters are empty
            SQLAlchemyError: If database operation fails
            
        Example:
            >>> logger.log_access(
            ...     user='analyst@bank.com',
            ...     resource='dim_customer',
            ...     action='read',
            ...     resource_id='CUST-12345',
            ...     details={'query': 'SELECT * FROM dim_customer WHERE customer_id = ?'}
            ... )
        """
        if not user:
            raise ValueError("user cannot be empty")
        if not resource:
            raise ValueError("resource cannot be empty")
        if not action:
            raise ValueError("action cannot be empty")
        
        # Add timestamp to details if provided
        if timestamp and details is None:
            details = {}
        if timestamp:
            details['event_timestamp'] = timestamp.isoformat()
        
        return self.data_warehouse.log_audit_event(
            user_id=user,
            resource_type=resource,
            action=action,
            resource_id=resource_id,
            ip_address=ip_address,
            details=details
        )
    
    def log_modification(
        self,
        user: str,
        table: str,
        operation: str,
        affected_rows: int,
        execution_id: str,
        resource_id: Optional[str] = None,
        ip_address: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None
    ) -> int:
        """Log data modification event.
        
        Records data modification operations (insert, update, delete) with
        affected row counts for audit trail and compliance.
        
        Args:
            user: User or system identifier performing the modification
            table: Table name being modified (e.g., 'fact_transactions', 'dim_customer')
            operation: Operation type ('insert', 'update', 'delete', 'truncate')
            affected_rows: Number of rows affected by the operation
            execution_id: ETL execution identifier for traceability
            resource_id: Specific resource identifier (optional)
            ip_address: IP address of the user (optional)
            details: Additional context as dictionary (optional)
            
        Returns:
            int: Audit record ID
            
        Raises:
            ValueError: If required parameters are empty or invalid
            SQLAlchemyError: If database operation fails
            
        Example:
            >>> logger.log_modification(
            ...     user='etl_pipeline',
            ...     table='fact_transactions',
            ...     operation='insert',
            ...     affected_rows=1523,
            ...     execution_id='etl_20240115_103045',
            ...     details={'source_file': 'transactions_20240115.csv'}
            ... )
        """
        if not user:
            raise ValueError("user cannot be empty")
        if not table:
            raise ValueError("table cannot be empty")
        if not operation:
            raise ValueError("operation cannot be empty")
        if affected_rows < 0:
            raise ValueError("affected_rows cannot be negative")
        if not execution_id:
            raise ValueError("execution_id cannot be empty")
        
        # Validate operation type
        valid_operations = ['insert', 'update', 'delete', 'truncate', 'merge', 'upsert']
        if operation.lower() not in valid_operations:
            raise ValueError(f"Invalid operation: {operation}. Must be one of {valid_operations}")
        
        # Build details dictionary
        if details is None:
            details = {}
        details['affected_rows'] = affected_rows
        details['execution_id'] = execution_id
        details['operation'] = operation
        
        return self.data_warehouse.log_audit_event(
            user_id=user,
            resource_type=table,
            action=f'modify_{operation}',
            resource_id=resource_id,
            ip_address=ip_address,
            details=details
        )
    
    def log_security_event(
        self,
        user: str,
        event_type: str,
        details: Dict[str, Any],
        resource: Optional[str] = None,
        resource_id: Optional[str] = None,
        ip_address: Optional[str] = None
    ) -> int:
        """Log security-related event.
        
        Records security violations, unauthorized access attempts, authentication
        failures, and other security-relevant events.
        
        Args:
            user: User or system identifier involved in the event
            event_type: Type of security event (e.g., 'unauthorized_access', 
                       'authentication_failure', 'permission_denied', 'encryption_error')
            details: Event details as dictionary (required for security events)
            resource: Resource type involved (optional)
            resource_id: Specific resource identifier (optional)
            ip_address: IP address of the user (optional)
            
        Returns:
            int: Audit record ID
            
        Raises:
            ValueError: If required parameters are empty
            SQLAlchemyError: If database operation fails
            
        Example:
            >>> logger.log_security_event(
            ...     user='analyst@bank.com',
            ...     event_type='unauthorized_access',
            ...     resource='dim_customer',
            ...     resource_id='CUST-12345',
            ...     details={
            ...         'reason': 'User lacks required role: data_analyst',
            ...         'attempted_action': 'read',
            ...         'severity': 'high'
            ...     }
            ... )
        """
        if not user:
            raise ValueError("user cannot be empty")
        if not event_type:
            raise ValueError("event_type cannot be empty")
        if not details:
            raise ValueError("details cannot be empty for security events")
        
        # Add event type to details
        details['event_type'] = event_type
        details['security_event'] = True
        
        # Use resource if provided, otherwise use 'security' as resource type
        resource_type = resource if resource else 'security'
        
        return self.data_warehouse.log_audit_event(
            user_id=user,
            resource_type=resource_type,
            action=f'security_{event_type}',
            resource_id=resource_id,
            ip_address=ip_address,
            details=details
        )
    
    def query_audit_trail(
        self,
        filters: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """Query audit trail with filters.
        
        Retrieves audit records based on filter criteria for compliance
        reporting and security analysis.
        
        Args:
            filters: Dictionary of filter criteria (optional):
                - user_id: Filter by user identifier
                - resource_type: Filter by resource type
                - action: Filter by action
                - start_time: Filter by start timestamp (datetime)
                - end_time: Filter by end timestamp (datetime)
                - limit: Maximum number of records (default: 100)
                
        Returns:
            List of audit records as dictionaries containing:
                - audit_id: Unique audit record ID
                - user_id: User identifier
                - resource_type: Resource type
                - resource_id: Resource identifier
                - action: Action performed
                - timestamp: Event timestamp
                - ip_address: IP address
                - details: Additional details as dictionary
                
        Raises:
            SQLAlchemyError: If database query fails
            
        Example:
            >>> records = logger.query_audit_trail({
            ...     'user_id': 'analyst@bank.com',
            ...     'resource_type': 'dim_customer',
            ...     'start_time': datetime(2024, 1, 1),
            ...     'limit': 50
            ... })
        """
        if filters is None:
            filters = {}
        
        # Extract filter parameters
        user_id = filters.get('user_id')
        resource_type = filters.get('resource_type')
        action = filters.get('action')
        start_time = filters.get('start_time')
        end_time = filters.get('end_time')
        limit = filters.get('limit', 100)
        
        # Query using data warehouse method
        df = self.data_warehouse.query_audit_trail(
            user_id=user_id,
            resource_type=resource_type,
            action=action,
            start_time=start_time,
            end_time=end_time,
            limit=limit
        )
        
        # Convert DataFrame to list of dictionaries
        if df.empty:
            return []
        
        # Parse JSON details column
        records = df.to_dict('records')
        for record in records:
            if record.get('details'):
                import json
                try:
                    record['details'] = json.loads(record['details'])
                except (json.JSONDecodeError, TypeError):
                    # Keep as string if parsing fails
                    pass
        
        return records
