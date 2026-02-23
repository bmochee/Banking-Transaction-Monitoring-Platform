"""
Feature Engineering DAG for Banking Transaction Monitoring Platform

This DAG orchestrates the feature engineering pipeline that calculates behavioral
features for machine learning models.

Schedule: Daily at 4:00 AM (after ETL completion)
Retry Policy: 3 retries with exponential backoff
"""

import os
import sys
from datetime import datetime, timedelta
from pathlib import Path

from airflow import DAG
from airflow.operators.python import PythonOperator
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

# Create DAG
dag = DAG(
    'feature_engineering_dag',
    default_args=default_args,
    description='Daily feature engineering pipeline for ML models',
    schedule_interval='0 4 * * *',  # Daily at 4:00 AM
    start_date=days_ago(1),
    catchup=False,
    tags=['feature-engineering', 'ml', 'daily'],
)


def calculate_velocity(**context):
    """
    Calculate transaction velocity features
    
    This task calculates transaction velocity (count of transactions) for 7-day
    and 30-day windows for each customer.
    """
    from src.ml.feature_engineer import FeatureEngineer
    from src.storage.data_warehouse import DataWarehouse
    import pandas as pd
    
    print("=" * 60)
    print("TASK: Calculate Transaction Velocity")
    print("=" * 60)
    
    # Initialize components
    db_url = f"postgresql://{os.getenv('POSTGRES_USER')}:{os.getenv('POSTGRES_PASSWORD')}@" \
             f"{os.getenv('POSTGRES_HOST')}/{os.getenv('POSTGRES_DB')}"
    
    warehouse = DataWarehouse(db_url)
    engineer = FeatureEngineer(db_url)  # Pass connection string, not warehouse object
    
    # Get as-of date (yesterday to avoid data leakage)
    as_of_date = (context['execution_date'] - timedelta(days=1)).date()
    
    print(f"As-of date: {as_of_date}")
    
    # Get list of customers
    query = "SELECT DISTINCT customer_id FROM dim_customer WHERE is_current = true"
    customers_df = pd.read_sql(query, warehouse.engine)
    customer_ids = customers_df['customer_id'].tolist()
    
    print(f"Processing {len(customer_ids)} customers")
    
    # Calculate velocity features
    velocity_features = []
    
    for customer_id in customer_ids:
        # 7-day velocity
        velocity_7d = engineer.calculate_transaction_velocity(
            customer_id=customer_id,
            time_window=timedelta(days=7),
            as_of_date=as_of_date
        )
        
        # 30-day velocity
        velocity_30d = engineer.calculate_transaction_velocity(
            customer_id=customer_id,
            time_window=timedelta(days=30),
            as_of_date=as_of_date
        )
        
        velocity_features.append({
            'customer_id': customer_id,
            'as_of_date': as_of_date,
            'transaction_velocity_7d': velocity_7d,
            'transaction_velocity_30d': velocity_30d
        })
    
    # Convert to DataFrame and push to XCom
    velocity_df = pd.DataFrame(velocity_features)
    
    # Save to temporary location
    temp_path = f"/opt/airflow/data/temp/velocity_features_{as_of_date}.parquet"
    os.makedirs(os.path.dirname(temp_path), exist_ok=True)
    velocity_df.to_parquet(temp_path, index=False)
    
    context['task_instance'].xcom_push(key='velocity_features_path', value=temp_path)
    context['task_instance'].xcom_push(key='as_of_date', value=str(as_of_date))
    
    print(f"\n✓ Calculated velocity features for {len(customer_ids)} customers")
    print(f"  Saved to: {temp_path}")
    print("=" * 60)


