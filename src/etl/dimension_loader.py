"""Dimension Loader Component - Populates dimension tables in the data warehouse.

This module implements dimension table loading logic including surrogate key
generation and SCD Type 2 logic for tracking historical changes in customer
risk profiles.

Requirements: 4.2, 4.3, 4.7, 4.8
"""

from datetime import date, datetime
from typing import Dict, List, Optional
import pandas as pd

from src.storage.data_warehouse import DataWarehouse


class DimensionLoader:
    """Loads and manages dimension tables in the data warehouse.
    
    Handles population of all dimension tables (dim_customer, dim_account,
    dim_channel, dim_date) with automatic surrogate key generation and
    SCD Type 2 logic for dim_customer to track historical changes.
    
    Attributes:
        data_warehouse: Data warehouse component for database operations
    """
    
    def __init__(self, data_warehouse: DataWarehouse):
        """Initialize Dimension Loader.
        
        Args:
            data_warehouse: Data warehouse component
        """
        self.data_warehouse = data_warehouse
    
    def load_dim_customer(
        self,
        customers: pd.DataFrame,
        scd_type: int = 2
    ) -> int:
        """Load customer dimension with SCD support.
        
        Populates dim_customer table with customer data. Supports both SCD Type 1
        (overwrite) and SCD Type 2 (historical tracking) strategies.
        
        For SCD Type 2, tracks changes in:
        - risk_rating
        - income_bracket
        - kyc_status
        
        Args:
            customers: DataFrame with customer data containing:
                - customer_id: Natural key (required)
                - full_name: Customer full name
                - date_of_birth: Date of birth
                - income_bracket: Income bracket classification
                - risk_rating: Risk rating (e.g., 'low', 'medium', 'high')
                - kyc_status: KYC verification status
            scd_type: SCD type - 1 for overwrite, 2 for historical tracking (default: 2)
        
        Returns:
            int: Number of rows affected (inserted or updated)
            
        Raises:
            ValueError: If required columns are missing
            SQLAlchemyError: If database operation fails
        """
        if customers.empty:
            return 0
        
        # Validate required columns
        required_cols = ['customer_id']
        missing_cols = [col for col in required_cols if col not in customers.columns]
        if missing_cols:
            raise ValueError(f"Missing required columns: {missing_cols}")
        
        # Add effective_date if not present
        customers = customers.copy()
        if 'effective_date' not in customers.columns:
            customers['effective_date'] = date.today()
        
        # Upsert to data warehouse
        rows_affected = self.data_warehouse.upsert_dimension(
            dimension_name='dim_customer',
            records=customers,
            scd_type=scd_type
        )
        
        return rows_affected
    
    def load_dim_account(self, accounts: pd.DataFrame) -> int:
        """Load account dimension.
        
        Populates dim_account table with account data using SCD Type 1
        (overwrite existing records).
        
        Args:
            accounts: DataFrame with account data containing:
                - account_id: Natural key (required)
                - account_type: Account type (e.g., 'checking', 'savings')
                - account_status: Account status (e.g., 'active', 'closed')
                - opening_date: Account opening date
                - customer_id: Associated customer ID
        
        Returns:
            int: Number of rows affected (inserted or updated)
            
        Raises:
            ValueError: If required columns are missing
            SQLAlchemyError: If database operation fails
        """
        if accounts.empty:
            return 0
        
        # Validate required columns
        required_cols = ['account_id', 'account_type', 'account_status', 'customer_id']
        missing_cols = [col for col in required_cols if col not in accounts.columns]
        if missing_cols:
            raise ValueError(f"Missing required columns: {missing_cols}")
        
        # Upsert to data warehouse (SCD Type 1)
        rows_affected = self.data_warehouse.upsert_dimension(
            dimension_name='dim_account',
            records=accounts,
            scd_type=1
        )
        
        return rows_affected
    
    def load_dim_channel(self, channels: pd.DataFrame) -> int:
        """Load channel dimension.
        
        Populates dim_channel table with transaction channel data using
        SCD Type 1 (overwrite existing records).
        
        Args:
            channels: DataFrame with channel data containing:
                - channel_id: Natural key (required)
                - channel_name: Channel display name
                - channel_type: Channel type (e.g., 'digital', 'physical')
        
        Returns:
            int: Number of rows affected (inserted or updated)
            
        Raises:
            ValueError: If required columns are missing
            SQLAlchemyError: If database operation fails
        """
        if channels.empty:
            return 0
        
        # Validate required columns
        required_cols = ['channel_id', 'channel_name', 'channel_type']
        missing_cols = [col for col in required_cols if col not in channels.columns]
        if missing_cols:
            raise ValueError(f"Missing required columns: {missing_cols}")
        
        # Upsert to data warehouse (SCD Type 1)
        rows_affected = self.data_warehouse.upsert_dimension(
            dimension_name='dim_channel',
            records=channels,
            scd_type=1
        )
        
        return rows_affected
    
    def load_dim_date(
        self,
        start_date: date,
        end_date: date,
        holidays: Optional[List[date]] = None
    ) -> int:
        """Load date dimension for a date range.
        
        Populates dim_date table with date records for the specified range.
        Automatically calculates date attributes like day of week, quarter, etc.
        
        Args:
            start_date: Start date of the range (inclusive)
            end_date: End date of the range (inclusive)
            holidays: Optional list of holiday dates to mark in the dimension
        
        Returns:
            int: Number of rows affected (inserted or updated)
            
        Raises:
            ValueError: If start_date is after end_date
            SQLAlchemyError: If database operation fails
        """
        if start_date > end_date:
            raise ValueError(f"start_date ({start_date}) must be <= end_date ({end_date})")
        
        holidays = holidays or []
        holiday_set = set(holidays)
        
        # Generate date records
        date_records = []
        current_date = start_date
        
        while current_date <= end_date:
            # Calculate date attributes
            date_sk = int(current_date.strftime("%Y%m%d"))
            day_of_week = current_date.weekday() + 1  # 1=Monday, 7=Sunday
            day_of_month = current_date.day
            day_of_year = current_date.timetuple().tm_yday
            week_of_year = current_date.isocalendar()[1]
            month = current_date.month
            quarter = (month - 1) // 3 + 1
            year = current_date.year
            is_weekend = day_of_week in [6, 7]  # Saturday or Sunday
            is_holiday = current_date in holiday_set
            
            date_records.append({
                'date_sk': date_sk,
                'full_date': current_date,
                'day_of_week': day_of_week,
                'day_of_month': day_of_month,
                'day_of_year': day_of_year,
                'week_of_year': week_of_year,
                'month': month,
                'quarter': quarter,
                'year': year,
                'is_weekend': is_weekend,
                'is_holiday': is_holiday
            })
            
            # Move to next day
            current_date = date.fromordinal(current_date.toordinal() + 1)
        
        # Create DataFrame
        dates_df = pd.DataFrame(date_records)
        
        # Upsert to data warehouse (SCD Type 1)
        rows_affected = self.data_warehouse.upsert_dimension(
            dimension_name='dim_date',
            records=dates_df,
            scd_type=1
        )
        
        return rows_affected
    
    def get_customer_surrogate_key(self, customer_id: str) -> Optional[int]:
        """Get surrogate key for a customer.
        
        Looks up the current surrogate key for a customer by their natural key.
        For SCD Type 2, returns the key of the current record (is_current=TRUE).
        
        Args:
            customer_id: Customer natural key
        
        Returns:
            Optional[int]: Surrogate key if found, None otherwise
        """
        return self.data_warehouse.get_surrogate_key(
            dimension='dim_customer',
            natural_key={'customer_id': customer_id}
        )
    
    def get_account_surrogate_key(self, account_id: str) -> Optional[int]:
        """Get surrogate key for an account.
        
        Looks up the surrogate key for an account by its natural key.
        
        Args:
            account_id: Account natural key
        
        Returns:
            Optional[int]: Surrogate key if found, None otherwise
        """
        return self.data_warehouse.get_surrogate_key(
            dimension='dim_account',
            natural_key={'account_id': account_id}
        )
    
    def get_channel_surrogate_key(self, channel_id: str) -> Optional[int]:
        """Get surrogate key for a channel.
        
        Looks up the surrogate key for a channel by its natural key.
        
        Args:
            channel_id: Channel natural key
        
        Returns:
            Optional[int]: Surrogate key if found, None otherwise
        """
        return self.data_warehouse.get_surrogate_key(
            dimension='dim_channel',
            natural_key={'channel_id': channel_id}
        )
    
    def get_date_surrogate_key(self, full_date: date) -> Optional[int]:
        """Get surrogate key for a date.
        
        Looks up the surrogate key for a date. The date_sk is typically
        the date in YYYYMMDD format as an integer.
        
        Args:
            full_date: Date to look up
        
        Returns:
            Optional[int]: Surrogate key if found, None otherwise
        """
        return self.data_warehouse.get_surrogate_key(
            dimension='dim_date',
            natural_key={'full_date': full_date}
        )
    
    def resolve_surrogate_keys(
        self,
        transactions: pd.DataFrame
    ) -> pd.DataFrame:
        """Resolve natural keys to surrogate keys for all dimensions.
        
        Takes a transaction DataFrame with natural keys and adds surrogate key
        columns by looking up each dimension. This prepares the data for loading
        into the fact table.
        
        Args:
            transactions: DataFrame with natural keys:
                - customer_id: Customer natural key
                - account_id: Account natural key (from_account or account_id)
                - channel_id: Channel natural key
                - transaction_date: Transaction date
        
        Returns:
            pd.DataFrame: DataFrame with added surrogate key columns:
                - customer_sk
                - account_sk
                - channel_sk
                - date_sk
                
        Raises:
            ValueError: If required natural key columns are missing
        """
        if transactions.empty:
            return transactions
        
        # Validate required columns
        required_cols = ['customer_id']
        missing_cols = [col for col in required_cols if col not in transactions.columns]
        if missing_cols:
            raise ValueError(f"Missing required columns: {missing_cols}")
        
        # Determine account column name
        account_col = None
        if 'account_id' in transactions.columns:
            account_col = 'account_id'
        elif 'from_account' in transactions.columns:
            account_col = 'from_account'
        else:
            raise ValueError("Missing account column: need 'account_id' or 'from_account'")
        
        # Determine date column name
        date_col = None
        if 'transaction_date' in transactions.columns:
            date_col = 'transaction_date'
        elif 'timestamp' in transactions.columns:
            date_col = 'timestamp'
        else:
            raise ValueError("Missing date column: need 'transaction_date' or 'timestamp'")
        
        # Determine channel column name
        channel_col = 'channel_id' if 'channel_id' in transactions.columns else 'channel'
        if channel_col not in transactions.columns:
            raise ValueError("Missing channel column: need 'channel_id' or 'channel'")
        
        result = transactions.copy()
        
        # Resolve customer surrogate keys
        result['customer_sk'] = result['customer_id'].apply(
            lambda cid: self.get_customer_surrogate_key(cid)
        )
        
        # Resolve account surrogate keys
        result['account_sk'] = result[account_col].apply(
            lambda aid: self.get_account_surrogate_key(aid)
        )
        
        # Resolve channel surrogate keys
        result['channel_sk'] = result[channel_col].apply(
            lambda chid: self.get_channel_surrogate_key(chid)
        )
        
        # Resolve date surrogate keys
        # Convert to date if it's a timestamp
        result['_date_only'] = pd.to_datetime(result[date_col]).dt.date
        result['date_sk'] = result['_date_only'].apply(
            lambda d: self.get_date_surrogate_key(d)
        )
        result = result.drop(columns=['_date_only'])
        
        return result
    
    def load_all_dimensions(
        self,
        customers: Optional[pd.DataFrame] = None,
        accounts: Optional[pd.DataFrame] = None,
        channels: Optional[pd.DataFrame] = None,
        date_range: Optional[tuple] = None,
        holidays: Optional[List[date]] = None
    ) -> Dict[str, int]:
        """Load all dimension tables in one operation.
        
        Convenience method to load multiple dimensions at once. Loads dimensions
        in the correct order to respect foreign key dependencies.
        
        Args:
            customers: Customer dimension data (optional)
            accounts: Account dimension data (optional)
            channels: Channel dimension data (optional)
            date_range: Tuple of (start_date, end_date) for date dimension (optional)
            holidays: List of holiday dates for date dimension (optional)
        
        Returns:
            Dict[str, int]: Dictionary mapping dimension names to rows affected
        """
        results = {}
        
        # Load customers first (no dependencies)
        if customers is not None and not customers.empty:
            results['dim_customer'] = self.load_dim_customer(customers)
        
        # Load accounts (depends on customers via customer_id FK)
        if accounts is not None and not accounts.empty:
            results['dim_account'] = self.load_dim_account(accounts)
        
        # Load channels (no dependencies)
        if channels is not None and not channels.empty:
            results['dim_channel'] = self.load_dim_channel(channels)
        
        # Load date dimension (no dependencies)
        if date_range is not None:
            start_date, end_date = date_range
            results['dim_date'] = self.load_dim_date(start_date, end_date, holidays)
        
        return results
