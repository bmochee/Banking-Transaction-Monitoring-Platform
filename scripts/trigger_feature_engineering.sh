#!/bin/bash
# Manual trigger script for Feature Engineering DAG
# Usage: ./trigger_feature_engineering.sh [as_of_date]

set -e

echo "=========================================="
echo "Triggering Feature Engineering DAG"
echo "=========================================="

# Default values
AS_OF_DATE=${1:-$(date -d "yesterday" +%Y-%m-%d)}

echo "Parameters:"
echo "  As-of Date: $AS_OF_DATE"
echo ""

# Build configuration JSON
CONF="{\"as_of_date\": \"$AS_OF_DATE\"}"

echo "Triggering DAG with configuration:"
echo "$CONF"
echo ""

# Trigger the DAG
docker exec airflow-scheduler airflow dags trigger feature_engineering_dag --conf "$CONF"

echo ""
echo "✓ Feature Engineering DAG triggered successfully"
echo ""
echo "Monitor execution at: http://localhost:8080/dags/feature_engineering_dag/grid"
echo "=========================================="
