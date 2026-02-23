#!/usr/bin/env python3
"""
Airflow Pipeline Monitoring Script

This script monitors the status of Airflow DAGs and provides a dashboard view
of pipeline execution status.
"""

import os
import sys
from datetime import datetime, timedelta
from typing import Dict, List
import pandas as pd

# Add src directory to Python path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.storage.data_warehouse import DataWarehouse


def get_pipeline_status(warehouse: DataWarehouse) -> Dict:
    """
    Get current status of all pipelines
    
    Returns:
        Dictionary containing pipeline status information
    """
    status = {
        'timestamp': datetime.now().isoformat(),
        'etl_pipeline': {},
        'feature_engineering': {},
        'ml_pipeline': {},
        'recent_executions': []
    }
    
    # Query ETL execution log
    query = """
        SELECT 
            pipeline_name,
            execution_id,
            start_time,
            end_time,
            status,
            records_processed,
            records_rejected
        FROM etl_execution_log
        WHERE start_time >= NOW() - INTERVAL '7 days'
        ORDER BY start_time DESC
        LIMIT 50
    """
    
    try:
        executions_df = pd.read_sql(query, warehouse.engine)
        
        if len(executions_df) > 0:
            # Get latest execution for each pipeline
            for pipeline in ['etl_pipeline', 'feature_engineering', 'ml_pipeline']:
                pipeline_executions = executions_df[executions_df['pipeline_name'] == pipeline]
                
                if len(pipeline_executions) > 0:
                    latest = pipeline_executions.iloc[0]
                    status[pipeline] = {
                        'execution_id': latest['execution_id'],
                        'start_time': str(latest['start_time']),
                        'end_time': str(latest['end_time']) if pd.notna(latest['end_time']) else None,
                        'status': latest['status'],
                        'records_processed': int(latest['records_processed']) if pd.notna(latest['records_processed']) else 0,
                        'records_rejected': int(latest['records_rejected']) if pd.notna(latest['records_rejected']) else 0
                    }
            
            # Add recent executions
            status['recent_executions'] = executions_df.head(10).to_dict('records')
    
    except Exception as e:
        print(f"Warning: Could not query execution log: {e}")
    
    return status


def get_data_quality_metrics(warehouse: DataWarehouse) -> Dict:
    """
    Get data quality metrics
    
    Returns:
        Dictionary containing data quality metrics
    """
    metrics = {
        'total_violations': 0,
        'violations_by_severity': {},
        'violations_by_rule': {},
        'recent_violations': []
    }
    
    query = """
        SELECT 
            rule_name,
            severity,
            COUNT(*) as violation_count
        FROM data_quality_violations
        WHERE created_at >= NOW() - INTERVAL '7 days'
        GROUP BY rule_name, severity
        ORDER BY violation_count DESC
    """
    
    try:
        violations_df = pd.read_sql(query, warehouse.engine)
        
        if len(violations_df) > 0:
            metrics['total_violations'] = int(violations_df['violation_count'].sum())
            metrics['violations_by_severity'] = violations_df.groupby('severity')['violation_count'].sum().to_dict()
            metrics['violations_by_rule'] = violations_df.groupby('rule_name')['violation_count'].sum().to_dict()
    
    except Exception as e:
        print(f"Warning: Could not query data quality violations: {e}")
    
    return metrics


def get_model_performance(warehouse: DataWarehouse) -> Dict:
    """
    Get model performance metrics
    
    Returns:
        Dictionary containing model performance metrics
    """
    performance = {
        'models': {}
    }
    
    query = """
        SELECT 
            model_name,
            model_version,
            evaluation_date,
            accuracy,
            precision_score,
            recall,
            f1_score
        FROM model_performance_log
        WHERE evaluation_date >= CURRENT_DATE - INTERVAL '30 days'
        ORDER BY evaluation_date DESC
    """
    
    try:
        perf_df = pd.read_sql(query, warehouse.engine)
        
        if len(perf_df) > 0:
            for model_name in perf_df['model_name'].unique():
                model_data = perf_df[perf_df['model_name'] == model_name]
                latest = model_data.iloc[0]
                
                performance['models'][model_name] = {
                    'version': latest['model_version'],
                    'evaluation_date': str(latest['evaluation_date']),
                    'accuracy': float(latest['accuracy']) if pd.notna(latest['accuracy']) else None,
                    'precision': float(latest['precision_score']) if pd.notna(latest['precision_score']) else None,
                    'recall': float(latest['recall']) if pd.notna(latest['recall']) else None,
                    'f1_score': float(latest['f1_score']) if pd.notna(latest['f1_score']) else None
                }
    
    except Exception as e:
        print(f"Warning: Could not query model performance: {e}")
    
    return performance


