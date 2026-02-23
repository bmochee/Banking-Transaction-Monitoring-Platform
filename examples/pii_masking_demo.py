"""
PII Masking Demo

Demonstrates the use of PIIMasker for protecting sensitive customer data
in analytics views and non-production environments.
"""

import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

import pandas as pd
from src.security.pii_masker import PIIMasker


def main():
    """Demonstrate PII masking capabilities."""
    
    print("=" * 80)
    print("PII Masking Demo - Banking Transaction Monitoring Platform")
    print("=" * 80)
    print()
    
    # Create PIIMasker instance
    masker = PIIMasker()
    
    # Sample customer data with PII
    print("1. Original Customer Data (with PII):")
    print("-" * 80)
    customer_data = pd.DataFrame({
        'customer_id': ['C001', 'C002', 'C003', 'C004'],
        'full_name': ['John Doe', 'Jane Smith', 'Bob Johnson', 'Alice Williams'],
        'email': [
            'john.doe@example.com',
            'jane.smith@test.org',
            'bob.johnson@company.co.uk',
            'alice.w@bank.com'
        ],
        'phone': [
            '555-123-4567',
            '555-987-6543',
            '555-111-2222',
            '555-444-5555'
        ],
        'account_number': [
            '1234567890',
            '9876543210',
            'ACCT-12345678',
            'ACCT-87654321'
        ],
        'risk_rating': ['Low', 'Medium', 'High', 'Low'],
        'total_balance': [15000.50, 45000.75, 8500.25, 32000.00]
    })
    
    print(customer_data.to_string(index=False))
    print()
    
    # Mask PII for analytics
    print("2. Masked Customer Data (for Analytics):")
    print("-" * 80)
    masked_data = masker.apply_masking(customer_data, {
        'full_name': 'name',
        'email': 'email',
        'phone': 'phone',
        'account_number': 'account'
    })
    
    print(masked_data.to_string(index=False))
    print()
    
    # Demonstrate individual masking functions
    print("3. Individual Masking Examples:")
    print("-" * 80)
    
    print(f"Email masking:")
    print(f"  Original: john.doe@example.com")
    print(f"  Masked:   {masker.mask_email('john.doe@example.com')}")
    print()
    
    print(f"Phone masking:")
    print(f"  Original: 555-123-4567")
    print(f"  Masked:   {masker.mask_phone('555-123-4567')}")
    print()
    
    print(f"Account number masking:")
    print(f"  Original: 1234567890")
    print(f"  Masked:   {masker.mask_account_number('1234567890')}")
    print()
    
    print(f"Name masking:")
    print(f"  Original: John Doe")
    print(f"  Masked:   {masker.mask_name('John Doe')}")
    print()
    
    # Demonstrate partial masking for different roles
    print("4. Role-Based Masking:")
    print("-" * 80)
    
    print("Analyst View (all PII masked):")
    analyst_view = masker.apply_masking(customer_data, {
        'full_name': 'name',
        'email': 'email',
        'phone': 'phone',
        'account_number': 'account'
    })
    print(analyst_view[['customer_id', 'full_name', 'email', 'risk_rating']].to_string(index=False))
    print()
    
    print("Auditor View (names visible, contact info masked):")
    auditor_view = masker.apply_masking(customer_data, {
        'email': 'email',
        'phone': 'phone',
        'account_number': 'account'
    })
    print(auditor_view[['customer_id', 'full_name', 'email', 'risk_rating']].to_string(index=False))
    print()
    
    # Demonstrate SQL view generation
    print("5. SQL Masked View Generation:")
    print("-" * 80)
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
    print(sql)
    print()
    
    # Summary
    print("=" * 80)
    print("Summary:")
    print("-" * 80)
    print("✓ PII fields (names, emails, phones, accounts) are masked")
    print("✓ Non-PII fields (IDs, risk ratings, balances) remain unchanged")
    print("✓ Analytics and aggregations can still be performed")
    print("✓ Different masking levels can be applied for different user roles")
    print("✓ SQL views can be generated for database-level masking")
    print("=" * 80)


if __name__ == "__main__":
    main()
