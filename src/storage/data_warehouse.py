"""Data Warehouse Component - PostgreSQL-based dimensional data warehouse.

This module implements the Curated Zone (Data Warehouse) using PostgreSQL with
a star schema design. It supports loading fact tables, managing dimension tables
with SCD Type 1 and Type 2 logic, surrogate key lookups, and metadata tracking
for ETL execution, data lineage, audit trail, and data quality violations.

Requirements: 2.3, 4.1, 4.2, 4.3, 4.4, 14.1, 14.2, 14.4
"""

from datetime import datetime, date
from typing import Dict, Optional, List, Any
import pandas as pd
from sqlalchemy import create_engine, text, MetaData, Table, Column, Integer, String, Date, Boolean, TIMESTAMP
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError


class DataWarehouse:
    """PostgreSQL-based dimensional data warehouse.
    
    Implements a star schema with fact and dimension tables. Supports:
    - Loading transaction facts with foreign key resolution
    - Dimension management with SCD Type 1 (overwrite) and Type 2 (historical tracking)
    - Surrogate key lookups for natural key resolution
    
    Attributes:
        engine: SQLAlchemy engine for database connections
        metadata: SQLAlchemy metadata for table reflection
    """
    
    def __init__(self, connection_string: str):
        """Initialize Data Warehouse connection.
        
        Args:
            connection_string: PostgreSQL connection string
                Format: postgresql://user:password@host:port/database
        
        Raises:
            SQLAlchemyError: If connection fails
        """
        try:
            self.engine = create_engine(connection_string)
            self.metadata = MetaData()
            # Test connection
            with self.engine.connect() as conn:
                conn.execute(text("SELECT 1"))
        except SQLAlchemyError as e:
            raise SQLAlchemyError(f"Failed to connect to database: {str(e)}")
    
    def load_fact_transactions(
        self, 
        transactions: pd.DataFrame, 
        execution_id: str
    ) -> int:
        """Load transactions into fact table.
        
        Inserts transaction records into the fact_transactions table. All foreign
        keys (customer_sk, account_sk, date_sk, channel_sk) must already be resolved
        before calling this method.
        
        Args:
            transactions: DataFrame with columns:
                - transaction_id: Unique transaction identifier
                - customer_sk: Foreign key to dim_customer
                - account_sk: Foreign key to dim_account
                - date_sk: Foreign key to dim_date
                - channel_sk: Foreign key to dim_channel
                - amount: Transaction amount
                - merchant_category: Optional merchant category
                - location_latitude: Optional latitude
                - location_longitude: Optional longitude
            execution_id: ETL execution identifier for lineage tracking
        
        Returns:
            int: Number of rows inserted
            
        Raises:
            ValueError: If required columns are missing or data is invalid
            SQLAlchemyError: If database operation fails
        """
        if transactions.empty:
            return 0
        
        # Validate required columns
        required_cols = [
            'transaction_id', 'customer_sk', 'account_sk', 
            'date_sk', 'channel_sk', 'amount'
        ]
        missing_cols = [col for col in required_cols if col not in transactions.columns]
        if missing_cols:
            raise ValueError(f"Missing required columns: {missing_cols}")
        
        # Add execution_id and created_at
        transactions = transactions.copy()
        transactions['execution_id'] = execution_id
        transactions['created_at'] = datetime.now()
        
        # Select columns for insertion
        insert_cols = required_cols + [
            'merchant_category', 'location_latitude', 'location_longitude',
            'execution_id', 'created_at'
        ]
        # Only include columns that exist in the dataframe
        insert_cols = [col for col in insert_cols if col in transactions.columns]
        
        try:
            # Insert into fact_transactions
            # Note: We use the default partition (will need to create partitions separately)
            # Reduced chunksize to 100 to avoid SQL parameter limit errors
            rows_inserted = transactions[insert_cols].to_sql(
                'fact_transactions',
                self.engine,
                if_exists='append',
                index=False,
                method='multi',
                chunksize=100
            )
            return rows_inserted if rows_inserted else len(transactions)
        except SQLAlchemyError as e:
            raise SQLAlchemyError(f"Failed to load fact transactions: {str(e)}")
    
    def upsert_dimension(
        self, 
        dimension_name: str, 
        records: pd.DataFrame,
        scd_type: int = 1
    ) -> int:
        """Upsert dimension records with SCD support.
        
        Supports two Slowly Changing Dimension strategies:
        - SCD Type 1: Overwrite existing records (no history)
        - SCD Type 2: Create new records for changes, expire old records (full history)
        
        For SCD Type 2, the method:
        1. Identifies changed records by comparing natural keys
        2. Expires old records (sets is_current=False, expiration_date=today)
        3. Inserts new records (sets is_current=True, effective_date=today)
        
        Args:
            dimension_name: Name of dimension table (e.g., 'dim_customer', 'dim_account')
            records: DataFrame with dimension data including natural key columns
            scd_type: SCD type - 1 for overwrite, 2 for historical tracking (default: 1)
        
        Returns:
            int: Number of rows affected (inserted or updated)
            
        Raises:
            ValueError: If dimension_name is invalid or scd_type not supported
            SQLAlchemyError: If database operation fails
        """
        if records.empty:
            return 0
        
        valid_dimensions = ['dim_customer', 'dim_account', 'dim_channel', 'dim_date']
        if dimension_name not in valid_dimensions:
            raise ValueError(f"Invalid dimension: {dimension_name}. Must be one of {valid_dimensions}")
        
        if scd_type not in [1, 2]:
            raise ValueError(f"Unsupported SCD type: {scd_type}. Must be 1 or 2")
        
        try:
            if scd_type == 1:
                return self._upsert_scd_type1(dimension_name, records)
            else:  # scd_type == 2
                return self._upsert_scd_type2(dimension_name, records)
        except SQLAlchemyError as e:
            raise SQLAlchemyError(f"Failed to upsert dimension {dimension_name}: {str(e)}")
    
    def _upsert_scd_type1(self, dimension_name: str, records: pd.DataFrame) -> int:
        """Upsert dimension with SCD Type 1 (overwrite).
        
        For existing records (matched by natural key), updates all attributes.
        For new records, inserts them.
        """
        # Get natural key column based on dimension
        natural_key_map = {
            'dim_customer': 'customer_id',
            'dim_account': 'account_id',
            'dim_channel': 'channel_id',
            'dim_date': 'full_date'
        }
        natural_key = natural_key_map[dimension_name]
        
        if natural_key not in records.columns:
            raise ValueError(f"Natural key '{natural_key}' not found in records")
        
        records = records.copy()
        records['created_at'] = datetime.now()
        
        # For simplicity, we'll use pandas to_sql with if_exists='append'
        # and handle duplicates with ON CONFLICT for PostgreSQL
        # This requires using raw SQL for proper UPSERT
        
        rows_affected = 0
        with self.engine.begin() as conn:
            for _, row in records.iterrows():
                if dimension_name == 'dim_customer':
                    # For dim_customer with SCD Type 1, we update the current record
                    result = conn.execute(text("""
                        INSERT INTO dim_customer (customer_id, full_name, date_of_birth, 
                                                 income_bracket, risk_rating, kyc_status,
                                                 effective_date, is_current, created_at, updated_at)
                        VALUES (:customer_id, :full_name, :date_of_birth, :income_bracket,
                               :risk_rating, :kyc_status, :effective_date, TRUE, :created_at, :updated_at)
                        ON CONFLICT (customer_sk) DO UPDATE SET
                            full_name = EXCLUDED.full_name,
                            date_of_birth = EXCLUDED.date_of_birth,
                            income_bracket = EXCLUDED.income_bracket,
                            risk_rating = EXCLUDED.risk_rating,
                            kyc_status = EXCLUDED.kyc_status,
                            updated_at = EXCLUDED.updated_at
                    """), {
                        'customer_id': row[natural_key],
                        'full_name': row.get('full_name'),
                        'date_of_birth': row.get('date_of_birth'),
                        'income_bracket': row.get('income_bracket'),
                        'risk_rating': row.get('risk_rating'),
                        'kyc_status': row.get('kyc_status'),
                        'effective_date': row.get('effective_date', date.today()),
                        'created_at': datetime.now(),
                        'updated_at': datetime.now()
                    })
                elif dimension_name == 'dim_account':
                    result = conn.execute(text("""
                        INSERT INTO dim_account (account_id, account_type, account_status,
                                                opening_date, customer_id, created_at)
                        VALUES (:account_id, :account_type, :account_status, :opening_date,
                               :customer_id, :created_at)
                        ON CONFLICT (account_id) DO UPDATE SET
                            account_type = EXCLUDED.account_type,
                            account_status = EXCLUDED.account_status,
                            opening_date = EXCLUDED.opening_date,
                            customer_id = EXCLUDED.customer_id
                    """), {
                        'account_id': row[natural_key],
                        'account_type': row.get('account_type'),
                        'account_status': row.get('account_status'),
                        'opening_date': row.get('opening_date'),
                        'customer_id': row.get('customer_id'),
                        'created_at': datetime.now()
                    })
                elif dimension_name == 'dim_channel':
                    result = conn.execute(text("""
                        INSERT INTO dim_channel (channel_id, channel_name, channel_type, created_at)
                        VALUES (:channel_id, :channel_name, :channel_type, :created_at)
                        ON CONFLICT (channel_id) DO UPDATE SET
                            channel_name = EXCLUDED.channel_name,
                            channel_type = EXCLUDED.channel_type
                    """), {
                        'channel_id': row[natural_key],
                        'channel_name': row.get('channel_name'),
                        'channel_type': row.get('channel_type'),
                        'created_at': datetime.now()
                    })
                elif dimension_name == 'dim_date':
                    result = conn.execute(text("""
                        INSERT INTO dim_date (date_sk, full_date, day_of_week, day_of_month,
                                            day_of_year, week_of_year, month, quarter, year,
                                            is_weekend, is_holiday)
                        VALUES (:date_sk, :full_date, :day_of_week, :day_of_month, :day_of_year,
                               :week_of_year, :month, :quarter, :year, :is_weekend, :is_holiday)
                        ON CONFLICT (date_sk) DO UPDATE SET
                            full_date = EXCLUDED.full_date,
                            day_of_week = EXCLUDED.day_of_week,
                            day_of_month = EXCLUDED.day_of_month,
                            day_of_year = EXCLUDED.day_of_year,
                            week_of_year = EXCLUDED.week_of_year,
                            month = EXCLUDED.month,
                            quarter = EXCLUDED.quarter,
                            year = EXCLUDED.year,
                            is_weekend = EXCLUDED.is_weekend,
                            is_holiday = EXCLUDED.is_holiday
                    """), {
                        'date_sk': row.get('date_sk'),
                        'full_date': row[natural_key],
                        'day_of_week': row.get('day_of_week'),
                        'day_of_month': row.get('day_of_month'),
                        'day_of_year': row.get('day_of_year'),
                        'week_of_year': row.get('week_of_year'),
                        'month': row.get('month'),
                        'quarter': row.get('quarter'),
                        'year': row.get('year'),
                        'is_weekend': row.get('is_weekend', False),
                        'is_holiday': row.get('is_holiday', False)
                    })
                rows_affected += result.rowcount
        
        return rows_affected
    
    def _upsert_scd_type2(self, dimension_name: str, records: pd.DataFrame) -> int:
        """Upsert dimension with SCD Type 2 (historical tracking).
        
        Creates new records for changes and expires old records.
        Only supported for dim_customer currently.
        """
        if dimension_name != 'dim_customer':
            raise ValueError(f"SCD Type 2 only supported for dim_customer, got {dimension_name}")
        
        natural_key = 'customer_id'
        if natural_key not in records.columns:
            raise ValueError(f"Natural key '{natural_key}' not found in records")
        
        rows_affected = 0
        today = date.today()
        
        with self.engine.begin() as conn:
            for _, row in records.iterrows():
                customer_id = row[natural_key]
                
                # Check if customer exists and if attributes changed
                existing = conn.execute(text("""
                    SELECT customer_sk, risk_rating, income_bracket, kyc_status
                    FROM dim_customer
                    WHERE customer_id = :customer_id AND is_current = TRUE
                """), {'customer_id': customer_id}).fetchone()
                
                if existing:
                    # Check if any tracked attributes changed
                    changed = (
                        existing[1] != row.get('risk_rating') or
                        existing[2] != row.get('income_bracket') or
                        existing[3] != row.get('kyc_status')
                    )
                    
                    if changed:
                        # Expire old record
                        result = conn.execute(text("""
                            UPDATE dim_customer
                            SET is_current = FALSE,
                                expiration_date = :expiration_date,
                                updated_at = :updated_at
                            WHERE customer_sk = :customer_sk
                        """), {
                            'customer_sk': existing[0],
                            'expiration_date': today,
                            'updated_at': datetime.now()
                        })
                        rows_affected += result.rowcount
                        
                        # Insert new record
                        result = conn.execute(text("""
                            INSERT INTO dim_customer (customer_id, full_name, date_of_birth,
                                                     income_bracket, risk_rating, kyc_status,
                                                     effective_date, is_current, created_at, updated_at)
                            VALUES (:customer_id, :full_name, :date_of_birth, :income_bracket,
                                   :risk_rating, :kyc_status, :effective_date, TRUE, :created_at, :updated_at)
                        """), {
                            'customer_id': customer_id,
                            'full_name': row.get('full_name'),
                            'date_of_birth': row.get('date_of_birth'),
                            'income_bracket': row.get('income_bracket'),
                            'risk_rating': row.get('risk_rating'),
                            'kyc_status': row.get('kyc_status'),
                            'effective_date': today,
                            'created_at': datetime.now(),
                            'updated_at': datetime.now()
                        })
                        rows_affected += result.rowcount
                else:
                    # New customer - insert
                    result = conn.execute(text("""
                        INSERT INTO dim_customer (customer_id, full_name, date_of_birth,
                                                 income_bracket, risk_rating, kyc_status,
                                                 effective_date, is_current, created_at, updated_at)
                        VALUES (:customer_id, :full_name, :date_of_birth, :income_bracket,
                               :risk_rating, :kyc_status, :effective_date, TRUE, :created_at, :updated_at)
                    """), {
                        'customer_id': customer_id,
                        'full_name': row.get('full_name'),
                        'date_of_birth': row.get('date_of_birth'),
                        'income_bracket': row.get('income_bracket'),
                        'risk_rating': row.get('risk_rating'),
                        'kyc_status': row.get('kyc_status'),
                        'effective_date': today,
                        'created_at': datetime.now(),
                        'updated_at': datetime.now()
                    })
                    rows_affected += result.rowcount
        
        return rows_affected
    
    def get_surrogate_key(
        self, 
        dimension: str, 
        natural_key: Dict[str, Any]
    ) -> Optional[int]:
        """Lookup surrogate key for natural key.
        
        Retrieves the surrogate key (primary key) for a dimension record
        identified by its natural key. For SCD Type 2 dimensions, returns
        the surrogate key of the current record (is_current=TRUE).
        
        Args:
            dimension: Dimension table name (e.g., 'dim_customer', 'dim_account')
            natural_key: Dictionary mapping natural key column(s) to value(s)
                Examples:
                - {'customer_id': 'CUST001'}
                - {'account_id': 'ACC123'}
                - {'channel_id': 'ATM'}
        
        Returns:
            Optional[int]: Surrogate key if found, None otherwise
            
        Raises:
            ValueError: If dimension is invalid or natural_key is empty
            SQLAlchemyError: If database query fails
        """
        valid_dimensions = ['dim_customer', 'dim_account', 'dim_channel', 'dim_date']
        if dimension not in valid_dimensions:
            raise ValueError(f"Invalid dimension: {dimension}. Must be one of {valid_dimensions}")
        
        if not natural_key:
            raise ValueError("natural_key cannot be empty")
        
        # Map dimension to surrogate key column
        sk_column_map = {
            'dim_customer': 'customer_sk',
            'dim_account': 'account_sk',
            'dim_channel': 'channel_sk',
            'dim_date': 'date_sk'
        }
        sk_column = sk_column_map[dimension]
        
        try:
            # Build WHERE clause
            where_clauses = []
            params = {}
            for key, value in natural_key.items():
                where_clauses.append(f"{key} = :{key}")
                params[key] = value
            
            # For SCD Type 2 dimensions, add is_current filter
            if dimension == 'dim_customer':
                where_clauses.append("is_current = TRUE")
            
            where_clause = " AND ".join(where_clauses)
            
            query = text(f"""
                SELECT {sk_column}
                FROM {dimension}
                WHERE {where_clause}
                LIMIT 1
            """)
            
            with self.engine.connect() as conn:
                result = conn.execute(query, params).fetchone()
                return result[0] if result else None
        except SQLAlchemyError as e:
            raise SQLAlchemyError(f"Failed to lookup surrogate key: {str(e)}")
    
    def log_etl_execution(
        self,
        execution_id: str,
        pipeline_name: str,
        start_time: datetime,
        end_time: Optional[datetime] = None,
        status: str = 'running',
        records_processed: Optional[int] = None,
        records_rejected: Optional[int] = None,
        error_message: Optional[str] = None
    ) -> None:
        """Log ETL execution to metadata table.
        
        Records ETL pipeline execution details for tracking and monitoring.
        
        Args:
            execution_id: Unique identifier for this execution
            pipeline_name: Name of the pipeline being executed
            start_time: Execution start timestamp
            end_time: Execution end timestamp (None if still running)
            status: Execution status ('running', 'success', 'failed')
            records_processed: Number of records successfully processed
            records_rejected: Number of records rejected due to errors
            error_message: Error message if execution failed
            
        Raises:
            SQLAlchemyError: If database operation fails
        """
        try:
            with self.engine.begin() as conn:
                conn.execute(text("""
                    INSERT INTO etl_execution_log 
                    (execution_id, pipeline_name, start_time, end_time, status,
                     records_processed, records_rejected, error_message)
                    VALUES (:execution_id, :pipeline_name, :start_time, :end_time, :status,
                            :records_processed, :records_rejected, :error_message)
                    ON CONFLICT (execution_id) DO UPDATE SET
                        end_time = EXCLUDED.end_time,
                        status = EXCLUDED.status,
                        records_processed = EXCLUDED.records_processed,
                        records_rejected = EXCLUDED.records_rejected,
                        error_message = EXCLUDED.error_message
                """), {
                    'execution_id': execution_id,
                    'pipeline_name': pipeline_name,
                    'start_time': start_time,
                    'end_time': end_time,
                    'status': status,
                    'records_processed': records_processed,
                    'records_rejected': records_rejected,
                    'error_message': error_message
                })
        except SQLAlchemyError as e:
            raise SQLAlchemyError(f"Failed to log ETL execution: {str(e)}")
    
    def record_lineage(
        self,
        source_path: str,
        destination_path: str,
        transformation_type: str,
        execution_id: str
    ) -> int:
        """Record data lineage for a transformation.
        
        Tracks data flow from source to destination for traceability.
        
        Args:
            source_path: Path to source data (e.g., 'data/raw/transactions.csv')
            destination_path: Path to destination data (e.g., 'data/cleaned/transactions.parquet')
            transformation_type: Type of transformation applied (e.g., 'validation', 'cleansing')
            execution_id: ETL execution identifier
            
        Returns:
            int: Lineage record ID
            
        Raises:
            SQLAlchemyError: If database operation fails
        """
        try:
            with self.engine.begin() as conn:
                result = conn.execute(text("""
                    INSERT INTO data_lineage 
                    (source_path, destination_path, transformation_type, execution_id)
                    VALUES (:source_path, :destination_path, :transformation_type, :execution_id)
                    RETURNING lineage_id
                """), {
                    'source_path': source_path,
                    'destination_path': destination_path,
                    'transformation_type': transformation_type,
                    'execution_id': execution_id
                })
                return result.fetchone()[0]
        except SQLAlchemyError as e:
            raise SQLAlchemyError(f"Failed to record lineage: {str(e)}")
    
    def get_lineage(
        self,
        destination_path: Optional[str] = None,
        execution_id: Optional[str] = None
    ) -> pd.DataFrame:
        """Query data lineage records.
        
        Retrieves lineage information for tracing data flow.
        
        Args:
            destination_path: Filter by destination path (optional)
            execution_id: Filter by execution ID (optional)
            
        Returns:
            DataFrame with lineage records containing:
                - lineage_id
                - source_path
                - destination_path
                - transformation_type
                - execution_id
                - created_at
                
        Raises:
            SQLAlchemyError: If database query fails
        """
        try:
            where_clauses = []
            params = {}
            
            if destination_path:
                where_clauses.append("destination_path = :destination_path")
                params['destination_path'] = destination_path
            
            if execution_id:
                where_clauses.append("execution_id = :execution_id")
                params['execution_id'] = execution_id
            
            where_clause = " WHERE " + " AND ".join(where_clauses) if where_clauses else ""
            
            query = text(f"""
                SELECT lineage_id, source_path, destination_path, 
                       transformation_type, execution_id, created_at
                FROM data_lineage
                {where_clause}
                ORDER BY created_at DESC
            """)
            
            with self.engine.connect() as conn:
                result = conn.execute(query, params)
                return pd.DataFrame(result.fetchall(), columns=result.keys())
        except SQLAlchemyError as e:
            raise SQLAlchemyError(f"Failed to query lineage: {str(e)}")
    
    def log_audit_event(
        self,
        user_id: str,
        resource_type: str,
        action: str,
        resource_id: Optional[str] = None,
        ip_address: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None
    ) -> int:
        """Log audit event for data access or modification.
        
        Records audit trail for compliance and security monitoring.
        
        Args:
            user_id: User or system identifier performing the action
            resource_type: Type of resource accessed (e.g., 'table', 'file', 'api')
            action: Action performed (e.g., 'read', 'write', 'delete')
            resource_id: Identifier of specific resource (optional)
            ip_address: IP address of the user (optional)
            details: Additional details as JSON (optional)
            
        Returns:
            int: Audit record ID
            
        Raises:
            SQLAlchemyError: If database operation fails
        """
        try:
            import json
            
            with self.engine.begin() as conn:
                result = conn.execute(text("""
                    INSERT INTO audit_trail 
                    (user_id, resource_type, resource_id, action, ip_address, details)
                    VALUES (:user_id, :resource_type, :resource_id, :action, :ip_address, :details)
                    RETURNING audit_id
                """), {
                    'user_id': user_id,
                    'resource_type': resource_type,
                    'resource_id': resource_id,
                    'action': action,
                    'ip_address': ip_address,
                    'details': json.dumps(details) if details else None
                })
                return result.fetchone()[0]
        except SQLAlchemyError as e:
            raise SQLAlchemyError(f"Failed to log audit event: {str(e)}")
    
    def query_audit_trail(
        self,
        user_id: Optional[str] = None,
        resource_type: Optional[str] = None,
        action: Optional[str] = None,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None,
        limit: int = 100
    ) -> pd.DataFrame:
        """Query audit trail records.
        
        Retrieves audit events for compliance reporting and security analysis.
        
        Args:
            user_id: Filter by user ID (optional)
            resource_type: Filter by resource type (optional)
            action: Filter by action (optional)
            start_time: Filter by start timestamp (optional)
            end_time: Filter by end timestamp (optional)
            limit: Maximum number of records to return (default: 100)
            
        Returns:
            DataFrame with audit records containing:
                - audit_id
                - user_id
                - resource_type
                - resource_id
                - action
                - timestamp
                - ip_address
                - details
                
        Raises:
            SQLAlchemyError: If database query fails
        """
        try:
            where_clauses = []
            params = {'limit': limit}
            
            if user_id:
                where_clauses.append("user_id = :user_id")
                params['user_id'] = user_id
            
            if resource_type:
                where_clauses.append("resource_type = :resource_type")
                params['resource_type'] = resource_type
            
            if action:
                where_clauses.append("action = :action")
                params['action'] = action
            
            if start_time:
                where_clauses.append("timestamp >= :start_time")
                params['start_time'] = start_time
            
            if end_time:
                where_clauses.append("timestamp <= :end_time")
                params['end_time'] = end_time
            
            where_clause = " WHERE " + " AND ".join(where_clauses) if where_clauses else ""
            
            query = text(f"""
                SELECT audit_id, user_id, resource_type, resource_id, 
                       action, timestamp, ip_address, details
                FROM audit_trail
                {where_clause}
                ORDER BY timestamp DESC
                LIMIT :limit
            """)
            
            with self.engine.connect() as conn:
                result = conn.execute(query, params)
                return pd.DataFrame(result.fetchall(), columns=result.keys())
        except SQLAlchemyError as e:
            raise SQLAlchemyError(f"Failed to query audit trail: {str(e)}")
    
    def log_data_quality_violation(
        self,
        execution_id: str,
        rule_name: str,
        severity: str,
        record_identifier: Optional[str] = None,
        violation_details: Optional[str] = None
    ) -> int:
        """Log data quality violation.
        
        Records data quality rule violations for monitoring and reporting.
        
        Args:
            execution_id: ETL execution identifier
            rule_name: Name of the violated rule (e.g., 'non_negative_amount')
            severity: Violation severity ('warning', 'error', 'critical')
            record_identifier: Identifier of the violating record (optional)
            violation_details: Detailed description of the violation (optional)
            
        Returns:
            int: Violation record ID
            
        Raises:
            ValueError: If severity is invalid
            SQLAlchemyError: If database operation fails
        """
        valid_severities = ['warning', 'error', 'critical']
        if severity not in valid_severities:
            raise ValueError(f"Invalid severity: {severity}. Must be one of {valid_severities}")
        
        try:
            with self.engine.begin() as conn:
                result = conn.execute(text("""
                    INSERT INTO data_quality_violations 
                    (execution_id, rule_name, severity, record_identifier, violation_details)
                    VALUES (:execution_id, :rule_name, :severity, :record_identifier, :violation_details)
                    RETURNING violation_id
                """), {
                    'execution_id': execution_id,
                    'rule_name': rule_name,
                    'severity': severity,
                    'record_identifier': record_identifier,
                    'violation_details': violation_details
                })
                return result.fetchone()[0]
        except SQLAlchemyError as e:
            raise SQLAlchemyError(f"Failed to log data quality violation: {str(e)}")
    
    def get_data_quality_violations(
        self,
        execution_id: Optional[str] = None,
        severity: Optional[str] = None,
        rule_name: Optional[str] = None,
        limit: int = 100
    ) -> pd.DataFrame:
        """Query data quality violations.
        
        Retrieves violation records for quality reporting and analysis.
        
        Args:
            execution_id: Filter by execution ID (optional)
            severity: Filter by severity level (optional)
            rule_name: Filter by rule name (optional)
            limit: Maximum number of records to return (default: 100)
            
        Returns:
            DataFrame with violation records containing:
                - violation_id
                - execution_id
                - rule_name
                - severity
                - record_identifier
                - violation_details
                - created_at
                
        Raises:
            SQLAlchemyError: If database query fails
        """
        try:
            where_clauses = []
            params = {'limit': limit}
            
            if execution_id:
                where_clauses.append("execution_id = :execution_id")
                params['execution_id'] = execution_id
            
            if severity:
                where_clauses.append("severity = :severity")
                params['severity'] = severity
            
            if rule_name:
                where_clauses.append("rule_name = :rule_name")
                params['rule_name'] = rule_name
            
            where_clause = " WHERE " + " AND ".join(where_clauses) if where_clauses else ""
            
            query = text(f"""
                SELECT violation_id, execution_id, rule_name, severity,
                       record_identifier, violation_details, created_at
                FROM data_quality_violations
                {where_clause}
                ORDER BY created_at DESC
                LIMIT :limit
            """)
            
            with self.engine.connect() as conn:
                result = conn.execute(query, params)
                return pd.DataFrame(result.fetchall(), columns=result.keys())
        except SQLAlchemyError as e:
            raise SQLAlchemyError(f"Failed to query data quality violations: {str(e)}")
    
    def get_execution_summary(self, execution_id: str) -> Optional[Dict[str, Any]]:
        """Get summary of an ETL execution including violations.
        
        Retrieves execution details and associated data quality violations.
        
        Args:
            execution_id: ETL execution identifier
            
        Returns:
            Dictionary with execution summary or None if not found:
                - execution_id
                - pipeline_name
                - start_time
                - end_time
                - status
                - records_processed
                - records_rejected
                - error_message
                - violation_count
                - violations_by_severity
                
        Raises:
            SQLAlchemyError: If database query fails
        """
        try:
            with self.engine.connect() as conn:
                # Get execution details
                exec_result = conn.execute(text("""
                    SELECT execution_id, pipeline_name, start_time, end_time, status,
                           records_processed, records_rejected, error_message
                    FROM etl_execution_log
                    WHERE execution_id = :execution_id
                """), {'execution_id': execution_id}).fetchone()
                
                if not exec_result:
                    return None
                
                # Get violation counts
                violation_result = conn.execute(text("""
                    SELECT severity, COUNT(*) as count
                    FROM data_quality_violations
                    WHERE execution_id = :execution_id
                    GROUP BY severity
                """), {'execution_id': execution_id}).fetchall()
                
                violations_by_severity = {row[0]: row[1] for row in violation_result}
                total_violations = sum(violations_by_severity.values())
                
                return {
                    'execution_id': exec_result[0],
                    'pipeline_name': exec_result[1],
                    'start_time': exec_result[2],
                    'end_time': exec_result[3],
                    'status': exec_result[4],
                    'records_processed': exec_result[5],
                    'records_rejected': exec_result[6],
                    'error_message': exec_result[7],
                    'violation_count': total_violations,
                    'violations_by_severity': violations_by_severity
                }
        except SQLAlchemyError as e:
            raise SQLAlchemyError(f"Failed to get execution summary: {str(e)}")
    
    def close(self):
        """Close database connection."""
        if self.engine:
            self.engine.dispose()
