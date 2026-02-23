"""
Airflow Callback Functions for Custom Alerting

This module provides custom callback functions for Airflow tasks to handle
failures, retries, and success events with custom alerting logic.
"""

import os
import sys
from datetime import datetime
from typing import Dict, Any

# Add src directory to Python path
sys.path.insert(0, '/opt/airflow')


def task_failure_alert(context: Dict[str, Any]):
    """
    Custom alert function for task failures
    
    This function is called when a task fails after exhausting all retries.
    It logs the failure and can send custom alerts.
    
    Args:
        context: Airflow context dictionary containing task instance info
    """
    from src.quality.critical_violation_handler import CriticalViolationHandler
    
    task_instance = context.get('task_instance')
    dag_id = context.get('dag').dag_id
    task_id = context.get('task').task_id
    execution_date = context.get('execution_date')
    exception = context.get('exception')
    
    print("=" * 60)
    print("TASK FAILURE ALERT")
    print("=" * 60)
    print(f"DAG: {dag_id}")
    print(f"Task: {task_id}")
    print(f"Execution Date: {execution_date}")
    print(f"Exception: {exception}")
    print("=" * 60)
    
    # Log to critical violation handler
    try:
        handler = CriticalViolationHandler()
        handler.handle_critical_violation(
            violation_type='airflow_task_failure',
            details={
                'dag_id': dag_id,
                'task_id': task_id,
                'execution_date': str(execution_date),
                'exception': str(exception)
            },
            execution_id=f"{dag_id}_{execution_date.strftime('%Y%m%d_%H%M%S')}"
        )
    except Exception as e:
        print(f"Warning: Could not log to critical violation handler: {e}")
    
    # Send email alert (handled by Airflow's email configuration)
    # Additional custom alerting logic can be added here
    # For example: Slack notifications, PagerDuty, etc.


def task_retry_alert(context: Dict[str, Any]):
    """
    Custom alert function for task retries
    
    This function is called when a task fails and will be retried.
    
    Args:
        context: Airflow context dictionary containing task instance info
    """
    task_instance = context.get('task_instance')
    dag_id = context.get('dag').dag_id
    task_id = context.get('task').task_id
    execution_date = context.get('execution_date')
    exception = context.get('exception')
    try_number = task_instance.try_number
    max_tries = task_instance.max_tries
    
    print("=" * 60)
    print("TASK RETRY ALERT")
    print("=" * 60)
    print(f"DAG: {dag_id}")
    print(f"Task: {task_id}")
    print(f"Execution Date: {execution_date}")
    print(f"Retry: {try_number}/{max_tries}")
    print(f"Exception: {exception}")
    print("=" * 60)


def task_success_callback(context: Dict[str, Any]):
    """
    Custom callback for task success
    
    This function is called when a task completes successfully.
    Can be used for custom logging or notifications.
    
    Args:
        context: Airflow context dictionary containing task instance info
    """
    task_instance = context.get('task_instance')
    dag_id = context.get('dag').dag_id
    task_id = context.get('task').task_id
    execution_date = context.get('execution_date')
    
    # Log success (optional - can be verbose)
    # print(f"✓ Task {dag_id}.{task_id} completed successfully at {execution_date}")
    pass


def dag_failure_alert(context: Dict[str, Any]):
    """
    Custom alert function for DAG failures
    
    This function is called when an entire DAG run fails.
    
    Args:
        context: Airflow context dictionary containing DAG info
    """
    dag_id = context.get('dag').dag_id
    execution_date = context.get('execution_date')
    
    print("=" * 60)
    print("DAG FAILURE ALERT")
    print("=" * 60)
    print(f"DAG: {dag_id}")
    print(f"Execution Date: {execution_date}")
    print("=" * 60)
    
    # Log critical failure
    try:
        from src.quality.critical_violation_handler import CriticalViolationHandler
        handler = CriticalViolationHandler()
        handler.handle_critical_violation(
            violation_type='airflow_dag_failure',
            details={
                'dag_id': dag_id,
                'execution_date': str(execution_date)
            },
            execution_id=f"{dag_id}_{execution_date.strftime('%Y%m%d_%H%M%S')}"
        )
    except Exception as e:
        print(f"Warning: Could not log DAG failure: {e}")


def data_quality_violation_alert(execution_id: str, violation_count: int, threshold: float):
    """
    Custom alert for data quality violations
    
    This function sends alerts when data quality violations exceed thresholds.
    
    Args:
        execution_id: ETL execution identifier
        violation_count: Number of violations detected
        threshold: Violation threshold percentage
    """
    print("=" * 60)
    print("DATA QUALITY VIOLATION ALERT")
    print("=" * 60)
    print(f"Execution ID: {execution_id}")
    print(f"Violations: {violation_count}")
    print(f"Threshold: {threshold}%")
    print("=" * 60)
    
    # Log critical violation
    try:
        from src.quality.critical_violation_handler import CriticalViolationHandler
        handler = CriticalViolationHandler()
        handler.handle_critical_violation(
            violation_type='data_quality_threshold_exceeded',
            details={
                'violation_count': violation_count,
                'threshold': threshold
            },
            execution_id=execution_id
        )
    except Exception as e:
        print(f"Warning: Could not log data quality violation: {e}")


def model_drift_alert(model_name: str, model_version: str, drift_features: Dict[str, float]):
    """
    Custom alert for model drift detection
    
    This function sends alerts when significant model drift is detected.
    
    Args:
        model_name: Name of the model
        model_version: Version of the model
        drift_features: Dictionary of features with drift scores
    """
    print("=" * 60)
    print("MODEL DRIFT ALERT")
    print("=" * 60)
    print(f"Model: {model_name} (version: {model_version})")
    print(f"Drifted Features:")
    for feature, score in drift_features.items():
        print(f"  {feature}: {score:.4f}")
    print("=" * 60)
    
    # Log drift event
    try:
        from src.quality.critical_violation_handler import CriticalViolationHandler
        handler = CriticalViolationHandler()
        handler.handle_critical_violation(
            violation_type='model_drift_detected',
            details={
                'model_name': model_name,
                'model_version': model_version,
                'drift_features': drift_features
            },
            execution_id=f"drift_{model_name}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        )
    except Exception as e:
        print(f"Warning: Could not log model drift: {e}")
