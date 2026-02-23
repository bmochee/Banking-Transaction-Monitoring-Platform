"""Integration tests for AuditLogger with database.

Tests the AuditLogger with real database operations to verify
audit trail recording and querying functionality.
"""

import pytest
from datetime import datetime, timedelta
from src.security.audit_logger import AuditLogger
from src.storage.data_warehouse import DataWarehouse


@pytest.mark.usefixtures("setup_test_database")
class TestAuditLoggerIntegration:
    """Integration tests for AuditLogger with real database."""
    
    @pytest.fixture
    def data_warehouse(self, test_database_url, clean_test_database):
        """Create DataWarehouse instance with test database."""
        dw = DataWarehouse(test_database_url)
        yield dw
        dw.close()
    
    @pytest.fixture
    def audit_logger(self, data_warehouse):
        """Create AuditLogger instance with real DataWarehouse."""
        return AuditLogger(data_warehouse)
    
    def test_log_and_query_access_event(self, audit_logger):
        """Test logging and querying a data access event."""
        # Log access event
        audit_id = audit_logger.log_access(
            user='analyst@bank.com',
            resource='dim_customer',
            action='read',
            resource_id='CUST-12345',
            ip_address='192.168.1.100',
            details={'query': 'SELECT * FROM dim_customer WHERE customer_id = ?'}
        )
        
        assert audit_id > 0
        
        # Query audit trail
        records = audit_logger.query_audit_trail({
            'user_id': 'analyst@bank.com',
            'limit': 10
        })
        
        assert len(records) == 1
        assert records[0]['user_id'] == 'analyst@bank.com'
        assert records[0]['resource_type'] == 'dim_customer'
        assert records[0]['action'] == 'read'
        assert records[0]['resource_id'] == 'CUST-12345'
        assert records[0]['ip_address'] == '192.168.1.100'
        assert isinstance(records[0]['details'], dict)
        assert records[0]['details']['query'] == 'SELECT * FROM dim_customer WHERE customer_id = ?'
    
    def test_log_and_query_modification_event(self, audit_logger):
        """Test logging and querying a data modification event."""
        # Log modification event
        audit_id = audit_logger.log_modification(
            user='etl_pipeline',
            table='fact_transactions',
            operation='insert',
            affected_rows=1523,
            execution_id='etl_20240115_103045',
            details={'source_file': 'transactions_20240115.csv'}
        )
        
        assert audit_id > 0
        
        # Query audit trail
        records = audit_logger.query_audit_trail({
            'resource_type': 'fact_transactions',
            'limit': 10
        })
        
        assert len(records) == 1
        assert records[0]['user_id'] == 'etl_pipeline'
        assert records[0]['resource_type'] == 'fact_transactions'
        assert records[0]['action'] == 'modify_insert'
        assert isinstance(records[0]['details'], dict)
        assert records[0]['details']['affected_rows'] == 1523
        assert records[0]['details']['execution_id'] == 'etl_20240115_103045'
        assert records[0]['details']['source_file'] == 'transactions_20240115.csv'
    
    def test_log_and_query_security_event(self, audit_logger):
        """Test logging and querying a security event."""
        # Log security event
        audit_id = audit_logger.log_security_event(
            user='analyst@bank.com',
            event_type='unauthorized_access',
            resource='dim_customer',
            resource_id='CUST-12345',
            ip_address='192.168.1.100',
            details={
                'reason': 'User lacks required role: data_analyst',
                'attempted_action': 'read',
                'severity': 'high'
            }
        )
        
        assert audit_id > 0
        
        # Query audit trail
        records = audit_logger.query_audit_trail({
            'action': 'security_unauthorized_access',
            'limit': 10
        })
        
        assert len(records) == 1
        assert records[0]['user_id'] == 'analyst@bank.com'
        assert records[0]['action'] == 'security_unauthorized_access'
        assert isinstance(records[0]['details'], dict)
        assert records[0]['details']['event_type'] == 'unauthorized_access'
        assert records[0]['details']['security_event'] is True
        assert records[0]['details']['severity'] == 'high'
    
    def test_query_with_time_range(self, audit_logger):
        """Test querying audit trail with time range filter."""
        # Log event with unique user
        audit_logger.log_access(
            user='user1_timerange',
            resource='table1',
            action='read'
        )
        
        # First verify the event was logged
        records = audit_logger.query_audit_trail({
            'user_id': 'user1_timerange',
            'limit': 10
        })
        
        assert len(records) >= 1
        assert records[0]['user_id'] == 'user1_timerange'
        
        # Now test with time range
        event_time = records[0]['timestamp']
        start_time = event_time - timedelta(minutes=1)
        end_time = event_time + timedelta(minutes=1)
        
        time_filtered_records = audit_logger.query_audit_trail({
            'start_time': start_time,
            'end_time': end_time,
            'user_id': 'user1_timerange',
            'limit': 10
        })
        
        # Should find the same record
        assert len(time_filtered_records) >= 1
    
    def test_multiple_events_different_users(self, audit_logger):
        """Test logging multiple events from different users."""
        # Use unique user names for this test to avoid conflicts
        test_user1 = 'test_analyst1@bank.com'
        test_user2 = 'test_analyst2@bank.com'
        test_user3 = 'test_etl_pipeline'
        
        # Log events from different users
        audit_logger.log_access(
            user=test_user1,
            resource='dim_customer',
            action='read'
        )
        
        audit_logger.log_access(
            user=test_user2,
            resource='fact_transactions',
            action='query'
        )
        
        audit_logger.log_modification(
            user=test_user3,
            table='dim_account',
            operation='update',
            affected_rows=5,
            execution_id='etl_001'
        )
        
        # Query by specific user
        analyst1_records = audit_logger.query_audit_trail({
            'user_id': test_user1,
            'limit': 10
        })
        assert len(analyst1_records) == 1
        assert analyst1_records[0]['user_id'] == test_user1
        
        # Query by another user
        analyst2_records = audit_logger.query_audit_trail({
            'user_id': test_user2,
            'limit': 10
        })
        assert len(analyst2_records) == 1
        assert analyst2_records[0]['user_id'] == test_user2
        
        # Query by ETL user
        etl_records = audit_logger.query_audit_trail({
            'user_id': test_user3,
            'limit': 10
        })
        assert len(etl_records) == 1
        assert etl_records[0]['user_id'] == test_user3
    
    def test_query_with_limit(self, audit_logger):
        """Test that query limit is respected."""
        # Log multiple events
        for i in range(10):
            audit_logger.log_access(
                user=f'user{i}',
                resource='test_table',
                action='read'
            )
        
        # Query with limit
        records = audit_logger.query_audit_trail({'limit': 5})
        
        assert len(records) <= 5
    
    def test_audit_trail_ordering(self, audit_logger):
        """Test that audit trail is ordered by timestamp descending."""
        # Log multiple events
        for i in range(3):
            audit_logger.log_access(
                user=f'user{i}',
                resource='test_table',
                action='read'
            )
        
        # Query all events
        records = audit_logger.query_audit_trail({'limit': 10})
        
        # Verify ordering (most recent first)
        if len(records) >= 2:
            for i in range(len(records) - 1):
                assert records[i]['timestamp'] >= records[i + 1]['timestamp']
    
    def test_complex_details_json_storage(self, audit_logger):
        """Test storing and retrieving complex details as JSON."""
        complex_details = {
            'query': 'SELECT * FROM table WHERE id = ?',
            'parameters': [123, 'test', True],
            'nested': {
                'key1': 'value1',
                'key2': 42
            },
            'list': [1, 2, 3]
        }
        
        audit_logger.log_access(
            user='test_user',
            resource='test_table',
            action='read',
            details=complex_details
        )
        
        # Query and verify
        records = audit_logger.query_audit_trail({
            'user_id': 'test_user',
            'limit': 1
        })
        
        assert len(records) == 1
        retrieved_details = records[0]['details']
        assert isinstance(retrieved_details, dict)
        assert retrieved_details['query'] == complex_details['query']
        assert retrieved_details['parameters'] == complex_details['parameters']
        assert retrieved_details['nested'] == complex_details['nested']
        assert retrieved_details['list'] == complex_details['list']
