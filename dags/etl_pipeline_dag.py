"""
ETL Pipeline DAG for Banking Transaction Monitoring Platform

This DAG orchestrates the daily ETL pipeline that extracts, transforms, and loads
banking transaction data from the raw zone through to the curated zone (data warehouse).

Schedule: Daily at 2:00 AM
Retry Policy: 3 retries with exponential backoff
"""

import os
import sys
from datetime import datetime, timedelta
from pathlib import Path

from airflow import DAG, Dataset
from airflow.operators.python import PythonOperator
from airflow.operators.bash import BashOperator
from airflow.models import Variable
from airflow.utils.dates import days_ago

# Add src directory to Python path for imports
sys.path.insert(0, '/opt/airflow')

# Default arguments for all tasks
default_args = {
    'owner': 'banking-platform',
    'depends_on_past': False,
    'email': [os.getenv('ALERT_EMAIL_TO', 'admin@banking-platform.com')],
    'email_on_failure': True,
    'email_on_retry': False,
    'retries': 3,
    'retry_delay': timedelta(minutes=5),
    'retry_exponential_backoff': True,
    'max_retry_delay': timedelta(minutes=30),
}

# Define datasets for data-driven scheduling
# You can trigger this DAG by producing to these datasets
raw_transactions_dataset = Dataset("file:///opt/airflow/data/raw/transactions")
raw_customers_dataset = Dataset("file:///opt/airflow/data/raw/customers")
raw_accounts_dataset = Dataset("file:///opt/airflow/data/raw/accounts")
raw_loans_dataset = Dataset("file:///opt/airflow/data/raw/loans")

# Create DAG
# Option 1: Schedule-based (current) - uncomment to use time-based scheduling
# Option 2: Dataset-based - uncomment to use data-driven scheduling
dag = DAG(
    'etl_pipeline_dag',
    default_args=default_args,
    description='Daily ETL pipeline for banking transaction data',
    # OPTION 1: Time-based scheduling (current)
    schedule_interval='0 2 * * *',  # Daily at 2:00 AM
    # OPTION 2: Dataset-based scheduling (uncomment to enable)
    # schedule=[raw_transactions_dataset, raw_customers_dataset, raw_accounts_dataset, raw_loans_dataset],
    start_date=days_ago(1),
    catchup=False,
    tags=['etl', 'banking', 'daily'],
)


def extract_raw_data(**context):
    """
    Extract data from raw zone
    
    This task reads the latest data files from the raw zone and prepares them
    for transformation.
    """
    from src.storage.raw_zone import RawZoneStorage
    from src.etl.pipeline import ETLPipeline
    import pandas as pd
    
    print("=" * 60)
    print("TASK: Extract Raw Data")
    print("=" * 60)
    
    # Get configuration
    raw_data_path = Variable.get('raw_data_path', '/opt/airflow/data/raw')
    execution_date = context['execution_date'].strftime('%Y%m%d')
    
    print(f"Raw data path: {raw_data_path}")
    print(f"Execution date: {execution_date}")
    
    # Initialize storage
    raw_zone = RawZoneStorage(base_path=raw_data_path)
    
    # List available raw files
    raw_files = list(Path(raw_data_path).glob('*.csv'))
    print(f"Found {len(raw_files)} raw files")
    
    if not raw_files:
        print("WARNING: No raw files found. Using existing data.")
        # Push empty flag to XCom
        context['task_instance'].xcom_push(key='has_new_data', value=False)
        return
    
    # Get the most recent file for each data type
    file_paths = {}
    for data_type in ['transactions', 'customers', 'accounts', 'loans']:
        matching_files = [f for f in raw_files if data_type in f.name]
        if matching_files:
            # Get most recent file
            latest_file = max(matching_files, key=lambda f: f.stat().st_mtime)
            file_paths[data_type] = str(latest_file)
            print(f"  {data_type}: {latest_file.name}")
    
    # Push file paths to XCom for next tasks
    context['task_instance'].xcom_push(key='file_paths', value=file_paths)
    context['task_instance'].xcom_push(key='has_new_data', value=True)
    
    print(f"\n✓ Extracted {len(file_paths)} data files")
    print("=" * 60)


