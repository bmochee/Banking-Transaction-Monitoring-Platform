"""
Unit tests for PII Masker

Tests masking functionality for emails, phone numbers, account numbers, and names.
"""

import pytest
import pandas as pd
from src.security.pii_masker import PIIMasker


class TestPIIMasker:
    """Test suite for PIIMasker class."""
    
    @pytest.fixture
    def masker(self):
        """Create PIIMasker instance for testing."""
        return PIIMasker()
    
    # Email masking tests
    def test_mask_email_standard(self, masker):
        """Test masking of standard email addresses."""
        assert masker.mask_email("john.doe@example.com") == "j***@example.com"
        assert masker.mask_email("alice@test.org") == "a***@test.org"
        assert masker.mask_email("bob.smith@company.co.uk") == "b***@company.co.uk"
    
    def test_mask_email_single_char(self, masker):
        """Test masking of email with single character local part."""
        assert masker.mask_email("a@example.com") == "a***@example.com"
    
    def test_mask_email_empty(self, masker):
        """Test masking of empty or null email."""
        assert masker.mask_email("") == ""
        assert masker.mask_email(None) is None
        assert pd.isna(masker.mask_email(pd.NA))
    
    def test_mask_email_invalid(self, masker):
        """Test masking of invalid email (no @ sign)."""
        assert masker.mask_email("notanemail") == "notanemail"
        assert masker.mask_email("no-at-sign.com") == "no-at-sign.com"
    
    # Phone masking tests
    def test_mask_phone_with_dashes(self, masker):
        """Test masking of phone numbers with dashes."""
        assert masker.mask_phone("555-123-4567") == "***-***-4567"
        assert masker.mask_phone("1-555-123-4567") == "***-***-***-4567"
    
    def test_mask_phone_no_separators(self, masker):
        """Test masking of phone numbers without separators."""
        assert masker.mask_phone("5551234567") == "******4567"
        assert masker.mask_phone("15551234567") == "*******4567"
    
    def test_mask_phone_with_dots(self, masker):
        """Test masking of phone numbers with dots."""
        assert masker.mask_phone("555.123.4567") == "***.***.4567"
    
    def test_mask_phone_with_spaces(self, masker):
        """Test masking of phone numbers with spaces."""
        assert masker.mask_phone("555 123 4567") == "*** *** 4567"
    
    def test_mask_phone_short(self, masker):
        """Test masking of short phone numbers."""
        assert masker.mask_phone("123") == "***"
        assert masker.mask_phone("12") == "***"
    
    def test_mask_phone_empty(self, masker):
        """Test masking of empty or null phone."""
        assert masker.mask_phone("") == ""
        assert masker.mask_phone(None) is None
    
    # Account number masking tests
    def test_mask_account_standard(self, masker):
        """Test masking of standard account numbers."""
        assert masker.mask_account_number("1234567890") == "******7890"
        assert masker.mask_account_number("9876543210") == "******3210"
    
    def test_mask_account_with_prefix(self, masker):
        """Test masking of account numbers with prefix."""
        assert masker.mask_account_number("ACCT-12345678") == "ACCT-****5678"
        assert masker.mask_account_number("ACC-1234") == "ACC-****"
    
    def test_mask_account_short(self, masker):
        """Test masking of short account numbers."""
        assert masker.mask_account_number("123") == "****"
        assert masker.mask_account_number("1234") == "****"
    
    def test_mask_account_empty(self, masker):
        """Test masking of empty or null account."""
        assert masker.mask_account_number("") == ""
        assert masker.mask_account_number(None) is None
    
    # Name masking tests
    def test_mask_name_full(self, masker):
        """Test masking of full names."""
        assert masker.mask_name("John Doe") == "J*** D***"
        assert masker.mask_name("Mary Jane Smith") == "M*** J*** S***"
    
    def test_mask_name_single(self, masker):
        """Test masking of single names."""
        assert masker.mask_name("Madonna") == "M***"
    
    def test_mask_name_empty(self, masker):
        """Test masking of empty or null names."""
        assert masker.mask_name("") == ""
        assert masker.mask_name(None) is None
    
    # DataFrame masking tests
    def test_apply_masking_email(self, masker):
        """Test applying email masking to DataFrame."""
        df = pd.DataFrame({
            'customer_id': ['C001', 'C002'],
            'email': ['john@example.com', 'jane@test.org']
        })
        
        masked_df = masker.apply_masking(df, {'email': 'email'})
        
        assert masked_df['email'].tolist() == ['j***@example.com', 'j***@test.org']
        assert masked_df['customer_id'].tolist() == ['C001', 'C002']
    
    def test_apply_masking_multiple_columns(self, masker):
        """Test applying masking to multiple columns."""
        df = pd.DataFrame({
            'customer_id': ['C001', 'C002'],
            'email': ['john@example.com', 'jane@test.org'],
            'phone': ['555-123-4567', '555-987-6543'],
            'account': ['1234567890', '9876543210']
        })
        
        masked_df = masker.apply_masking(df, {
            'email': 'email',
            'phone': 'phone',
            'account': 'account'
        })
        
        assert masked_df['email'].tolist() == ['j***@example.com', 'j***@test.org']
        assert masked_df['phone'].tolist() == ['***-***-4567', '***-***-6543']
        assert masked_df['account'].tolist() == ['******7890', '******3210']
    
    def test_apply_masking_inplace(self, masker):
        """Test applying masking in place."""
        df = pd.DataFrame({
            'email': ['john@example.com', 'jane@test.org']
        })
        
        original_id = id(df)
        result = masker.apply_masking(df, {'email': 'email'}, inplace=True)
        
        assert id(result) == original_id
        assert result['email'].tolist() == ['j***@example.com', 'j***@test.org']
    
    def test_apply_masking_not_inplace(self, masker):
        """Test applying masking returns a copy."""
        df = pd.DataFrame({
            'email': ['john@example.com']
        })
        
        original_id = id(df)
        result = masker.apply_masking(df, {'email': 'email'}, inplace=False)
        
        assert id(result) != original_id
        assert df['email'].tolist() == ['john@example.com']  # Original unchanged
        assert result['email'].tolist() == ['j***@example.com']
    
    def test_apply_masking_missing_column(self, masker):
        """Test error when column doesn't exist."""
        df = pd.DataFrame({'customer_id': ['C001']})
        
        with pytest.raises(KeyError, match="Column 'email' not found"):
            masker.apply_masking(df, {'email': 'email'})
    
    def test_apply_masking_invalid_type(self, masker):
        """Test error when masking type is invalid."""
        df = pd.DataFrame({'email': ['john@example.com']})
        
        with pytest.raises(ValueError, match="Unknown masking type 'invalid'"):
            masker.apply_masking(df, {'email': 'invalid'})
    
    def test_apply_masking_with_nulls(self, masker):
        """Test masking DataFrame with null values."""
        df = pd.DataFrame({
            'email': ['john@example.com', None, 'jane@test.org'],
            'phone': ['555-123-4567', '555-987-6543', None]
        })
        
        masked_df = masker.apply_masking(df, {
            'email': 'email',
            'phone': 'phone'
        })
        
        assert masked_df['email'].tolist()[0] == 'j***@example.com'
        assert pd.isna(masked_df['email'].tolist()[1])
        assert masked_df['email'].tolist()[2] == 'j***@test.org'
        
        assert masked_df['phone'].tolist()[0] == '***-***-4567'
        assert masked_df['phone'].tolist()[1] == '***-***-6543'
        assert pd.isna(masked_df['phone'].tolist()[2])
    
    # SQL view generation tests
    def test_create_masked_view_sql_basic(self, masker):
        """Test SQL generation for masked view."""
        sql = masker.create_masked_view_sql(
            'dim_customer',
            'vw_customers_masked',
            {'email': 'email', 'phone': 'phone'}
        )
        
        assert 'CREATE OR REPLACE VIEW vw_customers_masked' in sql
        assert 'FROM dim_customer' in sql
        assert 'email' in sql
        assert 'phone' in sql
    
    def test_create_masked_view_sql_with_columns(self, masker):
        """Test SQL generation with specific columns."""
        sql = masker.create_masked_view_sql(
            'dim_customer',
            'vw_customers_masked',
            {'email': 'email'},
            ['customer_id', 'full_name']
        )
        
        assert 'CREATE OR REPLACE VIEW vw_customers_masked' in sql
        assert 'customer_id' in sql
        assert 'full_name' in sql