def calculate_spend(**context):
    """
    Calculate average spend features
    
    This task calculates average transaction amounts for 7-day and 30-day windows
    for each customer.
    """
    from src.ml.feature_engineer import FeatureEngineer
    from src.storage.data_warehouse import DataWarehouse
    import pandas as pd
    
    print("=" * 60)
    print("TASK: Calculate Average Spend")
    print("=" * 60)
    
    # Initialize components
    db_url = f"postgresql://{os.getenv('POSTGRES_USER')}:{os.getenv('POSTGRES_PASSWORD')}@" \
             f"{os.getenv('POSTGRES_HOST')}/{os.getenv('POSTGRES_DB')}"
    
    warehouse = DataWarehouse(db_url)
    engineer = FeatureEngineer(db_url)  # Pass connection string, not warehouse object
    
    # Get as-of date (yesterday to avoid data leakage)
    as_of_date = (context['execution_date'] - timedelta(days=1)).date()
    
    print(f"As-of date: {as_of_date}")
    
    # Get list of customers
    query = "SELECT DISTINCT customer_id FROM dim_customer WHERE is_current = true"
    customers_df = pd.read_sql(query, warehouse.engine)
    customer_ids = customers_df['customer_id'].tolist()
    
    print(f"Processing {len(customer_ids)} customers")
    
    # Calculate spend features
    spend_features = []
    
    for customer_id in customer_ids:
        # 7-day average spend
        avg_spend_7d = engineer.calculate_average_spend(
            customer_id=customer_id,
            time_window=timedelta(days=7),
            as_of_date=as_of_date
        )
        
        # 30-day average spend
        avg_spend_30d = engineer.calculate_average_spend(
            customer_id=customer_id,
            time_window=timedelta(days=30),
            as_of_date=as_of_date
        )
        
        spend_features.append({
            'customer_id': customer_id,
            'as_of_date': as_of_date,
            'avg_spend_7d': avg_spend_7d,
            'avg_spend_30d': avg_spend_30d
        })
    
    # Convert to DataFrame and save
    spend_df = pd.DataFrame(spend_features)
    temp_path = f"/opt/airflow/data/temp/spend_features_{as_of_date}.parquet"
    spend_df.to_parquet(temp_path, index=False)
    
    context['task_instance'].xcom_push(key='spend_features_path', value=temp_path)
    
    print(f"\n✓ Calculated spend features for {len(customer_ids)} customers")
    print(f"  Saved to: {temp_path}")
    print("=" * 60)


def calculate_geo_deviation(**context):
    """
    Calculate geographic deviation features
    
    This task calculates how much a customer's recent transactions deviate from
    their typical transaction locations.
    """
    from src.ml.feature_engineer import FeatureEngineer
    from src.storage.data_warehouse import DataWarehouse
    import pandas as pd
    
    print("=" * 60)
    print("TASK: Calculate Geographic Deviation")
    print("=" * 60)
    
    # Initialize components
    db_url = f"postgresql://{os.getenv('POSTGRES_USER')}:{os.getenv('POSTGRES_PASSWORD')}@" \
             f"{os.getenv('POSTGRES_HOST')}/{os.getenv('POSTGRES_DB')}"
    
    warehouse = DataWarehouse(db_url)
    engineer = FeatureEngineer(db_url)  # Pass connection string, not warehouse object
    
    # Get as-of date (yesterday to avoid data leakage)
    as_of_date = (context['execution_date'] - timedelta(days=1)).date()
    
    print(f"As-of date: {as_of_date}")
    
    # Get list of customers
    query = "SELECT DISTINCT customer_id FROM dim_customer WHERE is_current = true"
    customers_df = pd.read_sql(query, warehouse.engine)
    customer_ids = customers_df['customer_id'].tolist()
    
    print(f"Processing {len(customer_ids)} customers")
    
    # Calculate geographic deviation features
    geo_features = []
    
    for customer_id in customer_ids:
        geo_deviation = engineer.calculate_geographic_deviation(
            customer_id=customer_id,
            as_of_date=as_of_date
        )
        
        geo_features.append({
            'customer_id': customer_id,
            'as_of_date': as_of_date,
            'geographic_deviation': geo_deviation
        })
    
    # Convert to DataFrame and save
    geo_df = pd.DataFrame(geo_features)
    temp_path = f"/opt/airflow/data/temp/geo_features_{as_of_date}.parquet"
    geo_df.to_parquet(temp_path, index=False)
    
    context['task_instance'].xcom_push(key='geo_features_path', value=temp_path)
    
    print(f"\n✓ Calculated geographic deviation for {len(customer_ids)} customers")
    print(f"  Saved to: {temp_path}")
    print("=" * 60)


