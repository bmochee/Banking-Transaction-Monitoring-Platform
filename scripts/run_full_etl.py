#!/usr/bin/env python3
"""Run full ETL pipeline on Dataset folder with quality reporting.

This script:
1. Loads data from Dataset folder to Raw zone
2. Runs ETL pipeline (validation, cleansing, business rules)
3. Generates comprehensive data quality report
4. Loads cleaned data to Curated zone (PostgreSQL)
"""

import os
import sys
from pathlib import Path
from datetime import datetime

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent))

import pandas as pd
from src.data_loading.dataset_loader import DatasetLoader
from src.storage.raw_zone import RawZoneStorage
from src.storage.cleaned_zone import CleanedZoneStorage
from src.storage.data_warehouse import DataWarehouse
from src.etl.pipeline import ETLPipeline
from src.etl.schema_validator import SchemaValidator
from src.etl.data_cleanser import DataCleanser
from src.quality.business_rules import BusinessRuleValidator
from src.quality.quality_reporter import DataQualityReporter
from src.etl.dimension_loader import DimensionLoader
from src.etl.fact_loader import FactLoader


def print_section(title):
    """Print a formatted section header."""
    print("\n" + "=" * 80)
    print(f"  {title}")
    print("=" * 80 + "\n")


def main():
    print_section("FULL ETL PIPELINE EXECUTION")
    
    # Configuration
    db_url = os.getenv(
        'DATABASE_URL',
        'postgresql://banking_user:banking_pass@localhost:5432/banking_dw'
    )
    execution_id = f"full_etl_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    
    print(f"Execution ID: {execution_id}")
    print(f"Started at: {datetime.now()}")
    
    # Initialize components
    print_section("STEP 1: LOADING DATA FROM DATASET FOLDER")
    loader = DatasetLoader('Dataset')
    datasets = loader.load_all_files()
    
    print("Loaded datasets:")
    for name, df in datasets.items():
        print(f"  - {name}: {len(df):,} records, {len(df.columns)} columns")
    
    # Save to Raw zone
    print_section("STEP 2: SAVING TO RAW ZONE")
    raw_zone = RawZoneStorage('data/raw')
    timestamp = datetime.now()
    
    for name, df in datasets.items():
        filepath = raw_zone.write_raw_data(df, source=name, timestamp=timestamp)
        print(f"  ✓ Saved {name} to {filepath}")
    
    # Initialize ETL components
    print_section("STEP 3: INITIALIZING ETL PIPELINE")
    
    dw = DataWarehouse(db_url)
    cleaned_zone = CleanedZoneStorage('data/cleaned')
    quality_reporter = DataQualityReporter(db_url)  # Pass connection string, not DataWarehouse object
    
    # Create schema config for transactions
    transaction_schema = {
        'name': 'transactions',
        'required_columns': ['TransactionID', 'AccountOriginID', 'Amount', 'TransactionDate'],
        'columns': {
            'TransactionID': {'type': 'int64', 'nullable': False},
            'AccountOriginID': {'type': 'int64', 'nullable': False},
            'Amount': {'type': 'float64', 'nullable': False},
            'TransactionDate': {'type': 'object', 'nullable': False}
        }
    }
    
    schema_validator = SchemaValidator(transaction_schema)
    data_cleanser = DataCleanser()
    business_validator = BusinessRuleValidator()
    
    print("  ✓ ETL components initialized")
    
    # Process transactions through ETL
    print_section("STEP 4: ETL PIPELINE - TRANSACTIONS")
    
    transactions_df = datasets['transactions'].copy()
    print(f"Input: {len(transactions_df):,} transactions")
    
    # Track statistics
    stats = {
        'input_records': len(transactions_df),
        'schema_violations': 0,
        'duplicates_removed': 0,
        'null_values_found': 0,
        'business_rule_violations': 0,
        'records_cleaned': 0
    }
    
    # Step 4.1: Schema Validation
    print("\n4.1 Schema Validation...")
    is_valid, schema_issues = schema_validator.validate(transactions_df)
    if not is_valid:
        print(f"  ⚠ Schema issues found:")
        for issue in schema_issues:
            print(f"    - {issue}")
        stats['schema_violations'] = len(schema_issues)
    else:
        print(f"  ✓ Schema valid")
    
    # Step 4.2: Check for duplicates
    print("\n4.2 Duplicate Detection...")
    duplicates_before = transactions_df.duplicated(subset=['TransactionID']).sum()
    print(f"  Found {duplicates_before:,} duplicate TransactionIDs")
    stats['duplicates_removed'] = duplicates_before
    
    # Step 4.3: Check for null values
    print("\n4.3 Null Value Analysis...")
    null_counts = transactions_df.isnull().sum()
    total_nulls = null_counts.sum()
    print(f"  Total null values: {total_nulls:,}")
    if total_nulls > 0:
        print("  Null values by column:")
        for col, count in null_counts[null_counts > 0].items():
            pct = (count / len(transactions_df)) * 100
            print(f"    - {col}: {count:,} ({pct:.2f}%)")
    stats['null_values_found'] = int(total_nulls)
    
    # Step 4.4: Data Cleansing
    print("\n4.4 Data Cleansing...")
    transactions_cleaned = data_cleanser.remove_duplicates(
        transactions_df,
        subset=['TransactionID']
    )
    print(f"  ✓ Removed {len(transactions_df) - len(transactions_cleaned):,} duplicates")
    
    # Handle nulls - drop rows with null in critical columns
    critical_cols = ['TransactionID', 'AccountOriginID', 'Amount', 'TransactionDate']
    before_null_drop = len(transactions_cleaned)
    transactions_cleaned = transactions_cleaned.dropna(subset=critical_cols)
    print(f"  ✓ Dropped {before_null_drop - len(transactions_cleaned):,} rows with null critical values")
    
    stats['records_cleaned'] = len(transactions_cleaned)
    
    # Step 4.5: Business Rule Validation
    print("\n4.5 Business Rule Validation...")
    
    # Check for negative amounts
    negative_amounts = (transactions_cleaned['Amount'] < 0).sum()
    print(f"  Negative amounts: {negative_amounts:,}")
    if negative_amounts > 0:
        for idx in transactions_cleaned[transactions_cleaned['Amount'] < 0].index[:5]:
            quality_reporter.log_violation(
                execution_id=execution_id,
                rule_name='non_negative_amount',
                severity='critical',
                record_identifier=str(transactions_cleaned.loc[idx, 'TransactionID']),
                violation_details=f"Negative amount: {transactions_cleaned.loc[idx, 'Amount']}"
            )
        stats['business_rule_violations'] += negative_amounts
    
    # Remove negative amounts
    transactions_cleaned = transactions_cleaned[transactions_cleaned['Amount'] >= 0]
    print(f"  ✓ Removed {negative_amounts:,} transactions with negative amounts")
    
    # Check for large transactions (>$50,000)
    large_transactions = (transactions_cleaned['Amount'] > 50000).sum()
    print(f"  Large transactions (>$50k): {large_transactions:,}")
    
    print(f"\n  Final cleaned records: {len(transactions_cleaned):,}")
    
    # Save cleaned data
    print("\n4.6 Saving Cleaned Data...")
    cleaned_path = cleaned_zone.write_cleaned_data(
        transactions_cleaned,
        source='transactions',
        execution_id=execution_id
    )
    print(f"  ✓ Saved to {cleaned_path}")
    
    # Generate Quality Report
    print_section("STEP 5: DATA QUALITY REPORT")
    
    print(f"Execution ID: {execution_id}")
    print(f"\nInput Statistics:")
    print(f"  Total input records: {stats['input_records']:,}")
    print(f"\nData Quality Issues:")
    print(f"  Schema violations: {stats['schema_violations']:,}")
    print(f"  Duplicate records: {stats['duplicates_removed']:,}")
    print(f"  Null values found: {stats['null_values_found']:,}")
    print(f"  Business rule violations: {stats['business_rule_violations']:,}")
    print(f"\nOutput Statistics:")
    print(f"  Records after cleaning: {stats['records_cleaned']:,}")
    print(f"  Records rejected: {stats['input_records'] - stats['records_cleaned']:,}")
    print(f"  Data quality score: {(stats['records_cleaned'] / stats['input_records'] * 100):.2f}%")
    
    # Check database for violations
    violation_summary = quality_reporter.get_violation_summary(execution_id)
    if violation_summary:
        print(f"\nViolations logged to database:")
        for rule, count in violation_summary.items():
            print(f"  - {rule}: {count} violations")
    
    # Save report to file
    report_path = f"data/reports/quality_report_{execution_id}.txt"
    os.makedirs('data/reports', exist_ok=True)
    with open(report_path, 'w') as f:
        f.write(f"DATA QUALITY REPORT\n")
        f.write(f"{'=' * 80}\n\n")
        f.write(f"Execution ID: {execution_id}\n")
        f.write(f"Timestamp: {datetime.now()}\n\n")
        f.write(f"INPUT STATISTICS:\n")
        f.write(f"  Total input records: {stats['input_records']:,}\n\n")
        f.write(f"DATA QUALITY ISSUES:\n")
        f.write(f"  Schema violations: {stats['schema_violations']:,}\n")
        f.write(f"  Duplicate records: {stats['duplicates_removed']:,}\n")
        f.write(f"  Null values found: {stats['null_values_found']:,}\n")
        f.write(f"  Business rule violations: {stats['business_rule_violations']:,}\n\n")
        f.write(f"OUTPUT STATISTICS:\n")
        f.write(f"  Records after cleaning: {stats['records_cleaned']:,}\n")
        f.write(f"  Records rejected: {stats['input_records'] - stats['records_cleaned']:,}\n")
        f.write(f"  Data quality score: {(stats['records_cleaned'] / stats['input_records'] * 100):.2f}%\n")
    
    print(f"\n  ✓ Report saved to {report_path}")
    
    print_section("STEP 6: LOADING TO DATA WAREHOUSE")
    
    # Now we'll continue in the next part...
    print("Ready to load cleaned data to PostgreSQL...")
    print(f"Cleaned transactions: {len(transactions_cleaned):,}")
    
    return execution_id, transactions_cleaned, datasets


if __name__ == '__main__':
    try:
        execution_id, transactions_cleaned, datasets = main()
        print("\n" + "=" * 80)
        print("  ETL PIPELINE COMPLETED - READY FOR WAREHOUSE LOAD")
        print("=" * 80)
    except Exception as e:
        print(f"\n✗ Error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
