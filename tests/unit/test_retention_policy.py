"""Unit tests for Data Retention Policy Manager.

Tests the retention policy implementation for all zones including:
- Configuration and policy management
- File-based zone cleanup (Raw, Cleaned)
- Database zone cleanup (Curated, Audit Trail)
- Statistics gathering

Requirements: 13.7, 14.8
"""

import unittest
from unittest.mock import Mock, patch, MagicMock
from datetime import datetime, timedelta
from pathlib import Path
import tempfile
import shutil
import pandas as pd
from sqlalchemy import create_engine, text

from src.security.retention_policy import RetentionPolicy


class TestRetentionPolicyConfiguration(unittest.TestCase):
    """Test retention policy configuration and management."""
    
    def test_default_retention_periods(self):
        """Test default retention periods are set correctly."""
        policy = RetentionPolicy()
        
        self.assertEqual(policy.get_retention_days('raw'), 90)
        self.assertEqual(policy.get_retention_days('cleaned'), 60)
        self.assertEqual(policy.get_retention_days('curated'), 365)
        self.assertEqual(policy.get_retention_days('audit'), 2555)  # 7 years
    
    def test_custom_retention_periods(self):
        """Test custom retention periods can be set."""
        policy = RetentionPolicy(
            raw_retention_days=30,
            cleaned_retention_days=15,
            curated_retention_days=180,
            audit_retention_days=3650  # 10 years
        )
        
        self.assertEqual(policy.get_retention_days('raw'), 30)
        self.assertEqual(policy.get_retention_days('cleaned'), 15)
        self.assertEqual(policy.get_retention_days('curated'), 180)
        self.assertEqual(policy.get_retention_days('audit'), 3650)
    
    def test_update_retention_period(self):
        """Test updating retention period for a zone."""
        policy = RetentionPolicy()
        
        policy.set_retention_days('raw', 120)
        self.assertEqual(policy.get_retention_days('raw'), 120)
        
        policy.set_retention_days('audit', 5475)  # 15 years
        self.assertEqual(policy.get_retention_days('audit'), 5475)
    
    def test_invalid_zone_raises_error(self):
        """Test that invalid zone names raise ValueError."""
        policy = RetentionPolicy()
        
        with self.assertRaises(ValueError):
            policy.get_retention_days('invalid_zone')
        
        with self.assertRaises(ValueError):
            policy.set_retention_days('invalid_zone', 30)
    
    def test_negative_retention_days_raises_error(self):
        """Test that negative retention days raise ValueError."""
        policy = RetentionPolicy()
        
        with self.assertRaises(ValueError):
            policy.set_retention_days('raw', -10)
        
        with self.assertRaises(ValueError):
            policy.set_retention_days('audit', 0)


