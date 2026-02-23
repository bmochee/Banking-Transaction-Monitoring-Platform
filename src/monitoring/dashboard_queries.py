"""Dashboard Queries - SQL queries for monitoring dashboard.

This module provides SQL queries for real-time monitoring and
historical trend visualization in the web dashboard.

Requirements: 12.1, 12.4
"""

from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional
import pandas as pd
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError

from ..utils.logger import get_component_logger


class DashboardQueries:
    """Provides SQL queries for monitoring dashboard.
    
    The DashboardQueries class encapsulates all SQL queries needed
    for the monitoring dashboard, including real-time metrics,
    historical trends, and aggregated statistics.
    
    Attributes:
        engine: SQLAlchemy database engine
        logger: Logger instance
    """
    
    def __init__(self, connection_string: str):
        """Initialize DashboardQueries.
        
        Args:
            connection_string: Database connection string
        """
        self.engine = create_engine(connection_string)
        self.logger = get_component_logger("monitoring")
    
    def get_platform_overview(self) -> Dict[str, Any]:
        """Get platform overview metrics.
        
        Returns:
            Dict[str, Any]: Platform overview with key metrics
        """
        query = """
        WITH recent_executions AS (
            SELECT 
                COUNT(*) as total_executions,
                SUM(CASE WHEN status = 'success' THEN 1 ELSE 0 END) as successful_executions,
                SUM(CASE WHEN status = 'failed' THEN 1 ELSE 0 END) as failed_executions,
                SUM(records_processed) as total_records_processed,
                SUM(records_rejected) as total_records_rejected
            FROM etl_execution_log
            WHERE start_time >= NOW() - INTERVAL '24 hours'
        ),
        recent_violations AS (
            SELECT 
                COUNT(*) as total_violations,
                SUM(CASE WHEN severity = 'critical' THEN 1 ELSE 0 END) as critical_violations
            FROM data_quality_violations
            WHERE created_at >= NOW() - INTERVAL '24 hours'
        ),
        active_alerts AS (
            SELECT COUNT(*) as active_alert_count
            FROM alert_history
            WHERE resolved = FALSE
        )
        SELECT 
            re.total_executions,
            re.successful_executions,
            re.failed_executions,
            re.total_records_processed,
            re.total_records_rejected,
            rv.total_violations,
            rv.critical_violations,
            aa.active_alert_count
        FROM recent_executions re
        CROSS JOIN recent_violations rv
        CROSS JOIN active_alerts aa
        """
        
        try:
            with self.engine.connect() as conn:
                result = conn.execute(text(query)).fetchone()
            
            if result:
                return {
                    "total_executions": int(result[0]) if result[0] else 0,
                    "successful_executions": int(result[1]) if result[1] else 0,
                    "failed_executions": int(result[2]) if result[2] else 0,
                    "total_records_processed": int(result[3]) if result[3] else 0,
                    "total_records_rejected": int(result[4]) if result[4] else 0,
                    "total_violations": int(result[5]) if result[5] else 0,
                    "critical_violations": int(result[6]) if result[6] else 0,
                    "active_alerts": int(result[7]) if result[7] else 0
                }
            else:
                return {
                    "total_executions": 0,
                    "successful_executions": 0,
                    "failed_executions": 0,
                    "total_records_processed": 0,
                    "total_records_rejected": 0,
                    "total_violations": 0,
                    "critical_violations": 0,
                    "active_alerts": 0
                }
        except SQLAlchemyError as e:
            self.logger.error(f"Failed to get platform overview: {e}")
            raise
    
    def get_etl_execution_trend(self, hours: int = 24) -> pd.DataFrame:
        """Get ETL execution trend over time.
        
        Args:
            hours: Number of hours to look back (default: 24)
            
        Returns:
            pd.DataFrame: ETL execution trend by hour
        """
        query = """
        SELECT 
            DATE_TRUNC('hour', start_time) as hour,
            COUNT(*) as execution_count,
            SUM(CASE WHEN status = 'success' THEN 1 ELSE 0 END) as success_count,
            SUM(CASE WHEN status = 'failed' THEN 1 ELSE 0 END) as failure_count,
            SUM(records_processed) as total_processed,
            SUM(records_rejected) as total_rejected,
            AVG(EXTRACT(EPOCH FROM (end_time - start_time))) as avg_duration_seconds
        FROM etl_execution_log
        WHERE start_time >= NOW() - INTERVAL ':hours hours'
        GROUP BY hour
        ORDER BY hour
        """
        
        try:
            with self.engine.connect() as conn:
                df = pd.read_sql(
                    text(query),
                    conn,
                    params={"hours": hours}
                )
            return df
        except SQLAlchemyError as e:
            self.logger.error(f"Failed to get ETL execution trend: {e}")
            raise
    
    def get_data_quality_trend(self, hours: int = 24) -> pd.DataFrame:
        """Get data quality trend over time.
        
        Args:
            hours: Number of hours to look back (default: 24)
            
        Returns:
            pd.DataFrame: Data quality trend by hour
        """
        query = """
        SELECT 
            DATE_TRUNC('hour', created_at) as hour,
            COUNT(*) as violation_count,
            SUM(CASE WHEN severity = 'critical' THEN 1 ELSE 0 END) as critical_count,
            SUM(CASE WHEN severity = 'error' THEN 1 ELSE 0 END) as error_count,
            SUM(CASE WHEN severity = 'warning' THEN 1 ELSE 0 END) as warning_count
        FROM data_quality_violations
        WHERE created_at >= NOW() - INTERVAL ':hours hours'
        GROUP BY hour
        ORDER BY hour
        """
        
        try:
            with self.engine.connect() as conn:
                df = pd.read_sql(
                    text(query),
                    conn,
                    params={"hours": hours}
                )
            return df
        except SQLAlchemyError as e:
            self.logger.error(f"Failed to get data quality trend: {e}")
            raise
    
    def get_recent_executions(self, limit: int = 10) -> pd.DataFrame:
        """Get recent ETL executions.
        
        Args:
            limit: Maximum number of executions to return (default: 10)
            
        Returns:
            pd.DataFrame: Recent ETL executions
        """
        query = """
        SELECT 
            execution_id,
            pipeline_name,
            start_time,
            end_time,
            status,
            records_processed,
            records_rejected,
            EXTRACT(EPOCH FROM (end_time - start_time)) as duration_seconds
        FROM etl_execution_log
        ORDER BY start_time DESC
        LIMIT :limit
        """
        
        try:
            with self.engine.connect() as conn:
                df = pd.read_sql(
                    text(query),
                    conn,
                    params={"limit": limit}
                )
            return df
        except SQLAlchemyError as e:
            self.logger.error(f"Failed to get recent executions: {e}")
            raise
    
    def get_active_alerts(self, limit: int = 10) -> pd.DataFrame:
        """Get active alerts.
        
        Args:
            limit: Maximum number of alerts to return (default: 10)
            
        Returns:
            pd.DataFrame: Active alerts
        """
        query = """
        SELECT 
            alert_id,
            rule_id,
            alert_type,
            severity,
            title,
            message,
            timestamp
        FROM alert_history
        WHERE resolved = FALSE
        ORDER BY timestamp DESC
        LIMIT :limit
        """
        
        try:
            with self.engine.connect() as conn:
                df = pd.read_sql(
                    text(query),
                    conn,
                    params={"limit": limit}
                )
            return df
        except SQLAlchemyError as e:
            self.logger.error(f"Failed to get active alerts: {e}")
            raise
    
    def get_model_performance_trend(self, model_name: str, days: int = 7) -> pd.DataFrame:
        """Get model performance trend over time.
        
        Args:
            model_name: Name of the model
            days: Number of days to look back (default: 7)
            
        Returns:
            pd.DataFrame: Model performance trend by day
        """
        query = """
        SELECT 
            evaluation_date,
            model_version,
            accuracy,
            precision_score,
            recall,
            f1_score,
            auc_roc,
            sample_size
        FROM model_performance_log
        WHERE model_name = :model_name
            AND evaluation_date >= CURRENT_DATE - INTERVAL ':days days'
        ORDER BY evaluation_date, model_version
        """
        
        try:
            with self.engine.connect() as conn:
                df = pd.read_sql(
                    text(query),
                    conn,
                    params={"model_name": model_name, "days": days}
                )
            return df
        except SQLAlchemyError as e:
            self.logger.error(f"Failed to get model performance trend: {e}")
            raise
    
    def get_transaction_volume_by_channel(self, days: int = 7) -> pd.DataFrame:
        """Get transaction volume by channel.
        
        Args:
            days: Number of days to look back (default: 7)
            
        Returns:
            pd.DataFrame: Transaction volume by channel
        """
        query = """
        SELECT 
            dc.channel_name,
            COUNT(*) as transaction_count,
            SUM(ft.amount) as total_amount,
            AVG(ft.amount) as avg_amount
        FROM fact_transactions ft
        JOIN dim_channel dc ON ft.channel_sk = dc.channel_sk
        JOIN dim_date dd ON ft.date_sk = dd.date_sk
        WHERE dd.full_date >= CURRENT_DATE - INTERVAL ':days days'
        GROUP BY dc.channel_name
        ORDER BY transaction_count DESC
        """
        
        try:
            with self.engine.connect() as conn:
                df = pd.read_sql(
                    text(query),
                    conn,
                    params={"days": days}
                )
            return df
        except SQLAlchemyError as e:
            self.logger.error(f"Failed to get transaction volume by channel: {e}")
            raise
    
    def get_high_risk_customers(self, limit: int = 10) -> pd.DataFrame:
        """Get high-risk customers.
        
        Args:
            limit: Maximum number of customers to return (default: 10)
            
        Returns:
            pd.DataFrame: High-risk customers
        """
        query = """
        SELECT 
            customer_id,
            full_name,
            risk_rating,
            effective_date,
            COUNT(DISTINCT ft.transaction_sk) as transaction_count,
            SUM(ft.amount) as total_transaction_amount
        FROM dim_customer dc
        LEFT JOIN fact_transactions ft ON dc.customer_sk = ft.customer_sk
        WHERE dc.is_current = TRUE
            AND dc.risk_rating IN ('high', 'critical')
        GROUP BY dc.customer_id, dc.full_name, dc.risk_rating, dc.effective_date
        ORDER BY 
            CASE dc.risk_rating 
                WHEN 'critical' THEN 1 
                WHEN 'high' THEN 2 
                ELSE 3 
            END,
            total_transaction_amount DESC
        LIMIT :limit
        """
        
        try:
            with self.engine.connect() as conn:
                df = pd.read_sql(
                    text(query),
                    conn,
                    params={"limit": limit}
                )
            return df
        except SQLAlchemyError as e:
            self.logger.error(f"Failed to get high-risk customers: {e}")
            raise
    
    def get_metrics_summary(self, hours: int = 24) -> Dict[str, Any]:
        """Get summary of platform metrics.
        
        Args:
            hours: Number of hours to look back (default: 24)
            
        Returns:
            Dict[str, Any]: Metrics summary
        """
        query = """
        SELECT 
            metric_type,
            metric_name,
            COUNT(*) as measurement_count,
            AVG(metric_value) as avg_value,
            MIN(metric_value) as min_value,
            MAX(metric_value) as max_value
        FROM platform_metrics
        WHERE timestamp >= NOW() - INTERVAL ':hours hours'
        GROUP BY metric_type, metric_name
        ORDER BY metric_type, metric_name
        """
        
        try:
            with self.engine.connect() as conn:
                df = pd.read_sql(
                    text(query),
                    conn,
                    params={"hours": hours}
                )
            
            # Convert to nested dictionary structure
            summary = {}
            for _, row in df.iterrows():
                metric_type = row['metric_type']
                if metric_type not in summary:
                    summary[metric_type] = {}
                
                summary[metric_type][row['metric_name']] = {
                    "measurement_count": int(row['measurement_count']),
                    "avg_value": float(row['avg_value']) if row['avg_value'] else 0.0,
                    "min_value": float(row['min_value']) if row['min_value'] else 0.0,
                    "max_value": float(row['max_value']) if row['max_value'] else 0.0
                }
            
            return summary
        except SQLAlchemyError as e:
            self.logger.error(f"Failed to get metrics summary: {e}")
            raise
    
    def get_pipeline_health_status(self) -> Dict[str, Any]:
        """Get overall pipeline health status.
        
        Returns:
            Dict[str, Any]: Pipeline health status
        """
        query = """
        WITH recent_executions AS (
            SELECT 
                pipeline_name,
                COUNT(*) as total_runs,
                SUM(CASE WHEN status = 'success' THEN 1 ELSE 0 END) as successful_runs,
                MAX(start_time) as last_run_time,
                MAX(CASE WHEN status = 'success' THEN start_time END) as last_success_time
            FROM etl_execution_log
            WHERE start_time >= NOW() - INTERVAL '24 hours'
            GROUP BY pipeline_name
        )
        SELECT 
            pipeline_name,
            total_runs,
            successful_runs,
            ROUND(100.0 * successful_runs / NULLIF(total_runs, 0), 2) as success_rate,
            last_run_time,
            last_success_time,
            EXTRACT(EPOCH FROM (NOW() - last_success_time)) / 3600 as hours_since_success
        FROM recent_executions
        ORDER BY pipeline_name
        """
        
        try:
            with self.engine.connect() as conn:
                df = pd.read_sql(text(query), conn)
            
            # Convert to dictionary
            pipelines = {}
            for _, row in df.iterrows():
                pipelines[row['pipeline_name']] = {
                    "total_runs": int(row['total_runs']),
                    "successful_runs": int(row['successful_runs']),
                    "success_rate": float(row['success_rate']) if row['success_rate'] else 0.0,
                    "last_run_time": row['last_run_time'].isoformat() if row['last_run_time'] else None,
                    "last_success_time": row['last_success_time'].isoformat() if row['last_success_time'] else None,
                    "hours_since_success": float(row['hours_since_success']) if row['hours_since_success'] else None,
                    "status": "healthy" if row['success_rate'] and row['success_rate'] >= 90 else "degraded"
                }
            
            return {
                "pipelines": pipelines,
                "overall_status": "healthy" if all(p["status"] == "healthy" for p in pipelines.values()) else "degraded"
            }
        except SQLAlchemyError as e:
            self.logger.error(f"Failed to get pipeline health status: {e}")
            raise
    
    def get_data_quality_score(self, execution_id: Optional[str] = None) -> float:
        """Calculate data quality score.
        
        Args:
            execution_id: ETL execution identifier (optional, uses latest if not provided)
            
        Returns:
            float: Data quality score (0-100)
        """
        if execution_id:
            query = """
            SELECT 
                el.records_processed,
                el.records_rejected,
                COUNT(dqv.violation_id) as violation_count,
                SUM(CASE WHEN dqv.severity = 'critical' THEN 1 ELSE 0 END) as critical_count
            FROM etl_execution_log el
            LEFT JOIN data_quality_violations dqv ON el.execution_id = dqv.execution_id
            WHERE el.execution_id = :execution_id
            GROUP BY el.records_processed, el.records_rejected
            """
            params = {"execution_id": execution_id}
        else:
            query = """
            SELECT 
                el.records_processed,
                el.records_rejected,
                COUNT(dqv.violation_id) as violation_count,
                SUM(CASE WHEN dqv.severity = 'critical' THEN 1 ELSE 0 END) as critical_count
            FROM etl_execution_log el
            LEFT JOIN data_quality_violations dqv ON el.execution_id = dqv.execution_id
            WHERE el.start_time = (SELECT MAX(start_time) FROM etl_execution_log)
            GROUP BY el.records_processed, el.records_rejected
            """
            params = {}
        
        try:
            with self.engine.connect() as conn:
                result = conn.execute(text(query), params).fetchone()
            
            if result and result[0]:
                records_processed = int(result[0])
                records_rejected = int(result[1]) if result[1] else 0
                violation_count = int(result[2]) if result[2] else 0
                critical_count = int(result[3]) if result[3] else 0
                
                total_records = records_processed + records_rejected
                
                # Calculate quality score
                # Base score starts at 100
                # Deduct points for rejections and violations
                rejection_penalty = (records_rejected / total_records) * 30 if total_records > 0 else 0
                violation_penalty = min((violation_count / total_records) * 20, 20) if total_records > 0 else 0
                critical_penalty = critical_count * 10  # 10 points per critical violation
                
                quality_score = max(0, 100 - rejection_penalty - violation_penalty - critical_penalty)
                return round(quality_score, 2)
            else:
                return 100.0  # No data means perfect score
        except SQLAlchemyError as e:
            self.logger.error(f"Failed to calculate data quality score: {e}")
            raise
