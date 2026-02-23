"""Unit tests for AuditLogger component.

Tests audit logging functionality including data access logging,
modification logging, security event logging, and audit trail queries.
"""

import pytest
from datetime import datetime, timedelta
from unittest.mock import Mock, MagicMock
import pandas as pd

from src.security.audit_logger import AuditLogger


@pytest.fixture
def mock_data_warehouse():
    """Mock DataWarehouse for testing."""
    mock_dw = Mock()
    mock_dw.log_audit_event = Mock(return_value=1)
    mock_dw.query_audit_trail = Mock(return_value=pd.DataFrame())
    return mock_dw


@pytest.fixture
def audit_logger(mock_data_warehouse):
    """AuditLogger instance with mocked DataWarehouse."""
    return AuditLogger(mock_data_warehouse)


class TestLogAccess:
    """Tests for log_access functionality."""
    
    def test_log_access_basic(self, audit_logger, mock_data_warehouse):
        """Test logging a basic data access event."""
        audit_id = audit_logger.log_access(
            user='analyst@bank.com',
            resource='dim_customer',
            action='read'
        )
        
        assert audit_id == 1
        mock_data_warehouse.log_audit_event.assert_called_once()
        call_args = mock_data_warehouse.log_audit_event.call_args
        assert call_args.kwargs['user_id'] == 'analyst@bank.com'
        assert call_args.kwargs['resource_type'] == 'dim_customer'
        assert call_args.kwargs['action'] == 'read'
    
    def test_log_access_with_resource_id(self, audit_logger, mock_data_warehouse):
        """Test logging access with specific resource identifier."""
        audit_logger.log_access(
            user='analyst@bank.com',
            resource='dim_customer',
            action='read',
            resource_id='CUST-12345'
        )
        
        call_args = mock_data_warehouse.log_audit_event.call_args
        assert call_args.kwargs['resource_id'] == 'CUST-12345'
    
    def test_log_access_with_ip_address(self, audit_logger, mock_data_warehouse):
        """Test logging access with IP address."""
        audit_logger.log_access(
            user='analyst@bank.com',
            resource='dim_customer',
            action='read',
            ip_address='192.168.1.100'
        )
        
        call_args = mock_data_warehouse.log_audit_event.call_args
        assert call_args.kwargs['ip_address'] == '192.168.1.100'
    
    def test_log_access_with_details(self, audit_logger, mock_data_warehouse):
        """Test logging access with additional details."""
        details = {'query': 'SELECT * FROM dim_customer WHERE customer_id = ?'}
        
        audit_logger.log_access(
            user='analyst@bank.com',
            resource='dim_customer',
            action='read',
            details=details
        )
        
        call_args = mock_data_warehouse.log_audit_event.call_args
        assert call_args.kwargs['details'] == details
    
    def test_log_access_with_timestamp(self, audit_logger, mock_data_warehouse):
        """Test logging access with custom timestamp."""
        timestamp = datetime(2024, 1, 15, 10, 30, 45)
        
        audit_logger.log_access(
            user='analyst@bank.com',
            resource='dim_customer',
            action='read',
            timestamp=timestamp
        )
        
        call_args = mock_data_warehouse.log_audit_event.call_args
        details = call_args.kwargs['details']
        assert 'event_timestamp' in details
        assert details['event_timestamp'] == timestamp.isoformat()
    
    def test_log_access_empty_user_raises_error(self, audit_logger):
        """Test that empty user raises ValueError."""
        with pytest.raises(ValueError, match="user cannot be empty"):
            audit_logger.log_access(
                user='',
                resource='dim_customer',
                action='read'
            )
    
    def test_log_access_empty_resource_raises_error(self, audit_logger):
        """Test that empty resource raises ValueError."""
        with pytest.raises(ValueError, match="resource cannot be empty"):
            audit_logger.log_access(
                user='analyst@bank.com',
                resource='',
                action='read'
            )
    
    def test_log_access_empty_action_raises_error(self, audit_logger):
        """Test that empty action raises ValueError."""
        with pytest.raises(ValueError, match="action cannot be empty"):
            audit_logger.log_access(
                user='analyst@bank.com',
                resource='dim_customer',
                action=''
            )


