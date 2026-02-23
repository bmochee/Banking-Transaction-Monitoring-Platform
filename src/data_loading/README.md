# Data Loading Module

This module provides functionality to load CSV files from the Dataset folder and prepare them for ETL processing.

## Features

- **Load CSV Files**: Automatically loads all banking data files from the Dataset folder
- **Referential Integrity Validation**: Validates foreign key relationships between tables
- **Data Profiling**: Generates comprehensive reports showing:
  - Row counts and column details for each table
  - Data types and null value statistics
  - Referential integrity status
  - Table relationships diagram
- **Raw Zone Copy**: Copies loaded data to the raw zone with timestamps for ETL processing

## Usage

### Command Line

Run the data loader directly:

```bash
python src/data_loading/dataset_loader.py
```

This will:
1. Load all CSV files from the Dataset folder
2. Validate referential integrity
3. Generate a profiling report (saved to `logs/`)
4. Copy data to `data/raw/` with timestamps

### Programmatic Usage

```python
from src.data_loading.dataset_loader import DatasetLoader

# Initialize loader
loader = DatasetLoader(
    dataset_path="Dataset",
    raw_zone_path="data/raw"
)

# Load all files
data = loader.load_all_files()

# Validate referential integrity
is_valid, errors = loader.validate_referential_integrity()
if not is_valid:
    print("Integrity errors:", errors)

# Generate profiling report
report = loader.generate_profiling_report()
print(report)

# Copy to raw zone
raw_files = loader.copy_to_raw_zone()
```

## Data Files Loaded

The loader processes the following CSV files:

### Core Tables
- `customers.csv` - Customer master data (1,111 rows)
- `accounts.csv` - Bank accounts (1,667 rows)
- `loans.csv` - Loan information (333 rows)
- `transactions.csv` - Financial transactions (50,000 rows)

### Reference Tables
- `customer_types.csv` - Customer type classifications
- `account_types.csv` - Account type definitions
- `account_statuses.csv` - Account status codes
- `transaction_types.csv` - Transaction type definitions
- `loan_statuses.csv` - Loan status codes
- `addresses.csv` - Address information
- `branches.csv` - Branch information

## Referential Integrity Checks

The loader validates the following relationships:

- `customers.CustomerTypeID` → `customer_types.CustomerTypeID`
- `customers.AddressID` → `addresses.AddressID`
- `accounts.CustomerID` → `customers.CustomerID`
- `accounts.AccountTypeID` → `account_types.AccountTypeID`
- `accounts.AccountStatusID` → `account_statuses.AccountStatusID`
- `loans.AccountID` → `accounts.AccountID`
- `loans.LoanStatusID` → `loan_statuses.LoanStatusID`
- `transactions.AccountOriginID` → `accounts.AccountID`
- `transactions.AccountDestinationID` → `accounts.AccountID`
- `transactions.TransactionTypeID` → `transaction_types.TransactionTypeID`
- `transactions.BranchID` → `branches.BranchID`

## Output

### Profiling Report

The profiling report includes:
- Table summaries with row counts and column details
- Data type information for each column
- Null value statistics (count and percentage)
- Referential integrity validation results
- Visual table relationships diagram

Reports are saved to `logs/data_profiling_report_YYYYMMDD_HHMMSS.txt`

### Raw Zone Files

Data files are copied to `data/raw/` with timestamps:
- Format: `{table_name}_YYYYMMDD_HHMMSS.csv`
- Example: `customers_20260213_114408.csv`

This timestamping ensures:
- Immutability of raw data
- Traceability for ETL processing
- Support for incremental loading

## Requirements

- Python 3.10+
- pandas
- pathlib (standard library)

## Testing

Run unit tests:

```bash
python -m pytest tests/unit/test_dataset_loader.py -v
```

## Next Steps

After loading data to the raw zone, the ETL pipeline will:
1. Read from raw zone
2. Validate and cleanse data
3. Transform to cleaned zone
4. Load to curated zone (data warehouse)
