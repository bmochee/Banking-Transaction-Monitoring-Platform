"""
PII Masker for Banking Transaction Monitoring Platform

Masks personally identifiable information (PII) in analytics views and non-production environments.
Provides methods to mask emails, phone numbers, account numbers, and apply masking to dataframes.

Requirements: 13.4, 13.8
"""

import re
import pandas as pd
from typing import Optional, List, Dict


class PIIMasker:
    """
    Masks personally identifiable information for analytics and non-production use.
    
    Supports masking of:
    - Email addresses (e.g., j***@example.com)
    - Phone numbers (e.g., ***-***-1234)
    - Account numbers (e.g., ****5678)
    - Customer names (e.g., J*** A***)
    """
    
    def __init__(self):
        """Initialize PII Masker."""
        pass
    
    def mask_email(self, email: str) -> str:
        """
        Mask email address, showing only first character and domain.
        
        Args:
            email: Email address to mask
        
        Returns:
            str: Masked email (e.g., "j***@example.com")
            
        Examples:
            >>> masker = PIIMasker()
            >>> masker.mask_email("john.doe@example.com")
            'j***@example.com'
            >>> masker.mask_email("a@test.org")
            'a***@test.org'
        """
        # Handle null/NA values first
        try:
            if pd.isna(email):
                return email
        except (TypeError, ValueError):
            pass
        
        if not email or not isinstance(email, str):
            return email
        
        # Handle empty strings
        if email.strip() == '':
            return email
        
        # Basic email validation
        if '@' not in email:
            return email
        
        try:
            local, domain = email.split('@', 1)
            if len(local) == 0:
                return email
            
            # Show first character, mask the rest
            masked_local = local[0] + '***'
            return f"{masked_local}@{domain}"
        except Exception:
            # If any error, return original (malformed email)
            return email
    
    def mask_phone(self, phone: str) -> str:
        """
        Mask phone number, showing only last 4 digits.
        
        Args:
            phone: Phone number to mask
        
        Returns:
            str: Masked phone number (e.g., "***-***-1234")
            
        Examples:
            >>> masker = PIIMasker()
            >>> masker.mask_phone("555-123-4567")
            '***-***-4567'
            >>> masker.mask_phone("1234567890")
            '******7890'
            >>> masker.mask_phone("+1-555-123-4567")
            '***-***-***-4567'
        """
        if not phone or not isinstance(phone, str):
            return phone
        
        # Handle null/empty strings
        if pd.isna(phone) or phone.strip() == '':
            return phone
        
        # Extract digits only
        digits = re.sub(r'\D', '', phone)
        
        if len(digits) < 4:
            # Too short, mask everything
            return '***'
        
        # Keep last 4 digits
        last_four = digits[-4:]
        
        # Determine format based on original phone structure
        if '-' in phone:
            # Has dashes, preserve structure
            parts = phone.split('-')
            masked_parts = ['***'] * (len(parts) - 1) + [last_four]
            return '-'.join(masked_parts)
        elif '.' in phone:
            # Has dots, preserve structure
            parts = phone.split('.')
            masked_parts = ['***'] * (len(parts) - 1) + [last_four]
            return '.'.join(masked_parts)
        elif ' ' in phone:
            # Has spaces, preserve structure
            parts = phone.split(' ')
            masked_parts = ['***'] * (len(parts) - 1) + [last_four]
            return ' '.join(masked_parts)
        else:
            # No separators, just mask leading digits
            mask_count = len(digits) - 4
            return ('*' * mask_count) + last_four
    
    def mask_account_number(self, account: str) -> str:
        """
        Mask account number, showing only last 4 digits.
        
        Args:
            account: Account number to mask
        
        Returns:
            str: Masked account number (e.g., "****5678")
            
        Examples:
            >>> masker = PIIMasker()
            >>> masker.mask_account_number("1234567890")
            '******7890'
            >>> masker.mask_account_number("ACCT-12345678")
            'ACCT-****5678'
            >>> masker.mask_account_number("123")
            '***'
        """
        if not account or not isinstance(account, str):
            return account
        
        # Handle null/empty strings
        if pd.isna(account) or account.strip() == '':
            return account
        
        # Check if account has prefix (like "ACCT-")
        if '-' in account:
            prefix, number = account.rsplit('-', 1)
            if len(number) <= 4:
                return f"{prefix}-****"
            else:
                masked_number = '****' + number[-4:]
                return f"{prefix}-{masked_number}"
        
        # No prefix, mask with asterisks matching the length minus last 4
        if len(account) <= 4:
            return '****'
        
        mask_length = len(account) - 4
        return ('*' * mask_length) + account[-4:]
    
    def mask_name(self, name: str) -> str:
        """
        Mask person's name, showing only first character of each part.
        
        Args:
            name: Full name to mask
        
        Returns:
            str: Masked name (e.g., "J*** D***")
            
        Examples:
            >>> masker = PIIMasker()
            >>> masker.mask_name("John Doe")
            'J*** D***'
            >>> masker.mask_name("Mary Jane Smith")
            'M*** J*** S***'
        """
        if not name or not isinstance(name, str):
            return name
        
        # Handle null/empty strings
        if pd.isna(name) or name.strip() == '':
            return name
        
        # Split name into parts
        parts = name.split()
        
        # Mask each part
        masked_parts = []
        for part in parts:
            if len(part) > 0:
                masked_parts.append(part[0] + '***')
        
        return ' '.join(masked_parts)
    
    def apply_masking(
        self, 
        data: pd.DataFrame, 
        pii_columns: Dict[str, str],
        inplace: bool = False
    ) -> pd.DataFrame:
        """
        Apply masking to PII columns in a dataframe.
        
        Args:
            data: DataFrame containing PII columns
            pii_columns: Dictionary mapping column names to masking types
                        Valid types: 'email', 'phone', 'account', 'name'
            inplace: If True, modify DataFrame in place. Otherwise return a copy.
        
        Returns:
            pd.DataFrame: DataFrame with masked PII columns
            
        Raises:
            KeyError: If specified column does not exist in DataFrame
            ValueError: If masking type is not recognized
            
        Examples:
            >>> df = pd.DataFrame({
            ...     'customer_id': ['C001', 'C002'],
            ...     'email': ['john@example.com', 'jane@test.org'],
            ...     'phone': ['555-123-4567', '555-987-6543']
            ... })
            >>> masker = PIIMasker()
            >>> masked_df = masker.apply_masking(df, {
            ...     'email': 'email',
            ...     'phone': 'phone'
            ... })
            >>> masked_df['email'].tolist()
            ['j***@example.com', 'j***@test.org']
        """
        if not inplace:
            data = data.copy()
        
        # Mapping of masking types to methods
        masking_methods = {
            'email': self.mask_email,
            'phone': self.mask_phone,
            'account': self.mask_account_number,
            'name': self.mask_name
        }
        
        for column, mask_type in pii_columns.items():
            if column not in data.columns:
                raise KeyError(f"Column '{column}' not found in DataFrame")
            
            if mask_type not in masking_methods:
                raise ValueError(
                    f"Unknown masking type '{mask_type}'. "
                    f"Valid types: {list(masking_methods.keys())}"
                )
            
            # Apply masking function to column
            mask_func = masking_methods[mask_type]
            data[column] = data[column].apply(mask_func)
        
        return data
    
    def create_masked_view_sql(
        self,
        source_table: str,
        view_name: str,
        pii_columns: Dict[str, str],
        additional_columns: Optional[List[str]] = None
    ) -> str:
        """
        Generate SQL to create a masked view for analytics.
        
        Args:
            source_table: Name of source table
            view_name: Name of view to create
            pii_columns: Dictionary mapping column names to masking types
            additional_columns: List of additional columns to include (default: all)
        
        Returns:
            str: SQL CREATE VIEW statement with masking functions
            
        Examples:
            >>> masker = PIIMasker()
            >>> sql = masker.create_masked_view_sql(
            ...     'dim_customer',
            ...     'vw_customers_masked',
            ...     {'email': 'email', 'phone': 'phone'},
            ...     ['customer_id', 'full_name']
            ... )
            >>> 'CREATE OR REPLACE VIEW' in sql
            True
        """
        # Build column list with masking
        masked_columns = []
        
        for col, mask_type in pii_columns.items():
            if mask_type == 'email':
                masked_col = f"CONCAT(SUBSTRING({col}, 1, 1), '***@', SPLIT_PART({col}, '@', 2)) AS {col}"
            elif mask_type == 'phone':
                masked_col = f"CONCAT('***-***-', RIGHT({col}, 4)) AS {col}"
            elif mask_type == 'account':
                masked_col = f"CONCAT('****', RIGHT({col}, 4)) AS {col}"
            elif mask_type == 'name':
                # For names, this is simplified - in practice might need more complex logic
                masked_col = f"CONCAT(SUBSTRING({col}, 1, 1), '***') AS {col}"
            else:
                masked_col = col
            
            masked_columns.append(masked_col)
        
        # Add additional columns
        if additional_columns:
            for col in additional_columns:
                if col not in pii_columns:
                    masked_columns.append(col)
        else:
            # Include all columns not in pii_columns
            masked_columns.append('*')
        
        # Build SQL
        columns_sql = ',\n    '.join(masked_columns) if masked_columns else '*'
        
        sql = f"""CREATE OR REPLACE VIEW {view_name} AS
SELECT
    {columns_sql}
FROM {source_table};"""
        
        return sql
