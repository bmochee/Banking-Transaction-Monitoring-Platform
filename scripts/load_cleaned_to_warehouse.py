#!/usr/bin/env python3
"""Load cleaned data to data warehouse with optimized batch operations.

This script loads cleaned data from the Cleaned zone into PostgreSQL
using bulk operations for much faster performance.
"""

import os
import sys
from pathlib import Path
from datetime import datetime, date

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent))

import pandas as pd
from sqlalchemy import text
from src.storage.cleaned_zone import CleanedZoneStorage
from src.storage.data_warehouse import DataWarehouse
from src.data_loading.dataset_loader import DatasetLoader


def print_section(title):
    """Print a formatted section header."""
    print("\n" + "=" * 80)
    print(f"  {title}")
    print("=" * 80 + "\n")


def load_dimensions_bulk(dw: DataWarehouse, datasets: dict):
    """Load dimension tables using bulk inserts."""
    print_section("LOADING DIMENSION TABLES")
    
    # Load dim_customer
    print("1. Loading dim_customer...")
    if 'customers' in datasets and 'customer_types' in datasets:
        customers_df = datasets['customers'].copy()
        customer_types_df = datasets['customer_types']
        
        # Join with customer types to get type name
        customers_df = customers_df.merge(
            customer_types_df[['CustomerTypeID', 'TypeName']],
            on='CustomerTypeID',
            how='left'
        )
        
        # Create full_name from FirstName and LastName
        customers_df['full_name'] = customers_df['FirstName'] + ' ' + customers_df['LastName']
        
        # Rename and prepare columns
        customers_df = customers_df.rename(columns={
            'CustomerID': 'customer_id',
            'DateOfBirth': 'date_of_birth'
        })
        
        # Add default values for missing columns
        customers_df['income_bracket'] = customers_df['TypeName'].map({
            'Individual': 'Medium',
            'Small Business': 'High',
            'Large Enterprise': 'Very High'
        }).fillna('Medium')
        
        customers_df['risk_rating'] = customers_df['TypeName'].map({
            'Individual': 'Low',
            'Small Business': 'Medium',
            'Large Enterprise': 'Low'
        }).fillna('Low')
        
        customers_df['kyc_status'] = 'Verified'
        
        # Convert types
        customers_df['customer_id'] = customers_df['customer_id'].astype('int64')
        customers_df['date_of_birth'] = pd.to_datetime(customers_df['date_of_birth'], errors='coerce')
        customers_df['date_of_birth'] = customers_df['date_of_birth'].astype(object).where(
            customers_df['date_of_birth'].notna(), None
        )
        customers_df['effective_date'] = date.today()
        customers_df['is_current'] = True
        customers_df['created_at'] = datetime.now()
        customers_df['updated_at'] = datetime.now()
        
        # Select only columns that exist in dim_customer table
        dim_customer_cols = [
            'customer_id', 'full_name', 'date_of_birth', 'income_bracket',
            'risk_rating', 'kyc_status', 'effective_date', 'is_current',
            'created_at', 'updated_at'
        ]
        customers_to_load = customers_df[dim_customer_cols].copy()
        
        # Bulk insert using pandas to_sql
        with dw.engine.begin() as conn:
            customers_to_load.to_sql(
                'dim_customer',
                conn,
                if_exists='append',
                index=False,
                method='multi',
                chunksize=500
            )
        print(f"   [OK] Loaded {len(customers_to_load):,} customers")
    
    # Load dim_account
    print("\n2. Loading dim_account...")
    if 'accounts' in datasets and 'account_types' in datasets and 'account_statuses' in datasets:
        accounts_df = datasets['accounts'].copy()
        account_types_df = datasets['account_types']
        account_statuses_df = datasets['account_statuses']
        
        # Join with reference tables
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
        
        # Convert types
        accounts_df['account_id'] = accounts_df['account_id'].astype('int64')
        accounts_df['customer_id'] = accounts_df['customer_id'].astype('int64')
        # Convert to date objects properly
        accounts_df['opening_date'] = pd.to_datetime(accounts_df['opening_date'], errors='coerce')
        accounts_df['opening_date'] = accounts_df['opening_date'].apply(lambda x: x.date() if pd.notna(x) else None)
        accounts_df['created_at'] = datetime.now()
        
        # Drop duplicates based on account_id (keep first occurrence)
        accounts_df = accounts_df.drop_duplicates(subset=['account_id'], keep='first')
        
        # Bulk insert
        with dw.engine.begin() as conn:
            accounts_df[['account_id', 'account_type', 'account_status', 'opening_date', 'customer_id', 'created_at']].to_sql(
                'dim_account',
                conn,
                if_exists='append',
                index=False,
                method='multi',
                chunksize=500
            )
        print(f"   [OK] Loaded {len(accounts_df):,} accounts")
    
    # Load dim_channel
    print("\n3. Loading dim_channel...")
    channels_df = pd.DataFrame({
        'channel_id': ['ATM', 'Online', 'Branch', 'Mobile', 'Phone'],
        'channel_name': ['ATM', 'Online Banking', 'Branch', 'Mobile App', 'Phone Banking'],
        'channel_type': ['Self-Service', 'Digital', 'In-Person', 'Digital', 'Assisted'],
        'created_at': [datetime.now()] * 5
    })
    
    with dw.engine.begin() as conn:
        channels_df.to_sql(
            'dim_channel',
            conn,
            if_exists='append',
            index=False,
            method='multi'
        )
    print(f"   [OK] Loaded {len(channels_df):,} channels")
    
    # Load dim_date (2018-2030 to cover all transaction dates including future dates)
    print("\n4. Loading dim_date...")
    start_date = date(2018, 1, 1)
    end_date = date(2030, 12, 31)
    
    date_records = []
    current_date = start_date
    while current_date <= end_date:
        date_sk = int(current_date.strftime("%Y%m%d"))
        day_of_week = current_date.weekday() + 1
        day_of_month = current_date.day
        day_of_year = current_date.timetuple().tm_yday
        week_of_year = current_date.isocalendar()[1]
        month = current_date.month
        quarter = (month - 1) // 3 + 1
        year = current_date.year
        is_weekend = day_of_week in [6, 7]
        
        date_records.append({
            'date_sk': date_sk,
            'full_date': current_date,
            'day_of_week': day_of_week,
            'day_of_month': day_of_month,
            'day_of_year': day_of_year,
            'week_of_year': week_of_year,
            'month': month,
            'quarter': quarter,
            'year': year,
            'is_weekend': is_weekend,
            'is_holiday': False
        })
        
        current_date = date.fromordinal(current_date.toordinal() + 1)
    
    dates_df = pd.DataFrame(date_records)
    
    with dw.engine.begin() as conn:
        dates_df.to_sql(
            'dim_date',
            conn,
            if_exists='append',
            index=False,
            method='multi',
            chunksize=500
        )
    print(f"   [OK] Loaded {len(dates_df):,} dates")


