"""Data Cleanser Component - Handles null values, duplicates, and standardization.

This module implements data cleansing operations for dataframes, including
configurable null handling strategies, duplicate removal, and financial field
standardization for amounts, dates, and currencies.

Requirements: 3.2, 3.3, 3.4
"""

from typing import Dict, List
import pandas as pd
import numpy as np
from datetime import datetime


class DataCleanser:
    """Handles null values, duplicates, and standardization.
    
    The DataCleanser provides methods to clean and standardize data according
    to configurable rules, ensuring data quality and consistency across the
    ETL pipeline.
    """
    
    def handle_nulls(self, data: pd.DataFrame, null_strategy: Dict) -> pd.DataFrame:
        """Apply null handling strategies per column.
        
        Processes null values in the dataframe according to column-specific
        strategies. Supports three strategies:
        - 'drop': Remove rows with null values in this column
        - 'fill': Replace nulls with a specified value
        - 'keep': Leave null values as-is
        
        Args:
            data: DataFrame to process
            null_strategy: Dictionary mapping column names to strategy configs.
                Each strategy config is a dict with:
                - 'strategy': One of 'drop', 'fill', or 'keep'
                - 'fill_value': Value to use for 'fill' strategy (optional)
                
                Example:
                {
                    'customer_id': {'strategy': 'drop'},
                    'amount': {'strategy': 'fill', 'fill_value': 0.0},
                    'notes': {'strategy': 'keep'}
                }
        
        Returns:
            pd.DataFrame: Cleaned dataframe with null handling applied
            
        Raises:
            ValueError: If strategy is invalid or fill_value missing for 'fill' strategy
        """
        result = data.copy()
        
        for col_name, strategy_config in null_strategy.items():
            # Skip columns not in dataframe
            if col_name not in result.columns:
                continue
            
            strategy = strategy_config.get('strategy')
            
            if strategy == 'drop':
                # Remove rows where this column has null values
                result = result.dropna(subset=[col_name])
            
            elif strategy == 'fill':
                # Fill null values with specified value
                if 'fill_value' not in strategy_config:
                    raise ValueError(
                        f"Column '{col_name}' has 'fill' strategy but no 'fill_value' specified"
                    )
                fill_value = strategy_config['fill_value']
                result[col_name] = result[col_name].fillna(fill_value)
            
            elif strategy == 'keep':
                # Do nothing - keep nulls as-is
                pass
            
            else:
                raise ValueError(
                    f"Invalid null handling strategy for column '{col_name}': {strategy}. "
                    f"Must be one of: 'drop', 'fill', 'keep'"
                )
        
        return result
    
    def remove_duplicates(self, data: pd.DataFrame, subset: List[str]) -> pd.DataFrame:
        """Remove duplicate records based on subset of columns.
        
        Identifies and removes duplicate rows based on the specified key columns,
        keeping only the first occurrence of each unique combination.
        
        Args:
            data: DataFrame to deduplicate
            subset: List of column names to use for identifying duplicates.
                Rows with identical values in all these columns are considered duplicates.
        
        Returns:
            pd.DataFrame: Deduplicated dataframe with only unique records
            
        Raises:
            ValueError: If any column in subset does not exist in dataframe
        """
        # Validate that all subset columns exist
        missing_cols = [col for col in subset if col not in data.columns]
        if missing_cols:
            raise ValueError(
                f"Cannot remove duplicates: columns not found in dataframe: {missing_cols}"
            )
        
        # Remove duplicates, keeping first occurrence
        result = data.drop_duplicates(subset=subset, keep='first')
        
        return result
    
    def standardize_financial_fields(self, data: pd.DataFrame) -> pd.DataFrame:
        """Standardize amounts, currencies, dates to consistent formats.
        
        Applies standardization rules to financial fields:
        - Amount fields: Round to 2 decimal places, ensure numeric type
        - Date fields: Convert to datetime64 format
        - Currency fields: Convert to uppercase, strip whitespace
        
        The method automatically detects and processes columns based on naming
        conventions:
        - Amount columns: contain 'amount' in name (case-insensitive)
        - Date columns: contain 'date' or 'timestamp' in name (case-insensitive)
        - Currency columns: contain 'currency' in name (case-insensitive)
        
        Args:
            data: DataFrame to standardize
        
        Returns:
            pd.DataFrame: Standardized dataframe with consistent field formats
        """
        result = data.copy()
        
        for col_name in result.columns:
            col_lower = col_name.lower()
            
            # Standardize amount fields
            if 'amount' in col_lower:
                result[col_name] = self._standardize_amount(result[col_name])
            
            # Standardize date fields
            elif 'date' in col_lower or 'timestamp' in col_lower:
                result[col_name] = self._standardize_date(result[col_name])
            
            # Standardize currency fields
            elif 'currency' in col_lower:
                result[col_name] = self._standardize_currency(result[col_name])
        
        return result
    
    def _standardize_amount(self, series: pd.Series) -> pd.Series:
        """Standardize amount column to 2 decimal places.
        
        Args:
            series: Amount column to standardize
            
        Returns:
            pd.Series: Standardized amount column
        """
        # Convert to numeric, coercing errors to NaN
        numeric_series = pd.to_numeric(series, errors='coerce')
        
        # Round to 2 decimal places
        standardized = numeric_series.round(2)
        
        return standardized
    
    def _standardize_date(self, series: pd.Series) -> pd.Series:
        """Standardize date column to datetime64 format.
        
        Args:
            series: Date column to standardize
            
        Returns:
            pd.Series: Standardized date column
        """
        # Convert to datetime, coercing errors to NaT
        standardized = pd.to_datetime(series, errors='coerce')
        
        return standardized
    
    def _standardize_currency(self, series: pd.Series) -> pd.Series:
        """Standardize currency column to uppercase.
        
        Args:
            series: Currency column to standardize
            
        Returns:
            pd.Series: Standardized currency column
        """
        # Convert to string, strip whitespace, convert to uppercase
        standardized = series.astype(str).str.strip().str.upper()
        
        # Replace 'NAN' and 'NONE' strings (from NaN/None conversion) back to NaN
        standardized = standardized.replace(['NAN', 'NONE'], np.nan)
        
        return standardized
