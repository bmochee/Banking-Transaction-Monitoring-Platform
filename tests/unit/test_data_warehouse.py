"""Unit tests for Data Warehouse component.

Tests the DataWarehouse class for loading facts, managing dimensions,
and surrogate key lookups.
"""

import pytest
import pandas as pd
from datetime import datetime, date
from sqlalchemy import create_engine, text
from src.storage.data_warehouse import DataWarehouse


@pytest.fixture
def test_db_connection():
    """Create a test database connection string."""
    # Use environment variable or default to local test database
    import os
    return os.getenv(
        'TEST_DATABASE_URL',
        'postgresql://banking_user:banking_pass@localhost:5432/banking_dw'
    )


@pytest.fixture
def data_warehouse(test_db_connection):
    """Create DataWarehouse instance for testing."""
    dw = DataWarehouse(test_db_connection)
    yield dw
    dw.close()


@pytest.fixture
def clean_tables(test_db_connection):
    """Clean test tables before and after tests."""
    engine = create_engine(test_db_connection)
    
    def cleanup():
        with engine.begin() as conn:
            # Clean in reverse order of dependencies
            conn.execute(text("TRUNCATE TABLE fact_transactions CASCADE"))
            conn.execute(text("TRUNCATE TABLE dim_customer RESTART IDENTITY CASCADE"))
            conn.execute(text("TRUNCATE TABLE dim_account RESTART IDENTITY CASCADE"))
            conn.execute(text("TRUNCATE TABLE dim_channel RESTART IDENTITY CASCADE"))
            conn.execute(text("TRUNCATE TABLE dim_date CASCADE"))
            conn.execute(text("TRUNCATE TABLE data_quality_violations CASCADE"))
            conn.execute(text("TRUNCATE TABLE data_lineage CASCADE"))
            conn.execute(text("TRUNCATE TABLE audit_trail CASCADE"))
            conn.execute(text("TRUNCATE TABLE etl_execution_log CASCADE"))
    
    cleanup()
    yield
    cleanup()
    engine.dispose()


