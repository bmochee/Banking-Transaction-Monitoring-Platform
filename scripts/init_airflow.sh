#!/bin/bash
# Airflow Initialization Script
# This script initializes Airflow database and creates necessary connections

set -e

echo "Initializing Airflow..."

# Wait for Airflow database to be ready
echo "Waiting for Airflow database..."
sleep 10

# Initialize Airflow database
echo "Initializing Airflow database..."
airflow db init

# Create admin user if it doesn't exist
echo "Creating Airflow admin user..."
airflow users create \
    --username admin \
    --firstname Admin \
    --lastname User \
    --role Admin \
    --email admin@banking-platform.com \
    --password admin || echo "Admin user already exists"

# Create PostgreSQL connection for data warehouse
echo "Creating PostgreSQL connection for data warehouse..."
airflow connections add 'banking_postgres' \
    --conn-type 'postgres' \
    --conn-host 'postgres' \
    --conn-schema 'banking_dw' \
    --conn-login 'banking_user' \
    --conn-password 'banking_pass' \
    --conn-port 5432 || echo "Connection already exists"

# Create variables for configuration
echo "Setting Airflow variables..."
airflow variables set raw_data_path "/opt/airflow/data/raw"
airflow variables set cleaned_data_path "/opt/airflow/data/cleaned"
airflow variables set curated_data_path "/opt/airflow/data/curated"
airflow variables set models_path "/opt/airflow/models"
airflow variables set logs_path "/opt/airflow/logs"

echo "Airflow initialization complete!"
