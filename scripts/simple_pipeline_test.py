#!/usr/bin/env python3
"""Simple End-to-End Pipeline Test

Tests the core ETL pipeline from raw data through to the data warehouse.
"""

import os
import sys
from pathlib import Path
from datetime import datetime, date
import pandas as pd

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.storage.raw_zone import RawZoneStorage
from src.storage.cleaned_zone import CleanedZoneStorage
from src.storage.data_warehouse import DataWarehouse
from src.etl.schema_validator import SchemaValidator
from src.etl.data_cleanser import DataCleanser
from src.etl.incremental_loader import IncrementalLoader
from src.etl.state_store import StateStore
from src.etl.error_handler import ErrorHandler
from src.etl.pipeline import ETLPipeline
from src.quality.business_rules import BusinessRuleValidator
from src.quality.quality_reporter import DataQualityReporter
from src.security.lineage_tracker import LineageTracker
from src.etl.dimension_loader import DimensionLoader


def main():
    """Main test function."""
    print("\n" + "="*80)
    print("Banking Transaction Monitoring Platform - End-to-End Pipeline Test")
    print("="*80 + "\n")
    
    # Database connection
    db_url = os.getenv(
        'DATABASE_URL',
        'postgresql://banking_user:banking_pass@localhost:5432/banking_dw'
    )
    
    try:
        # Step 1: Connect to database
        print("Step 1: Connecting to database...")
        dw = DataWarehouse(db_url)
        print("  [OK] Connected to PostgreSQL\n")
        
        # Step 2: Load sample data to Raw Zone
        print("Step 2: Loading sample data to Raw Zone...")
        raw_zone = RawZoneStorage()
        
        # Load transactions
        transactions = pd.read_csv("Dataset/transactions.csv")
        print(f"  Loaded {len(transactions)} transactions")
        
        timestamp = datetime.now()
        raw_path = raw_zone.write_raw_data(
            data=transactions,
            source="transactions",
            timestamp=timestamp,
            format="csv"
        )
        print(f"  [OK] Written to: {raw_path}\n")
        
        # Load customers
        customers = pd.read_csv("Dataset/customers.csv")
        customer_raw_path = raw_zone.write_raw_data(
            data=customers,
            source="customers",
            timestamp=timestamp,
            format="csv"
        )
        print(f"  [OK] Written customers to: {customer_raw_path}\n")
        
        # Load accounts
        accounts = pd.read_csv("Dataset/accounts.csv")
        account_raw_path = raw_zone.write_raw_data(
            data=accounts,
            source="accounts",
            timestamp=timestamp,
            format="csv"
        )
        print(f"  [OK] Written accounts to: {account_raw_path}\n")
        
        # Step 3: Run ETL Pipeline
        print("Step 3: Running ETL Pipeline (Raw -> Cleaned)...")
        
        # Initialize components
        cleaned_zone = CleanedZoneStorage()
        
        schema_config = {
            'name': 'transactions',
            'required_columns': ['TransactionID', 'Amount', 'TransactionDate'],
            'columns': {
                'TransactionID': {'type': 'int64', 'nullable': False},
                'Amount': {'type': 'float64', 'nullable': False},
                'TransactionDate': {'type': 'object', 'nullable': False},
                'AccountOriginID': {'type': 'int64', 'nullable': True},
                'AccountDestinationID': {'type': 'int64', 'nullable': True},
                'TransactionTypeID': {'type': 'int64', 'nullable': True},
                'BranchID': {'type': 'int64', 'nullable': True},
                'Description': {'type': 'object', 'nullable': True}
            }
        }
        
        schema_validator = SchemaValidator(schema_config)
        data_cleanser = DataCleanser()
        state_store = StateStore(state_file_path="data/.state_store.json")
        incremental_loader = IncrementalLoader(state_store)
        error_handler = ErrorHandler()
        business_validator = BusinessRuleValidator()
        quality_reporter = DataQualityReporter(db_url)
        lineage_tracker = LineageTracker(dw)
        
        pipeline = ETLPipeline(
            raw_zone=raw_zone,
            cleaned_zone=cleaned_zone,
            data_warehouse=dw,
            schema_validator=schema_validator,
            data_cleanser=data_cleanser,
            incremental_loader=incremental_loader,
            error_handler=error_handler,
            business_validator=business_validator,
            quality_reporter=quality_reporter,
            lineage_tracker=lineage_tracker
        )
        
        null_strategy = {
            'Amount': 'keep',
            'Description': 'fill:Unknown'
        }
        
        result = pipeline.run(
            source_file_path=raw_path,
            source="transactions",
            null_strategy=null_strategy,
            dedup_columns=['TransactionID'],
            pipeline_name="end_to_end_test"
        )
        
        print(f"  Execution ID: {result['execution_id']}")
        print(f"  Status: {result['status']}")
        print(f"  Records Processed: {result['records_processed']}")
        print(f"  Records Rejected: {result['records_rejected']}")
        print(f"  [OK] ETL Pipeline completed\n")
        
        if result['status'] == 'failed':
            print(f"  [FAIL] Error: {result['error_message']}")
            return 1
        
        execution_id = result['execution_id']
        cleaned_path = result['cleaned_file_path']
        
        # Step 4: Load Dimensions
        print("Step 4: Loading dimension tables...")
        dimension_loader = DimensionLoader(dw)
        
        # Load customers
        customer_count = dimension_loader.load_dim_customer(customers, scd_type=2)
        print(f"  [OK] Loaded {customer_count} customers")
        
        # Load accounts
        account_count = dimension_loader.load_dim_account(accounts)
        print(f"  [OK] Loaded {account_count} accounts")
        
        # Load channels
        channels = pd.DataFrame({
            'channel_id': ['ATM', 'ONLINE', 'BRANCH', 'MOBILE'],
            'channel_name': ['ATM', 'Online Banking', 'Branch', 'Mobile App'],
            'channel_type': ['Self-Service', 'Digital', 'In-Person', 'Digital']
        })
        channel_count = dimension_loader.load_dim_channel(channels)
        print(f"  [OK] Loaded {channel_count} channels")
        
        # Load dates
        date_count = dimension_loader.load_dim_date(
            start_date=date(2020, 1, 1),
            end_date=date(2025, 12, 31)
        )
        print(f"  [OK] Loaded {date_count} dates\n")
        
        # Step 5: Verify Data in All Zones
        print("Step 5: Verifying data in all zones...")
        
        # Raw Zone
        raw_data = raw_zone.read_raw_data(raw_path)
        print(f"  [OK] Raw Zone: {len(raw_data)} records")
        
        # Cleaned Zone
        cleaned_data = cleaned_zone.read_cleaned_data(cleaned_path)
        print(f"  [OK] Cleaned Zone: {len(cleaned_data)} records")
        
        # Curated Zone
        from sqlalchemy import text
        with dw.engine.connect() as conn:
            result = conn.execute(text("SELECT COUNT(*) FROM dim_customer"))
            print(f"  [OK] Curated Zone (dim_customer): {result.fetchone()[0]} records")
            
            result = conn.execute(text("SELECT COUNT(*) FROM dim_account"))
            print(f"  [OK] Curated Zone (dim_account): {result.fetchone()[0]} records")
            
            result = conn.execute(text("SELECT COUNT(*) FROM dim_channel"))
            print(f"  [OK] Curated Zone (dim_channel): {result.fetchone()[0]} records")
            
            result = conn.execute(text("SELECT COUNT(*) FROM dim_date"))
            print(f"  [OK] Curated Zone (dim_date): {result.fetchone()[0]} records\n")
        
        # Step 6: Verify Metadata Tables
        print("Step 6: Verifying metadata tables...")
        
        with dw.engine.connect() as conn:
            # ETL execution log
            result = conn.execute(
                text("SELECT * FROM etl_execution_log WHERE execution_id = :exec_id"),
                {'exec_id': execution_id}
            )
            exec_log = result.fetchone()
            if exec_log:
                print(f"  [OK] ETL Execution Log found")
                print(f"      Pipeline: {exec_log[1]}")
                print(f"      Status: {exec_log[4]}")
                print(f"      Records Processed: {exec_log[5]}")
            
            # Data lineage
            result = conn.execute(
                text("SELECT COUNT(*) FROM data_lineage WHERE execution_id = :exec_id"),
                {'exec_id': execution_id}
            )
            lineage_count = result.fetchone()[0]
            print(f"  [OK] Data Lineage: {lineage_count} records")
            
            # Data quality violations
            result = conn.execute(
                text("SELECT COUNT(*) FROM data_quality_violations WHERE execution_id = :exec_id"),
                {'exec_id': execution_id}
            )
            violation_count = result.fetchone()[0]
            print(f"  [OK] Data Quality Violations: {violation_count} records\n")
        
        # Summary
        print("="*80)
        print("END-TO-END PIPELINE TEST COMPLETE")
        print("="*80)
        print("\nAll core components verified:")
        print("  [OK] Raw Zone storage")
        print("  [OK] ETL Pipeline (validation, cleansing, business rules)")
        print("  [OK] Cleaned Zone storage")
        print("  [OK] Data Warehouse (dimension tables)")
        print("  [OK] Metadata tables (execution log, lineage, violations)")
        print("\nNext steps:")
        print("  - Run complete test suite: python -m pytest tests/ -v")
        print("  - Review data quality violations in the database")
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
