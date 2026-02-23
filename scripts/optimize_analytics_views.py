#!/usr/bin/env python3
"""Script to optimize analytics views with additional indexes.

This script creates additional strategic indexes to improve analytics view
performance and generates an optimization report.

Requirements: 8.5
"""

import os
import sys
import json
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.analytics.view_optimizer import ViewOptimizer
from dotenv import load_dotenv


def main():
    """Main function to optimize analytics views."""
    # Load environment variables
    load_dotenv()
    
    # Get database connection string
    db_host = os.getenv('DB_HOST', 'localhost')
    db_port = os.getenv('DB_PORT', '5432')
    db_name = os.getenv('DB_NAME', 'banking_dw')
    db_user = os.getenv('DB_USER', 'banking_user')
    db_password = os.getenv('DB_PASSWORD', 'banking_pass')
    
    connection_string = (
        f"postgresql://{db_user}:{db_password}@{db_host}:{db_port}/{db_name}"
    )
    
    print("=" * 80)
    print("Analytics View Optimization")
    print("=" * 80)
    print()
    
    try:
        # Initialize optimizer
        print("Connecting to database...")
        optimizer = ViewOptimizer(connection_string)
        print("✓ Connected successfully")
        print()
        
        # Create additional indexes
        print("Creating additional indexes for optimization...")
        print("-" * 80)
        index_results = optimizer.create_additional_indexes()
        
        if index_results['status'] == 'success':
            print(f"✓ Successfully created {len(index_results['indexes_created'])} indexes")
        elif index_results['status'] == 'partial':
            print(f"⚠ Partially successful: created {len(index_results['indexes_created'])} indexes")
            print(f"  Errors: {len(index_results['errors'])}")
        else:
            print("✗ Failed to create indexes")
        
        print()
        print("Indexes created:")
        for idx in index_results['indexes_created']:
            print(f"  • {idx['name']} on {idx['table']}")
            print(f"    {idx['description']}")
        
        if index_results['errors']:
            print()
            print("Errors encountered:")
            for error in index_results['errors']:
                print(f"  • {error}")
        
        print()
        print("-" * 80)
        
        # Generate optimization report
        print()
        print("Generating optimization report...")
        print("-" * 80)
        report = optimizer.generate_optimization_report()
        
        print()
        print("View Performance:")
        for view_perf in report['view_performance']:
            print(f"  • {view_perf['view_name']}")
            print(f"    Rows: {view_perf.get('row_count', 'N/A')}")
            print(f"    Query time: {view_perf.get('query_time_ms', 0):.2f}ms")
            if view_perf.get('recommendations'):
                for rec in view_perf['recommendations']:
                    print(f"    ⚠ {rec}")
        
        print()
        print("Table Statistics:")
        for table_stats in report['table_statistics']:
            print(f"  • {table_stats['table_name']}")
            print(f"    Rows (estimate): {table_stats.get('row_count_estimate', 'N/A')}")
            print(f"    Table size: {table_stats.get('table_size', 'N/A')}")
            print(f"    Index size: {table_stats.get('index_size', 'N/A')}")
            print(f"    Total size: {table_stats.get('total_size', 'N/A')}")
        
        print()
        print("Index Usage (Top 10):")
        for idx_usage in report['index_usage'][:10]:
            print(f"  • {idx_usage['index_name']} on {idx_usage['table_name']}")
            print(f"    Scans: {idx_usage['index_scans']}, Size: {idx_usage['size']}")
        
        if report['unused_indexes']:
            print()
            print("Unused Indexes (consider dropping):")
            for unused in report['unused_indexes'][:5]:
                print(f"  • {unused['index_name']} on {unused['table_name']}")
                print(f"    Scans: {unused['index_scans']}, Size: {unused['size']}")
        
        if report['recommendations']:
            print()
            print("Optimization Recommendations:")
            for rec in report['recommendations']:
                print(f"  • {rec}")
        
        # Save report to file
        report_file = Path(__file__).parent.parent / 'logs' / 'optimization_report.json'
        report_file.parent.mkdir(exist_ok=True)
        
        with open(report_file, 'w') as f:
            json.dump(report, f, indent=2)
        
        print()
        print(f"✓ Full report saved to: {report_file}")
        
        # Close connection
        optimizer.close()
        
        print()
        print("=" * 80)
        print("Optimization complete!")
        print("=" * 80)
        
    except Exception as e:
        print(f"✗ Error: {str(e)}")
        sys.exit(1)


if __name__ == '__main__':
    main()
