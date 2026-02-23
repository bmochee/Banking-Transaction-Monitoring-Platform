#!/usr/bin/env python3
"""
DAG Trigger Utility

This script provides a convenient way to manually trigger Airflow DAGs with
custom parameters from the command line.
"""

import argparse
import json
import subprocess
import sys
from datetime import datetime, timedelta
from typing import Dict, Optional


def trigger_dag(dag_id: str, conf: Optional[Dict] = None) -> bool:
    """
    Trigger an Airflow DAG with optional configuration
    
    Args:
        dag_id: ID of the DAG to trigger
        conf: Optional configuration dictionary
    
    Returns:
        True if trigger was successful, False otherwise
    """
    cmd = ['docker', 'exec', 'airflow-scheduler', 'airflow', 'dags', 'trigger', dag_id]
    
    if conf:
        conf_json = json.dumps(conf)
        cmd.extend(['--conf', conf_json])
    
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, check=True)
        print(result.stdout)
        return True
    except subprocess.CalledProcessError as e:
        print(f"Error triggering DAG: {e.stderr}", file=sys.stderr)
        return False


def trigger_etl_pipeline(args):
    """Trigger ETL Pipeline DAG"""
    print("=" * 60)
    print("Triggering ETL Pipeline DAG")
    print("=" * 60)
    
    conf = {}
    
    if args.start_date:
        conf['start_date'] = args.start_date
    else:
        conf['start_date'] = (datetime.now() - timedelta(days=1)).strftime('%Y-%m-%d')
    
    if args.end_date:
        conf['end_date'] = args.end_date
    else:
        conf['end_date'] = datetime.now().strftime('%Y-%m-%d')
    
    if args.source:
        conf['source'] = args.source
    
    print(f"Configuration: {json.dumps(conf, indent=2)}")
    print()
    
    if trigger_dag('etl_pipeline_dag', conf):
        print("\n✓ ETL Pipeline DAG triggered successfully")
        print("Monitor at: http://localhost:8080/dags/etl_pipeline_dag/grid")
    else:
        print("\n✗ Failed to trigger ETL Pipeline DAG")
        sys.exit(1)


def trigger_feature_engineering(args):
    """Trigger Feature Engineering DAG"""
    print("=" * 60)
    print("Triggering Feature Engineering DAG")
    print("=" * 60)
    
    conf = {}
    
    if args.as_of_date:
        conf['as_of_date'] = args.as_of_date
    else:
        conf['as_of_date'] = (datetime.now() - timedelta(days=1)).strftime('%Y-%m-%d')
    
    if args.customer_ids:
        conf['customer_ids'] = args.customer_ids.split(',')
    
    if args.force_recalculate:
        conf['force_recalculate'] = True
    
    print(f"Configuration: {json.dumps(conf, indent=2)}")
    print()
    
    if trigger_dag('feature_engineering_dag', conf):
        print("\n✓ Feature Engineering DAG triggered successfully")
        print("Monitor at: http://localhost:8080/dags/feature_engineering_dag/grid")
    else:
        print("\n✗ Failed to trigger Feature Engineering DAG")
        sys.exit(1)


def trigger_ml_pipeline(args):
    """Trigger ML Pipeline DAG"""
    print("=" * 60)
    print("Triggering ML Pipeline DAG")
    print("=" * 60)
    
    conf = {}
    
    if args.mode:
        conf['mode'] = args.mode
    
    if args.model_types:
        conf['model_types'] = args.model_types.split(',')
    
    if args.force_training:
        conf['force_training'] = True
    
    print(f"Configuration: {json.dumps(conf, indent=2)}")
    print()
    
    if trigger_dag('ml_pipeline_dag', conf):
        print("\n✓ ML Pipeline DAG triggered successfully")
        print("Monitor at: http://localhost:8080/dags/ml_pipeline_dag/grid")
    else:
        print("\n✗ Failed to trigger ML Pipeline DAG")
        sys.exit(1)


def main():
    """Main function"""
    parser = argparse.ArgumentParser(
        description='Trigger Airflow DAGs manually with custom parameters',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Trigger ETL pipeline for yesterday
  python trigger_dag.py etl
  
  # Trigger ETL pipeline for specific date range
  python trigger_dag.py etl --start-date 2024-01-01 --end-date 2024-01-31
  
  # Trigger feature engineering for specific date
  python trigger_dag.py features --as-of-date 2024-01-15
  
  # Trigger ML training
  python trigger_dag.py ml --mode training
        """
    )
    
    subparsers = parser.add_subparsers(dest='command', help='DAG to trigger')
    
    # ETL Pipeline
    etl_parser = subparsers.add_parser('etl', help='Trigger ETL Pipeline DAG')
    etl_parser.add_argument('--start-date', help='Start date (YYYY-MM-DD)')
    etl_parser.add_argument('--end-date', help='End date (YYYY-MM-DD)')
    etl_parser.add_argument('--source', choices=['transactions', 'customers', 'accounts', 'loans', 'all'],
                           help='Data source to process')
    
    # Feature Engineering
    features_parser = subparsers.add_parser('features', help='Trigger Feature Engineering DAG')
    features_parser.add_argument('--as-of-date', help='As-of date for features (YYYY-MM-DD)')
    features_parser.add_argument('--customer-ids', help='Comma-separated customer IDs')
    features_parser.add_argument('--force-recalculate', action='store_true',
                                help='Force recalculation of existing features')
    
    # ML Pipeline
    ml_parser = subparsers.add_parser('ml', help='Trigger ML Pipeline DAG')
    ml_parser.add_argument('--mode', choices=['training', 'scoring'], default='scoring',
                          help='Execution mode (default: scoring)')
    ml_parser.add_argument('--model-types', help='Comma-separated model types')
    ml_parser.add_argument('--force-training', action='store_true',
                          help='Force training even if not scheduled')
    
    args = parser.parse_args()
    
    if not args.command:
        parser.print_help()
        sys.exit(1)
    
    # Route to appropriate handler
    if args.command == 'etl':
        trigger_etl_pipeline(args)
    elif args.command == 'features':
        trigger_feature_engineering(args)
    elif args.command == 'ml':
        trigger_ml_pipeline(args)


if __name__ == '__main__':
    main()
