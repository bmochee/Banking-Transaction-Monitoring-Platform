"""Fact Loader Component - Loads fact tables with foreign key resolution.

This module implements fact table loading logic including natural key to surrogate
key resolution, foreign key constraint enforcement, and integration with dimension
loaders.

Requirements: 4.1, 4.4, 4.5, 4.6
"""

from datetime import datetime
from typing import Dict, List, Optional
import pandas as pd

from src.storage.data_warehouse import DataWarehouse
from src.etl.dimension_loader import DimensionLoader


class FactLoader:
    """Loads fact tables with foreign key resolution.
    
    Handles loading of fact_transactions table with automatic resolution of
    natural keys to surrogate keys, foreign key constraint enforcement, and
    rejection of records with missing dimension references.
    
    Attributes:
        data_warehouse: Data warehouse component for database operations
        dimension_loader: Dimension loader for surrogate key lookups
    """
    
    def __init__(
        self,
        data_warehouse: DataWarehouse,
        dimension_loader: DimensionLoader
    ):
        """Initialize Fact Loader.
        
        Args:
            data_warehouse: Data warehouse component
            dimension_loader: Dimension loader for surrogate key resolution
        """
        self.data_warehouse = data_warehouse
        self.dimension_loader = dimension_loader
    
    def load_fact_transactions(
        self,
        transactions: pd.DataFrame,
        execution_id: str,
        enforce_fk: bool = True
    ) -> Dict[str, int]:
        """Load transactions into fact table with FK resolution.
        
        Resolves natural keys to surrogate keys for all dimensions and loads
        the transactions into fact_transactions table. Optionally enforces
        foreign key constraints by rejecting records with missing dimension
        references.
        
        Args:
            transactions: DataFrame with transaction data containing:
                - transaction_id: Unique transaction identifier (required)
                - customer_id: Customer natural key (required)
                - account_id or from_account: Account natural key (required)
                - channel_id or channel: Channel natural key (required)
                - transaction_date or timestamp: Transaction date (required)
                - amount: Transaction amount (required)
                - merchant_category: Merchant category (optional)
                - location_latitude: Location latitude (optional)
                - location_longitude: Location longitude (optional)
            execution_id: ETL execution identifier for lineage tracking
            enforce_fk: If True, reject records with missing FK references (default: True)
        
        Returns:
            Dict[str, int]: Dictionary with loading statistics:
                - records_loaded: Number of records successfully loaded
                - records_rejected: Number of records rejected due to missing FKs
                - missing_customer_fk: Count of records with missing customer FK
                - missing_account_fk: Count of records with missing account FK
                - missing_channel_fk: Count of records with missing channel FK
                - missing_date_fk: Count of records with missing date FK
                
        Raises:
            ValueError: If required columns are missing
            SQLAlchemyError: If database operation fails
        """
        if transactions.empty:
            return {
                'records_loaded': 0,
                'records_rejected': 0,
                'missing_customer_fk': 0,
                'missing_account_fk': 0,
                'missing_channel_fk': 0,
                'missing_date_fk': 0
            }
        
        # Validate required columns
        required_cols = ['transaction_id', 'customer_id', 'amount']
        missing_cols = [col for col in required_cols if col not in transactions.columns]
        if missing_cols:
            raise ValueError(f"Missing required columns: {missing_cols}")
        
        # Resolve surrogate keys
        transactions_with_sk = self.dimension_loader.resolve_surrogate_keys(transactions)
        
        # Track FK resolution statistics
        stats = {
            'records_loaded': 0,
            'records_rejected': 0,
            'missing_customer_fk': 0,
            'missing_account_fk': 0,
            'missing_channel_fk': 0,
            'missing_date_fk': 0
        }
        
        if enforce_fk:
            # Identify records with missing FKs
            missing_customer = transactions_with_sk['customer_sk'].isna()
            missing_account = transactions_with_sk['account_sk'].isna()
            missing_channel = transactions_with_sk['channel_sk'].isna()
            missing_date = transactions_with_sk['date_sk'].isna()
            
            # Count missing FKs
            stats['missing_customer_fk'] = missing_customer.sum()
            stats['missing_account_fk'] = missing_account.sum()
            stats['missing_channel_fk'] = missing_channel.sum()
            stats['missing_date_fk'] = missing_date.sum()
            
            # Filter to only records with all FKs resolved
            has_all_fks = ~(missing_customer | missing_account | missing_channel | missing_date)
            valid_transactions = transactions_with_sk[has_all_fks].copy()
            stats['records_rejected'] = len(transactions_with_sk) - len(valid_transactions)
        else:
            # Load all records even if some FKs are missing
            valid_transactions = transactions_with_sk.copy()
            stats['records_rejected'] = 0
        
        if valid_transactions.empty:
            return stats
        
        # Prepare data for loading
        # Select only columns needed for fact table
        fact_columns = [
            'transaction_id', 'customer_sk', 'account_sk', 'date_sk', 'channel_sk', 'amount'
        ]
        
        # Add optional columns if present
        optional_columns = ['merchant_category', 'location_latitude', 'location_longitude']
        for col in optional_columns:
            if col in valid_transactions.columns:
                fact_columns.append(col)
        
        fact_data = valid_transactions[fact_columns].copy()
        
        # Load to data warehouse
        rows_loaded = self.data_warehouse.load_fact_transactions(
            transactions=fact_data,
            execution_id=execution_id
        )
        
        stats['records_loaded'] = rows_loaded
        
        return stats
    
    def validate_foreign_keys(
        self,
        transactions: pd.DataFrame
    ) -> Dict[str, List[str]]:
        """Validate that all foreign key references exist in dimensions.
        
        Checks each transaction to ensure that all referenced dimension records
        exist. Returns lists of transaction IDs that have missing references.
        
        Args:
            transactions: DataFrame with transaction data including natural keys
        
        Returns:
            Dict[str, List[str]]: Dictionary mapping FK type to list of transaction IDs
                with missing references:
                - missing_customer: Transaction IDs with missing customer FK
                - missing_account: Transaction IDs with missing account FK
                - missing_channel: Transaction IDs with missing channel FK
                - missing_date: Transaction IDs with missing date FK
                
        Raises:
            ValueError: If required columns are missing
        """
        if transactions.empty:
            return {
                'missing_customer': [],
                'missing_account': [],
                'missing_channel': [],
                'missing_date': []
            }
        
        # Resolve surrogate keys
        transactions_with_sk = self.dimension_loader.resolve_surrogate_keys(transactions)
        
        # Identify records with missing FKs
        missing_customer_mask = transactions_with_sk['customer_sk'].isna()
        missing_account_mask = transactions_with_sk['account_sk'].isna()
        missing_channel_mask = transactions_with_sk['channel_sk'].isna()
        missing_date_mask = transactions_with_sk['date_sk'].isna()
        
        # Get transaction IDs for records with missing FKs
        result = {
            'missing_customer': transactions_with_sk[missing_customer_mask]['transaction_id'].tolist(),
            'missing_account': transactions_with_sk[missing_account_mask]['transaction_id'].tolist(),
            'missing_channel': transactions_with_sk[missing_channel_mask]['transaction_id'].tolist(),
            'missing_date': transactions_with_sk[missing_date_mask]['transaction_id'].tolist()
        }
        
        return result
    
    def get_missing_dimension_records(
        self,
        transactions: pd.DataFrame
    ) -> Dict[str, set]:
        """Identify dimension records that need to be loaded before facts.
        
        Analyzes transactions to find natural keys that don't have corresponding
        dimension records. This helps identify which dimension records need to be
        loaded before the fact records can be loaded.
        
        Args:
            transactions: DataFrame with transaction data including natural keys
        
        Returns:
            Dict[str, set]: Dictionary mapping dimension name to set of missing natural keys:
                - customers: Set of missing customer IDs
                - accounts: Set of missing account IDs
                - channels: Set of missing channel IDs
                - dates: Set of missing dates
                
        Raises:
            ValueError: If required columns are missing
        """
        if transactions.empty:
            return {
                'customers': set(),
                'accounts': set(),
                'channels': set(),
                'dates': set()
            }
        
        # Resolve surrogate keys
        transactions_with_sk = self.dimension_loader.resolve_surrogate_keys(transactions)
        
        # Determine column names
        account_col = 'account_id' if 'account_id' in transactions.columns else 'from_account'
        channel_col = 'channel_id' if 'channel_id' in transactions.columns else 'channel'
        date_col = 'transaction_date' if 'transaction_date' in transactions.columns else 'timestamp'
        
        # Find missing customers
        missing_customer_mask = transactions_with_sk['customer_sk'].isna()
        missing_customers = set(transactions_with_sk[missing_customer_mask]['customer_id'].unique())
        
        # Find missing accounts
        missing_account_mask = transactions_with_sk['account_sk'].isna()
        missing_accounts = set(transactions_with_sk[missing_account_mask][account_col].unique())
        
        # Find missing channels
        missing_channel_mask = transactions_with_sk['channel_sk'].isna()
        missing_channels = set(transactions_with_sk[missing_channel_mask][channel_col].unique())
        
        # Find missing dates
        missing_date_mask = transactions_with_sk['date_sk'].isna()
        missing_dates_series = pd.to_datetime(transactions_with_sk[missing_date_mask][date_col]).dt.date
        missing_dates = set(missing_dates_series.unique())
        
        return {
            'customers': missing_customers,
            'accounts': missing_accounts,
            'channels': missing_channels,
            'dates': missing_dates
        }
    
    def load_with_dimension_check(
        self,
        transactions: pd.DataFrame,
        execution_id: str,
        auto_create_dimensions: bool = False
    ) -> Dict[str, any]:
        """Load transactions with automatic dimension checking and optional creation.
        
        Checks for missing dimension records before loading facts. Optionally
        creates missing dimension records automatically (useful for channels and dates).
        
        Args:
            transactions: DataFrame with transaction data
            execution_id: ETL execution identifier
            auto_create_dimensions: If True, automatically create missing channel and
                date dimensions (default: False). Customer and account dimensions
                must be loaded separately as they require more complete data.
        
        Returns:
            Dict containing:
                - load_stats: Loading statistics from load_fact_transactions
                - missing_dimensions: Dictionary of missing dimension records
                - dimensions_created: Dictionary of dimensions that were auto-created
                
        Raises:
            ValueError: If required columns are missing or critical dimensions are missing
            SQLAlchemyError: If database operation fails
        """
        # Check for missing dimensions
        missing_dims = self.get_missing_dimension_records(transactions)
        
        dimensions_created = {
            'channels': 0,
            'dates': 0
        }
        
        if auto_create_dimensions:
            # Auto-create missing channels
            if missing_dims['channels']:
                channel_col = 'channel_id' if 'channel_id' in transactions.columns else 'channel'
                channels_to_create = pd.DataFrame([
                    {
                        'channel_id': ch,
                        'channel_name': ch,
                        'channel_type': 'unknown'
                    }
                    for ch in missing_dims['channels']
                ])
                dimensions_created['channels'] = self.dimension_loader.load_dim_channel(channels_to_create)
            
            # Auto-create missing dates
            if missing_dims['dates']:
                min_date = min(missing_dims['dates'])
                max_date = max(missing_dims['dates'])
                dimensions_created['dates'] = self.dimension_loader.load_dim_date(
                    start_date=min_date,
                    end_date=max_date
                )
        
        # Load fact transactions
        load_stats = self.load_fact_transactions(
            transactions=transactions,
            execution_id=execution_id,
            enforce_fk=True
        )
        
        return {
            'load_stats': load_stats,
            'missing_dimensions': missing_dims,
            'dimensions_created': dimensions_created
        }