class TestPIIMaskerEdgeCases:
    """Test edge cases and special scenarios."""
    
    @pytest.fixture
    def masker(self):
        """Create PIIMasker instance for testing."""
        return PIIMasker()
    
    def test_mask_email_with_plus_sign(self, masker):
        """Test masking email with plus sign (common in Gmail)."""
        assert masker.mask_email("john+test@example.com") == "j***@example.com"
    
    def test_mask_phone_with_country_code(self, masker):
        """Test masking phone with country code."""
        assert masker.mask_phone("+1-555-123-4567") == "***-***-***-4567"
        assert masker.mask_phone("+44 20 1234 5678") == "*** *** *** 5678"
    
    def test_mask_account_alphanumeric(self, masker):
        """Test masking alphanumeric account numbers."""
        assert masker.mask_account_number("ABC123XYZ789") == "********Z789"
    
    def test_mask_name_with_middle_initial(self, masker):
        """Test masking name with middle initial."""
        assert masker.mask_name("John Q. Doe") == "J*** Q*** D***"
    
    def test_apply_masking_empty_dataframe(self, masker):
        """Test masking empty DataFrame."""
        df = pd.DataFrame(columns=['email', 'phone'])
        masked_df = masker.apply_masking(df, {'email': 'email', 'phone': 'phone'})
        
        assert len(masked_df) == 0
        assert list(masked_df.columns) == ['email', 'phone']
