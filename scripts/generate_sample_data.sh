#!/bin/bash
# Generate Sample Data Script
# This script generates synthetic banking data for demonstration purposes

set -e

echo "=========================================="
echo "Generating Sample Data"
echo "=========================================="

# Check if Dataset folder exists
if [ -d "Dataset" ]; then
  echo ""
  echo "✓ Dataset folder already exists with data files:"
  ls -lh Dataset/*.csv | awk '{print "  - " $9 " (" $5 ")"}'
  echo ""
  read -p "Do you want to regenerate the data? (y/N): " -n 1 -r
  echo
  if [[ ! $REPLY =~ ^[Yy]$ ]]; then
    echo "Keeping existing data. Exiting."
    exit 0
  fi
  echo "Regenerating data..."
fi

echo ""
echo "Note: The Dataset folder contains pre-generated realistic banking data."
echo "This includes:"
echo "  - customers.csv: Customer profiles with demographics and risk ratings"
echo "  - accounts.csv: Bank accounts linked to customers"
echo "  - transactions.csv: Transaction records with amounts and timestamps"
echo "  - loans.csv: Loan information with repayment history"
echo "  - Reference tables: account types, statuses, branches, etc."
echo ""

# Check if Python is available
if ! command -v python &> /dev/null; then
  echo "✗ Python is not installed. Please install Python 3.10+ to generate data."
  exit 1
fi

# Check if we have a data generation script
if [ -f "scripts/generate_synthetic_data.py" ]; then
  echo "Running data generation script..."
  python scripts/generate_synthetic_data.py
  echo "  ✓ Synthetic data generated successfully"
else
  echo "⚠ Data generation script not found."
  echo ""
  echo "The Dataset folder should already contain sample data."
  echo "If you need to generate new data, you can:"
  echo "  1. Use the existing Dataset folder (recommended)"
  echo "  2. Create a custom data generation script"
  echo "  3. Import your own CSV files into the Dataset folder"
  echo ""
  
  # Verify Dataset folder has required files
  REQUIRED_FILES=("customers.csv" "accounts.csv" "transactions.csv")
  MISSING_FILES=()
  
  for file in "${REQUIRED_FILES[@]}"; do
    if [ ! -f "Dataset/$file" ]; then
      MISSING_FILES+=("$file")
    fi
  done
  
  if [ ${#MISSING_FILES[@]} -eq 0 ]; then
    echo "✓ All required data files are present in Dataset folder"
  else
    echo "✗ Missing required files in Dataset folder:"
    for file in "${MISSING_FILES[@]}"; do
      echo "  - $file"
    done
    exit 1
  fi
fi

echo ""
echo "=========================================="
echo "✓ Sample data ready!"
echo "=========================================="
echo ""
echo "Data location: Dataset/"
echo ""
echo "Next steps:"
echo "  1. Run: bash scripts/init_db.sh"
echo "  2. Run: bash scripts/run_initial_load.sh"
echo ""
