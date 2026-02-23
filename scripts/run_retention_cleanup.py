#!/usr/bin/env python3
"""Data Retention Cleanup Script

This script executes data retention cleanup across all zones according to
configured retention policies. It can be run manually or scheduled via cron/Airflow.

Usage:
    python scripts/run_retention_cleanup.py [--config CONFIG_FILE] [--include-audit] [--dry-run]

Options:
    --config: Path to configuration file (default: config/config.yaml)
    --include-audit: Include audit trail cleanup (use with caution)
    --dry-run: Show what would be deleted without actually deleting
    --stats-only: Only show statistics, don't perform cleanup

Requirements: 13.7, 14.8
"""

import argparse
import os
import sys
from pathlib import Path
import yaml
import json
from datetime import datetime

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.security.retention_policy import RetentionPolicy


def load_config(config_path: str) -> dict:
    """Load configuration from YAML file."""
    with open(config_path, 'r') as f:
        config = yaml.safe_load(f)
    return config


def expand_env_vars(config: dict) -> dict:
    """Recursively expand environment variables in config."""
    if isinstance(config, dict):
        return {k: expand_env_vars(v) for k, v in config.items()}
    elif isinstance(config, list):
        return [expand_env_vars(item) for item in config]
    elif isinstance(config, str) and config.startswith('${') and config.endswith('}'):
        var_name = config[2:-1]
        return os.environ.get(var_name, config)
    else:
        return config


def format_bytes(bytes_value: int) -> str:
    """Format bytes as human-readable string."""
    for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
        if bytes_value < 1024.0:
            return f"{bytes_value:.2f} {unit}"
        bytes_value /= 1024.0
    return f"{bytes_value:.2f} PB"


def print_statistics(stats: dict):
    """Print zone statistics in a readable format."""
    print("\n" + "=" * 80)
    print("DATA RETENTION STATISTICS")
    print("=" * 80)
    
    for zone_name, zone_stats in stats.items():
        print(f"\n{zone_name.upper()} ZONE:")
        print("-" * 40)
        
        if zone_name in ['raw', 'cleaned']:
            if zone_stats.get('total_files', 0) == 0:
                print("  No files found")
            else:
                print(f"  Total Files: {zone_stats['total_files']}")
                print(f"  Total Size: {format_bytes(zone_stats['total_size_bytes'])} "
                      f"({zone_stats['total_size_mb']} MB)")
                print(f"  Oldest File: {zone_stats['oldest_file_date']}")
                print(f"  Newest File: {zone_stats['newest_file_date']}")
                print(f"  Retention Policy: {zone_stats['retention_days']} days")
                print(f"  Files Expired: {zone_stats['files_expired']}")
        
        elif zone_name == 'curated':
            if 'fact_transactions' in zone_stats:
                print("  Fact Transactions:")
                print(f"    Total Rows: {zone_stats['fact_transactions']['total_rows']}")
                print(f"    Oldest Record: {zone_stats['fact_transactions']['oldest_record']}")
                print(f"    Newest Record: {zone_stats['fact_transactions']['newest_record']}")
            
            if 'audit_trail' in zone_stats:
                print("  Audit Trail:")
                print(f"    Total Rows: {zone_stats['audit_trail']['total_rows']}")
                print(f"    Oldest Record: {zone_stats['audit_trail']['oldest_record']}")
                print(f"    Newest Record: {zone_stats['audit_trail']['newest_record']}")
                print(f"    Retention Policy: {zone_stats['audit_trail']['retention_days']} days "
                      f"({zone_stats['audit_trail']['retention_days'] / 365:.1f} years)")
            
            if 'retention_days' in zone_stats:
                print(f"  Retention Policy: {zone_stats['retention_days']} days")
    
    print("\n" + "=" * 80)


def print_cleanup_results(results: dict):
    """Print cleanup results in a readable format."""
    print("\n" + "=" * 80)
    print("DATA RETENTION CLEANUP RESULTS")
    print("=" * 80)
    
    # Raw Zone
    if 'raw' in results:
        files_deleted, bytes_freed = results['raw']
        print(f"\nRAW ZONE:")
        print(f"  Files Deleted: {files_deleted}")
        print(f"  Space Freed: {format_bytes(bytes_freed)}")
    
    # Cleaned Zone
    if 'cleaned' in results:
        files_deleted, bytes_freed = results['cleaned']
        print(f"\nCLEANED ZONE:")
        print(f"  Files Deleted: {files_deleted}")
        print(f"  Space Freed: {format_bytes(bytes_freed)}")
    
    # Curated Zone
    if 'curated' in results and results['curated']:
        print(f"\nCURATED ZONE:")
        for table_name, rows_deleted in results['curated'].items():
            print(f"  {table_name}: {rows_deleted} rows deleted")
    
    # Audit Trail
    if 'audit' in results and results['audit'] > 0:
        print(f"\nAUDIT TRAIL:")
        print(f"  Rows Deleted: {results['audit']}")
    
    print("\n" + "=" * 80)