class TestFileZoneCleanup(unittest.TestCase):
    """Test cleanup of file-based zones (Raw and Cleaned)."""
    
    def setUp(self):
        """Create temporary directories for testing."""
        self.temp_dir = tempfile.mkdtemp()
        self.raw_path = Path(self.temp_dir) / 'raw'
        self.cleaned_path = Path(self.temp_dir) / 'cleaned'
        
        self.raw_path.mkdir(parents=True)
        self.cleaned_path.mkdir(parents=True)
    
    def tearDown(self):
        """Clean up temporary directories."""
        shutil.rmtree(self.temp_dir)
    
    def create_test_file(self, base_path: Path, source: str, days_old: int, size_bytes: int = 1024):
        """Create a test file with specific age."""
        source_dir = base_path / source
        source_dir.mkdir(exist_ok=True)
        
        # Create file with timestamp in name
        file_date = datetime.now() - timedelta(days=days_old)
        timestamp_str = file_date.strftime("%Y%m%d_%H%M%S")
        filename = f"{source}_{timestamp_str}.csv"
        file_path = source_dir / filename
        
        # Write some data
        file_path.write_text('x' * size_bytes)
        
        # Set modification time to match
        import os
        timestamp = file_date.timestamp()
        os.utime(file_path, (timestamp, timestamp))
        
        return file_path
    
    def test_cleanup_raw_zone_removes_expired_files(self):
        """Test that expired files are removed from raw zone."""
        policy = RetentionPolicy(raw_retention_days=30)
        
        # Create files: some expired, some not
        old_file1 = self.create_test_file(self.raw_path, 'transactions', 45, 2048)
        old_file2 = self.create_test_file(self.raw_path, 'transactions', 60, 1024)
        recent_file = self.create_test_file(self.raw_path, 'transactions', 15, 3072)
        
        # Verify files exist
        self.assertTrue(old_file1.exists())
        self.assertTrue(old_file2.exists())
        self.assertTrue(recent_file.exists())
        
        # Run cleanup
        files_deleted, bytes_freed = policy.cleanup_raw_zone(str(self.raw_path))
        
        # Verify expired files deleted, recent file kept
        self.assertFalse(old_file1.exists())
        self.assertFalse(old_file2.exists())
        self.assertTrue(recent_file.exists())
        
        # Verify counts
        self.assertEqual(files_deleted, 2)
        self.assertEqual(bytes_freed, 3072)  # 2048 + 1024
    
    def test_cleanup_cleaned_zone_removes_expired_files(self):
        """Test that expired files are removed from cleaned zone."""
        policy = RetentionPolicy(cleaned_retention_days=20)
        
        # Create files with different ages
        old_file = self.create_test_file(self.cleaned_path, 'customers', 30, 5120)
        recent_file = self.create_test_file(self.cleaned_path, 'customers', 10, 2048)
        
        # Run cleanup
        files_deleted, bytes_freed = policy.cleanup_cleaned_zone(str(self.cleaned_path))
        
        # Verify results
        self.assertFalse(old_file.exists())
        self.assertTrue(recent_file.exists())
        self.assertEqual(files_deleted, 1)
        self.assertEqual(bytes_freed, 5120)
    
    def test_cleanup_nonexistent_path_returns_zero(self):
        """Test that cleanup of nonexistent path returns zero."""
        policy = RetentionPolicy()
        
        files_deleted, bytes_freed = policy.cleanup_raw_zone('/nonexistent/path')
        
        self.assertEqual(files_deleted, 0)
        self.assertEqual(bytes_freed, 0)
    
    def test_cleanup_empty_zone_returns_zero(self):
        """Test that cleanup of empty zone returns zero."""
        policy = RetentionPolicy()
        
        files_deleted, bytes_freed = policy.cleanup_raw_zone(str(self.raw_path))
        
        self.assertEqual(files_deleted, 0)
        self.assertEqual(bytes_freed, 0)
    
    def test_cleanup_handles_multiple_sources(self):
        """Test cleanup across multiple source directories."""
        policy = RetentionPolicy(raw_retention_days=30)
        
        # Create files in different source directories
        self.create_test_file(self.raw_path, 'transactions', 45, 1024)
        self.create_test_file(self.raw_path, 'customers', 50, 2048)
        self.create_test_file(self.raw_path, 'accounts', 15, 512)
        
        # Run cleanup
        files_deleted, bytes_freed = policy.cleanup_raw_zone(str(self.raw_path))
        
        # Should delete 2 expired files from different sources
        self.assertEqual(files_deleted, 2)
        self.assertEqual(bytes_freed, 3072)


