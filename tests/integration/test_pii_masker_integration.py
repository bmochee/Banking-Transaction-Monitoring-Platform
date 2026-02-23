"""
Integration tests for PII Masker with database views

Tests the PII masker with realistic data and database view creation.
"""

import pytest
import pandas as pd
from src.security.pii_masker import PIIMasker


class TestPIIMaskerIntegration:
    """Integration tests for PII masker with realistic scenarios."""
    
    @pytest.fixture
    def masker(self):
        """Create PIIMasker instance."""
        return PIIMasker()
    
    @pytest.fixture
    def customer_data(self):
        """Create realistic customer data for testing."""
        return pd.DataFrame({
            'customer_id': ['C001', 'C002', 'C003', 'C004'],
            'full_name': ['John Doe', 'Jane Smith', 'Bob Johnson', 'Alice Williams'],
            'email': [
                'john.doe@example.com',
                'jane.smith@test.org',
                'bob.j@company.co.uk',
                None
            ],
            'phone': [
                '555-123-4567',
                '555-987-6543',
                None,
                '555-111-2222'
            ],
            'account_number': [
                '1234567890',
                '9876543210',
                'ACCT-12345678',
                'ACCT-87654321'
            ],
            'risk_rating': ['Low', 'Medium', 'High', 'Low'],
            'income_bracket': ['50-75K', '75-100K', '100-150K', '50-75K']
        })
    
    def test_mask_customer_data_for_analytics(self, masker, customer_data):
        """Test masking complete customer dataset for analytics."""
        masked_df = masker.apply_masking(customer_data, {
            'full_name': 'name',
            'email': 'email',
            'phone': 'phone',
            'account_number': 'account'
        })
        
        # Verify customer_id and non-PII fields are unchanged
        assert masked_df['customer_id'].tolist() == ['C001', 'C002', 'C003', 'C004']
        assert masked_df['risk_rating'].tolist() == ['Low', 'Medium', 'High', 'Low']
        
        # Verify names are masked
        assert masked_df['full_name'].tolist() == [
            'J*** D***',
            'J*** S***',
            'B*** J***',
            'A*** W***'
        ]
        
        # Verify emails are masked (with null preserved)
        assert masked_df['email'].tolist()[0] == 'j***@example.com'
        assert masked_df['email'].tolist()[1] == 'j***@test.org'
        assert masked_df['email'].tolist()[2] == 'b***@company.co.uk'
        assert pd.isna(masked_df['email'].tolist()[3])
        
        # Verify phones are masked (with null preserved)
        assert masked_df['phone'].tolist()[0] == '***-***-4567'
        assert masked_df['phone'].tolist()[1] == '***-***-6543'
        assert pd.isna(masked_df['phone'].tolist()[2])
        assert masked_df['phone'].tolist()[3] == '***-***-2222'
        
        # Verify account numbers are masked
        assert masked_df['account_number'].tolist() == [
            '******7890',
            '******3210',
            'ACCT-****5678',
            'ACCT-****4321'
        ]
    
    def test_mask_transaction_data(self, masker):
        """Test masking transaction data with account references."""
        transaction_data = pd.DataFrame({
            'transaction_id': ['T001', 'T002', 'T003'],
            'from_account': ['1234567890', 'ACCT-12345678', '9876543210'],
            'to_account': ['9876543210', '1234567890', 'ACCT-87654321'],
            'amount': [100.50, 250.75, 500.00],
            'merchant_category': ['Retail', 'Food', 'Travel']
        })
        
        masked_df = masker.apply_masking(transaction_data, {
            'from_account': 'account',
            'to_account': 'account'
        })
        
        # Verify transaction details are unchanged
        assert masked_df['transaction_id'].tolist() == ['T001', 'T002', 'T003']
        assert masked_df['amount'].tolist() == [100.50, 250.75, 500.00]
        
        # Verify accounts are masked
        assert masked_df['from_account'].tolist() == [
            '******7890',
            'ACCT-****5678',
            '******3210'
        ]
        assert masked_df['to_account'].tolist() == [
            '******3210',
            '******7890',
            'ACCT-****4321'
        ]
    
    def test_partial_masking_for_different_roles(self, masker, customer_data):
        """Test different masking levels for different user roles."""
        # Analyst view - mask all PII
        analyst_view = masker.apply_masking(customer_data, {
            'full_name': 'name',
            'email': 'email',
            'phone': 'phone',
            'account_number': 'account'
        })
        
        # Auditor view - mask only contact info, keep names
        auditor_view = masker.apply_masking(customer_data, {
            'email': 'email',
            'phone': 'phone',
            'account_number': 'account'
        })
        
        # Verify analyst view has all PII masked
        assert analyst_view['full_name'].tolist()[0] == 'J*** D***'
        assert analyst_view['email'].tolist()[0] == 'j***@example.com'
        
        # Verify auditor view keeps names but masks contact info
        assert auditor_view['full_name'].tolist()[0] == 'John Doe'
        assert auditor_view['email'].tolist()[0] == 'j***@example.com'
    
    def test_create_masked_view_sql_for_customers(self, masker):
        """Test SQL generation for customer masked view."""
        sql = masker.create_masked_view_sql(
            source_table='dim_customer',
            view_name='vw_customers_masked',
            pii_columns={
                'full_name': 'name',
                'email': 'email',
                'phone': 'phone'
            },
            additional_columns=['customer_id', 'risk_rating', 'income_bracket']
        )
        
        # Verify SQL structure
        assert 'CREATE OR REPLACE VIEW vw_customers_masked' in sql
        assert 'FROM dim_customer' in sql
        assert 'customer_id' in sql
        assert 'risk_rating' in sql
        assert 'income_bracket' in sql
    
    def test_masking_preserves_dataframe_structure(self, masker, customer_data):
        """Test that masking preserves DataFrame structure and types."""
        original_shape = customer_data.shape
        original_columns = customer_data.columns.tolist()
        original_dtypes = customer_data.dtypes.to_dict()
        
        masked_df = masker.apply_masking(customer_data, {
            'full_name': 'name',
            'email': 'email'
        })
        
        # Verify shape is preserved
        assert masked_df.shape == original_shape
        
        # Verify columns are preserved
        assert masked_df.columns.tolist() == original_columns
        
        # Verify data types are preserved (all should be object/string)
        for col in ['full_name', 'email']:
            assert masked_df[col].dtype == original_dtypes[col]
    
    def test_masking_large_dataset(self, masker):
        """Test masking performance with larger dataset."""
        # Create a larger dataset
        large_data = pd.DataFrame({
            'customer_id': [f'C{i:06d}' for i in range(1000)],
            'email': [f'user{i}@example.com' for i in range(1000)],
            'phone': [f'555-{i:03d}-{i:04d}' for i in range(1000)],
            'account': [f'{1000000000 + i}' for i in range(1000)]
        })
        
        masked_df = masker.apply_masking(large_data, {
            'email': 'email',
            'phone': 'phone',
            'account': 'account'
        })
        
        # Verify all records are masked
        assert len(masked_df) == 1000
        assert all(email.startswith('u***@') for email in masked_df['email'])
        assert all(phone.startswith('***-') for phone in masked_df['phone'])
        assert all(account.startswith('******') for account in masked_df['account'])
    
    def test_masking_with_mixed_data_quality(self, masker):
        """Test masking with various data quality issues."""
        messy_data = pd.DataFrame({
            'email': [
                'valid@example.com',
                'invalid-email',
                '',
                None,
                'another@test.org'
            ],
            'phone': [
                '555-123-4567',
                '123',  # Too short
                '',
                None,
                '555-987-6543'
            ],
            'account': [
                '1234567890',
                'ABC',  # Too short
                '',
                None,
                'ACCT-12345678'
            ]
        })
        
        masked_df = masker.apply_masking(messy_data, {
            'email': 'email',
            'phone': 'phone',
            'account': 'account'
        })
        
        # Verify valid data is masked
        assert masked_df['email'].tolist()[0] == 'v***@example.com'
        assert masked_df['phone'].tolist()[0] == '***-***-4567'
        assert masked_df['account'].tolist()[0] == '******7890'
        
        # Verify invalid/short data is handled gracefully
        assert masked_df['email'].tolist()[1] == 'invalid-email'  # No @ sign
        assert masked_df['phone'].tolist()[1] == '***'  # Too short
        assert masked_df['account'].tolist()[2] == ''  # Empty preserved
        
        # Verify nulls are preserved
        assert pd.isna(masked_df['email'].tolist()[3])
        assert pd.isna(masked_df['phone'].tolist()[3])
        assert pd.isna(masked_df['account'].tolist()[3])