class TestLogModification:
    """Tests for log_modification functionality."""
    
    def test_log_modification_basic(self, audit_logger, mock_data_warehouse):
        """Test logging a basic data modification event."""
        audit_id = audit_logger.log_modification(
            user='etl_pipeline',
            table='fact_transactions',
            operation='insert',
            affected_rows=1523,
            execution_id='etl_20240115_103045'
        )
        
        assert audit_id == 1
        mock_data_warehouse.log_audit_event.assert_called_once()
        call_args = mock_data_warehouse.log_audit_event.call_args
        assert call_args.kwargs['user_id'] == 'etl_pipeline'
        assert call_args.kwargs['resource_type'] == 'fact_transactions'
        assert call_args.kwargs['action'] == 'modify_insert'
    
    def test_log_modification_with_details(self, audit_logger, mock_data_warehouse):
        """Test logging modification with additional details."""
        audit_logger.log_modification(
            user='etl_pipeline',
            table='fact_transactions',
            operation='insert',
            affected_rows=1523,
            execution_id='etl_20240115_103045',
            details={'source_file': 'transactions_20240115.csv'}
        )
        
        call_args = mock_data_warehouse.log_audit_event.call_args
        details = call_args.kwargs['details']
        assert details['affected_rows'] == 1523
        assert details['execution_id'] == 'etl_20240115_103045'
        assert details['operation'] == 'insert'
        assert details['source_file'] == 'transactions_20240115.csv'
    
    def test_log_modification_update_operation(self, audit_logger, mock_data_warehouse):
        """Test logging an update operation."""
        audit_logger.log_modification(
            user='etl_pipeline',
            table='dim_customer',
            operation='update',
            affected_rows=5,
            execution_id='etl_20240115_103045'
        )
        
        call_args = mock_data_warehouse.log_audit_event.call_args
        assert call_args.kwargs['action'] == 'modify_update'
    
    def test_log_modification_delete_operation(self, audit_logger, mock_data_warehouse):
        """Test logging a delete operation."""
        audit_logger.log_modification(
            user='admin',
            table='fact_transactions',
            operation='delete',
            affected_rows=10,
            execution_id='manual_cleanup_001'
        )
        
        call_args = mock_data_warehouse.log_audit_event.call_args
        assert call_args.kwargs['action'] == 'modify_delete'
    
    def test_log_modification_zero_affected_rows(self, audit_logger, mock_data_warehouse):
        """Test logging modification with zero affected rows."""
        audit_logger.log_modification(
            user='etl_pipeline',
            table='fact_transactions',
            operation='insert',
            affected_rows=0,
            execution_id='etl_20240115_103045'
        )
        
        call_args = mock_data_warehouse.log_audit_event.call_args
        details = call_args.kwargs['details']
        assert details['affected_rows'] == 0
    
    def test_log_modification_empty_user_raises_error(self, audit_logger):
        """Test that empty user raises ValueError."""
        with pytest.raises(ValueError, match="user cannot be empty"):
            audit_logger.log_modification(
                user='',
                table='fact_transactions',
                operation='insert',
                affected_rows=100,
                execution_id='etl_001'
            )
    
    def test_log_modification_empty_table_raises_error(self, audit_logger):
        """Test that empty table raises ValueError."""
        with pytest.raises(ValueError, match="table cannot be empty"):
            audit_logger.log_modification(
                user='etl_pipeline',
                table='',
                operation='insert',
                affected_rows=100,
                execution_id='etl_001'
            )
    
    def test_log_modification_empty_operation_raises_error(self, audit_logger):
        """Test that empty operation raises ValueError."""
        with pytest.raises(ValueError, match="operation cannot be empty"):
            audit_logger.log_modification(
                user='etl_pipeline',
                table='fact_transactions',
                operation='',
                affected_rows=100,
                execution_id='etl_001'
            )
    
    def test_log_modification_negative_affected_rows_raises_error(self, audit_logger):
        """Test that negative affected_rows raises ValueError."""
        with pytest.raises(ValueError, match="affected_rows cannot be negative"):
            audit_logger.log_modification(
                user='etl_pipeline',
                table='fact_transactions',
                operation='insert',
                affected_rows=-5,
                execution_id='etl_001'
            )
    
    def test_log_modification_empty_execution_id_raises_error(self, audit_logger):
        """Test that empty execution_id raises ValueError."""
        with pytest.raises(ValueError, match="execution_id cannot be empty"):
            audit_logger.log_modification(
                user='etl_pipeline',
                table='fact_transactions',
                operation='insert',
                affected_rows=100,
                execution_id=''
            )
    
    def test_log_modification_invalid_operation_raises_error(self, audit_logger):
        """Test that invalid operation raises ValueError."""
        with pytest.raises(ValueError, match="Invalid operation"):
            audit_logger.log_modification(
                user='etl_pipeline',
                table='fact_transactions',
                operation='invalid_op',
                affected_rows=100,
                execution_id='etl_001'
            )
    
    def test_log_modification_valid_operations(self, audit_logger, mock_data_warehouse):
        """Test all valid operation types."""
        valid_operations = ['insert', 'update', 'delete', 'truncate', 'merge', 'upsert']
        
        for operation in valid_operations:
            mock_data_warehouse.log_audit_event.reset_mock()
            
            audit_logger.log_modification(
                user='etl_pipeline',
                table='fact_transactions',
                operation=operation,
                affected_rows=100,
                execution_id='etl_001'
            )
            
            call_args = mock_data_warehouse.log_audit_event.call_args
            assert call_args.kwargs['action'] == f'modify_{operation}'