def calculate_repayment(**context):
    """
    Calculate repayment behavior features
    
    This task calculates repayment metrics including on-time payment rate and
    average delay days from loan data.
    """
    from src.ml.feature_engineer import FeatureEngineer
    from src.storage.data_warehouse import DataWarehouse
    import pandas as pd
    
    print("=" * 60)
    print("TASK: Calculate Repayment Behavior")
    print("=" * 60)
    
    # Initialize components
    db_url = f"postgresql://{os.getenv('POSTGRES_USER')}:{os.getenv('POSTGRES_PASSWORD')}@" \
             f"{os.getenv('POSTGRES_HOST')}/{os.getenv('POSTGRES_DB')}"
    
    warehouse = DataWarehouse(db_url)
    engineer = FeatureEngineer(db_url)  # Pass connection string, not warehouse object
    
    # Get as-of date (yesterday to avoid data leakage)
    as_of_date = (context['execution_date'] - timedelta(days=1)).date()
    
    print(f"As-of date: {as_of_date}")
    
    # Get list of customers with loans
    query = """
        SELECT DISTINCT customer_id 
        FROM dim_customer 
        WHERE is_current = true 
        AND customer_id IN (SELECT DISTINCT customer_id FROM loans)
    """
    
    try:
        customers_df = pd.read_sql(query, warehouse.engine)
        customer_ids = customers_df['customer_id'].tolist()
    except Exception as e:
        print(f"Warning: Could not query loans table: {e}")
        print("Skipping repayment features")
        context['task_instance'].xcom_push(key='repayment_features_path', value=None)
        return
    
    print(f"Processing {len(customer_ids)} customers with loans")
    
    # Calculate repayment features
    repayment_features = []
    
    for customer_id in customer_ids:
        repayment_metrics = engineer.calculate_repayment_behavior(
            customer_id=customer_id,
            as_of_date=as_of_date
        )
        
        repayment_features.append({
            'customer_id': customer_id,
            'as_of_date': as_of_date,
            'repayment_on_time_rate': repayment_metrics.get('on_time_rate', 0.0),
            'repayment_avg_delay_days': repayment_metrics.get('avg_delay_days', 0.0)
        })
    
    # Convert to DataFrame and save
    repayment_df = pd.DataFrame(repayment_features)
    temp_path = f"/opt/airflow/data/temp/repayment_features_{as_of_date}.parquet"
    repayment_df.to_parquet(temp_path, index=False)
    
    context['task_instance'].xcom_push(key='repayment_features_path', value=temp_path)
    
    print(f"\n✓ Calculated repayment features for {len(customer_ids)} customers")
    print(f"  Saved to: {temp_path}")
    print("=" * 60)