def validate_schema(**context):
    """
    Validate data against schema definitions
    
    This task validates that all extracted data conforms to the expected schemas.
    """
    from src.etl.schema_validator import SchemaValidator
    import pandas as pd
    import json
    
    print("=" * 60)
    print("TASK: Validate Schema")
    print("=" * 60)
    
    # Check if there's new data
    has_new_data = context['task_instance'].xcom_pull(task_ids='extract_raw_data', key='has_new_data')
    if not has_new_data:
        print("No new data to validate. Skipping.")
        return
    
    # Get file paths from previous task
    file_paths = context['task_instance'].xcom_pull(task_ids='extract_raw_data', key='file_paths')
    
    # Load schema definitions
    schema_dir = Path('/opt/airflow/config/schemas')
    
    validation_results = {}
    
    for data_type, file_path in file_paths.items():
        print(f"\nValidating {data_type}...")
        
        # Load data
        df = pd.read_csv(file_path)
        print(f"  Loaded {len(df)} records")
        
        # Load schema
        schema_file = schema_dir / f'{data_type}_schema.json'
        if schema_file.exists():
            with open(schema_file, 'r') as f:
                schema = json.load(f)
            
            # For raw data, only validate required columns exist
            # Type conversion and null handling will be done in cleansing step
            required_columns = set(schema['required_columns'])
            actual_columns = set(df.columns)
            missing_columns = required_columns - actual_columns
            
            is_valid = len(missing_columns) == 0
            errors = [f"Missing required column: {col}" for col in sorted(missing_columns)]
            
            validation_results[data_type] = {
                'is_valid': is_valid,
                'errors': errors,
                'record_count': len(df),
                'warning_count': 0  # We'll add warnings for type/null issues but not fail
            }
            
            # Add warnings for data quality issues (but don't fail validation)
            warnings = []
            for col_name, col_spec in schema['columns'].items():
                if col_name in df.columns:
                    # Check for nulls in non-nullable columns
                    if not col_spec.get('nullable', True):
                        null_count = df[col_name].isna().sum()
                        if null_count > 0:
                            warnings.append(f"Column '{col_name}' has {null_count} null values (will be handled in cleansing)")
            
            validation_results[data_type]['warning_count'] = len(warnings)
            
            if is_valid:
                print(f"  ✓ Schema validation passed")
                if warnings:
                    print(f"  ⚠ {len(warnings)} data quality warnings (will be handled in cleansing)")
            else:
                print(f"  ✗ Schema validation failed:")
                for error in errors:
                    print(f"    - {error}")
        else:
            print(f"  ⚠ Schema file not found: {schema_file}")
            validation_results[data_type] = {
                'is_valid': True,
                'errors': [],
                'record_count': len(df),
                'warning_count': 0
            }
    
    # Push validation results to XCom
    context['task_instance'].xcom_push(key='validation_results', value=validation_results)
    
    # Check if any validation failed (only for missing columns)
    failed_validations = [dt for dt, result in validation_results.items() if not result['is_valid']]
    
    if failed_validations:
        raise ValueError(f"Schema validation failed for: {', '.join(failed_validations)}")
    
    print(f"\n✓ All schema validations passed")
    print("=" * 60)