def load_facts_optimized(dw: DataWarehouse, transactions_df: pd.DataFrame, execution_id: str):
    """Load fact table using optimized bulk lookups."""
    print_section("LOADING FACT TABLE (OPTIMIZED)")
    
    print(f"Processing {len(transactions_df):,} transactions...")
    
    # Prepare transactions
    trans = transactions_df.copy()
    
    # Join with accounts to get customer_id
    print("\n1. Loading account lookup data...")
    with dw.engine.connect() as conn:
        accounts_lookup = pd.read_sql(
            "SELECT account_id, customer_id FROM dim_account",
            conn
        )
    
    # Convert account_id to int64 to match transactions
    accounts_lookup['account_id'] = accounts_lookup['account_id'].astype('int64')
    
    trans = trans.merge(
        accounts_lookup,
        left_on='AccountOriginID',
        right_on='account_id',
        how='left',
        suffixes=('', '_lookup')
    )
    
    # Drop the duplicate account_id column from the lookup
    if 'account_id_lookup' in trans.columns:
        trans = trans.drop(columns=['account_id_lookup'])
    
    # Rename columns
    trans = trans.rename(columns={
        'TransactionID': 'transaction_id',
        'customer_id': 'customer_id',
        'account_id': 'account_id',  # This is from the lookup merge
        'Amount': 'amount',
        'TransactionDate': 'transaction_date'
    })
    
    # Convert types - keep as int64 to match dimension tables
    trans['transaction_id'] = trans['transaction_id'].astype('int64')
    trans['customer_id'] = trans['customer_id'].astype('int64')
    trans['account_id'] = trans['account_id'].astype('int64')
    trans['channel_id'] = 'Branch'  # Default channel
    
    # Convert transaction_date to date
    trans['transaction_date'] = pd.to_datetime(trans['transaction_date'], errors='coerce')
    trans['date_only'] = trans['transaction_date'].dt.date
    
    print("\n2. Loading dimension surrogate keys (BULK)...")
    
    # Bulk load all surrogate keys at once
    with dw.engine.connect() as conn:
        # Get customer surrogate keys
        print("   - Loading customer_sk...")
        customer_map = pd.read_sql(
            "SELECT customer_id, customer_sk FROM dim_customer WHERE is_current = TRUE",
            conn
        )
        customer_map['customer_id'] = customer_map['customer_id'].astype('int64')
        trans = trans.merge(customer_map, on='customer_id', how='left')
        
        # Get account surrogate keys
        print("   - Loading account_sk...")
        account_map = pd.read_sql(
            "SELECT account_id, account_sk FROM dim_account",
            conn
        )
        account_map['account_id'] = account_map['account_id'].astype('int64')
        trans = trans.merge(account_map, on='account_id', how='left')
        
        # Get channel surrogate keys
        print("   - Loading channel_sk...")
        channel_map = pd.read_sql(
            "SELECT channel_id, channel_sk FROM dim_channel",
            conn
        )
        trans = trans.merge(channel_map, on='channel_id', how='left')
        
        # Get date surrogate keys
        print("   - Loading date_sk...")
        # Create date_sk from date
        trans['date_sk'] = trans['date_only'].apply(
            lambda d: int(d.strftime("%Y%m%d")) if pd.notna(d) else None
        )
    
    print("\n3. Filtering records with valid foreign keys...")
    # Filter to only records with all FKs (no date range restriction)
    valid_trans = trans[
        trans['customer_sk'].notna() &
        trans['account_sk'].notna() &
        trans['channel_sk'].notna() &
        trans['date_sk'].notna()
    ].copy()
    
    rejected = len(trans) - len(valid_trans)
    print(f"   [OK] Valid records: {len(valid_trans):,}")
    print(f"   [WARNING] Rejected (missing FKs): {rejected:,}")
    
    # Prepare final dataframe for loading
    fact_data = valid_trans[[
        'transaction_id', 'customer_sk', 'account_sk', 'date_sk', 
        'channel_sk', 'amount'
    ]].copy()
    
    # Add execution_id to track this load
    fact_data['execution_id'] = execution_id
    
    # Convert to correct types
    fact_data['customer_sk'] = fact_data['customer_sk'].astype('Int64')
    fact_data['account_sk'] = fact_data['account_sk'].astype('Int64')
    fact_data['date_sk'] = fact_data['date_sk'].astype('Int64')
    fact_data['channel_sk'] = fact_data['channel_sk'].astype('Int64')
    
    print("\n4. Bulk inserting to fact_transactions...")
    
    # Bulk insert in chunks (reduced to avoid parameter limit)
    chunk_size = 500
    total_loaded = 0
    
    with dw.engine.begin() as conn:
        for i in range(0, len(fact_data), chunk_size):
            chunk = fact_data.iloc[i:i+chunk_size]
            chunk.to_sql(
                'fact_transactions',
                conn,
                if_exists='append',
                index=False,
                method='multi'
            )
            total_loaded += len(chunk)
            print(f"   Progress: {total_loaded:,} / {len(fact_data):,} ({(total_loaded/len(fact_data)*100):.1f}%)")
    
    print(f"\n   [OK] Successfully loaded {total_loaded:,} transactions!")
    
    return {
        'records_loaded': total_loaded,
        'records_rejected': rejected
    }


