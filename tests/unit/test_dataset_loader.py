"""
Unit tests for the dataset loader module.
"""

import pytest
import pandas as pd
from pathlib import Path
import tempfile
import shutil
from src.data_loading.dataset_loader import DatasetLoader


class TestDatasetLoader:
    """Test suite for DatasetLoader class."""
    
    def test_load_all_files(self):
        """Test that all CSV files are loaded correctly."""
        loader = DatasetLoader()
        data = loader.load_all_files()
        
        # Check that key tables are loaded
        assert 'customers' in data
        assert 'accounts' in data
        assert 'transactions' in data
        assert 'loans' in data
        
        # Check that data is not empty
        assert len(data['customers']) > 0
        assert len(data['accounts']) > 0
        assert len(data['transactions']) > 0
        
        # Check that DataFrames have expected columns
        assert 'CustomerID' in data['customers'].columns
        assert 'AccountID' in data['accounts'].columns
        assert 'TransactionID' in data['transactions'].columns
    
    def test_referential_integrity_validation(self):
        """Test that referential integrity validation works."""
        loader = DatasetLoader()
        loader.load_all_files()
        
        is_valid, errors = loader.validate_referential_integrity()
        
        # The dataset should have valid referential integrity
        assert is_valid, f"Referential integrity errors found: {errors}"
        assert len(errors) == 0
    
    def test_profiling_report_generation(self):
        """Test that profiling report is generated correctly."""
        loader = DatasetLoader()
        loader.load_all_files()
        
        report = loader.generate_profiling_report()
        
        # Check that report contains expected sections
        assert "DATA PROFILING REPORT" in report
        assert "TABLE SUMMARIES" in report
        assert "REFERENTIAL INTEGRITY" in report
        assert "TABLE RELATIONSHIPS" in report
        
        # Check that report contains table information
        assert "CUSTOMERS" in report
        assert "ACCOUNTS" in report
        assert "TRANSACTIONS" in report
    
    def test_copy_to_raw_zone(self):
        """Test that data is copied to raw zone correctly."""
        # Create a temporary directory for testing
        with tempfile.TemporaryDirectory() as temp_dir:
            loader = DatasetLoader(raw_zone_path=temp_dir)
            loader.load_all_files()
            
            raw_files = loader.copy_to_raw_zone()
            
            # Check that files were created
            assert len(raw_files) > 0
            
            # Check that key tables were copied
            assert 'customers' in raw_files
            assert 'accounts' in raw_files
            assert 'transactions' in raw_files
            
            # Verify files exist
            for table_name, file_path in raw_files.items():
                assert Path(file_path).exists(), f"File not found: {file_path}"
                
                # Verify file is not empty
                df = pd.read_csv(file_path)
                assert len(df) > 0, f"File is empty: {file_path}"
    
    def test_check_foreign_key(self):
        """Test the foreign key checking method."""
        loader = DatasetLoader()
        loader.load_all_files()
        
        # Test valid foreign key relationship
        invalid_count = loader._check_foreign_key(
            'accounts', 'CustomerID',
            'customers', 'CustomerID'
        )
        
        # Should have no invalid references
        assert invalid_count == 0
    
    def test_data_types(self):
        """Test that loaded data has correct data types."""
        loader = DatasetLoader()
        data = loader.load_all_files()
        
        # Check numeric columns
        assert pd.api.types.is_numeric_dtype(data['accounts']['Balance'])
        assert pd.api.types.is_numeric_dtype(data['transactions']['Amount'])
        assert pd.api.types.is_numeric_dtype(data['loans']['PrincipalAmount'])
        
        # Check ID columns are integers
        assert pd.api.types.is_integer_dtype(data['customers']['CustomerID'])
        assert pd.api.types.is_integer_dtype(data['accounts']['AccountID'])
        assert pd.api.types.is_integer_dtype(data['transactions']['TransactionID'])


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