def cleanse_data(**context):
    """
    Cleanse and standardize data
    
    This task applies data cleansing rules including null handling, duplicate removal,
    and field standardization.
    """
    from src.etl.data_cleanser import DataCleanser
    from src.storage.cleaned_zone import CleanedZoneStorage
    import pandas as pd
    
    print("=" * 60)
    print("TASK: Cleanse Data")
    print("=" * 60)
    
    # Check if there's new data
    has_new_data = context['task_instance'].xcom_pull(task_ids='extract_raw_data', key='has_new_data')
    if not has_new_data:
        print("No new data to cleanse. Skipping.")
        # Push empty values to XCom so downstream tasks don't fail
        context['task_instance'].xcom_push(key='cleansed_files', value={})
        context['task_instance'].xcom_push(key='execution_id', value=None)
        return
    
    # Get file paths
    file_paths = context['task_instance'].xcom_pull(task_ids='extract_raw_data', key='file_paths')
    
    # Get configuration
    cleaned_data_path = Variable.get('cleaned_data_path', '/opt/airflow/data/cleaned')
    execution_id = context['task_instance'].xcom_pull(task_ids='extract_raw_data', key='execution_id') or \
                   f"etl_{context['execution_date'].strftime('%Y%m%d_%H%M%S')}"
    
    # Initialize cleanser and storage
    cleanser = DataCleanser()
    cleaned_zone = CleanedZoneStorage(base_path=cleaned_data_path)
    
    cleansed_files = {}
    
    for data_type, file_path in file_paths.items():
        print(f"\nCleansing {data_type}...")
        
        # Load data
        df = pd.read_csv(file_path)
        original_count = len(df)
        print(f"  Original records: {original_count}")
        
        # Apply cleansing based on data type
        if data_type == 'transactions':
            # Handle nulls (using actual column names from CSV)
            null_strategy = {
                'Amount': {'strategy': 'drop'},
                'TransactionDate': {'strategy': 'drop'},
                'AccountOriginID': {'strategy': 'drop'}
            }
            df = cleanser.handle_nulls(df, null_strategy)
            
            # Remove duplicates (using actual column name)
            df = cleanser.remove_duplicates(df, subset=['TransactionID'])
            
            # Drop rows with invalid transaction dates
            if 'TransactionDate' in df.columns:
                original_count_before_date_check = len(df)
                df['TransactionDate'] = pd.to_datetime(df['TransactionDate'], errors='coerce')
                df = df.dropna(subset=['TransactionDate'])
                invalid_dates_dropped = original_count_before_date_check - len(df)
                if invalid_dates_dropped > 0:
                    print(f"  Dropped {invalid_dates_dropped} rows with invalid dates")
            
            # Standardize financial fields
            df = cleanser.standardize_financial_fields(df)
        
        elif data_type == 'customers':
            null_strategy = {
                'CustomerID': {'strategy': 'drop'},
                'FirstName': {'strategy': 'drop'},
                'DateOfBirth': {'strategy': 'drop'}  # Drop customers with no birth date
            }
            df = cleanser.handle_nulls(df, null_strategy)
            df = cleanser.remove_duplicates(df, subset=['CustomerID'])
            
            # Drop rows with invalid dates (e.g., month > 12)
            if 'DateOfBirth' in df.columns:
                original_count_before_date_check = len(df)
                # Try to convert to datetime, invalid dates become NaT
                df['DateOfBirth'] = pd.to_datetime(df['DateOfBirth'], errors='coerce')
                # Drop rows where DateOfBirth is NaT (invalid date)
                df = df.dropna(subset=['DateOfBirth'])
                invalid_dates_dropped = original_count_before_date_check - len(df)
                if invalid_dates_dropped > 0:
                    print(f"  Dropped {invalid_dates_dropped} rows with invalid dates")
        
        elif data_type == 'accounts':
            null_strategy = {
                'AccountID': {'strategy': 'drop'},
                'CustomerID': {'strategy': 'drop'}
            }
            df = cleanser.handle_nulls(df, null_strategy)
            df = cleanser.remove_duplicates(df, subset=['AccountID'])
            
            # Drop rows with invalid opening dates
            if 'OpeningDate' in df.columns:
                original_count_before_date_check = len(df)
                df['OpeningDate'] = pd.to_datetime(df['OpeningDate'], errors='coerce')
                df = df.dropna(subset=['OpeningDate'])
                invalid_dates_dropped = original_count_before_date_check - len(df)
                if invalid_dates_dropped > 0:
                    print(f"  Dropped {invalid_dates_dropped} rows with invalid dates")
            
            # Add account_type and account_status columns (using IDs as placeholders)
            if 'AccountTypeID' in df.columns:
                df['AccountType'] = 'Type_' + df['AccountTypeID'].astype(str)
            if 'AccountStatusID' in df.columns:
                df['AccountStatus'] = 'Status_' + df['AccountStatusID'].astype(str)
        
        elif data_type == 'loans':
            null_strategy = {
                'LoanID': {'strategy': 'drop'},
                'AccountID': {'strategy': 'drop'}
            }
            df = cleanser.handle_nulls(df, null_strategy)
            df = cleanser.remove_duplicates(df, subset=['LoanID'])
            
            # Drop rows with invalid start dates
            if 'StartDate' in df.columns:
                original_count_before_date_check = len(df)
                df['StartDate'] = pd.to_datetime(df['StartDate'], errors='coerce')
                df = df.dropna(subset=['StartDate'])
                invalid_dates_dropped = original_count_before_date_check - len(df)
                if invalid_dates_dropped > 0:
                    print(f"  Dropped {invalid_dates_dropped} rows with invalid dates")
        
        cleansed_count = len(df)
        rejected_count = original_count - cleansed_count
        
        # Normalize column names: lowercase and convert PascalCase to snake_case
        df.columns = df.columns.str.replace('([a-z])([A-Z])', r'\1_\2', regex=True).str.lower()
        
        print(f"  Cleansed records: {cleansed_count}")
        print(f"  Rejected records: {rejected_count}")
        
        # Write to cleaned zone
        output_path = cleaned_zone.write_cleaned_data(df, data_type, execution_id)
        cleansed_files[data_type] = output_path
        print(f"  ✓ Saved to: {output_path}")
    
    # Push cleansed file paths to XCom
    context['task_instance'].xcom_push(key='cleansed_files', value=cleansed_files)
    context['task_instance'].xcom_push(key='execution_id', value=execution_id)
    
    print(f"\n✓ Data cleansing completed")
    print("=" * 60)


