"""Data Retention Policy Manager - Configurable retention policies for each zone.

This module implements data retention policies for the Raw, Cleaned, and Curated zones,
as well as audit trail retention for regulatory compliance. It provides automated cleanup
of expired data based on configurable retention periods.

Requirements: 13.7, 14.8
"""

from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Tuple
import logging
from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError


class RetentionPolicy:
    """Manages data retention policies across all storage zones.
    
    Implements configurable retention policies for:
    - Raw Zone: File-based retention with configurable days
    - Cleaned Zone: File-based retention with configurable days
    - Curated Zone: Database table retention with configurable days
    - Audit Trail: Special regulatory retention (typically longer)
    
    Attributes:
        policies: Dictionary mapping zone names to retention days
        logger: Logger instance for tracking cleanup operations
    """
    
    def __init__(
        self,
        raw_retention_days: int = 90,
        cleaned_retention_days: int = 60,
        curated_retention_days: int = 365,
        audit_retention_days: int = 2555,  # 7 years for regulatory compliance
        db_connection_string: Optional[str] = None
    ):
        """Initialize retention policy manager.
        
        Args:
            raw_retention_days: Days to retain raw zone files (default: 90)
            cleaned_retention_days: Days to retain cleaned zone files (default: 60)
            curated_retention_days: Days to retain curated zone records (default: 365)
            audit_retention_days: Days to retain audit trail (default: 2555 = 7 years)
            db_connection_string: PostgreSQL connection string for curated zone cleanup
        """
        self.policies = {
            'raw': raw_retention_days,
            'cleaned': cleaned_retention_days,
            'curated': curated_retention_days,
            'audit': audit_retention_days
        }
        
        self.db_connection_string = db_connection_string
        self.engine = None
        if db_connection_string:
            self.engine = create_engine(db_connection_string)
        
        # Set up logging
        self.logger = logging.getLogger(__name__)
        self.logger.setLevel(logging.INFO)
        
        # Create console handler if no handlers exist
        if not self.logger.handlers:
            handler = logging.StreamHandler()
            formatter = logging.Formatter(
                '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
            )
            handler.setFormatter(formatter)
            self.logger.addHandler(handler)
    
    def get_retention_days(self, zone: str) -> int:
        """Get retention period for a specific zone.
        
        Args:
            zone: Zone name ('raw', 'cleaned', 'curated', 'audit')
            
        Returns:
            int: Number of days to retain data
            
        Raises:
            ValueError: If zone is invalid
        """
        if zone not in self.policies:
            raise ValueError(
                f"Invalid zone: {zone}. Must be one of {list(self.policies.keys())}"
            )
        return self.policies[zone]
    
    def set_retention_days(self, zone: str, days: int) -> None:
        """Update retention period for a specific zone.
        
        Args:
            zone: Zone name ('raw', 'cleaned', 'curated', 'audit')
            days: Number of days to retain data (must be positive)
            
        Raises:
            ValueError: If zone is invalid or days is not positive
        """
        if zone not in self.policies:
            raise ValueError(
                f"Invalid zone: {zone}. Must be one of {list(self.policies.keys())}"
            )
        if days <= 0:
            raise ValueError(f"Retention days must be positive, got {days}")
        
        self.policies[zone] = days
        self.logger.info(f"Updated retention policy for {zone}: {days} days")
    
    def cleanup_raw_zone(self, base_path: str = "data/raw") -> Tuple[int, int]:
        """Clean up expired files from Raw Zone.
        
        Removes files older than the raw zone retention period. Files are
        identified as expired based on their timestamp in the filename.
        
        Args:
            base_path: Root directory of raw zone (default: data/raw)
            
        Returns:
            Tuple[int, int]: (files_deleted, bytes_freed)
        """
        retention_days = self.policies['raw']
        cutoff_date = datetime.now() - timedelta(days=retention_days)
        
        self.logger.info(
            f"Starting Raw Zone cleanup: retention={retention_days} days, "
            f"cutoff_date={cutoff_date.strftime('%Y-%m-%d')}"
        )
        
        return self._cleanup_file_zone(base_path, cutoff_date, "Raw")
    
    def cleanup_cleaned_zone(self, base_path: str = "data/cleaned") -> Tuple[int, int]:
        """Clean up expired files from Cleaned Zone.
        
        Removes files older than the cleaned zone retention period.
        
        Args:
            base_path: Root directory of cleaned zone (default: data/cleaned)
            
        Returns:
            Tuple[int, int]: (files_deleted, bytes_freed)
        """
        retention_days = self.policies['cleaned']
        cutoff_date = datetime.now() - timedelta(days=retention_days)
        
        self.logger.info(
            f"Starting Cleaned Zone cleanup: retention={retention_days} days, "
            f"cutoff_date={cutoff_date.strftime('%Y-%m-%d')}"
        )
        
        return self._cleanup_file_zone(base_path, cutoff_date, "Cleaned")
    
    def _cleanup_file_zone(
        self, 
        base_path: str, 
        cutoff_date: datetime,
        zone_name: str
    ) -> Tuple[int, int]:
        """Internal method to clean up file-based zones.
        
        Args:
            base_path: Root directory of the zone
            cutoff_date: Files older than this date will be deleted
            zone_name: Name of zone for logging
            
        Returns:
            Tuple[int, int]: (files_deleted, bytes_freed)
        """
        base = Path(base_path)
        if not base.exists():
            self.logger.warning(f"{zone_name} Zone path does not exist: {base_path}")
            return (0, 0)
        
        files_deleted = 0
        bytes_freed = 0
        
        # Iterate through all subdirectories and files
        for source_dir in base.iterdir():
            if not source_dir.is_dir():
                continue
            
            for file_path in source_dir.iterdir():
                if not file_path.is_file():
                    continue
                
                # Try to extract timestamp from filename
                try:
                    # Get file modification time as fallback
                    file_mtime = datetime.fromtimestamp(file_path.stat().st_mtime)
                    
                    # Try to parse timestamp from filename if it follows pattern
                    # Pattern: {source}_{YYYYMMDD_HHMMSS}.{ext} or {source}_{execution_id}.{ext}
                    filename = file_path.stem
                    
                    # Try to extract date from filename
                    file_date = None
                    parts = filename.split('_')
                    if len(parts) >= 2:
                        # Look for date pattern YYYYMMDD
                        for part in parts[1:]:
                            if len(part) == 8 and part.isdigit():
                                try:
                                    file_date = datetime.strptime(part, "%Y%m%d")
                                    break
                                except ValueError:
                                    continue
                    
                    # Use parsed date if available, otherwise use modification time
                    file_timestamp = file_date if file_date else file_mtime
                    
                    # Check if file is expired
                    if file_timestamp < cutoff_date:
                        file_size = file_path.stat().st_size
                        file_path.unlink()
                        files_deleted += 1
                        bytes_freed += file_size
                        self.logger.info(
                            f"Deleted expired file: {file_path} "
                            f"(date={file_timestamp.strftime('%Y-%m-%d')}, size={file_size} bytes)"
                        )
                
                except Exception as e:
                    self.logger.error(f"Error processing file {file_path}: {str(e)}")
                    continue
        
        self.logger.info(
            f"{zone_name} Zone cleanup complete: "
            f"deleted {files_deleted} files, freed {bytes_freed} bytes "
            f"({bytes_freed / (1024*1024):.2f} MB)"
        )
        
        return (files_deleted, bytes_freed)
    
    def cleanup_curated_zone(self) -> Dict[str, int]:
        """Clean up expired records from Curated Zone (Data Warehouse).
        
        Removes records older than the curated zone retention period from:
        - fact_transactions
        - ETL execution logs (except those referenced by audit trail)
        - Data lineage records
        - Data quality violations
        
        Note: Dimension tables are NOT cleaned up as they contain reference data.
        Note: Audit trail has its own retention policy (typically longer).
        
        Returns:
            Dict[str, int]: Dictionary mapping table names to rows deleted
            
        Raises:
            RuntimeError: If database connection is not configured
            SQLAlchemyError: If database operation fails
        """
        if not self.engine:
            raise RuntimeError(
                "Database connection not configured. "
                "Provide db_connection_string to constructor."
            )
        
        retention_days = self.policies['curated']
        cutoff_date = datetime.now() - timedelta(days=retention_days)
        
        self.logger.info(
            f"Starting Curated Zone cleanup: retention={retention_days} days, "
            f"cutoff_date={cutoff_date.strftime('%Y-%m-%d')}"
        )
        
        rows_deleted = {}
        
        try:
            with self.engine.begin() as conn:
                # Clean up fact_transactions (partitioned by date_sk)
                # Convert cutoff_date to date_sk format (YYYYMMDD as integer)
                cutoff_date_sk = int(cutoff_date.strftime("%Y%m%d"))
                
                result = conn.execute(text("""
                    DELETE FROM fact_transactions
                    WHERE date_sk < :cutoff_date_sk
                """), {'cutoff_date_sk': cutoff_date_sk})
                rows_deleted['fact_transactions'] = result.rowcount
                self.logger.info(
                    f"Deleted {result.rowcount} rows from fact_transactions "
                    f"(date_sk < {cutoff_date_sk})"
                )
                
                # Clean up data_quality_violations
                result = conn.execute(text("""
                    DELETE FROM data_quality_violations
                    WHERE created_at < :cutoff_date
                """), {'cutoff_date': cutoff_date})
                rows_deleted['data_quality_violations'] = result.rowcount
                self.logger.info(
                    f"Deleted {result.rowcount} rows from data_quality_violations"
                )
                
                # Clean up data_lineage (but keep if referenced by recent executions)
                result = conn.execute(text("""
                    DELETE FROM data_lineage
                    WHERE created_at < :cutoff_date
                    AND execution_id NOT IN (
                        SELECT execution_id FROM etl_execution_log
                        WHERE start_time >= :cutoff_date
                    )
                """), {'cutoff_date': cutoff_date})
                rows_deleted['data_lineage'] = result.rowcount
                self.logger.info(
                    f"Deleted {result.rowcount} rows from data_lineage"
                )
                
                # Clean up etl_execution_log (but keep if referenced by audit trail)
                result = conn.execute(text("""
                    DELETE FROM etl_execution_log
                    WHERE start_time < :cutoff_date
                    AND execution_id NOT IN (
                        SELECT DISTINCT execution_id FROM data_lineage
                    )
                """), {'cutoff_date': cutoff_date})
                rows_deleted['etl_execution_log'] = result.rowcount
                self.logger.info(
                    f"Deleted {result.rowcount} rows from etl_execution_log"
                )
        
        except SQLAlchemyError as e:
            self.logger.error(f"Error during Curated Zone cleanup: {str(e)}")
            raise SQLAlchemyError(f"Failed to cleanup Curated Zone: {str(e)}")
        
        total_deleted = sum(rows_deleted.values())
        self.logger.info(
            f"Curated Zone cleanup complete: deleted {total_deleted} total rows"
        )
        
        return rows_deleted
    
    def cleanup_audit_trail(self) -> int:
        """Clean up expired audit trail records.
        
        Removes audit trail records older than the audit retention period.
        This period is typically much longer (e.g., 7 years) to meet
        regulatory compliance requirements.
        
        IMPORTANT: Audit trail retention is critical for compliance.
        The default retention period is 7 years (2555 days).
        
        Returns:
            int: Number of audit records deleted
            
        Raises:
            RuntimeError: If database connection is not configured
            SQLAlchemyError: If database operation fails
        """
        if not self.engine:
            raise RuntimeError(
                "Database connection not configured. "
                "Provide db_connection_string to constructor."
            )
        
        retention_days = self.policies['audit']
        cutoff_date = datetime.now() - timedelta(days=retention_days)
        
        self.logger.info(
            f"Starting Audit Trail cleanup: retention={retention_days} days "
            f"({retention_days/365:.1f} years), "
            f"cutoff_date={cutoff_date.strftime('%Y-%m-%d')}"
        )
        
        try:
            with self.engine.begin() as conn:
                result = conn.execute(text("""
                    DELETE FROM audit_trail
                    WHERE timestamp < :cutoff_date
                """), {'cutoff_date': cutoff_date})
                
                rows_deleted = result.rowcount
                self.logger.info(
                    f"Deleted {rows_deleted} rows from audit_trail "
                    f"(older than {cutoff_date.strftime('%Y-%m-%d')})"
                )
                
                return rows_deleted
        
        except SQLAlchemyError as e:
            self.logger.error(f"Error during Audit Trail cleanup: {str(e)}")
            raise SQLAlchemyError(f"Failed to cleanup Audit Trail: {str(e)}")
    
    def cleanup_all_zones(
        self,
        raw_path: str = "data/raw",
        cleaned_path: str = "data/cleaned",
        include_audit: bool = False
    ) -> Dict[str, any]:
        """Execute cleanup across all zones.
        
        Performs automated cleanup of expired data in all zones according
        to configured retention policies.
        
        Args:
            raw_path: Path to raw zone (default: data/raw)
            cleaned_path: Path to cleaned zone (default: data/cleaned)
            include_audit: Whether to clean audit trail (default: False for safety)
            
        Returns:
            Dict containing cleanup results for each zone:
                - raw: (files_deleted, bytes_freed)
                - cleaned: (files_deleted, bytes_freed)
                - curated: {table_name: rows_deleted}
                - audit: rows_deleted (if include_audit=True)
        """
        self.logger.info("=" * 80)
        self.logger.info("Starting automated data retention cleanup across all zones")
        self.logger.info("=" * 80)
        
        results = {}
        
        # Clean up Raw Zone
        try:
            results['raw'] = self.cleanup_raw_zone(raw_path)
        except Exception as e:
            self.logger.error(f"Raw Zone cleanup failed: {str(e)}")
            results['raw'] = (0, 0)
        
        # Clean up Cleaned Zone
        try:
            results['cleaned'] = self.cleanup_cleaned_zone(cleaned_path)
        except Exception as e:
            self.logger.error(f"Cleaned Zone cleanup failed: {str(e)}")
            results['cleaned'] = (0, 0)
        
        # Clean up Curated Zone
        if self.engine:
            try:
                results['curated'] = self.cleanup_curated_zone()
            except Exception as e:
                self.logger.error(f"Curated Zone cleanup failed: {str(e)}")
                results['curated'] = {}
        else:
            self.logger.warning("Skipping Curated Zone cleanup: no database connection")
            results['curated'] = {}
        
        # Clean up Audit Trail (only if explicitly requested)
        if include_audit and self.engine:
            try:
                results['audit'] = self.cleanup_audit_trail()
            except Exception as e:
                self.logger.error(f"Audit Trail cleanup failed: {str(e)}")
                results['audit'] = 0
        else:
            if not include_audit:
                self.logger.info(
                    "Skipping Audit Trail cleanup (include_audit=False). "
                    "Audit retention: {} days ({:.1f} years)".format(
                        self.policies['audit'],
                        self.policies['audit'] / 365
                    )
                )
            results['audit'] = 0
        
        self.logger.info("=" * 80)
        self.logger.info("Data retention cleanup complete")
        self.logger.info("=" * 80)
        
        return results
    
    def get_zone_statistics(
        self,
        raw_path: str = "data/raw",
        cleaned_path: str = "data/cleaned"
    ) -> Dict[str, Dict[str, any]]:
        """Get statistics about data in each zone.
        
        Provides information about file counts, sizes, and age distribution
        to help monitor retention policies.
        
        Args:
            raw_path: Path to raw zone (default: data/raw)
            cleaned_path: Path to cleaned zone (default: data/cleaned)
            
        Returns:
            Dict containing statistics for each zone:
                - total_files: Number of files
                - total_size_bytes: Total size in bytes
                - oldest_file_date: Date of oldest file
                - newest_file_date: Date of newest file
                - files_expired: Number of files past retention period
        """
        stats = {}
        
        # Get Raw Zone stats
        stats['raw'] = self._get_file_zone_stats(
            raw_path, 
            self.policies['raw'],
            "Raw"
        )
        
        # Get Cleaned Zone stats
        stats['cleaned'] = self._get_file_zone_stats(
            cleaned_path,
            self.policies['cleaned'],
            "Cleaned"
        )
        
        # Get Curated Zone stats (if database available)
        if self.engine:
            stats['curated'] = self._get_curated_zone_stats()
        else:
            stats['curated'] = {}
        
        return stats
    
    def _get_file_zone_stats(
        self,
        base_path: str,
        retention_days: int,
        zone_name: str
    ) -> Dict[str, any]:
        """Get statistics for a file-based zone."""
        base = Path(base_path)
        if not base.exists():
            return {
                'total_files': 0,
                'total_size_bytes': 0,
                'oldest_file_date': None,
                'newest_file_date': None,
                'files_expired': 0
            }
        
        cutoff_date = datetime.now() - timedelta(days=retention_days)
        
        total_files = 0
        total_size = 0
        oldest_date = None
        newest_date = None
        expired_count = 0
        
        for source_dir in base.iterdir():
            if not source_dir.is_dir():
                continue
            
            for file_path in source_dir.iterdir():
                if not file_path.is_file():
                    continue
                
                total_files += 1
                total_size += file_path.stat().st_size
                
                # Get file date
                file_mtime = datetime.fromtimestamp(file_path.stat().st_mtime)
                
                if oldest_date is None or file_mtime < oldest_date:
                    oldest_date = file_mtime
                if newest_date is None or file_mtime > newest_date:
                    newest_date = file_mtime
                
                if file_mtime < cutoff_date:
                    expired_count += 1
        
        return {
            'total_files': total_files,
            'total_size_bytes': total_size,
            'total_size_mb': round(total_size / (1024 * 1024), 2),
            'oldest_file_date': oldest_date.strftime('%Y-%m-%d') if oldest_date else None,
            'newest_file_date': newest_date.strftime('%Y-%m-%d') if newest_date else None,
            'files_expired': expired_count,
            'retention_days': retention_days
        }
    
    def _get_curated_zone_stats(self) -> Dict[str, any]:
        """Get statistics for the Curated Zone (database)."""
        try:
            with self.engine.connect() as conn:
                # Get fact table stats
                result = conn.execute(text("""
                    SELECT 
                        COUNT(*) as total_rows,
                        MIN(created_at) as oldest_record,
                        MAX(created_at) as newest_record
                    FROM fact_transactions
                """)).fetchone()
                
                fact_stats = {
                    'total_rows': result[0] if result else 0,
                    'oldest_record': result[1].strftime('%Y-%m-%d') if result and result[1] else None,
                    'newest_record': result[2].strftime('%Y-%m-%d') if result and result[2] else None
                }
                
                # Get audit trail stats
                result = conn.execute(text("""
                    SELECT 
                        COUNT(*) as total_rows,
                        MIN(timestamp) as oldest_record,
                        MAX(timestamp) as newest_record
                    FROM audit_trail
                """)).fetchone()
                
                audit_stats = {
                    'total_rows': result[0] if result else 0,
                    'oldest_record': result[1].strftime('%Y-%m-%d') if result and result[1] else None,
                    'newest_record': result[2].strftime('%Y-%m-%d') if result and result[2] else None,
                    'retention_days': self.policies['audit']
                }
                
                return {
                    'fact_transactions': fact_stats,
                    'audit_trail': audit_stats,
                    'retention_days': self.policies['curated']
                }
        
        except SQLAlchemyError as e:
            self.logger.error(f"Error getting Curated Zone stats: {str(e)}")
            return {}
