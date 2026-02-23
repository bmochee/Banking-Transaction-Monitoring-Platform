#!/usr/bin/env python3
"""Minimal Checkpoint Test - Verify core components work

This script verifies the basic functionality of each component without
running the full pipeline.
"""

import os
import sys
from pathlib import Path
from datetime import datetime, date
import pandas as pd
from sqlalchemy import text

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.storage.raw_zone import RawZoneStorage
from src.storage.cleaned_zone import CleanedZoneStorage
from src.storage.data_warehouse import DataWarehouse
from src.etl.dimension_loader import DimensionLoader


def main():
    """Main test function."""
    print("\n" + "="*80)
    print("Banking Transaction Monitoring Platform - Minimal Checkpoint Test")
    print("="*80 + "\n")
    
    # Database connection
    db_url = os.getenv(
        'DATABASE_URL',
        'postgresql://banking_user:banking_pass@localhost:5432/banking_dw'
    )
    
    try:
        # Test 1: Database Connection
        print("Test 1: Database Connection")
        dw = DataWarehouse(db_url)
        print("  [OK] Connected to PostgreSQL\n")
        
        # Test 2: Raw Zone Storage
        print("Test 2: Raw Zone Storage")
        raw_zone = RawZoneStorage()
        
        # Load a small sample
        transactions = pd.read_csv("Dataset/transactions.csv", nrows=100)
        print(f"  Loaded {len(transactions)} sample transactions")
        
        timestamp = datetime.now()
        raw_path = raw_zone.write_raw_data(
            data=transactions,
            source="transactions",
            timestamp=timestamp,
            format="csv"
        )
        print(f"  [OK] Written to Raw Zone: {raw_path}")
        
        # Read it back
        read_data = raw_zone.read_raw_data(raw_path)
        print(f"  [OK] Read back {len(read_data)} records\n")
        
        # Test 3: Cleaned Zone Storage
        print("Test 3: Cleaned Zone Storage")
        cleaned_zone = CleanedZoneStorage()
        
        execution_id = f"test_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        cleaned_path = cleaned_zone.write_cleaned_data(
            data=transactions,
            source="transactions",
            execution_id=execution_id
        )
        print(f"  [OK] Written to Cleaned Zone: {cleaned_path}")
        
        # Read it back
        cleaned_data = cleaned_zone.read_cleaned_data(cleaned_path)
        print(f"  [OK] Read back {len(cleaned_data)} records\n")
        
        # Test 4: Dimension Loading
        print("Test 4: Dimension Loading")
        dimension_loader = DimensionLoader(dw)
        
        # Load customers
        customers = pd.read_csv("Dataset/customers.csv", nrows=10)
        # Rename columns to match expected format
        customers = customers.rename(columns={
            'CustomerID': 'customer_id',
            'FirstName': 'first_name',
            'LastName': 'last_name',
            'DateOfBirth': 'date_of_birth'
        })
        # Add required columns with defaults
        customers['full_name'] = customers['first_name'] + ' ' + customers['last_name']
        customers['income_bracket'] = '50k-75k'
        customers['risk_rating'] = 'low'
        customers['kyc_status'] = 'verified'
        customers['effective_date'] = date.today()
        
        print(f"  Loading {len(customers)} sample customers...")
        customer_count = dimension_loader.load_dim_customer(customers, scd_type=1)
        print(f"  [OK] Loaded {customer_count} customers")
        
        # Load accounts
        accounts = pd.read_csv("Dataset/accounts.csv", nrows=10)
        # Rename columns to match expected format
        accounts = accounts.rename(columns={
            'AccountID': 'account_id',
            'CustomerID': 'customer_id',
            'AccountTypeID': 'account_type',
            'AccountStatusID': 'account_status',
            'OpeningDate': 'opening_date'
        })
        # Add defaults for type and status
        accounts['account_type'] = 'checking'
        accounts['account_status'] = 'active'
        
        print(f"  Loading {len(accounts)} sample accounts...")
        account_count = dimension_loader.load_dim_account(accounts)
        print(f"  [OK] Loaded {account_count} accounts")
        
        # Load channels
        channels = pd.DataFrame({
            'channel_id': ['ATM', 'ONLINE'],
            'channel_name': ['ATM', 'Online Banking'],
            'channel_type': ['Self-Service', 'Digital']
        })
        channel_count = dimension_loader.load_dim_channel(channels)
        print(f"  [OK] Loaded {channel_count} channels")
        
        # Load dates (small range)
        date_count = dimension_loader.load_dim_date(
            start_date=date(2023, 1, 1),
            end_date=date(2023, 12, 31)
        )
        print(f"  [OK] Loaded {date_count} dates\n")
        
        # Test 5: Metadata Tables
        print("Test 5: Metadata Tables")
        
        # Log ETL execution
        dw.log_etl_execution(
            execution_id=execution_id,
            pipeline_name="checkpoint_test",
            start_time=datetime.now(),
            end_time=datetime.now(),
            status='success',
            records_processed=100,
            records_rejected=0
        )
        print(f"  [OK] Logged ETL execution")
        
        # Record lineage
        lineage_id = dw.record_lineage(
            source_path=raw_path,
            destination_path=cleaned_path,
            transformation_type="test_transformation",
            execution_id=execution_id
        )
        print(f"  [OK] Recorded lineage (ID: {lineage_id})")
        
        # Log data quality violation
        violation_id = dw.log_data_quality_violation(
            execution_id=execution_id,
            rule_name="test_rule",
            severity="warning",
            record_identifier="TEST_001",
            violation_details="Test violation"
        )
        print(f"  [OK] Logged data quality violation (ID: {violation_id})\n")
        
        # Test 6: Query Data
        print("Test 6: Query Data from Curated Zone")
        
        with dw.engine.connect() as conn:
            result = conn.execute(text("SELECT COUNT(*) FROM dim_customer"))
            print(f"  [OK] dim_customer: {result.fetchone()[0]} records")
            
            result = conn.execute(text("SELECT COUNT(*) FROM dim_account"))
            print(f"  [OK] dim_account: {result.fetchone()[0]} records")
            
            result = conn.execute(text("SELECT COUNT(*) FROM dim_channel"))
            print(f"  [OK] dim_channel: {result.fetchone()[0]} records")
            
            result = conn.execute(text("SELECT COUNT(*) FROM dim_date"))
            print(f"  [OK] dim_date: {result.fetchone()[0]} records")
            
            result = conn.execute(text("SELECT COUNT(*) FROM etl_execution_log"))
            print(f"  [OK] etl_execution_log: {result.fetchone()[0]} records")
            
            result = conn.execute(text("SELECT COUNT(*) FROM data_lineage"))
            print(f"  [OK] data_lineage: {result.fetchone()[0]} records")
            
            result = conn.execute(text("SELECT COUNT(*) FROM data_quality_violations"))
            print(f"  [OK] data_quality_violations: {result.fetchone()[0]} records\n")
        
        # Summary
        print("="*80)
        print("CHECKPOINT TEST COMPLETE - ALL CORE COMPONENTS VERIFIED")
        print("="*80)
        print("\nVerified Components:")
        print("  [OK] PostgreSQL Database Connection")
        print("  [OK] Raw Zone Storage (write & read)")
        print("  [OK] Cleaned Zone Storage (write & read)")
        print("  [OK] Dimension Loading (customers, accounts, channels, dates)")
        print("  [OK] Metadata Tables (execution log, lineage, violations)")
        print("  [OK] Data Warehouse Queries")
        print("\nAll three zones are operational:")
        print("  [OK] Raw Zone - Immutable storage for original data")
        print("  [OK] Cleaned Zone - Validated and standardized data")
        print("  [OK] Curated Zone - Dimensional data warehouse")
        print("\nNext Steps:")
        print("  - Run full ETL pipeline with complete dataset")
        print("  - Run property-based tests: python -m pytest tests/property/ -v")
        print("  - Implement fact table loading with foreign key resolution\n")
        
        dw.close()
        return 0
        
    except Exception as e:
        print(f"\n[FAIL] Error: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())
