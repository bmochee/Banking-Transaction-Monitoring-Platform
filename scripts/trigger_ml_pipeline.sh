#!/bin/bash
# Manual trigger script for ML Pipeline DAG
# Usage: ./trigger_ml_pipeline.sh [mode]
# mode: "training" or "scoring" (default: "scoring")

set -e

echo "=========================================="
echo "Triggering ML Pipeline DAG"
echo "=========================================="

# Default values
MODE=${1:-"scoring"}

echo "Parameters:"
echo "  Mode: $MODE"
echo ""

# Build configuration JSON
CONF="{\"mode\": \"$MODE\"}"

echo "Triggering DAG with configuration:"
echo "$CONF"
echo ""

# Trigger the DAG
docker exec airflow-scheduler airflow dags trigger ml_pipeline_dag --conf "$CONF"

echo ""
echo "✓ ML Pipeline DAG triggered successfully"
echo ""
echo "Monitor execution at: http://localhost:8080/dags/ml_pipeline_dag/grid"
echo "=========================================="