def print_dashboard(status: Dict, quality: Dict, performance: Dict):
    """
    Print a formatted dashboard to console
    
    Args:
        status: Pipeline status dictionary
        quality: Data quality metrics dictionary
        performance: Model performance dictionary
    """
    print("\n" + "=" * 80)
    print("BANKING TRANSACTION MONITORING PLATFORM - PIPELINE DASHBOARD")
    print("=" * 80)
    print(f"Generated: {status['timestamp']}")
    print("=" * 80)
    
    # Pipeline Status
    print("\n📊 PIPELINE STATUS")
    print("-" * 80)
    
    for pipeline_name in ['etl_pipeline', 'feature_engineering', 'ml_pipeline']:
        pipeline_data = status.get(pipeline_name, {})
        
        if pipeline_data:
            status_icon = "✓" if pipeline_data.get('status') == 'success' else "✗"
            print(f"\n{status_icon} {pipeline_name.upper().replace('_', ' ')}")
            print(f"  Status: {pipeline_data.get('status', 'unknown')}")
            print(f"  Last Run: {pipeline_data.get('start_time', 'N/A')}")
            print(f"  Records Processed: {pipeline_data.get('records_processed', 0):,}")
            print(f"  Records Rejected: {pipeline_data.get('records_rejected', 0):,}")
        else:
            print(f"\n⚠ {pipeline_name.upper().replace('_', ' ')}")
            print(f"  Status: No recent executions")
    
    # Data Quality
    print("\n\n🔍 DATA QUALITY METRICS")
    print("-" * 80)
    print(f"Total Violations (Last 7 Days): {quality['total_violations']:,}")
    
    if quality['violations_by_severity']:
        print("\nBy Severity:")
        for severity, count in quality['violations_by_severity'].items():
            print(f"  {severity}: {count:,}")
    
    if quality['violations_by_rule']:
        print("\nTop Violations by Rule:")
        sorted_rules = sorted(quality['violations_by_rule'].items(), key=lambda x: x[1], reverse=True)
        for rule, count in sorted_rules[:5]:
            print(f"  {rule}: {count:,}")
    
    # Model Performance
    print("\n\n🤖 MODEL PERFORMANCE")
    print("-" * 80)
    
    if performance['models']:
        for model_name, metrics in performance['models'].items():
            print(f"\n{model_name.upper().replace('_', ' ')}")
            print(f"  Version: {metrics.get('version', 'N/A')}")
            print(f"  Last Evaluation: {metrics.get('evaluation_date', 'N/A')}")
            
            if metrics.get('accuracy') is not None:
                print(f"  Accuracy: {metrics['accuracy']:.4f}")
            if metrics.get('precision') is not None:
                print(f"  Precision: {metrics['precision']:.4f}")
            if metrics.get('recall') is not None:
                print(f"  Recall: {metrics['recall']:.4f}")
            if metrics.get('f1_score') is not None:
                print(f"  F1 Score: {metrics['f1_score']:.4f}")
    else:
        print("No model performance data available")
    
    print("\n" + "=" * 80)


def main():
    """Main monitoring function"""
    # Initialize warehouse connection
    db_url = f"postgresql://{os.getenv('POSTGRES_USER', 'banking_user')}:" \
             f"{os.getenv('POSTGRES_PASSWORD', 'banking_pass')}@" \
             f"{os.getenv('POSTGRES_HOST', 'localhost')}:" \
             f"{os.getenv('POSTGRES_PORT', '5432')}/" \
             f"{os.getenv('POSTGRES_DB', 'banking_dw')}"
    
    try:
        warehouse = DataWarehouse(db_url)
        
        # Get metrics
        status = get_pipeline_status(warehouse)
        quality = get_data_quality_metrics(warehouse)
        performance = get_model_performance(warehouse)
        
        # Print dashboard
        print_dashboard(status, quality, performance)
        
    except Exception as e:
        print(f"Error: Could not connect to database: {e}")
        sys.exit(1)


if __name__ == '__main__':
    main()