class TestLogSecurityEvent:
    """Tests for log_security_event functionality."""
    
    def test_log_security_event_basic(self, audit_logger, mock_data_warehouse):
        """Test logging a basic security event."""
        audit_id = audit_logger.log_security_event(
            user='analyst@bank.com',
            event_type='unauthorized_access',
            details={'reason': 'User lacks required role'}
        )
        
        assert audit_id == 1
        mock_data_warehouse.log_audit_event.assert_called_once()
        call_args = mock_data_warehouse.log_audit_event.call_args
        assert call_args.kwargs['user_id'] == 'analyst@bank.com'
        assert call_args.kwargs['action'] == 'security_unauthorized_access'
    
    def test_log_security_event_with_resource(self, audit_logger, mock_data_warehouse):
        """Test logging security event with resource information."""
        audit_logger.log_security_event(
            user='analyst@bank.com',
            event_type='unauthorized_access',
            resource='dim_customer',
            resource_id='CUST-12345',
            details={'reason': 'User lacks required role'}
        )
        
        call_args = mock_data_warehouse.log_audit_event.call_args
        assert call_args.kwargs['resource_type'] == 'dim_customer'
        assert call_args.kwargs['resource_id'] == 'CUST-12345'
    
    def test_log_security_event_without_resource(self, audit_logger, mock_data_warehouse):
        """Test logging security event without resource uses 'security' as type."""
        audit_logger.log_security_event(
            user='analyst@bank.com',
            event_type='authentication_failure',
            details={'reason': 'Invalid credentials'}
        )
        
        call_args = mock_data_warehouse.log_audit_event.call_args
        assert call_args.kwargs['resource_type'] == 'security'
    
    def test_log_security_event_details_enrichment(self, audit_logger, mock_data_warehouse):
        """Test that security event details are enriched with metadata."""
        details = {'reason': 'User lacks required role', 'severity': 'high'}
        
        audit_logger.log_security_event(
            user='analyst@bank.com',
            event_type='unauthorized_access',
            details=details
        )
        
        call_args = mock_data_warehouse.log_audit_event.call_args
        enriched_details = call_args.kwargs['details']
        assert enriched_details['event_type'] == 'unauthorized_access'
        assert enriched_details['security_event'] is True
        assert enriched_details['reason'] == 'User lacks required role'
        assert enriched_details['severity'] == 'high'
    
    def test_log_security_event_empty_user_raises_error(self, audit_logger):
        """Test that empty user raises ValueError."""
        with pytest.raises(ValueError, match="user cannot be empty"):
            audit_logger.log_security_event(
                user='',
                event_type='unauthorized_access',
                details={'reason': 'test'}
            )
    
    def test_log_security_event_empty_event_type_raises_error(self, audit_logger):
        """Test that empty event_type raises ValueError."""
        with pytest.raises(ValueError, match="event_type cannot be empty"):
            audit_logger.log_security_event(
                user='analyst@bank.com',
                event_type='',
                details={'reason': 'test'}
            )
    
    def test_log_security_event_empty_details_raises_error(self, audit_logger):
        """Test that empty details raises ValueError."""
        with pytest.raises(ValueError, match="details cannot be empty"):
            audit_logger.log_security_event(
                user='analyst@bank.com',
                event_type='unauthorized_access',
                details={}
            )
    
    def test_log_security_event_none_details_raises_error(self, audit_logger):
        """Test that None details raises ValueError."""
        with pytest.raises(ValueError, match="details cannot be empty"):
            audit_logger.log_security_event(
                user='analyst@bank.com',
                event_type='unauthorized_access',
                details=None
            )


