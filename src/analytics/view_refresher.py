"""View Refresher Component - Manages analytics view refresh operations.

This module implements the view refresh mechanism for analytics views in the
Banking Transaction Monitoring Platform. Since the current views are standard
SQL views (not materialized), they automatically reflect current data. This
component provides a framework for future materialized view support and
manages view-related operations.

Requirements: 8.4
Validates: Property 22 - Aggregated view refresh
"""

from datetime import datetime
from typing import Dict, List, Optional, Any
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError
import logging


class ViewRefresher:
    """Manages analytics view refresh operations.
    
    This component handles refreshing analytics views after ETL pipeline
    completion. Currently supports standard views (which auto-refresh) and
    provides infrastructure for future materialized view support.
    
    Attributes:
        engine: SQLAlchemy engine for database connections
        logger: Logger instance for tracking refresh operations
    """
    
    def __init__(self, connection_string: str):
        """Initialize View Refresher.
        
        Args:
            connection_string: PostgreSQL connection string
                Format: postgresql://user:password@host:port/database
        
        Raises:
            SQLAlchemyError: If connection fails
        """
        try:
            self.engine = create_engine(connection_string)
            self.logger = logging.getLogger(__name__)
            
            # Test connection
            with self.engine.connect() as conn:
                conn.execute(text("SELECT 1"))
                
            self.logger.info("ViewRefresher initialized successfully")
        except SQLAlchemyError as e:
            self.logger.error(f"Failed to connect to database: {str(e)}")
            raise SQLAlchemyError(f"Failed to connect to database: {str(e)}")
    
    def refresh_all_views(self, execution_id: Optional[str] = None) -> Dict[str, Any]:
        """Refresh all analytics views.
        
        For standard views, this validates they exist and are accessible.
        For materialized views (future), this performs REFRESH MATERIALIZED VIEW.
        
        Args:
            execution_id: Optional ETL execution ID for tracking
        
        Returns:
            Dictionary with refresh results:
                - views_refreshed: List of view names refreshed
                - status: 'success' or 'partial' or 'failed'
                - errors: List of any errors encountered
                - timestamp: Refresh timestamp
        
        Validates: Property 22 - Aggregated view refresh
        """
        start_time = datetime.now()
        results = {
            'views_refreshed': [],
            'status': 'success',
            'errors': [],
            'timestamp': start_time.isoformat(),
            'execution_id': execution_id
        }
        
        # List of analytics views to refresh
        views = [
            'vw_daily_transaction_volume',
            'vw_high_risk_customers',
            'vw_abnormal_frequency'
        ]
        
        try:
            with self.engine.connect() as conn:
                for view_name in views:
                    try:
                        # For standard views, verify they exist and are accessible
                        # by running a simple query
                        query = text(f"SELECT COUNT(*) FROM {view_name}")
                        result = conn.execute(query)
                        count = result.scalar()
                        
                        results['views_refreshed'].append(view_name)
                        self.logger.info(
                            f"View {view_name} validated successfully "
                            f"(contains {count} rows)"
                        )
                        
                    except SQLAlchemyError as e:
                        error_msg = f"Failed to refresh view {view_name}: {str(e)}"
                        results['errors'].append(error_msg)
                        results['status'] = 'partial'
                        self.logger.error(error_msg)
                
                # If all views failed, mark as failed
                if len(results['views_refreshed']) == 0:
                    results['status'] = 'failed'
                    
        except SQLAlchemyError as e:
            results['status'] = 'failed'
            error_msg = f"Database connection error during refresh: {str(e)}"
            results['errors'].append(error_msg)
            self.logger.error(error_msg)
        
        end_time = datetime.now()
        results['duration_seconds'] = (end_time - start_time).total_seconds()
        
        return results
    
    def refresh_view(self, view_name: str, execution_id: Optional[str] = None) -> Dict[str, Any]:
        """Refresh a specific analytics view.
        
        Args:
            view_name: Name of the view to refresh
            execution_id: Optional ETL execution ID for tracking
        
        Returns:
            Dictionary with refresh results:
                - view_name: Name of the view
                - status: 'success' or 'failed'
                - row_count: Number of rows in the view (if successful)
                - error: Error message (if failed)
                - timestamp: Refresh timestamp
        
        Validates: Property 22 - Aggregated view refresh
        """
        start_time = datetime.now()
        result = {
            'view_name': view_name,
            'status': 'success',
            'timestamp': start_time.isoformat(),
            'execution_id': execution_id
        }
        
        try:
            with self.engine.connect() as conn:
                # For standard views, verify existence and get row count
                query = text(f"SELECT COUNT(*) FROM {view_name}")
                count_result = conn.execute(query)
                count = count_result.scalar()
                
                result['row_count'] = count
                self.logger.info(
                    f"View {view_name} refreshed successfully "
                    f"(contains {count} rows)"
                )
                
        except SQLAlchemyError as e:
            result['status'] = 'failed'
            result['error'] = str(e)
            self.logger.error(f"Failed to refresh view {view_name}: {str(e)}")
        
        end_time = datetime.now()
        result['duration_seconds'] = (end_time - start_time).total_seconds()
        
        return result
    
    def refresh_materialized_view(
        self, 
        view_name: str, 
        concurrently: bool = False,
        execution_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """Refresh a materialized view (for future use).
        
        This method provides support for materialized views, which can be
        created for better performance on large datasets. Materialized views
        store query results physically and need explicit refresh.
        
        Args:
            view_name: Name of the materialized view to refresh
            concurrently: If True, use CONCURRENTLY option (requires unique index)
            execution_id: Optional ETL execution ID for tracking
        
        Returns:
            Dictionary with refresh results:
                - view_name: Name of the view
                - status: 'success' or 'failed'
                - error: Error message (if failed)
                - timestamp: Refresh timestamp
                - concurrent: Whether concurrent refresh was used
        
        Note:
            REFRESH MATERIALIZED VIEW CONCURRENTLY requires a unique index
            on the materialized view.
        """
        start_time = datetime.now()
        result = {
            'view_name': view_name,
            'status': 'success',
            'timestamp': start_time.isoformat(),
            'execution_id': execution_id,
            'concurrent': concurrently
        }
        
        try:
            with self.engine.connect() as conn:
                # Build refresh command
                if concurrently:
                    refresh_sql = f"REFRESH MATERIALIZED VIEW CONCURRENTLY {view_name}"
                else:
                    refresh_sql = f"REFRESH MATERIALIZED VIEW {view_name}"
                
                conn.execute(text(refresh_sql))
                conn.commit()
                
                # Get row count after refresh
                count_query = text(f"SELECT COUNT(*) FROM {view_name}")
                count_result = conn.execute(count_query)
                result['row_count'] = count_result.scalar()
                
                self.logger.info(
                    f"Materialized view {view_name} refreshed successfully "
                    f"({'concurrently' if concurrently else 'blocking'})"
                )
                
        except SQLAlchemyError as e:
            result['status'] = 'failed'
            result['error'] = str(e)
            self.logger.error(
                f"Failed to refresh materialized view {view_name}: {str(e)}"
            )
        
        end_time = datetime.now()
        result['duration_seconds'] = (end_time - start_time).total_seconds()
        
        return result
    
    def get_view_info(self, view_name: str) -> Dict[str, Any]:
        """Get information about a view.
        
        Args:
            view_name: Name of the view
        
        Returns:
            Dictionary with view information:
                - view_name: Name of the view
                - exists: Whether the view exists
                - is_materialized: Whether it's a materialized view
                - row_count: Number of rows (if accessible)
                - definition: View definition SQL (if accessible)
        """
        info = {
            'view_name': view_name,
            'exists': False,
            'is_materialized': False
        }
        
        try:
            with self.engine.connect() as conn:
                # Check if view exists and get type
                check_query = text("""
                    SELECT 
                        CASE 
                            WHEN c.relkind = 'v' THEN 'view'
                            WHEN c.relkind = 'm' THEN 'materialized_view'
                            ELSE 'unknown'
                        END as view_type,
                        pg_get_viewdef(c.oid) as definition
                    FROM pg_class c
                    JOIN pg_namespace n ON n.oid = c.relnamespace
                    WHERE c.relname = :view_name
                      AND n.nspname = 'public'
                      AND c.relkind IN ('v', 'm')
                """)
                
                result = conn.execute(check_query, {'view_name': view_name})
                row = result.fetchone()
                
                if row:
                    info['exists'] = True
                    info['is_materialized'] = (row[0] == 'materialized_view')
                    info['definition'] = row[1]
                    
                    # Get row count
                    count_query = text(f"SELECT COUNT(*) FROM {view_name}")
                    count_result = conn.execute(count_query)
                    info['row_count'] = count_result.scalar()
                    
        except SQLAlchemyError as e:
            info['error'] = str(e)
            self.logger.error(f"Failed to get info for view {view_name}: {str(e)}")
        
        return info
    
    def list_analytics_views(self) -> List[Dict[str, Any]]:
        """List all analytics views in the database.
        
        Returns:
            List of dictionaries with view information:
                - view_name: Name of the view
                - is_materialized: Whether it's a materialized view
                - row_count: Number of rows
        """
        views = []
        
        try:
            with self.engine.connect() as conn:
                # Query for all views starting with 'vw_'
                query = text("""
                    SELECT 
                        c.relname as view_name,
                        CASE 
                            WHEN c.relkind = 'v' THEN FALSE
                            WHEN c.relkind = 'm' THEN TRUE
                        END as is_materialized
                    FROM pg_class c
                    JOIN pg_namespace n ON n.oid = c.relnamespace
                    WHERE c.relname LIKE 'vw_%'
                      AND n.nspname = 'public'
                      AND c.relkind IN ('v', 'm')
                    ORDER BY c.relname
                """)
                
                result = conn.execute(query)
                
                for row in result:
                    view_name = row[0]
                    is_materialized = row[1]
                    
                    # Get row count
                    try:
                        count_query = text(f"SELECT COUNT(*) FROM {view_name}")
                        count_result = conn.execute(count_query)
                        row_count = count_result.scalar()
                    except SQLAlchemyError:
                        row_count = None
                    
                    views.append({
                        'view_name': view_name,
                        'is_materialized': is_materialized,
                        'row_count': row_count
                    })
                    
        except SQLAlchemyError as e:
            self.logger.error(f"Failed to list analytics views: {str(e)}")
        
        return views
    
    def schedule_refresh_after_etl(
        self, 
        execution_id: str,
        refresh_all: bool = True
    ) -> Dict[str, Any]:
        """Schedule view refresh after ETL pipeline completion.
        
        This method is designed to be called by the ETL orchestrator after
        successful pipeline execution to ensure analytics views reflect the
        latest data.
        
        Args:
            execution_id: ETL execution ID for tracking
            refresh_all: If True, refresh all views; if False, only refresh
                        views that depend on recently updated tables
        
        Returns:
            Dictionary with refresh results from refresh_all_views()
        """
        self.logger.info(
            f"Scheduling view refresh after ETL execution {execution_id}"
        )
        
        if refresh_all:
            return self.refresh_all_views(execution_id=execution_id)
        else:
            # Future enhancement: selective refresh based on updated tables
            return self.refresh_all_views(execution_id=execution_id)
    
    def close(self):
        """Close database connection."""
        if self.engine:
            self.engine.dispose()
            self.logger.info("ViewRefresher connection closed")
