"""Metrics Collector - Platform metrics collection and time-series storage.

This module collects and stores platform metrics including:
- ETL pipeline metrics (records processed, rejected, duration)
- Data quality scores and violation trends
- Model performance metrics
- System health metrics

Requirements: 12.4
"""

import json
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
import pandas as pd
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError

from ..utils.logger import get_component_logger


class MetricType:
    """Metric type constants."""
    ETL_EXECUTION = "etl_execution"
    DATA_QUALITY = "data_quality"
    MODEL_PERFORMANCE = "model_performance"
    SYSTEM_HEALTH = "system_health"


class MetricsCollector:
    """Collects and stores platform metrics in time-series format.
    
    The MetricsCollector provides centralized metrics collection for all
    platform components, storing metrics in both database tables and
    local files for trending and analysis.
    
    Attributes:
        engine: SQLAlchemy database engine
        metrics_dir: Directory for local metrics storage
        logger: Logger instance
    """
    
    def __init__(
        self,
        connection_string: str,
        metrics_dir: str = "data/metrics"
    ):
        """Initialize MetricsCollector.
        
        Args:
            connection_string: Database connection string
            metrics_dir: Directory for local metrics storage
        """
        self.engine = create_engine(connection_string)
        self.metrics_dir = Path(metrics_dir)
        self.metrics_dir.mkdir(parents=True, exist_ok=True)
        self.logger = get_component_logger("monitoring")
        
        # Create metrics tables if they don't exist
        self._create_metrics_tables()
    
    def _create_metrics_tables(self):
        """Create metrics tables in the database."""
        create_table_sql = """
        CREATE TABLE IF NOT EXISTS platform_metrics (
            metric_id BIGSERIAL PRIMARY KEY,
            metric_type VARCHAR(50) NOT NULL,
            metric_name VARCHAR(100) NOT NULL,
            metric_value NUMERIC(20, 4),
            metric_unit VARCHAR(50),
            execution_id VARCHAR(100),
            component VARCHAR(100),
            timestamp TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
            metadata JSONB,
            created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        
        CREATE INDEX IF NOT EXISTS idx_platform_metrics_type 
            ON platform_metrics(metric_type);
        CREATE INDEX IF NOT EXISTS idx_platform_metrics_timestamp 
            ON platform_metrics(timestamp);
        CREATE INDEX IF NOT EXISTS idx_platform_metrics_execution 
            ON platform_metrics(execution_id);
        CREATE INDEX IF NOT EXISTS idx_platform_metrics_component 
            ON platform_metrics(component);
        """
        
        try:
            with self.engine.connect() as conn:
                conn.execute(text(create_table_sql))
                conn.commit()
            self.logger.info("Metrics tables created successfully")
        except SQLAlchemyError as e:
            self.logger.error(f"Failed to create metrics tables: {e}")
            raise
    
    def record_metric(
        self,
        metric_type: str,
        metric_name: str,
        metric_value: float,
        metric_unit: str = "count",
        execution_id: Optional[str] = None,
        component: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
        timestamp: Optional[datetime] = None
    ) -> int:
        """Record a single metric.
        
        Args:
            metric_type: Type of metric (etl_execution, data_quality, etc.)
            metric_name: Name of the metric
            metric_value: Numeric value of the metric
            metric_unit: Unit of measurement (count, seconds, percentage, etc.)
            execution_id: ETL execution identifier (optional)
            component: Component name (optional)
            metadata: Additional metadata as JSON (optional)
            timestamp: Metric timestamp (default: current time)
            
        Returns:
            int: Metric ID
        """
        if timestamp is None:
            timestamp = datetime.utcnow()
        
        insert_sql = """
        INSERT INTO platform_metrics 
            (metric_type, metric_name, metric_value, metric_unit, 
             execution_id, component, timestamp, metadata)
        VALUES 
            (:metric_type, :metric_name, :metric_value, :metric_unit,
             :execution_id, :component, :timestamp, :metadata)
        RETURNING metric_id
        """
        
        try:
            with self.engine.connect() as conn:
                result = conn.execute(
                    text(insert_sql),
                    {
                        "metric_type": metric_type,
                        "metric_name": metric_name,
                        "metric_value": metric_value,
                        "metric_unit": metric_unit,
                        "execution_id": execution_id,
                        "component": component,
                        "timestamp": timestamp,
                        "metadata": json.dumps(metadata) if metadata else None
                    }
                )
                conn.commit()
                metric_id = result.fetchone()[0]
                
                self.logger.debug(
                    f"Recorded metric: {metric_name}={metric_value} {metric_unit}",
                    extra={"execution_id": execution_id}
                )
                
                return metric_id
        except SQLAlchemyError as e:
            self.logger.error(f"Failed to record metric: {e}")
            raise
    
    def record_etl_metrics(
        self,
        execution_id: str,
        pipeline_name: str,
        records_processed: int,
        records_rejected: int,
        processing_duration_seconds: float,
        metadata: Optional[Dict[str, Any]] = None
    ):
        """Record ETL pipeline execution metrics.
        
        Args:
            execution_id: ETL execution identifier
            pipeline_name: Name of the pipeline
            records_processed: Number of records successfully processed
            records_rejected: Number of records rejected
            processing_duration_seconds: Total processing time in seconds
            metadata: Additional metadata (optional)
        """
        timestamp = datetime.utcnow()
        
        # Record individual metrics
        self.record_metric(
            metric_type=MetricType.ETL_EXECUTION,
            metric_name="records_processed",
            metric_value=records_processed,
            metric_unit="count",
            execution_id=execution_id,
            component=pipeline_name,
            metadata=metadata,
            timestamp=timestamp
        )
        
        self.record_metric(
            metric_type=MetricType.ETL_EXECUTION,
            metric_name="records_rejected",
            metric_value=records_rejected,
            metric_unit="count",
            execution_id=execution_id,
            component=pipeline_name,
            metadata=metadata,
            timestamp=timestamp
        )
        
        self.record_metric(
            metric_type=MetricType.ETL_EXECUTION,
            metric_name="processing_duration",
            metric_value=processing_duration_seconds,
            metric_unit="seconds",
            execution_id=execution_id,
            component=pipeline_name,
            metadata=metadata,
            timestamp=timestamp
        )
        
        # Calculate and record derived metrics
        if records_processed > 0:
            throughput = records_processed / processing_duration_seconds
            self.record_metric(
                metric_type=MetricType.ETL_EXECUTION,
                metric_name="throughput",
                metric_value=throughput,
                metric_unit="records_per_second",
                execution_id=execution_id,
                component=pipeline_name,
                metadata=metadata,
                timestamp=timestamp
            )
            
            rejection_rate = (records_rejected / (records_processed + records_rejected)) * 100
            self.record_metric(
                metric_type=MetricType.ETL_EXECUTION,
                metric_name="rejection_rate",
                metric_value=rejection_rate,
                metric_unit="percentage",
                execution_id=execution_id,
                component=pipeline_name,
                metadata=metadata,
                timestamp=timestamp
            )
        
        self.logger.info(
            f"Recorded ETL metrics for {pipeline_name}: "
            f"{records_processed} processed, {records_rejected} rejected, "
            f"{processing_duration_seconds:.2f}s duration",
            extra={"execution_id": execution_id}
        )
    
    def record_data_quality_metrics(
        self,
        execution_id: str,
        total_violations: int,
        critical_violations: int,
        warning_violations: int,
        quality_score: float,
        component: str = "data_quality",
        metadata: Optional[Dict[str, Any]] = None
    ):
        """Record data quality metrics.
        
        Args:
            execution_id: ETL execution identifier
            total_violations: Total number of violations
            critical_violations: Number of critical violations
            warning_violations: Number of warning violations
            quality_score: Overall quality score (0-100)
            component: Component name (default: "data_quality")
            metadata: Additional metadata (optional)
        """
        timestamp = datetime.utcnow()
        
        self.record_metric(
            metric_type=MetricType.DATA_QUALITY,
            metric_name="total_violations",
            metric_value=total_violations,
            metric_unit="count",
            execution_id=execution_id,
            component=component,
            metadata=metadata,
            timestamp=timestamp
        )
        
        self.record_metric(
            metric_type=MetricType.DATA_QUALITY,
            metric_name="critical_violations",
            metric_value=critical_violations,
            metric_unit="count",
            execution_id=execution_id,
            component=component,
            metadata=metadata,
            timestamp=timestamp
        )
        
        self.record_metric(
            metric_type=MetricType.DATA_QUALITY,
            metric_name="warning_violations",
            metric_value=warning_violations,
            metric_unit="count",
            execution_id=execution_id,
            component=component,
            metadata=metadata,
            timestamp=timestamp
        )
        
        self.record_metric(
            metric_type=MetricType.DATA_QUALITY,
            metric_name="quality_score",
            metric_value=quality_score,
            metric_unit="percentage",
            execution_id=execution_id,
            component=component,
            metadata=metadata,
            timestamp=timestamp
        )
        
        self.logger.info(
            f"Recorded data quality metrics: score={quality_score:.2f}%, "
            f"violations={total_violations} (critical={critical_violations})",
            extra={"execution_id": execution_id}
        )
    
    def record_model_performance_metrics(
        self,
        model_name: str,
        model_version: str,
        accuracy: float,
        precision: float,
        recall: float,
        f1_score: float,
        sample_size: int,
        metadata: Optional[Dict[str, Any]] = None
    ):
        """Record model performance metrics.
        
        Args:
            model_name: Name of the model
            model_version: Version of the model
            accuracy: Model accuracy (0-1)
            precision: Model precision (0-1)
            recall: Model recall (0-1)
            f1_score: Model F1 score (0-1)
            sample_size: Number of samples evaluated
            metadata: Additional metadata (optional)
        """
        timestamp = datetime.utcnow()
        component = f"{model_name}_v{model_version}"
        
        metrics = {
            "accuracy": accuracy,
            "precision": precision,
            "recall": recall,
            "f1_score": f1_score
        }
        
        for metric_name, metric_value in metrics.items():
            self.record_metric(
                metric_type=MetricType.MODEL_PERFORMANCE,
                metric_name=metric_name,
                metric_value=metric_value,
                metric_unit="score",
                component=component,
                metadata={
                    **(metadata or {}),
                    "model_name": model_name,
                    "model_version": model_version,
                    "sample_size": sample_size
                },
                timestamp=timestamp
            )
        
        self.logger.info(
            f"Recorded model performance metrics for {model_name} v{model_version}: "
            f"accuracy={accuracy:.4f}, f1={f1_score:.4f}",
            extra={"component": component}
        )
    
    def get_metrics(
        self,
        metric_type: Optional[str] = None,
        metric_name: Optional[str] = None,
        component: Optional[str] = None,
        execution_id: Optional[str] = None,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None,
        limit: int = 1000
    ) -> pd.DataFrame:
        """Query metrics with filters.
        
        Args:
            metric_type: Filter by metric type (optional)
            metric_name: Filter by metric name (optional)
            component: Filter by component (optional)
            execution_id: Filter by execution ID (optional)
            start_time: Filter by start time (optional)
            end_time: Filter by end time (optional)
            limit: Maximum number of records to return (default: 1000)
            
        Returns:
            pd.DataFrame: Metrics data
        """
        query = "SELECT * FROM platform_metrics WHERE 1=1"
        params = {}
        
        if metric_type:
            query += " AND metric_type = :metric_type"
            params["metric_type"] = metric_type
        
        if metric_name:
            query += " AND metric_name = :metric_name"
            params["metric_name"] = metric_name
        
        if component:
            query += " AND component = :component"
            params["component"] = component
        
        if execution_id:
            query += " AND execution_id = :execution_id"
            params["execution_id"] = execution_id
        
        if start_time:
            query += " AND timestamp >= :start_time"
            params["start_time"] = start_time
        
        if end_time:
            query += " AND timestamp <= :end_time"
            params["end_time"] = end_time
        
        query += " ORDER BY timestamp DESC LIMIT :limit"
        params["limit"] = limit
        
        try:
            with self.engine.connect() as conn:
                df = pd.read_sql(text(query), conn, params=params)
            return df
        except SQLAlchemyError as e:
            self.logger.error(f"Failed to query metrics: {e}")
            raise
    
    def get_metric_trend(
        self,
        metric_name: str,
        metric_type: Optional[str] = None,
        component: Optional[str] = None,
        time_window_hours: int = 24,
        aggregation: str = "avg"
    ) -> pd.DataFrame:
        """Get metric trend over time with aggregation.
        
        Args:
            metric_name: Name of the metric
            metric_type: Filter by metric type (optional)
            component: Filter by component (optional)
            time_window_hours: Time window in hours (default: 24)
            aggregation: Aggregation function (avg, sum, min, max, count)
            
        Returns:
            pd.DataFrame: Aggregated metric trend
        """
        start_time = datetime.utcnow() - timedelta(hours=time_window_hours)
        
        query = f"""
        SELECT 
            DATE_TRUNC('hour', timestamp) as hour,
            {aggregation}(metric_value) as value,
            COUNT(*) as count
        FROM platform_metrics
        WHERE metric_name = :metric_name
            AND timestamp >= :start_time
        """
        
        params = {
            "metric_name": metric_name,
            "start_time": start_time
        }
        
        if metric_type:
            query += " AND metric_type = :metric_type"
            params["metric_type"] = metric_type
        
        if component:
            query += " AND component = :component"
            params["component"] = component
        
        query += " GROUP BY hour ORDER BY hour"
        
        try:
            with self.engine.connect() as conn:
                df = pd.read_sql(text(query), conn, params=params)
            return df
        except SQLAlchemyError as e:
            self.logger.error(f"Failed to get metric trend: {e}")
            raise
    
    def get_summary_statistics(
        self,
        metric_name: str,
        metric_type: Optional[str] = None,
        component: Optional[str] = None,
        time_window_hours: int = 24
    ) -> Dict[str, float]:
        """Get summary statistics for a metric.
        
        Args:
            metric_name: Name of the metric
            metric_type: Filter by metric type (optional)
            component: Filter by component (optional)
            time_window_hours: Time window in hours (default: 24)
            
        Returns:
            Dict[str, float]: Summary statistics (min, max, avg, sum, count)
        """
        start_time = datetime.utcnow() - timedelta(hours=time_window_hours)
        
        query = """
        SELECT 
            MIN(metric_value) as min_value,
            MAX(metric_value) as max_value,
            AVG(metric_value) as avg_value,
            SUM(metric_value) as sum_value,
            COUNT(*) as count
        FROM platform_metrics
        WHERE metric_name = :metric_name
            AND timestamp >= :start_time
        """
        
        params = {
            "metric_name": metric_name,
            "start_time": start_time
        }
        
        if metric_type:
            query += " AND metric_type = :metric_type"
            params["metric_type"] = metric_type
        
        if component:
            query += " AND component = :component"
            params["component"] = component
        
        try:
            with self.engine.connect() as conn:
                result = conn.execute(text(query), params).fetchone()
            
            return {
                "min": float(result[0]) if result[0] is not None else 0.0,
                "max": float(result[1]) if result[1] is not None else 0.0,
                "avg": float(result[2]) if result[2] is not None else 0.0,
                "sum": float(result[3]) if result[3] is not None else 0.0,
                "count": int(result[4]) if result[4] is not None else 0
            }
        except SQLAlchemyError as e:
            self.logger.error(f"Failed to get summary statistics: {e}")
            raise
    
    def export_metrics_to_file(
        self,
        metric_type: Optional[str] = None,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None,
        output_format: str = "csv"
    ) -> str:
        """Export metrics to file for analysis.
        
        Args:
            metric_type: Filter by metric type (optional)
            start_time: Filter by start time (optional)
            end_time: Filter by end time (optional)
            output_format: Output format (csv or json)
            
        Returns:
            str: Path to exported file
        """
        df = self.get_metrics(
            metric_type=metric_type,
            start_time=start_time,
            end_time=end_time,
            limit=100000
        )
        
        timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
        filename = f"metrics_export_{timestamp}.{output_format}"
        file_path = self.metrics_dir / filename
        
        if output_format == "csv":
            df.to_csv(file_path, index=False)
        elif output_format == "json":
            df.to_json(file_path, orient="records", date_format="iso")
        else:
            raise ValueError(f"Unsupported output format: {output_format}")
        
        self.logger.info(f"Exported {len(df)} metrics to {file_path}")
        return str(file_path)