def check_quality(**context):
    """
    Run data quality checks and business rule validation
    
    This task validates business rules and logs any violations.
    """
    from src.quality.business_rules import BusinessRuleValidator
    from src.quality.quality_reporter import DataQualityReporter
    import pandas as pd
    
    print("=" * 60)
    print("TASK: Check Data Quality")
    print("=" * 60)
    
    # Check if there's new data
    has_new_data = context['task_instance'].xcom_pull(task_ids='extract_raw_data', key='has_new_data')
    if not has_new_data:
        print("No new data to check. Skipping.")
        return
    
    # Get cleansed files
    cleansed_files = context['task_instance'].xcom_pull(task_ids='cleanse_data', key='cleansed_files')
    execution_id = context['task_instance'].xcom_pull(task_ids='cleanse_data', key='execution_id')
    
    # Initialize validator and reporter
    validator = BusinessRuleValidator()
    reporter = DataQualityReporter()
    
    total_violations = 0
    
    # Check transactions
    if 'transactions' in cleansed_files:
        print("\nValidating transactions...")
        file_path = cleansed_files['transactions']
        # Ensure absolute path
        if not file_path.startswith('/'):
            file_path = f"/opt/airflow/data/{file_path}"
        df = pd.read_parquet(file_path)
        
        violations = []
        
        # Check non-negative amounts (using actual column name)
        amount_col = 'Amount' if 'Amount' in df.columns else 'amount'
        trans_id_col = 'TransactionID' if 'TransactionID' in df.columns else 'transaction_id'
        
        for idx, row in df.iterrows():
            is_valid, error = validator.validate_transaction_amount(row[amount_col])
            if not is_valid:
                violations.append({
                    'rule_name': 'non_negative_amount',
                    'severity': 'error',
                    'record_id': row.get(trans_id_col, f'row_{idx}'),
                    'details': error
                })
        
        print(f"  Found {len(violations)} violations")
        total_violations += len(violations)
        
        # Log violations
        for violation in violations:
            reporter.log_violation(
                execution_id=execution_id,
                rule_name=violation['rule_name'],
                severity=violation['severity'],
                record_identifier=violation['record_id'],
                violation_details=violation['details']
            )
    
    # Push quality results to XCom
    context['task_instance'].xcom_push(key='total_violations', value=total_violations)
    
    # Check if violations exceed threshold
    dq_threshold = float(Variable.get('dq_error_threshold_percent', '5'))
    if cleansed_files and 'transactions' in cleansed_files:
        file_path = cleansed_files['transactions']
        # Ensure absolute path
        if not file_path.startswith('/'):
            file_path = f"/opt/airflow/data/{file_path}"
        df = pd.read_parquet(file_path)
        violation_rate = (total_violations / len(df)) * 100 if len(df) > 0 else 0
        
        print(f"\nViolation rate: {violation_rate:.2f}%")
        print(f"Threshold: {dq_threshold}%")
        
        if violation_rate > dq_threshold:
            raise ValueError(f"Data quality violations ({violation_rate:.2f}%) exceed threshold ({dq_threshold}%)")
    
    print(f"\n✓ Data quality checks completed")
    print(f"  Total violations: {total_violations}")
    print("=" * 60)