class TestDataWarehouse:
    """Test suite for DataWarehouse class."""
    
    def test_connection(self, data_warehouse):
        """Test database connection is established."""
        assert data_warehouse.engine is not None
        with data_warehouse.engine.connect() as conn:
            result = conn.execute(text("SELECT 1")).fetchone()
            assert result[0] == 1
    
    def test_upsert_dimension_account_type1(self, data_warehouse, clean_tables):
        """Test upserting account dimension with SCD Type 1."""
        # Create test account data
        accounts = pd.DataFrame([
            {
                'account_id': 'ACC001',
                'account_type': 'Checking',
                'account_status': 'Active',
                'opening_date': date(2024, 1, 1),
                'customer_id': 'CUST001'
            }
        ])
        
        # Insert account
        rows = data_warehouse.upsert_dimension('dim_account', accounts, scd_type=1)
        assert rows > 0
        
        # Verify account was inserted
        sk = data_warehouse.get_surrogate_key('dim_account', {'account_id': 'ACC001'})
        assert sk is not None
        
        # Update account status
        accounts_updated = pd.DataFrame([
            {
                'account_id': 'ACC001',
                'account_type': 'Checking',
                'account_status': 'Closed',
                'opening_date': date(2024, 1, 1),
                'customer_id': 'CUST001'
            }
        ])
        
        rows = data_warehouse.upsert_dimension('dim_account', accounts_updated, scd_type=1)
        assert rows > 0
        
        # Verify surrogate key is the same (Type 1 overwrites)
        sk_after = data_warehouse.get_surrogate_key('dim_account', {'account_id': 'ACC001'})
        assert sk_after == sk
    
    def test_upsert_dimension_customer_type2(self, data_warehouse, clean_tables):
        """Test upserting customer dimension with SCD Type 2."""
        # Create test customer data
        customers = pd.DataFrame([
            {
                'customer_id': 'CUST001',
                'full_name': 'John Doe',
                'date_of_birth': date(1990, 1, 1),
                'income_bracket': '50K-75K',
                'risk_rating': 'Low',
                'kyc_status': 'Verified'
            }
        ])
        
        # Insert customer
        rows = data_warehouse.upsert_dimension('dim_customer', customers, scd_type=2)
        assert rows > 0
        
        # Get initial surrogate key
        sk1 = data_warehouse.get_surrogate_key('dim_customer', {'customer_id': 'CUST001'})
        assert sk1 is not None
        
        # Update customer risk rating (should create new record)
        customers_updated = pd.DataFrame([
            {
                'customer_id': 'CUST001',
                'full_name': 'John Doe',
                'date_of_birth': date(1990, 1, 1),
                'income_bracket': '50K-75K',
                'risk_rating': 'High',  # Changed
                'kyc_status': 'Verified'
            }
        ])
        
        rows = data_warehouse.upsert_dimension('dim_customer', customers_updated, scd_type=2)
        assert rows > 0
        
        # Get new surrogate key (should be different for Type 2)
        sk2 = data_warehouse.get_surrogate_key('dim_customer', {'customer_id': 'CUST001'})
        assert sk2 is not None
        assert sk2 != sk1  # New record created
        
        # Verify old record is expired
        with data_warehouse.engine.connect() as conn:
            old_record = conn.execute(text("""
                SELECT is_current, expiration_date
                FROM dim_customer
                WHERE customer_sk = :sk
            """), {'sk': sk1}).fetchone()
            assert old_record[0] is False  # is_current = False
            assert old_record[1] is not None  # expiration_date set
    
    def test_upsert_dimension_channel(self, data_warehouse, clean_tables):
        """Test upserting channel dimension."""
        channels = pd.DataFrame([
            {
                'channel_id': 'ATM',
                'channel_name': 'Automated Teller Machine',
                'channel_type': 'Self-Service'
            },
            {
                'channel_id': 'ONLINE',
                'channel_name': 'Online Banking',
                'channel_type': 'Digital'
            }
        ])
        
        rows = data_warehouse.upsert_dimension('dim_channel', channels, scd_type=1)
        assert rows > 0
        
        # Verify channels were inserted
        sk_atm = data_warehouse.get_surrogate_key('dim_channel', {'channel_id': 'ATM'})
        sk_online = data_warehouse.get_surrogate_key('dim_channel', {'channel_id': 'ONLINE'})
        assert sk_atm is not None
        assert sk_online is not None
    
    def test_upsert_dimension_date(self, data_warehouse, clean_tables):
        """Test upserting date dimension."""
        test_date = date(2024, 1, 15)
        dates = pd.DataFrame([
            {
                'date_sk': 20240115,
                'full_date': test_date,
                'day_of_week': test_date.weekday(),
                'day_of_month': test_date.day,
                'day_of_year': test_date.timetuple().tm_yday,
                'week_of_year': test_date.isocalendar()[1],
                'month': test_date.month,
                'quarter': (test_date.month - 1) // 3 + 1,
                'year': test_date.year,
                'is_weekend': test_date.weekday() >= 5,
                'is_holiday': False
            }
        ])
        
        rows = data_warehouse.upsert_dimension('dim_date', dates, scd_type=1)
        assert rows > 0
        
        # Verify date was inserted
        sk = data_warehouse.get_surrogate_key('dim_date', {'full_date': test_date})
        assert sk == 20240115
    
    def test_load_fact_transactions(self, data_warehouse, clean_tables):
        """Test loading fact transactions."""
        # First, set up dimension data
        customers = pd.DataFrame([{'customer_id': 'CUST001', 'full_name': 'John Doe',
                                   'date_of_birth': date(1990, 1, 1), 'income_bracket': '50K-75K',
                                   'risk_rating': 'Low', 'kyc_status': 'Verified'}])
        data_warehouse.upsert_dimension('dim_customer', customers, scd_type=1)
        
        accounts = pd.DataFrame([{'account_id': 'ACC001', 'account_type': 'Checking',
                                  'account_status': 'Active', 'opening_date': date(2024, 1, 1),
                                  'customer_id': 'CUST001'}])
        data_warehouse.upsert_dimension('dim_account', accounts, scd_type=1)
        
        channels = pd.DataFrame([{'channel_id': 'ATM', 'channel_name': 'ATM',
                                  'channel_type': 'Self-Service'}])
        data_warehouse.upsert_dimension('dim_channel', channels, scd_type=1)
        
        test_date = date(2024, 1, 15)
        dates = pd.DataFrame([{
            'date_sk': 20240115, 'full_date': test_date, 'day_of_week': 0,
            'day_of_month': 15, 'day_of_year': 15, 'week_of_year': 3,
            'month': 1, 'quarter': 1, 'year': 2024, 'is_weekend': False, 'is_holiday': False
        }])
        data_warehouse.upsert_dimension('dim_date', dates, scd_type=1)
        
        # Get surrogate keys
        customer_sk = data_warehouse.get_surrogate_key('dim_customer', {'customer_id': 'CUST001'})
        account_sk = data_warehouse.get_surrogate_key('dim_account', {'account_id': 'ACC001'})
        channel_sk = data_warehouse.get_surrogate_key('dim_channel', {'channel_id': 'ATM'})
        date_sk = data_warehouse.get_surrogate_key('dim_date', {'full_date': test_date})
        
        # Create transaction data
        transactions = pd.DataFrame([
            {
                'transaction_id': 'TXN001',
                'customer_sk': customer_sk,
                'account_sk': account_sk,
                'date_sk': date_sk,
                'channel_sk': channel_sk,
                'amount': 100.50,
                'merchant_category': 'Grocery',
                'location_latitude': 40.7128,
                'location_longitude': -74.0060
            }
        ])
        
        # Load transactions
        rows = data_warehouse.load_fact_transactions(transactions, 'test_exec_001')
        assert rows > 0
        
        # Verify transaction was loaded
        with data_warehouse.engine.connect() as conn:
            result = conn.execute(text("""
                SELECT transaction_id, amount, execution_id
                FROM fact_transactions
                WHERE transaction_id = 'TXN001'
            """)).fetchone()
            assert result is not None
            assert result[0] == 'TXN001'
            assert float(result[1]) == 100.50
            assert result[2] == 'test_exec_001'
    
    def test_get_surrogate_key_not_found(self, data_warehouse, clean_tables):
        """Test surrogate key lookup for non-existent record."""
        sk = data_warehouse.get_surrogate_key('dim_account', {'account_id': 'NONEXISTENT'})
        assert sk is None
    
    def test_invalid_dimension_name(self, data_warehouse):
        """Test error handling for invalid dimension name."""
        test_data = pd.DataFrame([{'test_id': 'TEST001'}])
        with pytest.raises(ValueError, match="Invalid dimension"):
            data_warehouse.upsert_dimension('invalid_dim', test_data, scd_type=1)
    
    def test_invalid_scd_type(self, data_warehouse):
        """Test error handling for invalid SCD type."""
        test_data = pd.DataFrame([{'account_id': 'ACC001'}])
        with pytest.raises(ValueError, match="Unsupported SCD type"):
            data_warehouse.upsert_dimension('dim_account', test_data, scd_type=3)
    
    def test_load_fact_missing_columns(self, data_warehouse):
        """Test error handling for missing required columns."""
        incomplete_data = pd.DataFrame([{'transaction_id': 'TXN001'}])
        with pytest.raises(ValueError, match="Missing required columns"):
            data_warehouse.load_fact_transactions(incomplete_data, 'test_exec')