class TestPIIMaskerRealWorldScenarios:
    """Test real-world scenarios for PII masking."""
    
    @pytest.fixture
    def masker(self):
        """Create PIIMasker instance."""
        return PIIMasker()
    
    def test_analytics_dashboard_data_preparation(self, masker):
        """Test preparing data for analytics dashboard with PII masking."""
        # Simulate data for analytics dashboard
        dashboard_data = pd.DataFrame({
            'customer_id': ['C001', 'C002', 'C003'],
            'full_name': ['John Doe', 'Jane Smith', 'Bob Johnson'],
            'email': ['john@example.com', 'jane@test.org', 'bob@company.com'],
            'total_transactions': [45, 67, 23],
            'total_amount': [12500.50, 34200.75, 8900.25],
            'risk_score': [0.15, 0.45, 0.78],
            'account_number': ['1234567890', '9876543210', 'ACCT-11223344']
        })
        
        # Mask PII for dashboard
        masked_dashboard = masker.apply_masking(dashboard_data, {
            'full_name': 'name',
            'email': 'email',
            'account_number': 'account'
        })
        
        # Verify analytics metrics are preserved
        assert masked_dashboard['total_transactions'].sum() == 135
        assert masked_dashboard['total_amount'].sum() == pytest.approx(55601.50)
        
        # Verify PII is masked
        assert all('***' in name for name in masked_dashboard['full_name'])
        assert all('***@' in email for email in masked_dashboard['email'])
        assert all('***' in account for account in masked_dashboard['account_number'])
    
    def test_export_for_third_party_analytics(self, masker):
        """Test preparing data export for third-party analytics with full anonymization."""
        export_data = pd.DataFrame({
            'customer_id': ['C001', 'C002', 'C003'],
            'full_name': ['John Doe', 'Jane Smith', 'Bob Johnson'],
            'email': ['john@example.com', 'jane@test.org', 'bob@company.com'],
            'phone': ['555-123-4567', '555-987-6543', '555-111-2222'],
            'account_number': ['1234567890', '9876543210', 'ACCT-11223344'],
            'transaction_count': [10, 20, 15],
            'avg_transaction_amount': [125.50, 342.75, 89.25]
        })
        
        # Mask all PII fields
        anonymized_export = masker.apply_masking(export_data, {
            'full_name': 'name',
            'email': 'email',
            'phone': 'phone',
            'account_number': 'account'
        })
        
        # Verify no PII is exposed
        for name in anonymized_export['full_name']:
            assert '***' in name
            assert len(name.replace('***', '').replace(' ', '')) <= 2  # Only initials
        
        for email in anonymized_export['email']:
            assert '***@' in email
        
        for phone in anonymized_export['phone']:
            assert '***' in phone
        
        for account in anonymized_export['account_number']:
            assert '***' in account
        
        # Verify analytics data is intact
        assert anonymized_export['transaction_count'].tolist() == [10, 20, 15]
        assert anonymized_export['avg_transaction_amount'].tolist() == [125.50, 342.75, 89.25]
