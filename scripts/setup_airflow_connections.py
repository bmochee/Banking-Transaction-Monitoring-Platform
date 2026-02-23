#!/usr/bin/env python3
"""
Setup Airflow Connections and Variables
This script configures Airflow with necessary connections and variables for the banking platform.
"""

import os
import sys
from airflow import settings
from airflow.models import Connection, Variable
from sqlalchemy.orm import sessionmaker

def create_postgres_connection():
    """Create PostgreSQL connection for data warehouse"""
    conn_id = 'banking_postgres'
    
    # Check if connection already exists
    session = settings.Session()
    existing_conn = session.query(Connection).filter(Connection.conn_id == conn_id).first()
    
    if existing_conn:
        print(f"Connection '{conn_id}' already exists. Updating...")
        session.delete(existing_conn)
        session.commit()
    
    # Create new connection
    conn = Connection(
        conn_id=conn_id,
        conn_type='postgres',
        host=os.getenv('POSTGRES_HOST', 'postgres'),
        schema=os.getenv('POSTGRES_DB', 'banking_dw'),
        login=os.getenv('POSTGRES_USER', 'banking_user'),
        password=os.getenv('POSTGRES_PASSWORD', 'banking_pass'),
        port=int(os.getenv('POSTGRES_PORT', '5432'))
    )
    
    session.add(conn)
    session.commit()
    session.close()
    
    print(f"✓ Created connection: {conn_id}")

def setup_airflow_variables():
    """Set up Airflow variables for configuration"""
    variables = {
        'raw_data_path': os.getenv('RAW_DATA_PATH', '/opt/airflow/data/raw'),
        'cleaned_data_path': os.getenv('CLEANED_DATA_PATH', '/opt/airflow/data/cleaned'),
        'curated_data_path': os.getenv('CURATED_DATA_PATH', '/opt/airflow/data/curated'),
        'models_path': os.getenv('MODELS_PATH', '/opt/airflow/models'),
        'logs_path': os.getenv('LOGS_PATH', '/opt/airflow/logs'),
        'etl_batch_size': os.getenv('ETL_BATCH_SIZE', '1000'),
        'etl_max_retries': os.getenv('ETL_MAX_RETRIES', '3'),
        'dq_error_threshold_percent': os.getenv('DQ_ERROR_THRESHOLD_PERCENT', '5'),
    }
    
    for key, value in variables.items():
        Variable.set(key, value)
        print(f"✓ Set variable: {key} = {value}")

def main():
    """Main setup function"""
    print("=" * 60)
    print("Setting up Airflow Connections and Variables")
    print("=" * 60)
    
    try:
        # Create PostgreSQL connection
        print("\n1. Creating PostgreSQL connection...")
        create_postgres_connection()
        
        # Set up variables
        print("\n2. Setting up Airflow variables...")
        setup_airflow_variables()
        
        print("\n" + "=" * 60)
        print("✓ Airflow setup completed successfully!")
        print("=" * 60)
        
    except Exception as e:
        print(f"\n✗ Error during setup: {str(e)}", file=sys.stderr)
        sys.exit(1)

if __name__ == '__main__':
    main()