class TestMetadataTracking:
    """Test suite for metadata tracking functionality."""
    
    def test_log_etl_execution(self, data_warehouse, clean_tables):
        """Test logging ETL execution metadata."""
        execution_id = 'test_exec_001'
        pipeline_name = 'transaction_pipeline'
        start_time = datetime(2024, 1, 15, 10, 0, 0)
        
        # Log execution start
        data_warehouse.log_etl_execution(
            execution_id=execution_id,
            pipeline_name=pipeline_name,
            start_time=start_time,
            status='running'
        )
        
        # Verify execution was logged
        with data_warehouse.engine.connect() as conn:
            result = conn.execute(text("""
                SELECT execution_id, pipeline_name, status
                FROM etl_execution_log
                WHERE execution_id = :execution_id
            """), {'execution_id': execution_id}).fetchone()
            assert result is not None
            assert result[0] == execution_id
            assert result[1] == pipeline_name
            assert result[2] == 'running'
        
        # Update execution with completion
        end_time = datetime(2024, 1, 15, 10, 30, 0)
        data_warehouse.log_etl_execution(
            execution_id=execution_id,
            pipeline_name=pipeline_name,
            start_time=start_time,
            end_time=end_time,
            status='success',
            records_processed=1000,
            records_rejected=5
        )
        
        # Verify execution was updated
        with data_warehouse.engine.connect() as conn:
            result = conn.execute(text("""
                SELECT status, records_processed, records_rejected
                FROM etl_execution_log
                WHERE execution_id = :execution_id
            """), {'execution_id': execution_id}).fetchone()
            assert result[0] == 'success'
            assert result[1] == 1000
            assert result[2] == 5
    
    def test_record_lineage(self, data_warehouse, clean_tables):
        """Test recording data lineage."""
        execution_id = 'test_exec_001'
        
        # Log execution first (required for foreign key)
        data_warehouse.log_etl_execution(
            execution_id=execution_id,
            pipeline_name='test_pipeline',
            start_time=datetime.now(),
            status='running'
        )
        
        # Record lineage
        lineage_id = data_warehouse.record_lineage(
            source_path='data/raw/transactions.csv',
            destination_path='data/cleaned/transactions.parquet',
            transformation_type='validation',
            execution_id=execution_id
        )
        
        assert lineage_id is not None
        
        # Verify lineage was recorded
        with data_warehouse.engine.connect() as conn:
            result = conn.execute(text("""
                SELECT source_path, destination_path, transformation_type
                FROM data_lineage
                WHERE lineage_id = :lineage_id
            """), {'lineage_id': lineage_id}).fetchone()
            assert result is not None
            assert result[0] == 'data/raw/transactions.csv'
            assert result[1] == 'data/cleaned/transactions.parquet'
            assert result[2] == 'validation'
    
    def test_get_lineage(self, data_warehouse, clean_tables):
        """Test querying data lineage."""
        execution_id = 'test_exec_001'
        
        # Log execution
        data_warehouse.log_etl_execution(
            execution_id=execution_id,
            pipeline_name='test_pipeline',
            start_time=datetime.now(),
            status='running'
        )
        
        # Record multiple lineage entries
        data_warehouse.record_lineage(
            source_path='data/raw/transactions.csv',
            destination_path='data/cleaned/transactions.parquet',
            transformation_type='validation',
            execution_id=execution_id
        )
        data_warehouse.record_lineage(
            source_path='data/cleaned/transactions.parquet',
            destination_path='fact_transactions',
            transformation_type='load',
            execution_id=execution_id
        )
        
        # Query lineage by execution_id
        lineage_df = data_warehouse.get_lineage(execution_id=execution_id)
        assert len(lineage_df) == 2
        assert 'source_path' in lineage_df.columns
        assert 'destination_path' in lineage_df.columns
        
        # Query lineage by destination_path
        lineage_df = data_warehouse.get_lineage(destination_path='fact_transactions')
        assert len(lineage_df) == 1
        assert lineage_df.iloc[0]['source_path'] == 'data/cleaned/transactions.parquet'
    
    def test_log_audit_event(self, data_warehouse, clean_tables):
        """Test logging audit events."""
        audit_id = data_warehouse.log_audit_event(
            user_id='test_user',
            resource_type='table',
            resource_id='fact_transactions',
            action='read',
            ip_address='192.168.1.1',
            details={'query': 'SELECT * FROM fact_transactions LIMIT 10'}
        )
        
        assert audit_id is not None
        
        # Verify audit event was logged
        with data_warehouse.engine.connect() as conn:
            result = conn.execute(text("""
                SELECT user_id, resource_type, action, ip_address
                FROM audit_trail
                WHERE audit_id = :audit_id
            """), {'audit_id': audit_id}).fetchone()
            assert result is not None
            assert result[0] == 'test_user'
            assert result[1] == 'table'
            assert result[2] == 'read'
            assert result[3] == '192.168.1.1'
    
    def test_query_audit_trail(self, data_warehouse, clean_tables):
        """Test querying audit trail."""
        # Log multiple audit events
        data_warehouse.log_audit_event(
            user_id='user1',
            resource_type='table',
            action='read',
            resource_id='fact_transactions'
        )
        data_warehouse.log_audit_event(
            user_id='user1',
            resource_type='table',
            action='write',
            resource_id='dim_customer'
        )
        data_warehouse.log_audit_event(
            user_id='user2',
            resource_type='api',
            action='read',
            resource_id='/api/transactions'
        )
        
        # Query by user_id
        audit_df = data_warehouse.query_audit_trail(user_id='user1')
        assert len(audit_df) == 2
        
        # Query by resource_type
        audit_df = data_warehouse.query_audit_trail(resource_type='table')
        assert len(audit_df) == 2
        
        # Query by action
        audit_df = data_warehouse.query_audit_trail(action='read')
        assert len(audit_df) == 2
        
        # Query with limit
        audit_df = data_warehouse.query_audit_trail(limit=1)
        assert len(audit_df) == 1
    
    def test_log_data_quality_violation(self, data_warehouse, clean_tables):
        """Test logging data quality violations."""
        execution_id = 'test_exec_001'
        
        # Log execution first
        data_warehouse.log_etl_execution(
            execution_id=execution_id,
            pipeline_name='test_pipeline',
            start_time=datetime.now(),
            status='running'
        )
        
        # Log violation
        violation_id = data_warehouse.log_data_quality_violation(
            execution_id=execution_id,
            rule_name='non_negative_amount',
            severity='error',
            record_identifier='TXN001',
            violation_details='Transaction amount is negative: -50.00'
        )
        
        assert violation_id is not None
        
        # Verify violation was logged
        with data_warehouse.engine.connect() as conn:
            result = conn.execute(text("""
                SELECT rule_name, severity, record_identifier
                FROM data_quality_violations
                WHERE violation_id = :violation_id
            """), {'violation_id': violation_id}).fetchone()
            assert result is not None
            assert result[0] == 'non_negative_amount'
            assert result[1] == 'error'
            assert result[2] == 'TXN001'
    
    def test_log_data_quality_violation_invalid_severity(self, data_warehouse, clean_tables):
        """Test error handling for invalid severity."""
        with pytest.raises(ValueError, match="Invalid severity"):
            data_warehouse.log_data_quality_violation(
                execution_id='test_exec',
                rule_name='test_rule',
                severity='invalid'
            )
    
    def test_get_data_quality_violations(self, data_warehouse, clean_tables):
        """Test querying data quality violations."""
        execution_id = 'test_exec_001'
        
        # Log execution
        data_warehouse.log_etl_execution(
            execution_id=execution_id,
            pipeline_name='test_pipeline',
            start_time=datetime.now(),
            status='running'
        )
        
        # Log multiple violations
        data_warehouse.log_data_quality_violation(
            execution_id=execution_id,
            rule_name='non_negative_amount',
            severity='error',
            record_identifier='TXN001'
        )
        data_warehouse.log_data_quality_violation(
            execution_id=execution_id,
            rule_name='account_exists',
            severity='critical',
            record_identifier='TXN002'
        )
        data_warehouse.log_data_quality_violation(
            execution_id=execution_id,
            rule_name='non_negative_amount',
            severity='error',
            record_identifier='TXN003'
        )
        
        # Query by execution_id
        violations_df = data_warehouse.get_data_quality_violations(execution_id=execution_id)
        assert len(violations_df) == 3
        
        # Query by severity
        violations_df = data_warehouse.get_data_quality_violations(severity='critical')
        assert len(violations_df) == 1
        assert violations_df.iloc[0]['rule_name'] == 'account_exists'
        
        # Query by rule_name
        violations_df = data_warehouse.get_data_quality_violations(rule_name='non_negative_amount')
        assert len(violations_df) == 2
    
    def test_get_execution_summary(self, data_warehouse, clean_tables):
        """Test getting execution summary with violations."""
        execution_id = 'test_exec_001'
        
        # Log execution
        data_warehouse.log_etl_execution(
            execution_id=execution_id,
            pipeline_name='test_pipeline',
            start_time=datetime(2024, 1, 15, 10, 0, 0),
            end_time=datetime(2024, 1, 15, 10, 30, 0),
            status='success',
            records_processed=1000,
            records_rejected=5
        )
        
        # Log violations
        data_warehouse.log_data_quality_violation(
            execution_id=execution_id,
            rule_name='rule1',
            severity='warning'
        )
        data_warehouse.log_data_quality_violation(
            execution_id=execution_id,
            rule_name='rule2',
            severity='error'
        )
        data_warehouse.log_data_quality_violation(
            execution_id=execution_id,
            rule_name='rule3',
            severity='error'
        )
        
        # Get summary
        summary = data_warehouse.get_execution_summary(execution_id)
        
        assert summary is not None
        assert summary['execution_id'] == execution_id
        assert summary['pipeline_name'] == 'test_pipeline'
        assert summary['status'] == 'success'
        assert summary['records_processed'] == 1000
        assert summary['records_rejected'] == 5
        assert summary['violation_count'] == 3
        assert summary['violations_by_severity']['warning'] == 1
        assert summary['violations_by_severity']['error'] == 2
    
    def test_get_execution_summary_not_found(self, data_warehouse, clean_tables):
        """Test getting summary for non-existent execution."""
        summary = data_warehouse.get_execution_summary('nonexistent_exec')
        assert summary is None
