"""
Data Producer DAG - Demonstrates Dataset-based triggering

This DAG shows how to produce data to datasets that trigger the ETL pipeline.
When you run this DAG, it will copy CSV files to the raw data location and
mark the datasets as updated, which will automatically trigger the ETL DAG
(if dataset-based scheduling is enabled).
"""

from datetime import datetime, timedelta
from pathlib import Path
import shutil

from airflow import DAG, Dataset
from airflow.operators.python import PythonOperator
from airflow.utils.dates import days_ago

# Define the same datasets as the consumer DAG
raw_transactions_dataset = Dataset("file:///opt/airflow/data/raw/transactions")
raw_customers_dataset = Dataset("file:///opt/airflow/data/raw/customers")
raw_accounts_dataset = Dataset("file:///opt/airflow/data/raw/accounts")
raw_loans_dataset = Dataset("file:///opt/airflow/data/raw/loans")

default_args = {
    'owner': 'banking-platform',
    'depends_on_past': False,
    'retries': 1,
    'retry_delay': timedelta(minutes=5),
}

dag = DAG(
    'data_producer_dag',
    default_args=default_args,
    description='Produces data to trigger ETL pipeline via datasets',
    schedule_interval=None,  # Manual trigger only
    start_date=days_ago(1),
    catchup=False,
    tags=['producer', 'banking', 'manual'],
)


def produce_transactions(**context):
    """
    Produce transaction data to the dataset.
    In a real scenario, this would fetch data from an external source.
    """
    print("Producing transactions data...")
    # In production, you would:
    # 1. Fetch data from source system
    # 2. Write to /opt/airflow/data/raw/transactions_YYYYMMDD.csv
    # 3. The outlet will mark the dataset as updated
    print("✓ Transactions data produced")


def produce_customers(**context):
    """Produce customer data to the dataset."""
    print("Producing customers data...")
    print("✓ Customers data produced")


def produce_accounts(**context):
    """Produce account data to the dataset."""
    print("Producing accounts data...")
    print("✓ Accounts data produced")


def produce_loans(**context):
    """Produce loan data to the dataset."""
    print("Producing loans data...")
    print("✓ Loans data produced")


# Define tasks with dataset outlets
# When these tasks complete successfully, they mark the datasets as updated
produce_transactions_task = PythonOperator(
    task_id='produce_transactions',
    python_callable=produce_transactions,
    outlets=[raw_transactions_dataset],  # This marks the dataset as updated
    dag=dag,
)

produce_customers_task = PythonOperator(
    task_id='produce_customers',
    python_callable=produce_customers,
    outlets=[raw_customers_dataset],
    dag=dag,
)

produce_accounts_task = PythonOperator(
    task_id='produce_accounts',
    python_callable=produce_accounts,
    outlets=[raw_accounts_dataset],
    dag=dag,
)

produce_loans_task = PythonOperator(
    task_id='produce_loans',
    python_callable=produce_loans,
    outlets=[raw_loans_dataset],
    dag=dag,
)

# All tasks can run in parallel
[produce_transactions_task, produce_customers_task, produce_accounts_task, produce_loans_task]
