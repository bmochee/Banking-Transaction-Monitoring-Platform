"""
Example usage of EncryptionManager for Banking Transaction Monitoring Platform

This example demonstrates how to use the EncryptionManager to:
1. Generate encryption keys
2. Encrypt/decrypt files (data at rest)
3. Encrypt/decrypt sensitive columns in DataFrames
"""

import os
import sys
import pandas as pd
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.security.encryption import EncryptionManager, generate_encryption_key


def example_key_generation():
    """Example: Generate and store encryption key"""
    print("=" * 60)
    print("Example 1: Key Generation")
    print("=" * 60)
    
    # Generate a new encryption key
    key = generate_encryption_key()
    print(f"Generated encryption key: {key[:20]}...")
    print("\nAdd this to your .env file:")
    print(f"ENCRYPTION_KEY={key}")
    print()


def example_file_encryption():
    """Example: Encrypt and decrypt files"""
    print("=" * 60)
    print("Example 2: File Encryption")
    print("=" * 60)
    
    # Create encryption manager
    key = EncryptionManager.generate_key()
    manager = EncryptionManager(key=key)
    
    # Create a sample file with sensitive data
    sample_data = b"Customer ID: 12345\nAccount: ACC-98765\nBalance: $50,000"
    
    # Write to temporary file
    temp_file = Path("temp_sensitive_data.txt")
    temp_file.write_bytes(sample_data)
    print(f"Created file: {temp_file}")
    print(f"Original content:\n{sample_data.decode()}\n")
    
    # Encrypt the file
    encrypted_file = manager.encrypt_file(str(temp_file))
    print(f"Encrypted file: {encrypted_file}")
    
    # Show encrypted content (unreadable)
    encrypted_content = Path(encrypted_file).read_bytes()
    print(f"Encrypted content (first 50 bytes): {encrypted_content[:50]}...\n")
    
    # Decrypt the file
    decrypted_file = manager.decrypt_file(encrypted_file)
    decrypted_content = Path(decrypted_file).read_bytes()
    print(f"Decrypted file: {decrypted_file}")
    print(f"Decrypted content:\n{decrypted_content.decode()}\n")
    
    # Verify round-trip
    assert decrypted_content == sample_data
    print("✓ Round-trip encryption/decryption successful!")
    
    # Cleanup
    temp_file.unlink()
    Path(encrypted_file).unlink()
    print()


def example_column_encryption():
    """Example: Encrypt sensitive columns in DataFrame"""
    print("=" * 60)
    print("Example 3: Column Encryption")
    print("=" * 60)
    
    # Create encryption manager
    key = EncryptionManager.generate_key()
    manager = EncryptionManager(key=key)
    
    # Create sample customer data
    df = pd.DataFrame({
        'customer_id': [1001, 1002, 1003],
        'name': ['Alice Johnson', 'Bob Smith', 'Charlie Brown'],
        'email': ['alice@example.com', 'bob@example.com', 'charlie@example.com'],
        'ssn': ['123-45-6789', '987-65-4321', '555-12-3456'],
        'balance': [50000.00, 75000.00, 120000.00]
    })
    
    print("Original DataFrame:")
    print(df)
    print()
    
    # Encrypt sensitive columns (email and SSN)
    encrypted_df = manager.encrypt_dataframe_columns(
        df, 
        columns=['email', 'ssn']
    )
    
    print("DataFrame with encrypted columns:")
    print(encrypted_df)
    print()
    
    # Decrypt the columns
    decrypted_df = manager.decrypt_dataframe_columns(
        encrypted_df,
        columns=['email', 'ssn']
    )
    
    print("Decrypted DataFrame:")
    print(decrypted_df)
    print()
    
    # Verify round-trip
    pd.testing.assert_frame_equal(df, decrypted_df)
    print("✓ Round-trip column encryption/decryption successful!")
    print()


def example_environment_variable_key():
    """Example: Use encryption key from environment variable"""
    print("=" * 60)
    print("Example 4: Environment Variable Key")
    print("=" * 60)
    
    # Generate and set key in environment
    key = generate_encryption_key()
    os.environ['ENCRYPTION_KEY'] = key
    
    print("Set ENCRYPTION_KEY environment variable")
    
    # Create manager without explicit key (uses environment variable)
    manager = EncryptionManager()
    
    print("Created EncryptionManager using environment variable")
    
    # Test encryption
    data = pd.Series(['sensitive1', 'sensitive2', 'sensitive3'])
    encrypted = manager.encrypt_column(data)
    decrypted = manager.decrypt_column(encrypted)
    
    pd.testing.assert_series_equal(data, decrypted, check_names=False)
    print("✓ Encryption with environment variable key successful!")
    print()


def example_production_workflow():
    """Example: Production workflow for encrypting data at rest"""
    print("=" * 60)
    print("Example 5: Production Workflow")
    print("=" * 60)
    
    # Simulate production scenario
    key = EncryptionManager.generate_key()
    manager = EncryptionManager(key=key)
    
    # 1. Load sensitive customer data
    customer_data = pd.DataFrame({
        'customer_id': [1, 2, 3],
        'email': ['customer1@bank.com', 'customer2@bank.com', 'customer3@bank.com'],
        'phone': ['555-0001', '555-0002', '555-0003'],
        'account_number': ['ACC001', 'ACC002', 'ACC003'],
        'balance': [10000, 20000, 30000]
    })
    
    print("Step 1: Load customer data")
    print(customer_data.head())
    print()
    
    # 2. Encrypt PII columns before storing
    sensitive_columns = ['email', 'phone', 'account_number']
    encrypted_data = manager.encrypt_dataframe_columns(
        customer_data,
        columns=sensitive_columns
    )
    
    print("Step 2: Encrypt PII columns")
    print(f"Encrypted columns: {sensitive_columns}")
    print(encrypted_data.head())
    print()
    
    # 3. Save encrypted data to storage (simulated)
    print("Step 3: Save encrypted data to storage")
    print("✓ Data saved with PII encrypted at rest")
    print()
    
    # 4. Later, when data is needed, decrypt specific columns
    print("Step 4: Retrieve and decrypt data when needed")
    decrypted_data = manager.decrypt_dataframe_columns(
        encrypted_data,
        columns=sensitive_columns
    )
    print(decrypted_data.head())
    print()
    
    # Verify data integrity
    pd.testing.assert_frame_equal(customer_data, decrypted_data)
    print("✓ Production workflow completed successfully!")
    print()


if __name__ == "__main__":
    print("\n" + "=" * 60)
    print("EncryptionManager Examples")
    print("Banking Transaction Monitoring Platform")
    print("=" * 60 + "\n")
    
    # Run all examples
    example_key_generation()
    example_file_encryption()
    example_column_encryption()
    example_environment_variable_key()
    example_production_workflow()
    
    print("=" * 60)
    print("All examples completed successfully!")
    print("=" * 60)