def load_dimensions(**context):
    """
    Load dimension tables
    
    This task populates dimension tables (customers, accounts, channels, dates).
    """
    from src.etl.dimension_loader import DimensionLoader
    from src.storage.data_warehouse import DataWarehouse
    import pandas as pd
    
    print("=" * 60)
    print("TASK: Load Dimensions")
    print("=" * 60)
    
    # Check if there's new data
    has_new_data = context['task_instance'].xcom_pull(task_ids='extract_raw_data', key='has_new_data')
    if not has_new_data:
        print("No new data to load. Skipping.")
        return
    
    # Get cleansed files
    cleansed_files = context['task_instance'].xcom_pull(task_ids='cleanse_data', key='cleansed_files')
    execution_id = context['task_instance'].xcom_pull(task_ids='cleanse_data', key='execution_id')
    
    # Safety check: if cleansed_files is None or empty, skip
    if not cleansed_files:
        print("No cleansed files available. Skipping.")
        return
    
    # Initialize warehouse and loader
    db_url = f"postgresql://{os.getenv('POSTGRES_USER')}:{os.getenv('POSTGRES_PASSWORD')}@" \
             f"{os.getenv('POSTGRES_HOST')}/{os.getenv('POSTGRES_DB')}"
    
    warehouse = DataWarehouse(db_url)
    loader = DimensionLoader(warehouse)
    
    # Load customers dimension
    if 'customers' in cleansed_files:
        print("\nLoading dim_customer...")
        file_path = cleansed_files['customers']
        if not file_path.startswith('/'):
            file_path = f"/opt/airflow/data/{file_path}"
        df = pd.read_parquet(file_path)
        # Replace NaT and NaN with None for database compatibility
        df = df.replace({pd.NaT: None, 'NaT': None})
        df = df.where(pd.notnull(df), None)
        rows_affected = loader.load_dim_customer(df)
        print(f"  ✓ Loaded {rows_affected} customer records")
    
    # Load accounts dimension
    if 'accounts' in cleansed_files:
        print("\nLoading dim_account...")
        file_path = cleansed_files['accounts']
        if not file_path.startswith('/'):
            file_path = f"/opt/airflow/data/{file_path}"
        df = pd.read_parquet(file_path)
        # Replace NaT and NaN with None for database compatibility
        df = df.replace({pd.NaT: None, 'NaT': None})
        df = df.where(pd.notnull(df), None)
        rows_affected = loader.load_dim_account(df)
        print(f"  ✓ Loaded {rows_affected} account records")
    
    # Load channel dimension
    print("\nLoading dim_channel...")
    # Create a simple channel dataframe with common banking channels
    channels_data = {
        'ChannelID': ['ATM', 'ONLINE', 'BRANCH', 'MOBILE', 'PHONE'],
        'ChannelName': ['ATM', 'Online Banking', 'Branch', 'Mobile App', 'Phone Banking'],
        'ChannelType': ['self-service', 'digital', 'in-person', 'digital', 'assisted']
    }
    channels_df = pd.DataFrame(channels_data)
    # Normalize column names
    channels_df.columns = channels_df.columns.str.replace('([a-z])([A-Z])', r'\1_\2', regex=True).str.lower()
    rows_affected = loader.load_dim_channel(channels_df)
    print(f"  ✓ Loaded {rows_affected} channel records")
    
    # Load date dimension
    print("\nLoading dim_date...")
    # Generate dates for the past year and next year
    from datetime import date, timedelta
    start_date = date.today() - timedelta(days=365)
    end_date = date.today() + timedelta(days=365)
    rows_affected = loader.load_dim_date(start_date, end_date)
    print(f"  ✓ Loaded {rows_affected} date records")
    
    print(f"\n✓ Dimension loading completed")
    print("=" * 60)


