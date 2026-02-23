#!/usr/bin/env python3
"""Load all data from Dataset folder into the data warehouse.

This script loads all CSV files from the Dataset folder, processes them through
the ETL pipeline, and loads them into the PostgreSQL data warehouse.
"""

import os
import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent))

import pandas as pd
from datetime import datetime
from src.data_loading.dataset_loader import DatasetLoader
from src.storage.raw_zone import RawZoneStorage
from src.storage.data_warehouse import DataWarehouse
from src.etl.dimension_loader import DimensionLoader
from src.etl.fact_loader import FactLoader


def main():
    """Load all data from Dataset folder."""
    print("=" * 80)
    print("LOADING ALL DATA FROM DATASET FOLDER")
    print("=" * 80)
    
    # Get database connection string
    db_url = os.getenv(
        'DATABASE_URL',
        'postgresql://banking_user:banking_pass@localhost:5432/banking_dw'
    )
    
    print(f"\n1. Loading data from Dataset folder...")
    loader = DatasetLoader('Dataset')
    datasets = loader.load_all_files()
    
    print(f"\n   Loaded datasets:")
    for name, df in datasets.items():
        print(f"   - {name}: {len(df)} records")
    
    # Initialize components
    print(f"\n2. Initializing data warehouse connection...")
    dw = DataWarehouse(db_url)
    print(f"   ✓ Connected to database")
    
    # Load dimensions
    print(f"\n3. Loading dimension tables...")
    dim_loader = DimensionLoader(dw)
    
    # Load dim_customer
    if 'customers' in datasets:
        customers_df = datasets['customers'].copy()
        # Rename columns to match expected format
        customers_df = customers_df.rename(columns={
            'CustomerID': 'customer_id',
            'FullName': 'full_name',
            'DateOfBirth': 'date_of_birth',
            'IncomeBracket': 'income_bracket',
            'RiskRating': 'risk_rating',
            'KYCStatus': 'kyc_status'
        })
        # Convert customer_id to string to match database VARCHAR type
        customers_df['customer_id'] = customers_df['customer_id'].astype(str)
        # Replace NaT with None for date columns - convert to object first
        if 'date_of_birth' in customers_df.columns:
            customers_df['date_of_birth'] = pd.to_datetime(customers_df['date_of_birth'], errors='coerce')
            customers_df['date_of_birth'] = customers_df['date_of_birth'].astype(object).where(customers_df['date_of_birth'].notna(), None)
        count = dim_loader.load_dim_customer(customers_df)
        print(f"   ✓ dim_customer: {count} records loaded")
    
    # Load dim_account
    if 'accounts' in datasets and 'account_types' in datasets and 'account_statuses' in datasets:
        accounts_df = datasets['accounts'].copy()
        account_types_df = datasets['account_types']
        account_statuses_df = datasets['account_statuses']
        
        # Join with reference tables to get names
        accounts_df = accounts_df.merge(
            account_types_df[['AccountTypeID', 'TypeName']],
            on='AccountTypeID',
            how='left'
        )
        accounts_df = accounts_df.merge(
            account_statuses_df[['AccountStatusID', 'StatusName']],
            on='AccountStatusID',
            how='left'
        )
        
        accounts_df = accounts_df.rename(columns={
            'AccountID': 'account_id',
            'TypeName': 'account_type',
            'StatusName': 'account_status',
            'OpeningDate': 'opening_date',
            'CustomerID': 'customer_id'
        })
        # Convert IDs to string to match database VARCHAR type
        accounts_df['account_id'] = accounts_df['account_id'].astype(str)
        accounts_df['customer_id'] = accounts_df['customer_id'].astype(str)
        # Replace NaT with None for date columns - convert to object first
        if 'opening_date' in accounts_df.columns:
            accounts_df['opening_date'] = pd.to_datetime(accounts_df['opening_date'], errors='coerce')
            accounts_df['opening_date'] = accounts_df['opening_date'].astype(object).where(accounts_df['opening_date'].notna(), None)
        count = dim_loader.load_dim_account(accounts_df)
        print(f"   ✓ dim_account: {count} records loaded")
    
    # Load dim_channel (reference data)
    channels_df = pd.DataFrame({
        'channel_id': ['ATM', 'Online', 'Branch', 'Mobile', 'Phone'],
        'channel_name': ['ATM', 'Online Banking', 'Branch', 'Mobile App', 'Phone Banking'],
        'channel_type': ['Self-Service', 'Digital', 'In-Person', 'Digital', 'Assisted']
    })
    count = dim_loader.load_dim_channel(channels_df)
    print(f"   ✓ dim_channel: {count} records loaded")
    
    # Load dim_date (2023-2024)
    from datetime import date
    print(f"   ✓ dim_date: Loading 2023-2024...")
    count = dim_loader.load_dim_date(date(2023, 1, 1), date(2024, 12, 31))
    print(f"   ✓ dim_date: {count} records loaded")
    
    # Load fact_transactions
    print(f"\n4. Loading fact table...")
    if 'transactions' in datasets:
        transactions_df = datasets['transactions'].copy()
        
        # Join with accounts to get customer_id
        # Use the accounts data we already have
        if 'accounts' in datasets:
            accounts_lookup = datasets['accounts'][['AccountID', 'CustomerID']].copy()
            transactions_df = transactions_df.merge(
                accounts_lookup,
                left_on='AccountOriginID',
                right_on='AccountID',
                how='left'
            )
        
        transactions_df = transactions_df.rename(columns={
            'TransactionID': 'transaction_id',
            'CustomerID': 'customer_id',
            'AccountOriginID': 'account_id',
            'Amount': 'amount',
            'TransactionDate': 'transaction_date',
            'BranchID': 'channel_id',  # Using BranchID as channel for now
            'Description': 'merchant_category'
        })
        # Convert IDs to string to match database VARCHAR type
        transactions_df['transaction_id'] = transactions_df['transaction_id'].astype(str)
        transactions_df['customer_id'] = transactions_df['customer_id'].astype(str)
        transactions_df['account_id'] = transactions_df['account_id'].astype(str)
        # Map BranchID to channel - for now use 'Branch' as channel
        transactions_df['channel_id'] = 'Branch'
        
        fact_loader = FactLoader(dw, dim_loader)
        execution_id = f"full_load_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        stats = fact_loader.load_fact_transactions(transactions_df, execution_id)
        print(f"   ✓ fact_transactions: {stats['records_loaded']} records loaded")
        if stats['records_rejected'] > 0:
            print(f"   ⚠ {stats['records_rejected']} records rejected (missing FKs)")
    
    # Verify data
    print(f"\n5. Verifying data in warehouse...")
    with dw.engine.connect() as conn:
        from sqlalchemy import text
        
        result = conn.execute(text("SELECT COUNT(*) FROM dim_customer")).scalar()
        print(f"   ✓ dim_customer: {result} records")
        
        result = conn.execute(text("SELECT COUNT(*) FROM dim_account")).scalar()
        print(f"   ✓ dim_account: {result} records")
        
        result = conn.execute(text("SELECT COUNT(*) FROM dim_channel")).scalar()
        print(f"   ✓ dim_channel: {result} records")
        
        result = conn.execute(text("SELECT COUNT(*) FROM dim_date")).scalar()
        print(f"   ✓ dim_date: {result} records")
        
        result = conn.execute(text("SELECT COUNT(*) FROM fact_transactions")).scalar()
        print(f"   ✓ fact_transactions: {result} records")
    
    print("\n" + "=" * 80)
    print("✓ ALL DATA LOADED SUCCESSFULLY!")
    print("=" * 80)
    print("\nYou can now query the data warehouse in pgAdmin 4")
    print("Try this query:")
    print("""
    SELECT 
        d.full_date,
        c.channel_name,
        COUNT(*) as transaction_count,
        SUM(f.amount) as total_volume
    FROM fact_transactions f
    JOIN dim_date d ON f.date_sk = d.date_sk
    JOIN dim_channel c ON f.channel_sk = c.channel_sk
    GROUP BY d.full_date, c.channel_name
    ORDER BY d.full_date DESC
    LIMIT 10;
    """)
    
    dw.close()


if __name__ == '__main__':
    try:
        main()
    except Exception as e:
        print(f"\n✗ Error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