def main():
    print_section("LOAD CLEANED DATA TO WAREHOUSE (OPTIMIZED)")
    
    # Configuration
    db_url = os.getenv(
        'DATABASE_URL',
        'postgresql://banking_user:banking_pass@localhost:5432/banking_dw'
    )
    execution_id = f"warehouse_load_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    
    print(f"Execution ID: {execution_id}")
    print(f"Started at: {datetime.now()}")
    
    # Initialize components
    dw = DataWarehouse(db_url)
    cleaned_zone = CleanedZoneStorage('data/cleaned')
    
    # Load reference data for dimensions
    print_section("LOADING REFERENCE DATA")
    loader = DatasetLoader('Dataset')
    datasets = loader.load_all_files()
    print(f"[OK] Loaded {len(datasets)} datasets")
    
    # Load dimensions
    load_dimensions_bulk(dw, datasets)
    
    # Load cleaned transactions
    print_section("LOADING CLEANED TRANSACTIONS")
    
    # Find the most recent cleaned transactions file
    cleaned_files = list(Path('data/cleaned/transactions').glob('*.parquet'))
    if not cleaned_files:
        print("[ERROR] No cleaned transaction files found!")
        return
    
    latest_file = max(cleaned_files, key=lambda p: p.stat().st_mtime)
    print(f"Loading from: {latest_file}")
    
    transactions_cleaned = pd.read_parquet(latest_file)
    print(f"[OK] Loaded {len(transactions_cleaned):,} cleaned transactions")
    
    # Load to warehouse
    stats = load_facts_optimized(dw, transactions_cleaned, execution_id)
    
    # Verify data
    print_section("VERIFICATION")
    
    with dw.engine.connect() as conn:
        result = conn.execute(text("SELECT COUNT(*) FROM dim_customer")).scalar()
        print(f"[OK] dim_customer: {result:,} records")
        
        result = conn.execute(text("SELECT COUNT(*) FROM dim_account")).scalar()
        print(f"[OK] dim_account: {result:,} records")
        
        result = conn.execute(text("SELECT COUNT(*) FROM dim_channel")).scalar()
        print(f"[OK] dim_channel: {result:,} records")
        
        result = conn.execute(text("SELECT COUNT(*) FROM dim_date")).scalar()
        print(f"[OK] dim_date: {result:,} records")
        
        result = conn.execute(text("SELECT COUNT(*) FROM fact_transactions")).scalar()
        print(f"[OK] fact_transactions: {result:,} records")
    
    dw.close()
    
    print_section("WAREHOUSE LOAD COMPLETE!")
    print(f"Loaded {stats['records_loaded']:,} transactions")
    print(f"Rejected {stats['records_rejected']:,} transactions (missing FKs)")
    print(f"\nYou can now query the data in pgAdmin 4!")


if __name__ == '__main__':
    try:
        main()
    except Exception as e:
        print(f"\n[ERROR] Error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
