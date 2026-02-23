"""
Encryption Manager for Banking Transaction Monitoring Platform

Handles data encryption at rest and for sensitive columns using Fernet symmetric encryption.
Supports secure key management through environment variables or key management services.

Requirements: 13.2, 13.3
"""

import os
from pathlib import Path
from typing import Optional, Union
import pandas as pd
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
import base64


class EncryptionManager:
    """
    Manages data encryption at rest and in transit using Fernet symmetric encryption.
    
    Supports:
    - File encryption/decryption for data at rest
    - Column-level encryption for sensitive data
    - Secure key management via environment variables or KMS
    """
    
    def __init__(self, key: Optional[bytes] = None, key_env_var: str = "ENCRYPTION_KEY"):
        """
        Initialize encryption manager with encryption key.
        
        Args:
            key: Encryption key bytes. If None, loads from environment variable.
            key_env_var: Name of environment variable containing the key.
        
        Raises:
            ValueError: If no key is provided and environment variable is not set.
        """
        if key is None:
            key_str = os.environ.get(key_env_var)
            if key_str is None:
                raise ValueError(
                    f"No encryption key provided and {key_env_var} environment variable not set. "
                    f"Generate a key using: EncryptionManager.generate_key()"
                )
            key = key_str.encode()
        
        # Ensure key is valid Fernet key format
        try:
            self.cipher = Fernet(key)
        except Exception as e:
            raise ValueError(f"Invalid encryption key format: {e}")
    
    @staticmethod
    def generate_key() -> bytes:
        """
        Generate a new Fernet encryption key.
        
        Returns:
            bytes: A new encryption key suitable for Fernet encryption.
        """
        return Fernet.generate_key()
    
    @staticmethod
    def derive_key_from_password(password: str, salt: Optional[bytes] = None) -> tuple[bytes, bytes]:
        """
        Derive an encryption key from a password using PBKDF2.
        
        Args:
            password: Password to derive key from.
            salt: Salt for key derivation. If None, generates a new salt.
        
        Returns:
            tuple: (derived_key, salt) - The derived key and salt used.
        """
        if salt is None:
            salt = os.urandom(16)
        
        kdf = PBKDF2HMAC(
            algorithm=hashes.SHA256(),
            length=32,
            salt=salt,
            iterations=100000,
        )
        key = base64.urlsafe_b64encode(kdf.derive(password.encode()))
        return key, salt
    
    def encrypt_file(self, file_path: str, output_path: Optional[str] = None) -> str:
        """
        Encrypt a file and save to disk.
        
        Args:
            file_path: Path to file to encrypt.
            output_path: Path to save encrypted file. If None, appends '.encrypted' to original path.
        
        Returns:
            str: Path to encrypted file.
        
        Raises:
            FileNotFoundError: If input file does not exist.
            IOError: If file read/write fails.
        """
        file_path = Path(file_path)
        if not file_path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")
        
        # Read file contents
        with open(file_path, 'rb') as f:
            plaintext = f.read()
        
        # Encrypt data
        encrypted_data = self.cipher.encrypt(plaintext)
        
        # Determine output path
        if output_path is None:
            output_path = str(file_path) + '.encrypted'
        
        # Write encrypted data
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        with open(output_path, 'wb') as f:
            f.write(encrypted_data)
        
        return str(output_path)
    
    def decrypt_file(self, encrypted_path: str, output_path: Optional[str] = None) -> str:
        """
        Decrypt a file and save to disk.
        
        Args:
            encrypted_path: Path to encrypted file.
            output_path: Path to save decrypted file. If None, removes '.encrypted' extension.
        
        Returns:
            str: Path to decrypted file.
        
        Raises:
            FileNotFoundError: If encrypted file does not exist.
            cryptography.fernet.InvalidToken: If decryption fails (wrong key or corrupted data).
            IOError: If file read/write fails.
        """
        encrypted_path = Path(encrypted_path)
        if not encrypted_path.exists():
            raise FileNotFoundError(f"Encrypted file not found: {encrypted_path}")
        
        # Read encrypted data
        with open(encrypted_path, 'rb') as f:
            encrypted_data = f.read()
        
        # Decrypt data
        plaintext = self.cipher.decrypt(encrypted_data)
        
        # Determine output path
        if output_path is None:
            output_path = str(encrypted_path)
            if output_path.endswith('.encrypted'):
                output_path = output_path[:-10]  # Remove '.encrypted'
            else:
                output_path = output_path + '.decrypted'
        
        # Write decrypted data
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        with open(output_path, 'wb') as f:
            f.write(plaintext)
        
        return str(output_path)
    
    def encrypt_column(self, data: pd.Series, encoding: str = 'utf-8') -> pd.Series:
        """
        Encrypt sensitive column data in a pandas Series.
        
        Args:
            data: Pandas Series containing sensitive data to encrypt.
            encoding: Text encoding for string data (default: 'utf-8').
        
        Returns:
            pd.Series: Series with encrypted values (as base64-encoded strings).
        
        Note:
            - Null values are preserved as null
            - Non-string values are converted to string before encryption
            - Encrypted values are returned as base64-encoded strings for storage
        """
        def encrypt_value(value):
            if pd.isna(value):
                return value
            
            # Convert to string if not already
            if not isinstance(value, str):
                value = str(value)
            
            # Encrypt and return as base64 string for storage
            encrypted_bytes = self.cipher.encrypt(value.encode(encoding))
            return encrypted_bytes.decode('ascii')
        
        return data.apply(encrypt_value)
    
    def decrypt_column(self, data: pd.Series, encoding: str = 'utf-8') -> pd.Series:
        """
        Decrypt encrypted column data in a pandas Series.
        
        Args:
            data: Pandas Series containing encrypted data (as base64-encoded strings).
            encoding: Text encoding for string data (default: 'utf-8').
        
        Returns:
            pd.Series: Series with decrypted values.
        
        Raises:
            cryptography.fernet.InvalidToken: If decryption fails (wrong key or corrupted data).
        """
        def decrypt_value(value):
            if pd.isna(value):
                return value
            
            # Decrypt from base64 string
            encrypted_bytes = value.encode('ascii')
            decrypted_bytes = self.cipher.decrypt(encrypted_bytes)
            return decrypted_bytes.decode(encoding)
        
        return data.apply(decrypt_value)
    
    def encrypt_dataframe_columns(
        self, 
        df: pd.DataFrame, 
        columns: list[str],
        inplace: bool = False
    ) -> pd.DataFrame:
        """
        Encrypt multiple columns in a DataFrame.
        
        Args:
            df: DataFrame containing sensitive columns.
            columns: List of column names to encrypt.
            inplace: If True, modify DataFrame in place. Otherwise return a copy.
        
        Returns:
            pd.DataFrame: DataFrame with encrypted columns.
        
        Raises:
            KeyError: If any specified column does not exist in DataFrame.
        """
        if not inplace:
            df = df.copy()
        
        for col in columns:
            if col not in df.columns:
                raise KeyError(f"Column '{col}' not found in DataFrame")
            df[col] = self.encrypt_column(df[col])
        
        return df
    
    def decrypt_dataframe_columns(
        self,
        df: pd.DataFrame,
        columns: list[str],
        inplace: bool = False
    ) -> pd.DataFrame:
        """
        Decrypt multiple columns in a DataFrame.
        
        Args:
            df: DataFrame containing encrypted columns.
            columns: List of column names to decrypt.
            inplace: If True, modify DataFrame in place. Otherwise return a copy.
        
        Returns:
            pd.DataFrame: DataFrame with decrypted columns.
        
        Raises:
            KeyError: If any specified column does not exist in DataFrame.
            cryptography.fernet.InvalidToken: If decryption fails.
        """
        if not inplace:
            df = df.copy()
        
        for col in columns:
            if col not in df.columns:
                raise KeyError(f"Column '{col}' not found in DataFrame")
            df[col] = self.decrypt_column(df[col])
        
        return df


# Convenience function for key generation
def generate_encryption_key() -> str:
    """
    Generate a new encryption key and return as string for environment variable.
    
    Returns:
        str: Base64-encoded encryption key suitable for ENCRYPTION_KEY environment variable.
    
    Example:
        >>> key = generate_encryption_key()
        >>> print(f"export ENCRYPTION_KEY='{key}'")
    """
    return EncryptionManager.generate_key().decode('ascii')


if __name__ == "__main__":
    # Generate a new key for setup
    print("Generated encryption key:")
    print(generate_encryption_key())
    print("\nAdd this to your .env file:")
    print(f"ENCRYPTION_KEY={generate_encryption_key()}")