class TestCuratedZoneCleanup(unittest.TestCase):
    """Test cleanup of database-based curated zone."""
    
    def setUp(self):
        """Set up in-memory SQLite database for testing."""
        self.engine = create_engine('sqlite:///:memory:')
        
        # Create test tables
        with self.engine.begin() as conn:
            # Create fact_transactions table
            conn.execute(text("""
                CREATE TABLE fact_transactions (
                    transaction_sk INTEGER PRIMARY KEY,
                    transaction_id VARCHAR(50),
                    date_sk INTEGER,
                    amount DECIMAL(15, 2),
                    created_at TIMESTAMP
                )
            """))
            
            # Create etl_execution_log table
            conn.execute(text("""
                CREATE TABLE etl_execution_log (
                    execution_id VARCHAR(100) PRIMARY KEY,
                    pipeline_name VARCHAR(100),
                    start_time TIMESTAMP,
                    status VARCHAR(20)
                )
            """))
            
            # Create data_lineage table
            conn.execute(text("""
                CREATE TABLE data_lineage (
                    lineage_id INTEGER PRIMARY KEY,
                    source_path VARCHAR(500),
                    destination_path VARCHAR(500),
                    execution_id VARCHAR(100),
                    created_at TIMESTAMP
                )
            """))
            
            # Create data_quality_violations table
            conn.execute(text("""
                CREATE TABLE data_quality_violations (
                    violation_id INTEGER PRIMARY KEY,
                    execution_id VARCHAR(100),
                    rule_name VARCHAR(100),
                    created_at TIMESTAMP
                )
            """))
            
            # Create audit_trail table
            conn.execute(text("""
                CREATE TABLE audit_trail (
                    audit_id INTEGER PRIMARY KEY,
                    user_id VARCHAR(100),
                    action VARCHAR(50),
                    timestamp TIMESTAMP
                )
            """))
    
    def test_cleanup_curated_zone_removes_old_transactions(self):
        """Test that old transaction records are removed."""
        # Create policy with same engine URL
        connection_string = str(self.engine.url)
        policy = RetentionPolicy(
            curated_retention_days=365,
            db_connection_string=connection_string
        )
        # Replace the engine with our test engine to use the same in-memory database
        policy.engine = self.engine
        
        # Insert test data
        with self.engine.begin() as conn:
            # Old transactions (should be deleted)
            old_date = datetime.now() - timedelta(days=400)
            old_date_sk = int(old_date.strftime("%Y%m%d"))
            conn.execute(text("""
                INSERT INTO fact_transactions (transaction_id, date_sk, amount, created_at)
                VALUES ('TXN001', :date_sk, 100.00, :created_at)
            """), {'date_sk': old_date_sk, 'created_at': old_date})
            
            # Recent transactions (should be kept)
            recent_date = datetime.now() - timedelta(days=30)
            recent_date_sk = int(recent_date.strftime("%Y%m%d"))
            conn.execute(text("""
                INSERT INTO fact_transactions (transaction_id, date_sk, amount, created_at)
                VALUES ('TXN002', :date_sk, 200.00, :created_at)
            """), {'date_sk': recent_date_sk, 'created_at': recent_date})
        
        # Run cleanup
        results = policy.cleanup_curated_zone()
        
        # Verify old transaction deleted
        self.assertEqual(results['fact_transactions'], 1)
        
        # Verify recent transaction still exists
        with self.engine.connect() as conn:
            result = conn.execute(text("SELECT COUNT(*) FROM fact_transactions")).fetchone()
            self.assertEqual(result[0], 1)
    
    def test_cleanup_removes_old_quality_violations(self):
        """Test that old data quality violations are removed."""
        connection_string = str(self.engine.url)
        policy = RetentionPolicy(
            curated_retention_days=180,
            db_connection_string=connection_string
        )
        # Replace the engine with our test engine
        policy.engine = self.engine
        
        # Insert violations
        with self.engine.begin() as conn:
            old_date = datetime.now() - timedelta(days=200)
            conn.execute(text("""
                INSERT INTO data_quality_violations (execution_id, rule_name, created_at)
                VALUES ('exec_001', 'test_rule', :created_at)
            """), {'created_at': old_date})
            
            recent_date = datetime.now() - timedelta(days=30)
            conn.execute(text("""
                INSERT INTO data_quality_violations (execution_id, rule_name, created_at)
                VALUES ('exec_002', 'test_rule', :created_at)
            """), {'created_at': recent_date})
        
        # Run cleanup
        results = policy.cleanup_curated_zone()
        
        # Verify old violation deleted
        self.assertEqual(results['data_quality_violations'], 1)
    
    def test_cleanup_without_db_connection_raises_error(self):
        """Test that cleanup without database connection raises error."""
        policy = RetentionPolicy()  # No db_connection_string
        
        with self.assertRaises(RuntimeError):
            policy.cleanup_curated_zone()