def store_features(**context):
    """
    Store all calculated features to the feature store
    
    This task combines all feature sets and stores them in the ml_features table.
    """
    from src.storage.data_warehouse import DataWarehouse
    import pandas as pd
    
    print("=" * 60)
    print("TASK: Store Features")
    print("=" * 60)
    
    # Get feature paths from previous tasks
    velocity_path = context['task_instance'].xcom_pull(task_ids='calculate_velocity', key='velocity_features_path')
    spend_path = context['task_instance'].xcom_pull(task_ids='calculate_spend', key='spend_features_path')
    geo_path = context['task_instance'].xcom_pull(task_ids='calculate_geo_deviation', key='geo_features_path')
    repayment_path = context['task_instance'].xcom_pull(task_ids='calculate_repayment', key='repayment_features_path')
    as_of_date_str = context['task_instance'].xcom_pull(task_ids='calculate_velocity', key='as_of_date')
    
    # Load all feature sets
    velocity_df = pd.read_parquet(velocity_path)
    spend_df = pd.read_parquet(spend_path)
    geo_df = pd.read_parquet(geo_path)
    
    print(f"Loaded feature sets:")
    print(f"  Velocity: {len(velocity_df)} records")
    print(f"  Spend: {len(spend_df)} records")
    print(f"  Geographic: {len(geo_df)} records")
    
    # Merge all features
    features_df = velocity_df.merge(spend_df, on=['customer_id', 'as_of_date'], how='outer')
    features_df = features_df.merge(geo_df, on=['customer_id', 'as_of_date'], how='outer')
    
    # Add repayment features if available
    if repayment_path:
        repayment_df = pd.read_parquet(repayment_path)
        print(f"  Repayment: {len(repayment_df)} records")
        features_df = features_df.merge(repayment_df, on=['customer_id', 'as_of_date'], how='left')
    else:
        # Add null columns for repayment features
        features_df['repayment_on_time_rate'] = None
        features_df['repayment_avg_delay_days'] = None
    
    print(f"\nCombined features: {len(features_df)} records")
    
    # Initialize warehouse
    db_url = f"postgresql://{os.getenv('POSTGRES_USER')}:{os.getenv('POSTGRES_PASSWORD')}@" \
             f"{os.getenv('POSTGRES_HOST')}/{os.getenv('POSTGRES_DB')}"
    
    warehouse = DataWarehouse(db_url)
    
    # Store features in database
    features_df.to_sql(
        'ml_features',
        warehouse.engine,
        if_exists='append',
        index=False,
        method='multi'
    )
    
    print(f"\n✓ Stored {len(features_df)} feature records to ml_features table")
    
    # Clean up temporary files
    for path in [velocity_path, spend_path, geo_path, repayment_path]:
        if path and os.path.exists(path):
            os.remove(path)
            print(f"  Cleaned up: {path}")
    
    print("=" * 60)


def check_etl_data(**context):
    """
    Check if ETL has loaded data to the warehouse.
    
    This is a simpler alternative to ExternalTaskSensor that just verifies
    data exists in the fact table.
    """
    from src.storage.data_warehouse import DataWarehouse
    import pandas as pd
    
    print("=" * 60)
    print("TASK: Check ETL Data Availability")
    print("=" * 60)
    
    # Initialize warehouse
    db_url = f"postgresql://{os.getenv('POSTGRES_USER')}:{os.getenv('POSTGRES_PASSWORD')}@" \
             f"{os.getenv('POSTGRES_HOST')}/{os.getenv('POSTGRES_DB')}"
    
    warehouse = DataWarehouse(db_url)
    
    # Check if we have transaction data
    query = "SELECT COUNT(*) as count FROM fact_transactions"
    result = pd.read_sql(query, warehouse.engine)
    count = result['count'].iloc[0]
    
    print(f"Found {count} transactions in warehouse")
    
    if count == 0:
        raise ValueError("No transaction data found in warehouse. ETL must run first.")
    
    print("✓ ETL data is available")
    print("=" * 60)


# Check for ETL data availability
wait_for_etl = PythonOperator(
    task_id='wait_for_etl',
    python_callable=check_etl_data,
    provide_context=True,
    dag=dag,
)

# Define tasks
velocity_task = PythonOperator(
    task_id='calculate_velocity',
    python_callable=calculate_velocity,
    provide_context=True,
    dag=dag,
)

spend_task = PythonOperator(
    task_id='calculate_spend',
    python_callable=calculate_spend,
    provide_context=True,
    dag=dag,
)

geo_task = PythonOperator(
    task_id='calculate_geo_deviation',
    python_callable=calculate_geo_deviation,
    provide_context=True,
    dag=dag,
)

repayment_task = PythonOperator(
    task_id='calculate_repayment',
    python_callable=calculate_repayment,
    provide_context=True,
    dag=dag,
)

store_task = PythonOperator(
    task_id='store_features',
    python_callable=store_features,
    provide_context=True,
    dag=dag,
)

# Set up task dependencies
# Wait for ETL, then calculate all features in parallel, then store
wait_for_etl >> [velocity_task, spend_task, geo_task, repayment_task] >> store_task
