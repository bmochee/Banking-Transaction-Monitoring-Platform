"""
Dataset loader for loading CSV files from the Dataset folder.

This module loads existing banking data files (customers, accounts, loans, transactions)
and validates referential integrity between tables.
"""

import os
import pandas as pd
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Tuple
import shutil


class DatasetLoader:
    """Loads CSV files from Dataset folder and validates referential integrity."""
    
    def __init__(self, dataset_path: str = "Dataset", raw_zone_path: str = "data/raw"):
        """
        Initialize the dataset loader.
        
        Args:
            dataset_path: Path to the Dataset folder containing CSV files
            raw_zone_path: Path to the raw zone for storing loaded data
        """
        self.dataset_path = Path(dataset_path)
        self.raw_zone_path = Path(raw_zone_path)
        self.data: Dict[str, pd.DataFrame] = {}
        self.integrity_errors: List[str] = []
        
    def load_all_files(self) -> Dict[str, pd.DataFrame]:
        """
        Load all CSV files from the Dataset folder.
        
        Returns:
            Dictionary mapping table names to DataFrames
        """
        # Define the files to load
        files_to_load = [
            'customers.csv',
            'accounts.csv',
            'loans.csv',
            'transactions.csv',
            'customer_types.csv',
            'account_types.csv',
            'account_statuses.csv',
            'transaction_types.csv',
            'loan_statuses.csv',
            'addresses.csv',
            'branches.csv'
        ]
        
        for filename in files_to_load:
            file_path = self.dataset_path / filename
            if file_path.exists():
                table_name = filename.replace('.csv', '')
                try:
                    self.data[table_name] = pd.read_csv(file_path)
                    print(f"[OK] Loaded {table_name}: {len(self.data[table_name])} rows")
                except Exception as e:
                    print(f"[ERROR] Error loading {filename}: {str(e)}")
            else:
                print(f"[WARNING] File not found: {filename}")
        
        return self.data
    
    def validate_referential_integrity(self) -> Tuple[bool, List[str]]:
        """
        Validate referential integrity between tables.
        
        Checks:
        - customers.CustomerTypeID → customer_types.CustomerTypeID
        - customers.AddressID → addresses.AddressID
        - accounts.CustomerID → customers.CustomerID
        - accounts.AccountTypeID → account_types.AccountTypeID
        - accounts.AccountStatusID → account_statuses.AccountStatusID
        - loans.CustomerID → customers.CustomerID
        - loans.LoanStatusID → loan_statuses.LoanStatusID
        - transactions.AccountOriginID → accounts.AccountID
        - transactions.AccountDestinationID → accounts.AccountID
        - transactions.TransactionTypeID → transaction_types.TransactionTypeID
        - transactions.BranchID → branches.BranchID
        
        Returns:
            Tuple of (is_valid, list of error messages)
        """
        self.integrity_errors = []
        
        # Check customers → customer_types
        if 'customers' in self.data and 'customer_types' in self.data:
            invalid = self._check_foreign_key(
                'customers', 'CustomerTypeID',
                'customer_types', 'CustomerTypeID'
            )
            if invalid > 0:
                self.integrity_errors.append(
                    f"customers.CustomerTypeID: {invalid} invalid references to customer_types"
                )
        
        # Check customers → addresses
        if 'customers' in self.data and 'addresses' in self.data:
            invalid = self._check_foreign_key(
                'customers', 'AddressID',
                'addresses', 'AddressID'
            )
            if invalid > 0:
                self.integrity_errors.append(
                    f"customers.AddressID: {invalid} invalid references to addresses"
                )
        
        # Check accounts → customers
        if 'accounts' in self.data and 'customers' in self.data:
            invalid = self._check_foreign_key(
                'accounts', 'CustomerID',
                'customers', 'CustomerID'
            )
            if invalid > 0:
                self.integrity_errors.append(
                    f"accounts.CustomerID: {invalid} invalid references to customers"
                )
        
        # Check accounts → account_types
        if 'accounts' in self.data and 'account_types' in self.data:
            invalid = self._check_foreign_key(
                'accounts', 'AccountTypeID',
                'account_types', 'AccountTypeID'
            )
            if invalid > 0:
                self.integrity_errors.append(
                    f"accounts.AccountTypeID: {invalid} invalid references to account_types"
                )
        
        # Check accounts → account_statuses
        if 'accounts' in self.data and 'account_statuses' in self.data:
            invalid = self._check_foreign_key(
                'accounts', 'AccountStatusID',
                'account_statuses', 'AccountStatusID'
            )
            if invalid > 0:
                self.integrity_errors.append(
                    f"accounts.AccountStatusID: {invalid} invalid references to account_statuses"
                )
        
        # Check loans → accounts
        if 'loans' in self.data and 'accounts' in self.data:
            invalid = self._check_foreign_key(
                'loans', 'AccountID',
                'accounts', 'AccountID'
            )
            if invalid > 0:
                self.integrity_errors.append(
                    f"loans.AccountID: {invalid} invalid references to accounts"
                )
        
        # Check loans → loan_statuses
        if 'loans' in self.data and 'loan_statuses' in self.data:
            invalid = self._check_foreign_key(
                'loans', 'LoanStatusID',
                'loan_statuses', 'LoanStatusID'
            )
            if invalid > 0:
                self.integrity_errors.append(
                    f"loans.LoanStatusID: {invalid} invalid references to loan_statuses"
                )
        
        # Check transactions → accounts (origin)
        if 'transactions' in self.data and 'accounts' in self.data:
            invalid = self._check_foreign_key(
                'transactions', 'AccountOriginID',
                'accounts', 'AccountID'
            )
            if invalid > 0:
                self.integrity_errors.append(
                    f"transactions.AccountOriginID: {invalid} invalid references to accounts"
                )
        
        # Check transactions → accounts (destination)
        if 'transactions' in self.data and 'accounts' in self.data:
            invalid = self._check_foreign_key(
                'transactions', 'AccountDestinationID',
                'accounts', 'AccountID'
            )
            if invalid > 0:
                self.integrity_errors.append(
                    f"transactions.AccountDestinationID: {invalid} invalid references to accounts"
                )
        
        # Check transactions → transaction_types
        if 'transactions' in self.data and 'transaction_types' in self.data:
            invalid = self._check_foreign_key(
                'transactions', 'TransactionTypeID',
                'transaction_types', 'TransactionTypeID'
            )
            if invalid > 0:
                self.integrity_errors.append(
                    f"transactions.TransactionTypeID: {invalid} invalid references to transaction_types"
                )
        
        # Check transactions → branches
        if 'transactions' in self.data and 'branches' in self.data:
            invalid = self._check_foreign_key(
                'transactions', 'BranchID',
                'branches', 'BranchID'
            )
            if invalid > 0:
                self.integrity_errors.append(
                    f"transactions.BranchID: {invalid} invalid references to branches"
                )
        
        is_valid = len(self.integrity_errors) == 0
        return is_valid, self.integrity_errors
    
    def _check_foreign_key(self, source_table: str, source_col: str,
                          target_table: str, target_col: str) -> int:
        """
        Check foreign key constraint between two tables.
        
        Returns:
            Number of invalid references (excluding nulls)
        """
        source_df = self.data[source_table]
        target_df = self.data[target_table]
        
        # Get non-null foreign key values
        fk_values = source_df[source_col].dropna()
        
        # Get valid primary key values
        pk_values = set(target_df[target_col].dropna())
        
        # Count invalid references
        invalid_count = sum(~fk_values.isin(pk_values))
        
        return invalid_count
    
    def generate_profiling_report(self) -> str:
        """
        Generate a data profiling report showing row counts, columns, data types, and relationships.
        
        Returns:
            Formatted profiling report as string
        """
        report_lines = []
        report_lines.append("=" * 80)
        report_lines.append("DATA PROFILING REPORT")
        report_lines.append(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        report_lines.append("=" * 80)
        report_lines.append("")
        
        # Table summaries
        report_lines.append("TABLE SUMMARIES")
        report_lines.append("-" * 80)
        
        for table_name, df in sorted(self.data.items()):
            report_lines.append(f"\n{table_name.upper()}")
            report_lines.append(f"  Rows: {len(df):,}")
            report_lines.append(f"  Columns: {len(df.columns)}")
            report_lines.append(f"  Column Details:")
            
            for col in df.columns:
                dtype = df[col].dtype
                null_count = df[col].isna().sum()
                null_pct = (null_count / len(df) * 100) if len(df) > 0 else 0
                report_lines.append(
                    f"    - {col}: {dtype} (nulls: {null_count} / {null_pct:.1f}%)"
                )
        
        # Referential integrity
        report_lines.append("\n" + "=" * 80)
        report_lines.append("REFERENTIAL INTEGRITY")
        report_lines.append("-" * 80)
        
        is_valid, errors = self.validate_referential_integrity()
        
        if is_valid:
            report_lines.append("[OK] All referential integrity checks passed")
        else:
            report_lines.append(f"[ERROR] Found {len(errors)} referential integrity issues:")
            for error in errors:
                report_lines.append(f"  - {error}")
        
        # Relationships
        report_lines.append("\n" + "=" * 80)
        report_lines.append("TABLE RELATIONSHIPS")
        report_lines.append("-" * 80)
        report_lines.append("""
customers
  ├─→ customer_types (CustomerTypeID)
  └─→ addresses (AddressID)

accounts
  ├─→ customers (CustomerID)
  ├─→ account_types (AccountTypeID)
  └─→ account_statuses (AccountStatusID)

loans
  ├─→ accounts (AccountID)
  └─→ loan_statuses (LoanStatusID)

transactions
  ├─→ accounts (AccountOriginID)
  ├─→ accounts (AccountDestinationID)
  ├─→ transaction_types (TransactionTypeID)
  └─→ branches (BranchID)
        """)
        
        report_lines.append("=" * 80)
        
        return "\n".join(report_lines)
    
    def copy_to_raw_zone(self) -> Dict[str, str]:
        """
        Copy loaded data to raw zone with timestamps for ETL processing.
        
        Returns:
            Dictionary mapping table names to raw zone file paths
        """
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        raw_zone_files = {}
        
        # Ensure raw zone directory exists
        self.raw_zone_path.mkdir(parents=True, exist_ok=True)
        
        for table_name, df in self.data.items():
            # Create filename with timestamp
            filename = f"{table_name}_{timestamp}.csv"
            file_path = self.raw_zone_path / filename
            
            # Save to raw zone
            df.to_csv(file_path, index=False)
            raw_zone_files[table_name] = str(file_path)
            print(f"[OK] Copied {table_name} to {file_path}")
        
        return raw_zone_files


def main():
    """Main function to demonstrate data loading."""
    print("Banking Transaction Monitoring - Dataset Loader")
    print("=" * 80)
    print()
    
    # Initialize loader
    loader = DatasetLoader()
    
    # Load all files
    print("Loading CSV files from Dataset folder...")
    print("-" * 80)
    data = loader.load_all_files()
    print()
    
    # Generate profiling report
    print("Generating profiling report...")
    print()
    report = loader.generate_profiling_report()
    print(report)
    
    # Save report to file
    report_path = Path("logs") / f"data_profiling_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
    report_path.parent.mkdir(parents=True, exist_ok=True)
    with open(report_path, 'w', encoding='utf-8') as f:
        f.write(report)
    print(f"\n[OK] Report saved to {report_path}")
    print()
    
    # Copy to raw zone
    print("Copying data to raw zone...")
    print("-" * 80)
    raw_files = loader.copy_to_raw_zone()
    print()
    print(f"[OK] Successfully copied {len(raw_files)} tables to raw zone")
    print()


if __name__ == "__main__":
    main()