class TestAuditTrailCleanup(unittest.TestCase):
    """Test audit trail cleanup with regulatory retention."""
    
    def setUp(self):
        """Set up in-memory SQLite database for testing."""
        self.engine = create_engine('sqlite:///:memory:')
        
        with self.engine.begin() as conn:
            conn.execute(text("""
                CREATE TABLE audit_trail (
                    audit_id INTEGER PRIMARY KEY,
                    user_id VARCHAR(100),
                    action VARCHAR(50),
                    timestamp TIMESTAMP
                )
            """))
    
    def test_audit_trail_cleanup_respects_long_retention(self):
        """Test that audit trail uses long retention period (7 years)."""
        connection_string = str(self.engine.url)
        policy = RetentionPolicy(
            audit_retention_days=2555,  # 7 years
            db_connection_string=connection_string
        )
        # Replace the engine with our test engine
        policy.engine = self.engine
        
        # Insert audit records
        with self.engine.begin() as conn:
            # Very old (8 years - should be deleted)
            very_old = datetime.now() - timedelta(days=2920)
            conn.execute(text("""
                INSERT INTO audit_trail (user_id, action, timestamp)
                VALUES ('user1', 'read', :timestamp)
            """), {'timestamp': very_old})
            
            # 6 years old (should be kept)
            old = datetime.now() - timedelta(days=2190)
            conn.execute(text("""
                INSERT INTO audit_trail (user_id, action, timestamp)
                VALUES ('user2', 'write', :timestamp)
            """), {'timestamp': old})
        
        # Run cleanup
        rows_deleted = policy.cleanup_audit_trail()
        
        # Verify only very old record deleted
        self.assertEqual(rows_deleted, 1)
        
        with self.engine.connect() as conn:
            result = conn.execute(text("SELECT COUNT(*) FROM audit_trail")).fetchone()
            self.assertEqual(result[0], 1)
    
    def test_audit_cleanup_without_db_raises_error(self):
        """Test that audit cleanup without database raises error."""
        policy = RetentionPolicy()
        
        with self.assertRaises(RuntimeError):
            policy.cleanup_audit_trail()