def main():
    parser = argparse.ArgumentParser(
        description='Execute data retention cleanup across all zones'
    )
    parser.add_argument(
        '--config',
        default='config/config.yaml',
        help='Path to configuration file (default: config/config.yaml)'
    )
    parser.add_argument(
        '--include-audit',
        action='store_true',
        help='Include audit trail cleanup (use with caution)'
    )
    parser.add_argument(
        '--dry-run',
        action='store_true',
        help='Show what would be deleted without actually deleting'
    )
    parser.add_argument(
        '--stats-only',
        action='store_true',
        help='Only show statistics, do not perform cleanup'
    )
    
    args = parser.parse_args()
    
    # Load configuration
    print(f"Loading configuration from: {args.config}")
    config = load_config(args.config)
    config = expand_env_vars(config)
    
    # Get retention settings
    retention_config = config.get('security', {}).get('retention', {})
    
    raw_retention = retention_config.get('raw_zone_days', 90)
    cleaned_retention = retention_config.get('cleaned_zone_days', 60)
    curated_retention = retention_config.get('curated_zone_days', 365)
    audit_retention = retention_config.get('audit_trail_days', 2555)
    
    # Get database connection string
    db_config = config.get('database', {})
    db_connection_string = None
    if all(k in db_config for k in ['host', 'port', 'database', 'user', 'password']):
        db_connection_string = (
            f"postgresql://{db_config['user']}:{db_config['password']}"
            f"@{db_config['host']}:{db_config['port']}/{db_config['database']}"
        )
    
    # Get data paths
    data_paths = config.get('data_paths', {})
    raw_path = data_paths.get('raw', 'data/raw')
    cleaned_path = data_paths.get('cleaned', 'data/cleaned')
    
    # Initialize retention policy manager
    print("\nInitializing Retention Policy Manager...")
    print(f"  Raw Zone Retention: {raw_retention} days")
    print(f"  Cleaned Zone Retention: {cleaned_retention} days")
    print(f"  Curated Zone Retention: {curated_retention} days")
    print(f"  Audit Trail Retention: {audit_retention} days ({audit_retention/365:.1f} years)")
    
    retention_policy = RetentionPolicy(
        raw_retention_days=raw_retention,
        cleaned_retention_days=cleaned_retention,
        curated_retention_days=curated_retention,
        audit_retention_days=audit_retention,
        db_connection_string=db_connection_string
    )
    
    # Get and display statistics
    print("\nGathering zone statistics...")
    stats = retention_policy.get_zone_statistics(
        raw_path=raw_path,
        cleaned_path=cleaned_path
    )
    print_statistics(stats)
    
    # Exit if stats-only mode
    if args.stats_only:
        print("\nStats-only mode: exiting without cleanup")
        return 0
    
    # Dry run warning
    if args.dry_run:
        print("\n" + "!" * 80)
        print("DRY RUN MODE: No files or records will be deleted")
        print("!" * 80)
        return 0
    
    # Audit cleanup warning
    if args.include_audit:
        print("\n" + "!" * 80)
        print("WARNING: Audit trail cleanup is enabled!")
        print(f"This will delete audit records older than {audit_retention} days "
              f"({audit_retention/365:.1f} years)")
        print("!" * 80)
        response = input("\nAre you sure you want to proceed? (yes/no): ")
        if response.lower() != 'yes':
            print("Audit cleanup cancelled")
            args.include_audit = False
    
    # Execute cleanup
    print("\nExecuting data retention cleanup...")
    print(f"Timestamp: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    
    results = retention_policy.cleanup_all_zones(
        raw_path=raw_path,
        cleaned_path=cleaned_path,
        include_audit=args.include_audit
    )
    
    # Display results
    print_cleanup_results(results)
    
    # Save results to log file
    log_dir = Path('logs/retention')
    log_dir.mkdir(parents=True, exist_ok=True)
    
    log_file = log_dir / f"cleanup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    with open(log_file, 'w') as f:
        json.dump({
            'timestamp': datetime.now().isoformat(),
            'config': {
                'raw_retention_days': raw_retention,
                'cleaned_retention_days': cleaned_retention,
                'curated_retention_days': curated_retention,
                'audit_retention_days': audit_retention
            },
            'results': {
                'raw': {'files_deleted': results['raw'][0], 'bytes_freed': results['raw'][1]},
                'cleaned': {'files_deleted': results['cleaned'][0], 'bytes_freed': results['cleaned'][1]},
                'curated': results['curated'],
                'audit': results['audit']
            }
        }, f, indent=2)
    
    print(f"\nCleanup log saved to: {log_file}")
    print("\nData retention cleanup completed successfully!")
    
    return 0


if __name__ == '__main__':
    sys.exit(main())