class TestQueryAuditTrail:
    """Tests for query_audit_trail functionality."""
    
    def test_query_audit_trail_no_filters(self, audit_logger, mock_data_warehouse):
        """Test querying audit trail without filters."""
        mock_df = pd.DataFrame({
            'audit_id': [1, 2],
            'user_id': ['user1', 'user2'],
            'resource_type': ['table1', 'table2'],
            'resource_id': ['id1', 'id2'],
            'action': ['read', 'write'],
            'timestamp': [datetime.now(), datetime.now()],
            'ip_address': ['192.168.1.1', '192.168.1.2'],
            'details': ['{}', '{}']
        })
        mock_data_warehouse.query_audit_trail.return_value = mock_df
        
        records = audit_logger.query_audit_trail()
        
        assert len(records) == 2
        mock_data_warehouse.query_audit_trail.assert_called_once_with(
            user_id=None,
            resource_type=None,
            action=None,
            start_time=None,
            end_time=None,
            limit=100
        )
    
    def test_query_audit_trail_with_user_filter(self, audit_logger, mock_data_warehouse):
        """Test querying audit trail with user filter."""
        mock_data_warehouse.query_audit_trail.return_value = pd.DataFrame()
        
        audit_logger.query_audit_trail({'user_id': 'analyst@bank.com'})
        
        call_args = mock_data_warehouse.query_audit_trail.call_args
        assert call_args.kwargs['user_id'] == 'analyst@bank.com'
    
    def test_query_audit_trail_with_resource_type_filter(self, audit_logger, mock_data_warehouse):
        """Test querying audit trail with resource type filter."""
        mock_data_warehouse.query_audit_trail.return_value = pd.DataFrame()
        
        audit_logger.query_audit_trail({'resource_type': 'dim_customer'})
        
        call_args = mock_data_warehouse.query_audit_trail.call_args
        assert call_args.kwargs['resource_type'] == 'dim_customer'
    
    def test_query_audit_trail_with_time_range(self, audit_logger, mock_data_warehouse):
        """Test querying audit trail with time range."""
        mock_data_warehouse.query_audit_trail.return_value = pd.DataFrame()
        
        start_time = datetime(2024, 1, 1)
        end_time = datetime(2024, 1, 31)
        
        audit_logger.query_audit_trail({
            'start_time': start_time,
            'end_time': end_time
        })
        
        call_args = mock_data_warehouse.query_audit_trail.call_args
        assert call_args.kwargs['start_time'] == start_time
        assert call_args.kwargs['end_time'] == end_time
    
    def test_query_audit_trail_with_limit(self, audit_logger, mock_data_warehouse):
        """Test querying audit trail with custom limit."""
        mock_data_warehouse.query_audit_trail.return_value = pd.DataFrame()
        
        audit_logger.query_audit_trail({'limit': 50})
        
        call_args = mock_data_warehouse.query_audit_trail.call_args
        assert call_args.kwargs['limit'] == 50
    
    def test_query_audit_trail_empty_result(self, audit_logger, mock_data_warehouse):
        """Test querying audit trail with no results."""
        mock_data_warehouse.query_audit_trail.return_value = pd.DataFrame()
        
        records = audit_logger.query_audit_trail()
        
        assert records == []
    
    def test_query_audit_trail_parses_json_details(self, audit_logger, mock_data_warehouse):
        """Test that JSON details are parsed into dictionaries."""
        import json
        
        details_dict = {'key': 'value', 'count': 42}
        mock_df = pd.DataFrame({
            'audit_id': [1],
            'user_id': ['user1'],
            'resource_type': ['table1'],
            'resource_id': ['id1'],
            'action': ['read'],
            'timestamp': [datetime.now()],
            'ip_address': ['192.168.1.1'],
            'details': [json.dumps(details_dict)]
        })
        mock_data_warehouse.query_audit_trail.return_value = mock_df
        
        records = audit_logger.query_audit_trail()
        
        assert len(records) == 1
        assert isinstance(records[0]['details'], dict)
        assert records[0]['details'] == details_dict
    
    def test_query_audit_trail_handles_invalid_json(self, audit_logger, mock_data_warehouse):
        """Test that invalid JSON in details is kept as string."""
        mock_df = pd.DataFrame({
            'audit_id': [1],
            'user_id': ['user1'],
            'resource_type': ['table1'],
            'resource_id': ['id1'],
            'action': ['read'],
            'timestamp': [datetime.now()],
            'ip_address': ['192.168.1.1'],
            'details': ['invalid json']
        })
        mock_data_warehouse.query_audit_trail.return_value = mock_df
        
        records = audit_logger.query_audit_trail()
        
        assert len(records) == 1
        assert records[0]['details'] == 'invalid json'
    
    def test_query_audit_trail_multiple_filters(self, audit_logger, mock_data_warehouse):
        """Test querying audit trail with multiple filters."""
        mock_data_warehouse.query_audit_trail.return_value = pd.DataFrame()
        
        filters = {
            'user_id': 'analyst@bank.com',
            'resource_type': 'dim_customer',
            'action': 'read',
            'limit': 25
        }
        
        audit_logger.query_audit_trail(filters)
        
        call_args = mock_data_warehouse.query_audit_trail.call_args
        assert call_args.kwargs['user_id'] == 'analyst@bank.com'
        assert call_args.kwargs['resource_type'] == 'dim_customer'
        assert call_args.kwargs['action'] == 'read'
        assert call_args.kwargs['limit'] == 25
