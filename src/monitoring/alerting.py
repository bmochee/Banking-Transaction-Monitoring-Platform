"""Alerting System - Platform alerting for critical events.

This module provides alerting capabilities for:
- Critical data quality violations
- Pipeline failures
- Model performance degradation
- Security events

Requirements: 12.5
"""

import json
import smtplib
from datetime import datetime, timedelta
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional
import pandas as pd
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError

from ..utils.logger import get_component_logger


class AlertSeverity(Enum):
    """Alert severity levels."""
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"


class AlertType(Enum):
    """Alert type categories."""
    DATA_QUALITY_VIOLATION = "data_quality_violation"
    PIPELINE_FAILURE = "pipeline_failure"
    MODEL_DEGRADATION = "model_degradation"
    SECURITY_EVENT = "security_event"
    SYSTEM_ERROR = "system_error"


class AlertRule:
    """Defines an alert rule with conditions and thresholds.
    
    Attributes:
        rule_id: Unique identifier for the rule
        rule_name: Human-readable name
        alert_type: Type of alert
        severity: Alert severity level
        condition: Condition to evaluate (e.g., "metric > threshold")
        threshold: Threshold value
        time_window_minutes: Time window for evaluation
        enabled: Whether the rule is active
    """
    
    def __init__(
        self,
        rule_id: str,
        rule_name: str,
        alert_type: AlertType,
        severity: AlertSeverity,
        condition: str,
        threshold: float,
        time_window_minutes: int = 60,
        enabled: bool = True
    ):
        """Initialize alert rule.
        
        Args:
            rule_id: Unique identifier for the rule
            rule_name: Human-readable name
            alert_type: Type of alert
            severity: Alert severity level
            condition: Condition to evaluate
            threshold: Threshold value
            time_window_minutes: Time window for evaluation (default: 60)
            enabled: Whether the rule is active (default: True)
        """
        self.rule_id = rule_id
        self.rule_name = rule_name
        self.alert_type = alert_type
        self.severity = severity
        self.condition = condition
        self.threshold = threshold
        self.time_window_minutes = time_window_minutes
        self.enabled = enabled


class Alert:
    """Represents an alert instance.
    
    Attributes:
        alert_id: Unique identifier
        rule_id: ID of the rule that triggered the alert
        alert_type: Type of alert
        severity: Alert severity level
        title: Alert title
        message: Detailed alert message
        timestamp: When the alert was triggered
        metadata: Additional context
        resolved: Whether the alert has been resolved
    """
    
    def __init__(
        self,
        rule_id: str,
        alert_type: AlertType,
        severity: AlertSeverity,
        title: str,
        message: str,
        metadata: Optional[Dict[str, Any]] = None,
        alert_id: Optional[int] = None,
        timestamp: Optional[datetime] = None,
        resolved: bool = False
    ):
        """Initialize alert.
        
        Args:
            rule_id: ID of the rule that triggered the alert
            alert_type: Type of alert
            severity: Alert severity level
            title: Alert title
            message: Detailed alert message
            metadata: Additional context (optional)
            alert_id: Unique identifier (optional, auto-generated)
            timestamp: When the alert was triggered (default: now)
            resolved: Whether the alert has been resolved (default: False)
        """
        self.alert_id = alert_id
        self.rule_id = rule_id
        self.alert_type = alert_type
        self.severity = severity
        self.title = title
        self.message = message
        self.timestamp = timestamp or datetime.utcnow()
        self.metadata = metadata or {}
        self.resolved = resolved


