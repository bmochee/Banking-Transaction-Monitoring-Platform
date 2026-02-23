#!/bin/bash
# Run Initial Data Load Script
# This script loads data from the Dataset folder into the data warehouse

set -e

echo "=========================================="
echo "Initial Data Load"
echo "=========================================="

# Database connection parameters
POSTGRES_HOST=${POSTGRES_HOST:-localhost}
POSTGRES_PORT=${POSTGRES_PORT:-5432}
POSTGRES_DB=${POSTGRES_DB:-banking_dw}
POSTGRES_USER=${POSTGRES_USER:-banking_user}
POSTGRES_PASSWORD=${POSTGRES_PASSWORD:-banking_pass}

export DATABASE_URL="postgresql://${POSTGRES_USER}:${POSTGRES_PASSWORD}@${POSTGRES_HOST}:${POSTGRES_PORT}/${POSTGRES_DB}"

echo ""
echo "Configuration:"
echo "  Database: $POSTGRES_DB"
echo "  Host: $POSTGRES_HOST:$POSTGRES_PORT"
echo "  User: $POSTGRES_USER"
echo ""

# Check if Dataset folder exists
if [ ! -d "Dataset" ]; then
  echo "✗ Dataset folder not found!"
  echo ""
  echo "Please run: bash scripts/generate_sample_data.sh"
  exit 1
fi

# Check if required data files exist
REQUIRED_FILES=("customers.csv" "accounts.csv" "transactions.csv")
MISSING_FILES=()

for file in "${REQUIRED_FILES[@]}"; do
  if [ ! -f "Dataset/$file" ]; then
    MISSING_FILES+=("$file")
  fi
done

if [ ${#MISSING_FILES[@]} -ne 0 ]; then
  echo "✗ Missing required data files in Dataset folder:"
  for file in "${MISSING_FILES[@]}"; do
    echo "  - $file"
  done
  exit 1
fi

echo "✓ Dataset folder found with required files"
echo ""

# Check if PostgreSQL is ready
echo "Checking database connection..."
export PGPASSWORD=$POSTGRES_PASSWORD
if pg_isready -h $POSTGRES_HOST -p $POSTGRES_PORT -U $POSTGRES_USER > /dev/null 2>&1; then
  echo "  ✓ Database is ready"
else
  echo "  ✗ Cannot connect to database"
  echo ""
  echo "Please ensure:"
  echo "  1. PostgreSQL is running (docker-compose up -d postgres)"
  echo "  2. Database has been initialized (bash scripts/init_db.sh)"
  exit 1
fi
unset PGPASSWORD

echo ""
echo "Starting data load..."
echo ""

# Check if Python is available
if ! command -v python &> /dev/null; then
  echo "✗ Python is not installed. Please install Python 3.10+"
  exit 1
fi

# Check if load script exists
if [ -f "scripts/load_all_data.py" ]; then
  echo "Running data load script..."
  python scripts/load_all_data.py
  
  if [ $? -eq 0 ]; then
    echo ""
    echo "=========================================="
    echo "✓ Initial data load complete!"
    echo "=========================================="
    echo ""
    echo "Data has been loaded into the data warehouse."
    echo ""
    echo "You can now:"
    echo "  1. Query the data warehouse using pgAdmin 4 or psql"
    echo "  2. Start Airflow to run ETL pipelines: docker-compose up -d"
    echo "  3. Access the web dashboard: http://localhost:3000"
    echo "  4. Access the API docs: http://localhost:8000/docs"
    echo ""
    echo "Example query:"
    echo "  psql -h $POSTGRES_HOST -p $POSTGRES_PORT -U $POSTGRES_USER -d $POSTGRES_DB -c 'SELECT COUNT(*) FROM fact_transactions;'"
    echo ""
  else
    echo ""
    echo "✗ Data load failed. Check the error messages above."
    exit 1
  fi
else
  echo "✗ Data load script not found: scripts/load_all_data.py"
  echo ""
  echo "Please ensure the project is properly set up with all required scripts."
  exit 1
fi
