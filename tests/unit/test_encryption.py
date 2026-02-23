"""
Unit tests for EncryptionManager

Tests encryption and decryption functionality for files and columns.
"""

import os
import tempfile
from pathlib import Path
import pytest
import pandas as pd
from cryptography.fernet import Fernet, InvalidToken

from src.security.encryption import EncryptionManager, generate_encryption_key


class TestEncryptionManager:
    """Unit tests for EncryptionManager class"""
    
    @pytest.fixture
    def encryption_key(self):
        """Generate a test encryption key"""
        return Fernet.generate_key()
    
    @pytest.fixture
    def manager(self, encryption_key):
        """Create an EncryptionManager instance with test key"""
        return EncryptionManager(key=encryption_key)
    
    @pytest.fixture
    def temp_dir(self):
        """Create a temporary directory for test files"""
        with tempfile.TemporaryDirectory() as tmpdir:
            yield Path(tmpdir)
    
    def test_initialization_with_key(self, encryption_key):
        """Test EncryptionManager initialization with provided key"""
        manager = EncryptionManager(key=encryption_key)
        assert manager.cipher is not None
    
    def test_initialization_with_env_var(self, encryption_key, monkeypatch):
        """Test EncryptionManager initialization from environment variable"""
        monkeypatch.setenv("ENCRYPTION_KEY", encryption_key.decode('ascii'))
        manager = EncryptionManager()
        assert manager.cipher is not None
    
    def test_initialization_without_key_raises_error(self, monkeypatch):
        """Test that initialization without key raises ValueError"""
        monkeypatch.delenv("ENCRYPTION_KEY", raising=False)
        with pytest.raises(ValueError, match="No encryption key provided"):
            EncryptionManager()
    
    def test_initialization_with_invalid_key(self):
        """Test that initialization with invalid key raises ValueError"""
        with pytest.raises(ValueError, match="Invalid encryption key format"):
            EncryptionManager(key=b"invalid_key")
    
    def test_generate_key(self):
        """Test key generation"""
        key = EncryptionManager.generate_key()
        assert isinstance(key, bytes)
        assert len(key) == 44  # Fernet keys are 44 bytes when base64 encoded
        
        # Verify key is valid by creating a cipher
        cipher = Fernet(key)
        assert cipher is not None
    
    def test_derive_key_from_password(self):
        """Test key derivation from password"""
        password = "test_password_123"
        key1, salt1 = EncryptionManager.derive_key_from_password(password)
        
        assert isinstance(key1, bytes)
        assert isinstance(salt1, bytes)
        assert len(salt1) == 16
        
        # Same password with same salt should produce same key
        key2, _ = EncryptionManager.derive_key_from_password(password, salt=salt1)
        assert key1 == key2
        
        # Different salt should produce different key
        key3, salt3 = EncryptionManager.derive_key_from_password(password)
        assert key1 != key3
        assert salt1 != salt3
    
    def test_encrypt_file(self, manager, temp_dir):
        """Test file encryption"""
        # Create test file
        test_file = temp_dir / "test.txt"
        test_content = b"Sensitive banking data"
        test_file.write_bytes(test_content)
        
        # Encrypt file
        encrypted_path = manager.encrypt_file(str(test_file))
        
        assert Path(encrypted_path).exists()
        assert encrypted_path == str(test_file) + '.encrypted'
        
        # Verify encrypted content is different from original
        encrypted_content = Path(encrypted_path).read_bytes()
        assert encrypted_content != test_content
        assert len(encrypted_content) > len(test_content)  # Encrypted data is larger
    
    def test_encrypt_file_with_custom_output_path(self, manager, temp_dir):
        """Test file encryption with custom output path"""
        test_file = temp_dir / "test.txt"
        test_file.write_bytes(b"Test data")
        
        output_path = temp_dir / "encrypted" / "output.enc"
        encrypted_path = manager.encrypt_file(str(test_file), str(output_path))
        
        assert encrypted_path == str(output_path)
        assert Path(encrypted_path).exists()
    
    def test_encrypt_file_not_found(self, manager):
        """Test encrypting non-existent file raises error"""
        with pytest.raises(FileNotFoundError):
            manager.encrypt_file("/nonexistent/file.txt")
    
    def test_decrypt_file(self, manager, temp_dir):
        """Test file decryption"""
        # Create and encrypt test file
        test_file = temp_dir / "test.txt"
        test_content = b"Sensitive banking data"
        test_file.write_bytes(test_content)
        
        encrypted_path = manager.encrypt_file(str(test_file))
        
        # Decrypt file
        decrypted_path = manager.decrypt_file(encrypted_path)
        
        assert Path(decrypted_path).exists()
        assert decrypted_path == str(test_file)  # Should remove .encrypted extension
        
        # Verify decrypted content matches original
        decrypted_content = Path(decrypted_path).read_bytes()
        assert decrypted_content == test_content
    
    def test_decrypt_file_with_custom_output_path(self, manager, temp_dir):
        """Test file decryption with custom output path"""
        test_file = temp_dir / "test.txt"
        test_content = b"Test data"
        test_file.write_bytes(test_content)
        
        encrypted_path = manager.encrypt_file(str(test_file))
        output_path = temp_dir / "decrypted" / "output.txt"
        
        decrypted_path = manager.decrypt_file(encrypted_path, str(output_path))
        
        assert decrypted_path == str(output_path)
        assert Path(decrypted_path).read_bytes() == test_content
    
    def test_decrypt_file_not_found(self, manager):
        """Test decrypting non-existent file raises error"""
        with pytest.raises(FileNotFoundError):
            manager.decrypt_file("/nonexistent/file.encrypted")
    
    def test_decrypt_file_with_wrong_key(self, temp_dir):
        """Test decrypting with wrong key raises InvalidToken"""
        # Encrypt with one key
        manager1 = EncryptionManager(key=Fernet.generate_key())
        test_file = temp_dir / "test.txt"
        test_file.write_bytes(b"Secret data")
        encrypted_path = manager1.encrypt_file(str(test_file))
        
        # Try to decrypt with different key
        manager2 = EncryptionManager(key=Fernet.generate_key())
        with pytest.raises(InvalidToken):
            manager2.decrypt_file(encrypted_path)
    
    def test_encrypt_column(self, manager):
        """Test column encryption"""
        data = pd.Series(['alice@example.com', 'bob@example.com', 'charlie@example.com'])
        
        encrypted = manager.encrypt_column(data)
        
        assert len(encrypted) == len(data)
        # Verify all values are encrypted (different from original)
        for original, encrypted_val in zip(data, encrypted):
            assert encrypted_val != original
            assert isinstance(encrypted_val, str)
    
    def test_encrypt_column_with_nulls(self, manager):
        """Test column encryption preserves null values"""
        data = pd.Series(['alice@example.com', None, 'bob@example.com', pd.NA])
        
        encrypted = manager.encrypt_column(data)
        
        assert pd.isna(encrypted.iloc[1])
        assert pd.isna(encrypted.iloc[3])
        assert not pd.isna(encrypted.iloc[0])
        assert not pd.isna(encrypted.iloc[2])
    
    def test_encrypt_column_with_non_string_values(self, manager):
        """Test column encryption handles non-string values"""
        data = pd.Series([12345, 67890, 11111])
        
        encrypted = manager.encrypt_column(data)
        
        assert len(encrypted) == len(data)
        for encrypted_val in encrypted:
            assert isinstance(encrypted_val, str)
    
    def test_decrypt_column(self, manager):
        """Test column decryption"""
        original_data = pd.Series(['alice@example.com', 'bob@example.com', 'charlie@example.com'])
        
        encrypted = manager.encrypt_column(original_data)
        decrypted = manager.decrypt_column(encrypted)
        
        pd.testing.assert_series_equal(decrypted, original_data, check_names=False)
    
    def test_decrypt_column_with_nulls(self, manager):
        """Test column decryption preserves null values"""
        original_data = pd.Series(['alice@example.com', None, 'bob@example.com'])
        
        encrypted = manager.encrypt_column(original_data)
        decrypted = manager.decrypt_column(encrypted)
        
        assert decrypted.iloc[0] == 'alice@example.com'
        assert pd.isna(decrypted.iloc[1])
        assert decrypted.iloc[2] == 'bob@example.com'
    
    def test_encrypt_dataframe_columns(self, manager):
        """Test encrypting multiple DataFrame columns"""
        df = pd.DataFrame({
            'customer_id': [1, 2, 3],
            'email': ['alice@example.com', 'bob@example.com', 'charlie@example.com'],
            'phone': ['555-0001', '555-0002', '555-0003'],
            'amount': [100.0, 200.0, 300.0]
        })
        
        encrypted_df = manager.encrypt_dataframe_columns(df, ['email', 'phone'])
        
        # Original DataFrame should be unchanged
        assert df['email'].iloc[0] == 'alice@example.com'
        
        # Encrypted DataFrame should have encrypted columns
        assert encrypted_df['email'].iloc[0] != 'alice@example.com'
        assert encrypted_df['phone'].iloc[0] != '555-0001'
        
        # Non-encrypted columns should be unchanged
        assert encrypted_df['customer_id'].iloc[0] == 1
        assert encrypted_df['amount'].iloc[0] == 100.0
    
    def test_encrypt_dataframe_columns_inplace(self, manager):
        """Test encrypting DataFrame columns in place"""
        df = pd.DataFrame({
            'email': ['alice@example.com', 'bob@example.com'],
            'phone': ['555-0001', '555-0002']
        })
        
        original_email = df['email'].iloc[0]
        manager.encrypt_dataframe_columns(df, ['email'], inplace=True)
        
        # DataFrame should be modified in place
        assert df['email'].iloc[0] != original_email
    
    def test_encrypt_dataframe_columns_missing_column(self, manager):
        """Test encrypting non-existent column raises KeyError"""
        df = pd.DataFrame({'email': ['alice@example.com']})
        
        with pytest.raises(KeyError, match="Column 'phone' not found"):
            manager.encrypt_dataframe_columns(df, ['email', 'phone'])
    
    def test_decrypt_dataframe_columns(self, manager):
        """Test decrypting multiple DataFrame columns"""
        df = pd.DataFrame({
            'customer_id': [1, 2, 3],
            'email': ['alice@example.com', 'bob@example.com', 'charlie@example.com'],
            'phone': ['555-0001', '555-0002', '555-0003']
        })
        
        encrypted_df = manager.encrypt_dataframe_columns(df, ['email', 'phone'])
        decrypted_df = manager.decrypt_dataframe_columns(encrypted_df, ['email', 'phone'])
        
        # Decrypted data should match original
        pd.testing.assert_frame_equal(decrypted_df, df)
    
    def test_decrypt_dataframe_columns_inplace(self, manager):
        """Test decrypting DataFrame columns in place"""
        df = pd.DataFrame({
            'email': ['alice@example.com', 'bob@example.com']
        })
        
        encrypted_df = manager.encrypt_dataframe_columns(df, ['email'])
        manager.decrypt_dataframe_columns(encrypted_df, ['email'], inplace=True)
        
        # DataFrame should be modified in place
        assert encrypted_df['email'].iloc[0] == 'alice@example.com'
    
    def test_file_encryption_round_trip(self, manager, temp_dir):
        """Test complete file encryption and decryption round trip"""
        # Create test file with various content
        test_file = temp_dir / "banking_data.csv"
        test_content = b"customer_id,account_number,balance\n1,ACC001,1000.50\n2,ACC002,2500.75"
        test_file.write_bytes(test_content)
        
        # Encrypt
        encrypted_path = manager.encrypt_file(str(test_file))
        
        # Delete original
        test_file.unlink()
        
        # Decrypt
        decrypted_path = manager.decrypt_file(encrypted_path, str(test_file))
        
        # Verify content matches
        assert Path(decrypted_path).read_bytes() == test_content
    
    def test_column_encryption_round_trip_with_mixed_data(self, manager):
        """Test column encryption round trip with mixed data types"""
        df = pd.DataFrame({
            'email': ['alice@example.com', None, 'charlie@example.com'],
            'ssn': ['123-45-6789', '987-65-4321', None],
            'account': [1001, 1002, 1003]
        })
        
        # Encrypt sensitive columns
        encrypted_df = manager.encrypt_dataframe_columns(df, ['email', 'ssn'])
        
        # Decrypt
        decrypted_df = manager.decrypt_dataframe_columns(encrypted_df, ['email', 'ssn'])
        
        # Verify data integrity
        pd.testing.assert_frame_equal(decrypted_df, df)


class TestGenerateEncryptionKey:
    """Tests for generate_encryption_key convenience function"""
    
    def test_generate_encryption_key(self):
        """Test key generation returns valid string"""
        key = generate_encryption_key()
        
        assert isinstance(key, str)
        assert len(key) == 44  # Fernet keys are 44 characters when base64 encoded
        
        # Verify key can be used to create EncryptionManager
        manager = EncryptionManager(key=key.encode('ascii'))
        assert manager.cipher is not None
    
    def test_generate_encryption_key_uniqueness(self):
        """Test that generated keys are unique"""
        key1 = generate_encryption_key()
        key2 = generate_encryption_key()
        
        assert key1 != key2