class AlertingSystem:
    """Manages alert rules, evaluation, and notifications.
    
    The AlertingSystem provides centralized alerting for all platform
    components, with configurable rules, email notifications, and
    alert history tracking.
    
    Attributes:
        engine: SQLAlchemy database engine
        rules: Dictionary of alert rules by rule_id
        logger: Logger instance
        smtp_config: SMTP configuration for email notifications
    """
    
    def __init__(
        self,
        connection_string: str,
        smtp_config: Optional[Dict[str, Any]] = None
    ):
        """Initialize AlertingSystem.
        
        Args:
            connection_string: Database connection string
            smtp_config: SMTP configuration for email notifications (optional)
                Format: {
                    "host": "smtp.example.com",
                    "port": 587,
                    "username": "user@example.com",
                    "password": "password",
                    "from_address": "alerts@example.com",
                    "to_addresses": ["admin@example.com"]
                }
        """
        self.engine = create_engine(connection_string)
        self.rules: Dict[str, AlertRule] = {}
        self.logger = get_component_logger("alerting")
        self.smtp_config = smtp_config
        
        # Create alert tables
        self._create_alert_tables()
        
        # Load default rules
        self._load_default_rules()
    
    def _create_alert_tables(self):
        """Create alert tables in the database."""
        create_table_sql = """
        CREATE TABLE IF NOT EXISTS alert_history (
            alert_id BIGSERIAL PRIMARY KEY,
            rule_id VARCHAR(100) NOT NULL,
            alert_type VARCHAR(50) NOT NULL,
            severity VARCHAR(20) NOT NULL,
            title VARCHAR(200) NOT NULL,
            message TEXT NOT NULL,
            timestamp TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
            resolved BOOLEAN NOT NULL DEFAULT FALSE,
            resolved_at TIMESTAMP,
            resolved_by VARCHAR(100),
            metadata JSONB,
            created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        
        CREATE INDEX IF NOT EXISTS idx_alert_history_type 
            ON alert_history(alert_type);
        CREATE INDEX IF NOT EXISTS idx_alert_history_severity 
            ON alert_history(severity);
        CREATE INDEX IF NOT EXISTS idx_alert_history_timestamp 
            ON alert_history(timestamp);
        CREATE INDEX IF NOT EXISTS idx_alert_history_resolved 
            ON alert_history(resolved);
        """
        
        try:
            with self.engine.connect() as conn:
                conn.execute(text(create_table_sql))
                conn.commit()
            self.logger.info("Alert tables created successfully")
        except SQLAlchemyError as e:
            self.logger.error(f"Failed to create alert tables: {e}")
            raise
    
    def _load_default_rules(self):
        """Load default alert rules."""
        # Critical data quality violations
        self.add_rule(AlertRule(
            rule_id="dq_critical_violations",
            rule_name="Critical Data Quality Violations",
            alert_type=AlertType.DATA_QUALITY_VIOLATION,
            severity=AlertSeverity.CRITICAL,
            condition="critical_violations > threshold",
            threshold=0,
            time_window_minutes=60
        ))
        
        # High rejection rate
        self.add_rule(AlertRule(
            rule_id="etl_high_rejection_rate",
            rule_name="High ETL Rejection Rate",
            alert_type=AlertType.DATA_QUALITY_VIOLATION,
            severity=AlertSeverity.WARNING,
            condition="rejection_rate > threshold",
            threshold=10.0,  # 10%
            time_window_minutes=60
        ))
        
        # Pipeline failure
        self.add_rule(AlertRule(
            rule_id="pipeline_failure",
            rule_name="Pipeline Execution Failure",
            alert_type=AlertType.PIPELINE_FAILURE,
            severity=AlertSeverity.ERROR,
            condition="status == 'failed'",
            threshold=0,
            time_window_minutes=60
        ))
        
        # Model accuracy degradation
        self.add_rule(AlertRule(
            rule_id="model_accuracy_degradation",
            rule_name="Model Accuracy Degradation",
            alert_type=AlertType.MODEL_DEGRADATION,
            severity=AlertSeverity.WARNING,
            condition="accuracy < threshold",
            threshold=0.85,
            time_window_minutes=1440  # 24 hours
        ))
        
        # Unauthorized access attempts
        self.add_rule(AlertRule(
            rule_id="unauthorized_access",
            rule_name="Unauthorized Access Attempt",
            alert_type=AlertType.SECURITY_EVENT,
            severity=AlertSeverity.CRITICAL,
            condition="unauthorized_access_count > threshold",
            threshold=0,
            time_window_minutes=60
        ))
    
    def add_rule(self, rule: AlertRule):
        """Add or update an alert rule.
        
        Args:
            rule: AlertRule instance
        """
        self.rules[rule.rule_id] = rule
        self.logger.info(f"Added alert rule: {rule.rule_name} ({rule.rule_id})")
    
    def remove_rule(self, rule_id: str):
        """Remove an alert rule.
        
        Args:
            rule_id: ID of the rule to remove
        """
        if rule_id in self.rules:
            del self.rules[rule_id]
            self.logger.info(f"Removed alert rule: {rule_id}")
    
    def enable_rule(self, rule_id: str):
        """Enable an alert rule.
        
        Args:
            rule_id: ID of the rule to enable
        """
        if rule_id in self.rules:
            self.rules[rule_id].enabled = True
            self.logger.info(f"Enabled alert rule: {rule_id}")
    
    def disable_rule(self, rule_id: str):
        """Disable an alert rule.
        
        Args:
            rule_id: ID of the rule to disable
        """
        if rule_id in self.rules:
            self.rules[rule_id].enabled = False
            self.logger.info(f"Disabled alert rule: {rule_id}")
    
    def trigger_alert(
        self,
        rule_id: str,
        title: str,
        message: str,
        metadata: Optional[Dict[str, Any]] = None,
        send_notification: bool = True
    ) -> int:
        """Trigger an alert.
        
        Args:
            rule_id: ID of the rule that triggered the alert
            title: Alert title
            message: Detailed alert message
            metadata: Additional context (optional)
            send_notification: Whether to send email notification (default: True)
            
        Returns:
            int: Alert ID
        """
        if rule_id not in self.rules:
            raise ValueError(f"Unknown rule ID: {rule_id}")
        
        rule = self.rules[rule_id]
        
        alert = Alert(
            rule_id=rule_id,
            alert_type=rule.alert_type,
            severity=rule.severity,
            title=title,
            message=message,
            metadata=metadata
        )
        
        # Store alert in database
        alert_id = self._store_alert(alert)
        alert.alert_id = alert_id
        
        # Send notification if configured
        if send_notification and self.smtp_config:
            try:
                self._send_email_notification(alert)
            except Exception as e:
                self.logger.error(f"Failed to send email notification: {e}")
        
        self.logger.warning(
            f"Alert triggered: {title}",
            extra={"alert_id": alert_id, "severity": rule.severity.value}
        )
        
        return alert_id
    
    def _store_alert(self, alert: Alert) -> int:
        """Store alert in database.
        
        Args:
            alert: Alert instance
            
        Returns:
            int: Alert ID
        """
        insert_sql = """
        INSERT INTO alert_history 
            (rule_id, alert_type, severity, title, message, timestamp, metadata)
        VALUES 
            (:rule_id, :alert_type, :severity, :title, :message, :timestamp, :metadata)
        RETURNING alert_id
        """
        
        try:
            with self.engine.connect() as conn:
                result = conn.execute(
                    text(insert_sql),
                    {
                        "rule_id": alert.rule_id,
                        "alert_type": alert.alert_type.value,
                        "severity": alert.severity.value,
                        "title": alert.title,
                        "message": alert.message,
                        "timestamp": alert.timestamp,
                        "metadata": json.dumps(alert.metadata) if alert.metadata else None
                    }
                )
                conn.commit()
                return result.fetchone()[0]
        except SQLAlchemyError as e:
            self.logger.error(f"Failed to store alert: {e}")
            raise
    
    def _send_email_notification(self, alert: Alert):
        """Send email notification for alert.
        
        Args:
            alert: Alert instance
        """
        if not self.smtp_config:
            return
        
        # Create email message
        msg = MIMEMultipart()
        msg['From'] = self.smtp_config['from_address']
        msg['To'] = ', '.join(self.smtp_config['to_addresses'])
        msg['Subject'] = f"[{alert.severity.value.upper()}] {alert.title}"
        
        # Email body
        body = f"""
Banking Transaction Monitoring Platform Alert

Severity: {alert.severity.value.upper()}
Type: {alert.alert_type.value}
Time: {alert.timestamp.isoformat()}

{alert.message}

Alert ID: {alert.alert_id}
Rule ID: {alert.rule_id}

---
This is an automated alert from the Banking Transaction Monitoring Platform.
        """
        
        msg.attach(MIMEText(body, 'plain'))
        
        # Send email
        try:
            with smtplib.SMTP(self.smtp_config['host'], self.smtp_config['port']) as server:
                server.starttls()
                server.login(self.smtp_config['username'], self.smtp_config['password'])
                server.send_message(msg)
            
            self.logger.info(f"Email notification sent for alert {alert.alert_id}")
        except Exception as e:
            self.logger.error(f"Failed to send email: {e}")
            raise
    
    def check_critical_violations(self, execution_id: str, critical_count: int):
        """Check for critical data quality violations.
        
        Args:
            execution_id: ETL execution identifier
            critical_count: Number of critical violations
        """
        rule = self.rules.get("dq_critical_violations")
        if rule and rule.enabled and critical_count > rule.threshold:
            self.trigger_alert(
                rule_id="dq_critical_violations",
                title=f"Critical Data Quality Violations Detected",
                message=f"Execution {execution_id} has {critical_count} critical violations. "
                       f"Pipeline processing may have been halted.",
                metadata={
                    "execution_id": execution_id,
                    "critical_count": critical_count
                }
            )
    
    def check_rejection_rate(self, execution_id: str, rejection_rate: float):
        """Check for high rejection rate.
        
        Args:
            execution_id: ETL execution identifier
            rejection_rate: Rejection rate percentage
        """
        rule = self.rules.get("etl_high_rejection_rate")
        if rule and rule.enabled and rejection_rate > rule.threshold:
            self.trigger_alert(
                rule_id="etl_high_rejection_rate",
                title=f"High ETL Rejection Rate",
                message=f"Execution {execution_id} has rejection rate of {rejection_rate:.2f}%, "
                       f"exceeding threshold of {rule.threshold}%.",
                metadata={
                    "execution_id": execution_id,
                    "rejection_rate": rejection_rate,
                    "threshold": rule.threshold
                }
            )
    
    def check_pipeline_failure(self, execution_id: str, pipeline_name: str, error_message: str):
        """Check for pipeline failure.
        
        Args:
            execution_id: ETL execution identifier
            pipeline_name: Name of the pipeline
            error_message: Error message
        """
        rule = self.rules.get("pipeline_failure")
        if rule and rule.enabled:
            self.trigger_alert(
                rule_id="pipeline_failure",
                title=f"Pipeline Execution Failed: {pipeline_name}",
                message=f"Pipeline {pipeline_name} (execution {execution_id}) failed with error: {error_message}",
                metadata={
                    "execution_id": execution_id,
                    "pipeline_name": pipeline_name,
                    "error_message": error_message
                }
            )
    
    def check_model_degradation(self, model_name: str, model_version: str, accuracy: float):
        """Check for model accuracy degradation.
        
        Args:
            model_name: Name of the model
            model_version: Version of the model
            accuracy: Current accuracy
        """
        rule = self.rules.get("model_accuracy_degradation")
        if rule and rule.enabled and accuracy < rule.threshold:
            self.trigger_alert(
                rule_id="model_accuracy_degradation",
                title=f"Model Accuracy Degradation: {model_name}",
                message=f"Model {model_name} v{model_version} accuracy ({accuracy:.4f}) "
                       f"is below threshold ({rule.threshold:.4f}). Model may need retraining.",
                metadata={
                    "model_name": model_name,
                    "model_version": model_version,
                    "accuracy": accuracy,
                    "threshold": rule.threshold
                }
            )
    
    def check_unauthorized_access(self, user_id: str, resource: str, details: str):
        """Check for unauthorized access attempts.
        
        Args:
            user_id: User identifier
            resource: Resource being accessed
            details: Additional details
        """
        rule = self.rules.get("unauthorized_access")
        if rule and rule.enabled:
            self.trigger_alert(
                rule_id="unauthorized_access",
                title=f"Unauthorized Access Attempt",
                message=f"User {user_id} attempted unauthorized access to {resource}. {details}",
                metadata={
                    "user_id": user_id,
                    "resource": resource,
                    "details": details
                }
            )
    
    def resolve_alert(self, alert_id: int, resolved_by: str):
        """Mark an alert as resolved.
        
        Args:
            alert_id: Alert ID
            resolved_by: User who resolved the alert
        """
        update_sql = """
        UPDATE alert_history
        SET resolved = TRUE,
            resolved_at = :resolved_at,
            resolved_by = :resolved_by
        WHERE alert_id = :alert_id
        """
        
        try:
            with self.engine.connect() as conn:
                conn.execute(
                    text(update_sql),
                    {
                        "alert_id": alert_id,
                        "resolved_at": datetime.utcnow(),
                        "resolved_by": resolved_by
                    }
                )
                conn.commit()
            
            self.logger.info(f"Alert {alert_id} resolved by {resolved_by}")
        except SQLAlchemyError as e:
            self.logger.error(f"Failed to resolve alert: {e}")
            raise
    
    def get_active_alerts(
        self,
        alert_type: Optional[AlertType] = None,
        severity: Optional[AlertSeverity] = None,
        limit: int = 100
    ) -> pd.DataFrame:
        """Get active (unresolved) alerts.
        
        Args:
            alert_type: Filter by alert type (optional)
            severity: Filter by severity (optional)
            limit: Maximum number of alerts to return (default: 100)
            
        Returns:
            pd.DataFrame: Active alerts
        """
        query = "SELECT * FROM alert_history WHERE resolved = FALSE"
        params = {}
        
        if alert_type:
            query += " AND alert_type = :alert_type"
            params["alert_type"] = alert_type.value
        
        if severity:
            query += " AND severity = :severity"
            params["severity"] = severity.value
        
        query += " ORDER BY timestamp DESC LIMIT :limit"
        params["limit"] = limit
        
        try:
            with self.engine.connect() as conn:
                df = pd.read_sql(text(query), conn, params=params)
            return df
        except SQLAlchemyError as e:
            self.logger.error(f"Failed to get active alerts: {e}")
            raise
    
    def get_alert_history(
        self,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None,
        alert_type: Optional[AlertType] = None,
        severity: Optional[AlertSeverity] = None,
        limit: int = 1000
    ) -> pd.DataFrame:
        """Get alert history.
        
        Args:
            start_time: Filter by start time (optional)
            end_time: Filter by end time (optional)
            alert_type: Filter by alert type (optional)
            severity: Filter by severity (optional)
            limit: Maximum number of alerts to return (default: 1000)
            
        Returns:
            pd.DataFrame: Alert history
        """
        query = "SELECT * FROM alert_history WHERE 1=1"
        params = {}
        
        if start_time:
            query += " AND timestamp >= :start_time"
            params["start_time"] = start_time
        
        if end_time:
            query += " AND timestamp <= :end_time"
            params["end_time"] = end_time
        
        if alert_type:
            query += " AND alert_type = :alert_type"
            params["alert_type"] = alert_type.value
        
        if severity:
            query += " AND severity = :severity"
            params["severity"] = severity.value
        
        query += " ORDER BY timestamp DESC LIMIT :limit"
        params["limit"] = limit
        
        try:
            with self.engine.connect() as conn:
                df = pd.read_sql(text(query), conn, params=params)
            return df
        except SQLAlchemyError as e:
            self.logger.error(f"Failed to get alert history: {e}")
            raise
    
    def get_alert_summary(self, time_window_hours: int = 24) -> Dict[str, Any]:
        """Get summary of alerts in time window.
        
        Args:
            time_window_hours: Time window in hours (default: 24)
            
        Returns:
            Dict[str, Any]: Alert summary
        """
        start_time = datetime.utcnow() - timedelta(hours=time_window_hours)
        
        query = """
        SELECT 
            COUNT(*) as total_alerts,
            SUM(CASE WHEN resolved THEN 1 ELSE 0 END) as resolved_alerts,
            SUM(CASE WHEN NOT resolved THEN 1 ELSE 0 END) as active_alerts,
            COUNT(DISTINCT alert_type) as alert_types,
            MAX(timestamp) as latest_alert
        FROM alert_history
        WHERE timestamp >= :start_time
        """
        
        try:
            with self.engine.connect() as conn:
                result = conn.execute(text(query), {"start_time": start_time}).fetchone()
            
            return {
                "time_window_hours": time_window_hours,
                "total_alerts": int(result[0]) if result[0] else 0,
                "resolved_alerts": int(result[1]) if result[1] else 0,
                "active_alerts": int(result[2]) if result[2] else 0,
                "alert_types": int(result[3]) if result[3] else 0,
                "latest_alert": result[4].isoformat() if result[4] else None
            }
        except SQLAlchemyError as e:
            self.logger.error(f"Failed to get alert summary: {e}")
            raise
