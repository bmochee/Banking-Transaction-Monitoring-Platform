"""ETL Pipeline Orchestrator - Main pipeline for Extract, Transform, Load operations.

This module implements the main ETL pipeline that orchestrates the complete data
processing workflow from Raw Zone through validation, cleansing, business rule
enforcement, and loading to both Cleaned and Curated zones.

Requirements: 3.1, 3.2, 3.3, 3.4, 3.5, 3.6, 3.7
"""

import uuid
from datetime import datetime
from typing import Dict, List, Optional, Tuple
from pathlib import Path
import pandas as pd

from src.storage.raw_zone import RawZoneStorage
from src.storage.cleaned_zone import CleanedZoneStorage
from src.storage.data_warehouse import DataWarehouse
from src.etl.schema_validator import SchemaValidator
from src.etl.data_cleanser import DataCleanser
from src.etl.incremental_loader import IncrementalLoader
from src.etl.error_handler import ErrorHandler, ErrorType, ErrorSeverity
from src.quality.business_rules import BusinessRuleValidator
from src.quality.quality_reporter import DataQualityReporter
from src.security.lineage_tracker import LineageTracker


class ETLPipeline:
    """Main ETL pipeline orchestrator.
    
    Coordinates the complete ETL workflow:
    1. Extract: Read data from Raw Zone
    2. Transform: Apply validation, cleansing, and business rules
    3. Load: Write to Cleaned Zone and Curated Zone
    
    The pipeline generates a unique execution_id for each run to enable
    traceability and lineage tracking.
    
    Attributes:
        raw_zone: Raw zone storage component
        cleaned_zone: Cleaned zone storage component
        data_warehouse: Data warehouse component
        schema_validator: Schema validation component
        data_cleanser: Data cleansing component
        incremental_loader: Incremental loading component
        error_handler: Error handling component
        business_validator: Business rule validation component
        quality_reporter: Data quality reporting component
    """
    
    def __init__(
        self,
        raw_zone: RawZoneStorage,
        cleaned_zone: CleanedZoneStorage,
        data_warehouse: DataWarehouse,
        schema_validator: SchemaValidator,
        data_cleanser: DataCleanser,
        incremental_loader: IncrementalLoader,
        error_handler: ErrorHandler,
        business_validator: BusinessRuleValidator,
        quality_reporter: DataQualityReporter,
        lineage_tracker: LineageTracker
    ):
        """Initialize ETL Pipeline with all required components.
        
        Args:
            raw_zone: Raw zone storage component
            cleaned_zone: Cleaned zone storage component
            data_warehouse: Data warehouse component
            schema_validator: Schema validation component
            data_cleanser: Data cleansing component
            incremental_loader: Incremental loading component
            error_handler: Error handling component
            business_validator: Business rule validation component
            quality_reporter: Data quality reporting component
            lineage_tracker: Lineage tracking component
        """
        self.raw_zone = raw_zone
        self.cleaned_zone = cleaned_zone
        self.data_warehouse = data_warehouse
        self.schema_validator = schema_validator
        self.data_cleanser = data_cleanser
        self.incremental_loader = incremental_loader
        self.error_handler = error_handler
        self.business_validator = business_validator
        self.quality_reporter = quality_reporter
        self.lineage_tracker = lineage_tracker
    
    def generate_execution_id(self) -> str:
        """Generate unique execution ID for this pipeline run.
        
        Returns:
            str: Unique execution identifier in format: etl_{timestamp}_{uuid}
        """
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        unique_id = str(uuid.uuid4())[:8]
        return f"etl_{timestamp}_{unique_id}"
    
    def extract(self, source_file_path: str, execution_id: str) -> pd.DataFrame:
        """Extract data from Raw Zone.
        
        Reads data from the specified file in the Raw Zone. The file can be
        in CSV or Parquet format.
        
        Args:
            source_file_path: Path to the raw data file (relative or absolute)
            execution_id: Unique execution identifier for error logging
        
        Returns:
            pd.DataFrame: Extracted data
            
        Raises:
            FileNotFoundError: If source file does not exist
            IOError: If file read fails
        """
        try:
            data = self.raw_zone.read_raw_data(source_file_path)
            return data
        except Exception as e:
            self.error_handler.log_error(
                error_type=ErrorType.SYSTEM_ERROR,
                message=f"Failed to extract data from {source_file_path}",
                execution_id=execution_id,
                exception=e,
                context={'source_file': source_file_path}
            )
            raise
    
    def transform(
        self,
        data: pd.DataFrame,
        source: str,
        execution_id: str,
        null_strategy: Dict,
        dedup_columns: List[str],
        account_registry: Optional[set] = None,
        threshold_config: Optional[Dict] = None
    ) -> Tuple[pd.DataFrame, pd.DataFrame, List[Dict]]:
        """Apply validation, cleansing, and business rules.
        
        Performs the complete transformation workflow:
        1. Schema validation
        2. Null handling
        3. Duplicate removal
        4. Financial field standardization
        5. Business rule validation
        
        Records that fail validation or business rules are separated into
        rejected records for error handling.
        
        Args:
            data: DataFrame to transform
            source: Source identifier (e.g., 'transactions', 'customers')
            execution_id: Unique execution identifier
            null_strategy: Null handling strategy configuration
            dedup_columns: Columns to use for duplicate detection
            account_registry: Set of valid account IDs for validation (optional)
            threshold_config: Transaction threshold configuration (optional)
        
        Returns:
            Tuple[pd.DataFrame, pd.DataFrame, List[Dict]]:
                - valid_data: Successfully transformed records
                - rejected_data: Records that failed validation/rules
                - violations: List of data quality violations
                
        Raises:
            ValueError: If transformation fails critically
        """
        violations = []
        rejected_records = []
        
        # 1. Schema Validation
        is_valid, schema_errors = self.schema_validator.validate(data)
        if not is_valid:
            error_msg = f"Schema validation failed: {'; '.join(schema_errors)}"
            self.error_handler.log_error(
                error_type=ErrorType.DATA_ERROR,
                message=error_msg,
                execution_id=execution_id,
                severity=ErrorSeverity.ERROR,
                context={'errors': schema_errors}
            )
            # For schema errors, we can't proceed with this data
            raise ValueError(error_msg)
        
        # 2. Null Handling
        try:
            data = self.data_cleanser.handle_nulls(data, null_strategy)
        except Exception as e:
            self.error_handler.log_error(
                error_type=ErrorType.DATA_ERROR,
                message=f"Failed to handle nulls: {str(e)}",
                execution_id=execution_id,
                exception=e
            )
            raise
        
        # 3. Duplicate Removal
        try:
            original_count = len(data)
            data = self.data_cleanser.remove_duplicates(data, dedup_columns)
            duplicates_removed = original_count - len(data)
            if duplicates_removed > 0:
                violations.append({
                    'rule_name': 'duplicate_detection',
                    'severity': 'warning',
                    'record_identifier': None,
                    'violation_details': f"Removed {duplicates_removed} duplicate records"
                })
        except Exception as e:
            self.error_handler.log_error(
                error_type=ErrorType.DATA_ERROR,
                message=f"Failed to remove duplicates: {str(e)}",
                execution_id=execution_id,
                exception=e
            )
            raise
        
        # 4. Financial Field Standardization
        try:
            data = self.data_cleanser.standardize_financial_fields(data)
        except Exception as e:
            self.error_handler.log_error(
                error_type=ErrorType.DATA_ERROR,
                message=f"Failed to standardize fields: {str(e)}",
                execution_id=execution_id,
                exception=e
            )
            raise
        
        # 5. Business Rule Validation (row-by-row)
        valid_indices = []
        for idx, row in data.iterrows():
            is_valid_row = True
            
            # Validate transaction amount (if applicable)
            if 'amount' in row:
                is_valid_amount, error_msg = self.business_validator.validate_transaction_amount(
                    row['amount']
                )
                if not is_valid_amount:
                    is_valid_row = False
                    violations.append({
                        'rule_name': 'non_negative_amount',
                        'severity': 'error',
                        'record_identifier': str(row.get('transaction_id', idx)),
                        'violation_details': error_msg
                    })
            
            # Validate account relationships (if applicable)
            if account_registry and 'from_account' in row and 'to_account' in row:
                is_valid_accounts, error_msg = self.business_validator.validate_account_relationship(
                    row['from_account'],
                    row['to_account'],
                    account_registry
                )
                if not is_valid_accounts:
                    is_valid_row = False
                    violations.append({
                        'rule_name': 'account_relationship',
                        'severity': 'error',
                        'record_identifier': str(row.get('transaction_id', idx)),
                        'violation_details': error_msg
                    })
            
            # Check transaction thresholds (if applicable)
            if threshold_config and 'amount' in row and 'customer_id' in row:
                is_within_threshold, warning_msg = self.business_validator.check_transaction_threshold(
                    row['amount'],
                    row['customer_id'],
                    threshold_config
                )
                if not is_within_threshold:
                    violations.append({
                        'rule_name': 'transaction_threshold',
                        'severity': 'warning',
                        'record_identifier': str(row.get('transaction_id', idx)),
                        'violation_details': warning_msg
                    })
                    # Threshold violations are warnings, not rejections
            
            if is_valid_row:
                valid_indices.append(idx)
            else:
                rejected_records.append(idx)
        
        # Split data into valid and rejected
        valid_data = data.loc[valid_indices].copy() if valid_indices else pd.DataFrame()
        rejected_data = data.loc[rejected_records].copy() if rejected_records else pd.DataFrame()
        
        return valid_data, rejected_data, violations
    
    def load(
        self,
        data: pd.DataFrame,
        source: str,
        execution_id: str,
        raw_path: Optional[str] = None
    ) -> Tuple[str, int]:
        """Write to Cleaned Zone and optionally to Curated Zone.
        
        Loads the transformed data to the Cleaned Zone. The data can then be
        further processed and loaded to the Curated Zone (Data Warehouse) by
        separate dimension and fact loaders.
        
        Records lineage from Raw → Cleaned if raw_path is provided.
        
        Args:
            data: Transformed data to load
            source: Source identifier
            execution_id: Unique execution identifier
            raw_path: Path to raw data file for lineage tracking (optional)
        
        Returns:
            Tuple[str, int]:
                - cleaned_file_path: Path to the cleaned data file
                - records_loaded: Number of records loaded
                
        Raises:
            IOError: If write operation fails
        """
        if data.empty:
            return "", 0
        
        try:
            # Write to Cleaned Zone
            cleaned_file_path = self.cleaned_zone.write_cleaned_data(
                data=data,
                source=source,
                execution_id=execution_id
            )
            
            records_loaded = len(data)
            
            # Record lineage if raw_path provided
            if raw_path:
                self.lineage_tracker.record_transformation(
                    source_path=raw_path,
                    destination_path=cleaned_file_path,
                    transformation='validation_and_cleansing',
                    execution_id=execution_id
                )
            
            return cleaned_file_path, records_loaded
        except Exception as e:
            self.error_handler.log_error(
                error_type=ErrorType.SYSTEM_ERROR,
                message=f"Failed to load data to cleaned zone: {str(e)}",
                execution_id=execution_id,
                exception=e,
                context={'source': source}
            )
            raise
    
    def run(
        self,
        source_file_path: str,
        source: str,
        null_strategy: Dict,
        dedup_columns: List[str],
        timestamp_column: Optional[str] = None,
        account_registry: Optional[set] = None,
        threshold_config: Optional[Dict] = None,
        pipeline_name: str = "etl_pipeline"
    ) -> Dict:
        """Execute complete ETL pipeline.
        
        Runs the full Extract-Transform-Load workflow with error handling,
        logging, and metrics collection.
        
        Args:
            source_file_path: Path to raw data file
            source: Source identifier
            null_strategy: Null handling configuration
            dedup_columns: Columns for duplicate detection
            timestamp_column: Column for incremental loading (optional)
            account_registry: Valid account IDs for validation (optional)
            threshold_config: Transaction threshold configuration (optional)
            pipeline_name: Name of the pipeline for logging (default: 'etl_pipeline')
        
        Returns:
            Dict: Execution summary containing:
                - execution_id: Unique execution identifier
                - status: 'success' or 'failed'
                - start_time: Execution start timestamp
                - end_time: Execution end timestamp
                - records_processed: Number of records successfully processed
                - records_rejected: Number of records rejected
                - cleaned_file_path: Path to cleaned data file
                - violations: List of data quality violations
                - error_message: Error message if failed (None if success)
        """
        # Generate execution ID
        execution_id = self.generate_execution_id()
        start_time = datetime.now()
        
        # Log execution start
        self.data_warehouse.log_etl_execution(
            execution_id=execution_id,
            pipeline_name=pipeline_name,
            start_time=start_time,
            status='running'
        )
        
        try:
            # Extract
            raw_data = self.extract(source_file_path, execution_id)
            
            # Apply incremental loading if timestamp column provided
            if timestamp_column:
                raw_data = self.incremental_loader.filter_new_records(
                    data=raw_data,
                    source=source,
                    timestamp_column=timestamp_column
                )
                
                if raw_data.empty:
                    # No new records to process
                    end_time = datetime.now()
                    self.data_warehouse.log_etl_execution(
                        execution_id=execution_id,
                        pipeline_name=pipeline_name,
                        start_time=start_time,
                        end_time=end_time,
                        status='success',
                        records_processed=0,
                        records_rejected=0
                    )
                    return {
                        'execution_id': execution_id,
                        'status': 'success',
                        'start_time': start_time,
                        'end_time': end_time,
                        'records_processed': 0,
                        'records_rejected': 0,
                        'cleaned_file_path': None,
                        'violations': [],
                        'error_message': None
                    }
            
            # Transform
            valid_data, rejected_data, violations = self.transform(
                data=raw_data,
                source=source,
                execution_id=execution_id,
                null_strategy=null_strategy,
                dedup_columns=dedup_columns,
                account_registry=account_registry,
                threshold_config=threshold_config
            )
            
            # Log violations to data warehouse
            for violation in violations:
                self.data_warehouse.log_data_quality_violation(
                    execution_id=execution_id,
                    rule_name=violation['rule_name'],
                    severity=violation['severity'],
                    record_identifier=violation['record_identifier'],
                    violation_details=violation['violation_details']
                )
            
            # Load
            cleaned_file_path, records_loaded = self.load(
                data=valid_data,
                source=source,
                execution_id=execution_id,
                raw_path=source_file_path
            )
            
            # Mark records as processed for incremental loading
            if timestamp_column and not valid_data.empty:
                max_timestamp = self.incremental_loader.get_max_timestamp(
                    valid_data,
                    timestamp_column
                )
                if max_timestamp:
                    self.incremental_loader.mark_processed(
                        source=source,
                        timestamp=max_timestamp,
                        execution_id=execution_id,
                        records_processed=records_loaded
                    )
            
            # Log execution success
            end_time = datetime.now()
            self.data_warehouse.log_etl_execution(
                execution_id=execution_id,
                pipeline_name=pipeline_name,
                start_time=start_time,
                end_time=end_time,
                status='success',
                records_processed=records_loaded,
                records_rejected=len(rejected_data)
            )
            
            return {
                'execution_id': execution_id,
                'status': 'success',
                'start_time': start_time,
                'end_time': end_time,
                'records_processed': records_loaded,
                'records_rejected': len(rejected_data),
                'cleaned_file_path': cleaned_file_path,
                'violations': violations,
                'error_message': None
            }
            
        except Exception as e:
            # Log execution failure
            end_time = datetime.now()
            error_message = str(e)
            
            self.data_warehouse.log_etl_execution(
                execution_id=execution_id,
                pipeline_name=pipeline_name,
                start_time=start_time,
                end_time=end_time,
                status='failed',
                error_message=error_message
            )
            
            return {
                'execution_id': execution_id,
                'status': 'failed',
                'start_time': start_time,
                'end_time': end_time,
                'records_processed': 0,
                'records_rejected': 0,
                'cleaned_file_path': None,
                'violations': [],
                'error_message': error_message
            }