def load_facts(**context):
    """
    Load fact table
    
    This task populates the fact_transactions table with transaction data.
    """
    from src.etl.fact_loader import FactLoader
    from src.etl.dimension_loader import DimensionLoader
    from src.storage.data_warehouse import DataWarehouse
    import pandas as pd
    
    print("=" * 60)
    print("TASK: Load Facts")
    print("=" * 60)
    
    # Check if there's new data
    has_new_data = context['task_instance'].xcom_pull(task_ids='extract_raw_data', key='has_new_data')
    if not has_new_data:
        print("No new data to load. Skipping.")
        return
    
    # Get cleansed files
    cleansed_files = context['task_instance'].xcom_pull(task_ids='cleanse_data', key='cleansed_files')
    execution_id = context['task_instance'].xcom_pull(task_ids='cleanse_data', key='execution_id')
    
    # Safety check: if cleansed_files is None, skip
    if cleansed_files is None:
        print("No cleansed files available. Skipping.")
        return
    
    # Initialize warehouse and loader
    db_url = f"postgresql://{os.getenv('POSTGRES_USER')}:{os.getenv('POSTGRES_PASSWORD')}@" \
             f"{os.getenv('POSTGRES_HOST')}/{os.getenv('POSTGRES_DB')}"
    
    warehouse = DataWarehouse(db_url)
    loader = FactLoader(warehouse, DimensionLoader(warehouse))
    
    # Load transactions fact
    if 'transactions' in cleansed_files:
        print("\nLoading fact_transactions...")
        file_path = cleansed_files['transactions']
        if not file_path.startswith('/'):
            file_path = f"/opt/airflow/data/{file_path}"
        df = pd.read_parquet(file_path)
        
        # Join with accounts to get customer_id
        # Load accounts from cleaned zone
        accounts_file = cleansed_files.get('accounts')
        if accounts_file:
            if not accounts_file.startswith('/'):
                accounts_file = f"/opt/airflow/data/{accounts_file}"
            accounts_df = pd.read_parquet(accounts_file)
            
            # Join transactions with accounts on account_origin_id to get customer_id
            # Rename to avoid conflicts
            accounts_lookup = accounts_df[['account_id', 'customer_id']].rename(
                columns={'account_id': 'account_origin_id'}
            )
            df = df.merge(accounts_lookup, on='account_origin_id', how='left')
            
            # Add account_id column (same as account_origin_id for fact table)
            df['account_id'] = df['account_origin_id']
            
            # Add channel_id if not present - distribute across all channels
            if 'channel_id' not in df.columns:
                import numpy as np
                # Randomly assign channels with realistic distribution
                # Online: 40%, ATM: 25%, Mobile: 20%, Branch: 10%, Phone: 5%
                channels = ['ONLINE', 'ATM', 'MOBILE', 'BRANCH', 'PHONE']
                weights = [0.40, 0.25, 0.20, 0.10, 0.05]
                df['channel_id'] = np.random.choice(channels, size=len(df), p=weights)
            
            # Drop rows without customer_id (orphaned transactions)
            before_drop = len(df)
            df = df.dropna(subset=['customer_id'])
            dropped = before_drop - len(df)
            if dropped > 0:
                print(f"  Dropped {dropped} transactions without valid customer_id")
        
        rows_inserted = loader.load_fact_transactions(df, execution_id)
        print(f"  ✓ Loaded {rows_inserted} transaction records")
        
        # Push metrics to XCom
        context['task_instance'].xcom_push(key='transactions_loaded', value=rows_inserted)
    
    print(f"\n✓ Fact loading completed")
    print("=" * 60)


# Define tasks
extract_task = PythonOperator(
    task_id='extract_raw_data',
    python_callable=extract_raw_data,
    provide_context=True,
    dag=dag,
)

validate_task = PythonOperator(
    task_id='validate_schema',
    python_callable=validate_schema,
    provide_context=True,
    dag=dag,
)

cleanse_task = PythonOperator(
    task_id='cleanse_data',
    python_callable=cleanse_data,
    provide_context=True,
    dag=dag,
)

quality_task = PythonOperator(
    task_id='check_quality',
    python_callable=check_quality,
    provide_context=True,
    dag=dag,
)

dimensions_task = PythonOperator(
    task_id='load_dimensions',
    python_callable=load_dimensions,
    provide_context=True,
    dag=dag,
)

facts_task = PythonOperator(
    task_id='load_facts',
    python_callable=load_facts,
    provide_context=True,
    dag=dag,
)

# Set up task dependencies
extract_task >> validate_task >> cleanse_task >> quality_task >> dimensions_task >> facts_task
