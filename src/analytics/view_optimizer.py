"""View Optimizer Component - Analyzes and optimizes analytics view performance.

This module provides tools for analyzing query patterns and optimizing analytics
views through strategic indexing and partitioning. It helps maintain optimal
performance as data volume grows.

Requirements: 8.5
"""

from datetime import datetime
from typing import Dict, List, Optional, Any, Tuple
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError
import logging


class ViewOptimizer:
    """Analyzes and optimizes analytics view performance.
    
    This component provides tools for:
    - Analyzing query patterns and identifying slow queries
    - Creating strategic indexes to improve view performance
    - Managing table partitioning for large datasets
    - Monitoring index usage and effectiveness
    
    Attributes:
        engine: SQLAlchemy engine for database connections
        logger: Logger instance for tracking optimization operations
    """
    
    def __init__(self, connection_string: str):
        """Initialize View Optimizer.
        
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
                
            self.logger.info("ViewOptimizer initialized successfully")
        except SQLAlchemyError as e:
            self.logger.error(f"Failed to connect to database: {str(e)}")
            raise SQLAlchemyError(f"Failed to connect to database: {str(e)}")
    
    def analyze_view_performance(self, view_name: str) -> Dict[str, Any]:
        """Analyze performance characteristics of a view.
        
        Args:
            view_name: Name of the view to analyze
        
        Returns:
            Dictionary with performance analysis:
                - view_name: Name of the view
                - row_count: Number of rows in the view
                - query_time_ms: Time to execute a full scan (milliseconds)
                - indexes_used: List of indexes used by the view
                - recommendations: List of optimization recommendations
        """
        analysis = {
            'view_name': view_name,
            'timestamp': datetime.now().isoformat()
        }
        
        try:
            with self.engine.connect() as conn:
                # Get row count
                start_time = datetime.now()
                count_query = text(f"SELECT COUNT(*) FROM {view_name}")
                result = conn.execute(count_query)
                row_count = result.scalar()
                end_time = datetime.now()
                
                analysis['row_count'] = row_count
                analysis['query_time_ms'] = (end_time - start_time).total_seconds() * 1000
                
                # Get query plan to see which indexes are used
                explain_query = text(f"EXPLAIN (FORMAT JSON) SELECT * FROM {view_name} LIMIT 100")
                explain_result = conn.execute(explain_query)
                plan = explain_result.scalar()
                
                analysis['query_plan'] = plan
                
                # Generate recommendations
                recommendations = []
                
                if analysis['query_time_ms'] > 1000:
                    recommendations.append(
                        "Query time exceeds 1 second - consider adding indexes or "
                        "converting to materialized view"
                    )
                
                if row_count > 1000000:
                    recommendations.append(
                        "Large dataset (>1M rows) - consider partitioning or "
                        "materialized view with incremental refresh"
                    )
                
                analysis['recommendations'] = recommendations
                
        except SQLAlchemyError as e:
            analysis['error'] = str(e)
            self.logger.error(f"Failed to analyze view {view_name}: {str(e)}")
        
        return analysis
    
    def create_additional_indexes(self) -> Dict[str, Any]:
        """Create additional indexes to optimize analytics view performance.
        
        This method creates strategic indexes based on common query patterns
        for the analytics views. These indexes complement the basic indexes
        already created with the views.
        
        Returns:
            Dictionary with results:
                - indexes_created: List of index names created
                - status: 'success' or 'partial' or 'failed'
                - errors: List of any errors encountered
        
        Requirements: 8.5
        """
        results = {
            'indexes_created': [],
            'status': 'success',
            'errors': [],
            'timestamp': datetime.now().isoformat()
        }
        
        # Additional indexes for optimization
        indexes = [
            # Composite index for date range queries with channel filtering
            {
                'name': 'idx_fact_trans_date_channel_amount',
                'table': 'fact_transactions',
                'columns': '(date_sk, channel_sk, amount)',
                'description': 'Optimizes date range queries with channel and amount filtering'
            },
            # Index for customer transaction history queries
            {
                'name': 'idx_fact_trans_customer_created',
                'table': 'fact_transactions',
                'columns': '(customer_sk, created_at)',
                'description': 'Optimizes customer transaction history queries'
            },
            # Index for merchant category analysis
            {
                'name': 'idx_fact_trans_merchant_date',
                'table': 'fact_transactions',
                'columns': '(merchant_category, date_sk)',
                'description': 'Optimizes merchant category analysis queries'
            },
            # Index for amount-based queries (high-value transactions)
            {
                'name': 'idx_fact_trans_amount_desc',
                'table': 'fact_transactions',
                'columns': '(amount DESC)',
                'description': 'Optimizes queries for high-value transactions'
            },
            # Composite index for customer risk analysis
            {
                'name': 'idx_dim_customer_risk_income',
                'table': 'dim_customer',
                'columns': '(risk_rating, income_bracket, is_current)',
                'description': 'Optimizes customer segmentation queries'
            },
            # Index for account type analysis
            {
                'name': 'idx_dim_account_type_status',
                'table': 'dim_account',
                'columns': '(account_type, account_status)',
                'description': 'Optimizes account type and status queries'
            },
            # Index for date dimension queries
            {
                'name': 'idx_dim_date_year_month',
                'table': 'dim_date',
                'columns': '(year, month)',
                'description': 'Optimizes monthly aggregation queries'
            },
            # Index for weekend/holiday analysis
            {
                'name': 'idx_dim_date_weekend_holiday',
                'table': 'dim_date',
                'columns': '(is_weekend, is_holiday)',
                'description': 'Optimizes weekend and holiday pattern analysis'
            }
        ]
        
        try:
            with self.engine.connect() as conn:
                for idx in indexes:
                    try:
                        # Create index if it doesn't exist
                        create_sql = text(
                            f"CREATE INDEX IF NOT EXISTS {idx['name']} "
                            f"ON {idx['table']} {idx['columns']}"
                        )
                        conn.execute(create_sql)
                        conn.commit()
                        
                        results['indexes_created'].append({
                            'name': idx['name'],
                            'table': idx['table'],
                            'description': idx['description']
                        })
                        
                        self.logger.info(
                            f"Created index {idx['name']} on {idx['table']}"
                        )
                        
                    except SQLAlchemyError as e:
                        error_msg = f"Failed to create index {idx['name']}: {str(e)}"
                        results['errors'].append(error_msg)
                        results['status'] = 'partial'
                        self.logger.error(error_msg)
                
                # If all indexes failed, mark as failed
                if len(results['indexes_created']) == 0:
                    results['status'] = 'failed'
                    
        except SQLAlchemyError as e:
            results['status'] = 'failed'
            error_msg = f"Database connection error: {str(e)}"
            results['errors'].append(error_msg)
            self.logger.error(error_msg)
        
        return results
    
    def analyze_index_usage(self) -> List[Dict[str, Any]]:
        """Analyze index usage statistics.
        
        Returns:
            List of dictionaries with index usage information:
                - index_name: Name of the index
                - table_name: Table the index belongs to
                - index_scans: Number of times index was used
                - tuples_read: Number of tuples read via index
                - tuples_fetched: Number of tuples fetched via index
                - size_mb: Size of the index in MB
        """
        usage_stats = []
        
        try:
            with self.engine.connect() as conn:
                query = text("""
                    SELECT 
                        schemaname,
                        tablename,
                        indexname,
                        idx_scan as index_scans,
                        idx_tup_read as tuples_read,
                        idx_tup_fetch as tuples_fetched,
                        pg_size_pretty(pg_relation_size(indexrelid)) as size
                    FROM pg_stat_user_indexes
                    WHERE schemaname = 'public'
                      AND (tablename LIKE 'fact_%' OR tablename LIKE 'dim_%')
                    ORDER BY idx_scan DESC
                """)
                
                result = conn.execute(query)
                
                for row in result:
                    usage_stats.append({
                        'schema': row[0],
                        'table_name': row[1],
                        'index_name': row[2],
                        'index_scans': row[3],
                        'tuples_read': row[4],
                        'tuples_fetched': row[5],
                        'size': row[6]
                    })
                    
        except SQLAlchemyError as e:
            self.logger.error(f"Failed to analyze index usage: {str(e)}")
        
        return usage_stats
    
    def identify_unused_indexes(self, min_scans: int = 10) -> List[Dict[str, Any]]:
        """Identify indexes that are rarely or never used.
        
        Args:
            min_scans: Minimum number of scans to consider an index "used"
        
        Returns:
            List of dictionaries with unused index information:
                - index_name: Name of the index
                - table_name: Table the index belongs to
                - index_scans: Number of times index was used
                - size: Size of the index
        """
        unused_indexes = []
        
        try:
            with self.engine.connect() as conn:
                query = text("""
                    SELECT 
                        schemaname,
                        tablename,
                        indexname,
                        idx_scan as index_scans,
                        pg_size_pretty(pg_relation_size(indexrelid)) as size
                    FROM pg_stat_user_indexes
                    WHERE schemaname = 'public'
                      AND (tablename LIKE 'fact_%' OR tablename LIKE 'dim_%')
                      AND idx_scan < :min_scans
                      AND indexname NOT LIKE '%_pkey'  -- Exclude primary keys
                    ORDER BY idx_scan ASC, pg_relation_size(indexrelid) DESC
                """)
                
                result = conn.execute(query, {'min_scans': min_scans})
                
                for row in result:
                    unused_indexes.append({
                        'schema': row[0],
                        'table_name': row[1],
                        'index_name': row[2],
                        'index_scans': row[3],
                        'size': row[4]
                    })
                    
        except SQLAlchemyError as e:
            self.logger.error(f"Failed to identify unused indexes: {str(e)}")
        
        return unused_indexes
    
    def get_table_statistics(self, table_name: str) -> Dict[str, Any]:
        """Get statistics for a table.
        
        Args:
            table_name: Name of the table
        
        Returns:
            Dictionary with table statistics:
                - table_name: Name of the table
                - row_count: Estimated number of rows
                - table_size: Size of the table
                - index_size: Total size of all indexes
                - total_size: Total size (table + indexes)
        """
        stats = {'table_name': table_name}
        
        try:
            with self.engine.connect() as conn:
                query = text("""
                    SELECT 
                        schemaname,
                        tablename,
                        pg_size_pretty(pg_total_relation_size(schemaname||'.'||tablename)) as total_size,
                        pg_size_pretty(pg_relation_size(schemaname||'.'||tablename)) as table_size,
                        pg_size_pretty(pg_total_relation_size(schemaname||'.'||tablename) - 
                                      pg_relation_size(schemaname||'.'||tablename)) as index_size
                    FROM pg_tables
                    WHERE schemaname = 'public'
                      AND tablename = :table_name
                """)
                
                result = conn.execute(query, {'table_name': table_name})
                row = result.fetchone()
                
                if row:
                    stats['schema'] = row[0]
                    stats['total_size'] = row[2]
                    stats['table_size'] = row[3]
                    stats['index_size'] = row[4]
                    
                    # Get row count estimate
                    count_query = text(f"""
                        SELECT reltuples::bigint AS estimate
                        FROM pg_class
                        WHERE relname = :table_name
                    """)
                    count_result = conn.execute(count_query, {'table_name': table_name})
                    count_row = count_result.fetchone()
                    if count_row:
                        stats['row_count_estimate'] = count_row[0]
                    
        except SQLAlchemyError as e:
            stats['error'] = str(e)
            self.logger.error(f"Failed to get statistics for table {table_name}: {str(e)}")
        
        return stats
    
    def generate_optimization_report(self) -> Dict[str, Any]:
        """Generate comprehensive optimization report.
        
        Returns:
            Dictionary with optimization report:
                - timestamp: Report generation timestamp
                - view_performance: Performance analysis for each view
                - index_usage: Index usage statistics
                - unused_indexes: List of unused indexes
                - table_statistics: Statistics for fact and dimension tables
                - recommendations: List of optimization recommendations
        """
        report = {
            'timestamp': datetime.now().isoformat(),
            'view_performance': [],
            'index_usage': [],
            'unused_indexes': [],
            'table_statistics': [],
            'recommendations': []
        }
        
        # Analyze each analytics view
        views = ['vw_daily_transaction_volume', 'vw_high_risk_customers', 'vw_abnormal_frequency']
        for view in views:
            analysis = self.analyze_view_performance(view)
            report['view_performance'].append(analysis)
        
        # Get index usage statistics
        report['index_usage'] = self.analyze_index_usage()
        
        # Identify unused indexes
        report['unused_indexes'] = self.identify_unused_indexes()
        
        # Get table statistics
        tables = ['fact_transactions', 'dim_customer', 'dim_account', 'dim_date', 'dim_channel']
        for table in tables:
            stats = self.get_table_statistics(table)
            report['table_statistics'].append(stats)
        
        # Generate recommendations
        recommendations = []
        
        # Check for slow views
        for view_perf in report['view_performance']:
            if view_perf.get('query_time_ms', 0) > 1000:
                recommendations.append(
                    f"View {view_perf['view_name']} has slow query time "
                    f"({view_perf['query_time_ms']:.0f}ms) - consider materialized view"
                )
        
        # Check for unused indexes
        if len(report['unused_indexes']) > 0:
            recommendations.append(
                f"Found {len(report['unused_indexes'])} unused indexes - "
                "consider dropping to save space"
            )
        
        # Check for large tables without partitioning
        for table_stats in report['table_statistics']:
            if table_stats.get('row_count_estimate', 0) > 10000000:
                recommendations.append(
                    f"Table {table_stats['table_name']} has >10M rows - "
                    "ensure partitioning is properly configured"
                )
        
        report['recommendations'] = recommendations
        
        return report
    
    def close(self):
        """Close database connection."""
        if self.engine:
            self.engine.dispose()
            self.logger.info("ViewOptimizer connection closed")