class TestCleanupAllZones(unittest.TestCase):
    """Test cleanup across all zones."""
    
    def setUp(self):
        """Set up test environment."""
        self.temp_dir = tempfile.mkdtemp()
        self.raw_path = Path(self.temp_dir) / 'raw'
        self.cleaned_path = Path(self.temp_dir) / 'cleaned'
        
        self.raw_path.mkdir(parents=True)
        self.cleaned_path.mkdir(parents=True)
        
        # Create in-memory database
        self.engine = create_engine('sqlite:///:memory:')
        with self.engine.begin() as conn:
            conn.execute(text("""
                CREATE TABLE fact_transactions (
                    transaction_sk INTEGER PRIMARY KEY,
                    date_sk INTEGER,
                    created_at TIMESTAMP
                )
            """))
            conn.execute(text("""
                CREATE TABLE etl_execution_log (
                    execution_id VARCHAR(100) PRIMARY KEY,
                    start_time TIMESTAMP
                )
            """))
            conn.execute(text("""
                CREATE TABLE data_lineage (
                    lineage_id INTEGER PRIMARY KEY,
                    execution_id VARCHAR(100),
                    created_at TIMESTAMP
                )
            """))
            conn.execute(text("""
                CREATE TABLE data_quality_violations (
                    violation_id INTEGER PRIMARY KEY,
                    created_at TIMESTAMP
                )
            """))
            conn.execute(text("""
                CREATE TABLE audit_trail (
                    audit_id INTEGER PRIMARY KEY,
                    timestamp TIMESTAMP
                )
            """))
    
    def tearDown(self):
        """Clean up test environment."""
        shutil.rmtree(self.temp_dir)
    
    def test_cleanup_all_zones_executes_all_cleanups(self):
        """Test that cleanup_all_zones executes cleanup for all zones."""
        policy = RetentionPolicy(
            raw_retention_days=30,
            cleaned_retention_days=20,
            curated_retention_days=180,
            db_connection_string=str(self.engine.url)
        )
        
        # Create test files
        source_dir = self.raw_path / 'test'
        source_dir.mkdir()
        old_file = source_dir / 'test_20200101_120000.csv'
        old_file.write_text('test data')
        
        # Run cleanup
        results = policy.cleanup_all_zones(
            raw_path=str(self.raw_path),
            cleaned_path=str(self.cleaned_path),
            include_audit=False
        )
        
        # Verify all zones processed
        self.assertIn('raw', results)
        self.assertIn('cleaned', results)
        self.assertIn('curated', results)
        self.assertIn('audit', results)
        
        # Verify audit not cleaned (include_audit=False)
        self.assertEqual(results['audit'], 0)
    
    def test_cleanup_all_zones_with_audit_cleanup(self):
        """Test that audit cleanup is executed when explicitly requested."""
        connection_string = str(self.engine.url)
        policy = RetentionPolicy(
            audit_retention_days=100,
            db_connection_string=connection_string
        )
        # Replace the engine with our test engine
        policy.engine = self.engine
        
        # Insert old audit record
        with self.engine.begin() as conn:
            old_date = datetime.now() - timedelta(days=150)
            conn.execute(text("""
                INSERT INTO audit_trail (timestamp)
                VALUES (:timestamp)
            """), {'timestamp': old_date})
        
        # Run cleanup with audit
        results = policy.cleanup_all_zones(
            raw_path=str(self.raw_path),
            cleaned_path=str(self.cleaned_path),
            include_audit=True
        )
        
        # Verify audit was cleaned
        self.assertGreater(results['audit'], 0)


class TestZoneStatistics(unittest.TestCase):
    """Test statistics gathering for zones."""
    
    def setUp(self):
        """Set up test environment."""
        self.temp_dir = tempfile.mkdtemp()
        self.raw_path = Path(self.temp_dir) / 'raw'
        self.raw_path.mkdir(parents=True)
    
    def tearDown(self):
        """Clean up test environment."""
        shutil.rmtree(self.temp_dir)
    
    def create_test_file(self, source: str, days_old: int, size_bytes: int):
        """Create a test file."""
        source_dir = self.raw_path / source
        source_dir.mkdir(exist_ok=True)
        
        file_date = datetime.now() - timedelta(days=days_old)
        timestamp_str = file_date.strftime("%Y%m%d_%H%M%S")
        filename = f"{source}_{timestamp_str}.csv"
        file_path = source_dir / filename
        
        file_path.write_text('x' * size_bytes)
        
        import os
        timestamp = file_date.timestamp()
        os.utime(file_path, (timestamp, timestamp))
        
        return file_path
    
    def test_get_zone_statistics_returns_correct_counts(self):
        """Test that statistics return correct file counts and sizes."""
        policy = RetentionPolicy(raw_retention_days=30)
        
        # Create test files
        self.create_test_file('transactions', 10, 1024)
        self.create_test_file('transactions', 45, 2048)
        self.create_test_file('customers', 20, 512)
        
        # Get statistics
        stats = policy.get_zone_statistics(raw_path=str(self.raw_path))
        
        # Verify raw zone stats
        self.assertEqual(stats['raw']['total_files'], 3)
        self.assertEqual(stats['raw']['total_size_bytes'], 3584)
        self.assertEqual(stats['raw']['files_expired'], 1)  # 45-day old file
    
    def test_statistics_for_empty_zone(self):
        """Test statistics for empty zone."""
        policy = RetentionPolicy()
        
        stats = policy.get_zone_statistics(raw_path=str(self.raw_path))
        
        self.assertEqual(stats['raw']['total_files'], 0)
        self.assertEqual(stats['raw']['total_size_bytes'], 0)
        self.assertEqual(stats['raw']['files_expired'], 0)


if __name__ == '__main__':
    unittest.main()
