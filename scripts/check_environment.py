#!/usr/bin/env python3
"""Environment Check Script

Verifies that all required components are available for running the ETL pipeline.
"""

import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent))


def check_database():
    """Check if PostgreSQL database is accessible."""
    print("Checking PostgreSQL database connection...")
    try:
        from src.storage.data_warehouse import DataWarehouse
        import os
        
        db_url = os.getenv(
            'DATABASE_URL',
            'postgresql://banking_user:banking_pass@localhost:5432/banking_dw'
        )
        
        dw = DataWarehouse(db_url)
        print("  ✓ PostgreSQL database is accessible")
        dw.close()
        return True
    except Exception as e:
        print(f"  ✗ PostgreSQL database is NOT accessible: {e}")
        print("\n  To start PostgreSQL:")
        print("    docker-compose up -d postgres")
        print("\n  Or check if it's already running:")
        print("    docker ps | grep postgres")
        return False


def check_dataset():
    """Check if Dataset folder exists with required files."""
    print("\nChecking Dataset folder...")
    dataset_path = Path("Dataset")
    
    if not dataset_path.exists():
        print(f"  ✗ Dataset folder not found at {dataset_path}")
        return False
    
    required_files = [
        "transactions.csv",
        "customers.csv",
        "accounts.csv"
    ]
    
    missing_files = []
    for file in required_files:
        file_path = dataset_path / file
        if file_path.exists():
            print(f"  ✓ {file} found")
        else:
            print(f"  ✗ {file} NOT found")
            missing_files.append(file)
    
    return len(missing_files) == 0


def check_directories():
    """Check if required directories exist."""
    print("\nChecking required directories...")
    
    required_dirs = [
        "data/raw",
        "data/cleaned",
        "data/curated",
        "logs",
        "models",
        "config/schema"
    ]
    
    all_exist = True
    for dir_path in required_dirs:
        path = Path(dir_path)
        if path.exists():
            print(f"  ✓ {dir_path}")
        else:
            print(f"  ✗ {dir_path} NOT found")
            all_exist = False
    
    return all_exist


def check_python_packages():
    """Check if required Python packages are installed."""
    print("\nChecking Python packages...")
    
    required_packages = [
        "pandas",
        "sqlalchemy",
        "psycopg2",
        "hypothesis",
        "pytest"
    ]
    
    missing_packages = []
    for package in required_packages:
        try:
            __import__(package)
            print(f"  ✓ {package}")
        except ImportError:
            print(f"  ✗ {package} NOT installed")
            missing_packages.append(package)
    
    if missing_packages:
        print(f"\n  To install missing packages:")
        print(f"    pip install {' '.join(missing_packages)}")
        return False
    
    return True


def main():
    """Main check function."""
    print("="*80)
    print("  Banking Transaction Monitoring Platform")
    print("  Environment Check")
    print("="*80 + "\n")
    
    checks = [
        ("Python Packages", check_python_packages()),
        ("Directories", check_directories()),
        ("Dataset Files", check_dataset()),
        ("PostgreSQL Database", check_database())
    ]
    
    print("\n" + "="*80)
    print("  Summary")
    print("="*80)
    
    all_passed = True
    for name, passed in checks:
        status = "✓ PASS" if passed else "✗ FAIL"
        print(f"  {status}: {name}")
        if not passed:
            all_passed = False
    
    print()
    
    if all_passed:
        print("✓ All checks passed! Ready to run the ETL pipeline.")
        print("\nTo run the end-to-end pipeline test:")
        print("  python scripts/run_end_to_end_pipeline.py")
        return 0
    else:
        print("✗ Some checks failed. Please fix the issues above before running the pipeline.")
        return 1


if __name__ == "__main__":
    sys.exit(main())
