#!/bin/bash
# Manual trigger script for ETL Pipeline DAG
# Usage: ./trigger_etl_pipeline.sh [start_date] [end_date] [source]

set -e

echo "=========================================="
echo "Triggering ETL Pipeline DAG"
echo "=========================================="

# Default values
START_DATE=${1:-$(date -d "yesterday" +%Y-%m-%d)}
END_DATE=${2:-$(date +%Y-%m-%d)}
SOURCE=${3:-"all"}

echo "Parameters:"
echo "  Start Date: $START_DATE"
echo "  End Date: $END_DATE"
echo "  Source: $SOURCE"
echo ""

# Build configuration JSON
CONF="{\"start_date\": \"$START_DATE\", \"end_date\": \"$END_DATE\", \"source\": \"$SOURCE\"}"

echo "Triggering DAG with configuration:"
echo "$CONF"
echo ""

# Trigger the DAG
docker exec airflow-scheduler airflow dags trigger etl_pipeline_dag --conf "$CONF"

echo ""
echo "✓ ETL Pipeline DAG triggered successfully"
echo ""
echo "Monitor execution at: http://localhost:8080/dags/etl_pipeline_dag/grid"
echo "=========================================="
