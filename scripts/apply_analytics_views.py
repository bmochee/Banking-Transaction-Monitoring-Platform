#!/usr/bin/env python3
"""Script to apply analytics views to the data warehouse.

This script creates the analytics views defined in 06_create_analytics_views.sql:
- vw_daily_transaction_volume: Daily transaction volume by channel
- vw_high_risk_customers: Customers with high risk ratings
- vw_abnormal_frequency: Customers with unusual transaction patterns

Requirements: 8.1, 8.2, 8.3, 8.5
"""

import os
import sys
from pathlib import Path
from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError

# Add src to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent / 'src'))


def get_connection_string() -> str:
    """Get database connection string from environment or use default.
    
    Returns:
        PostgreSQL connection string
    """
    return os.getenv(
        'DATABASE_URL',
        'postgresql://banking_user:banking_pass@localhost:5432/banking_dw'
    )


def apply_sql_file(engine, sql_file_path: Path) -> None:
    """Apply SQL file to database.
    
    Args:
        engine: SQLAlchemy engine
        sql_file_path: Path to SQL file
        
    Raises:
        FileNotFoundError: If SQL file doesn't exist
        SQLAlchemyError: If SQL execution fails
    """
    if not sql_file_path.exists():
        raise FileNotFoundError(f"SQL file not found: {sql_file_path}")
    
    print(f"Applying SQL file: {sql_file_path.name}")
    
    # Read SQL file
    with open(sql_file_path, 'r') as f:
        sql_content = f.read()
    
    # Split by semicolons to execute statements separately
    # This handles CREATE VIEW and CREATE INDEX statements properly
    statements = [stmt.strip() for stmt in sql_content.split(';') if stmt.strip()]
    
    with engine.connect() as conn:
        for i, statement in enumerate(statements, 1):
            # Skip comments and empty statements
            if not statement or statement.startswith('--'):
                continue
            
            try:
                conn.execute(text(statement))
                conn.commit()
                
                # Extract statement type for logging
                stmt_type = statement.split()[0].upper()
                if stmt_type in ['CREATE', 'DROP', 'ALTER']:
                    stmt_type = ' '.join(statement.split()[:3]).upper()
                
                print(f"  ✓ Executed statement {i}: {stmt_type}")
                
            except SQLAlchemyError as e:
                print(f"  ✗ Failed to execute statement {i}: {e}")
                raise


def verify_views_created(engine) -> None:
    """Verify that all analytics views were created successfully.
    
    Args:
        engine: SQLAlchemy engine
        
    Raises:
        AssertionError: If views are not found
    """
    expected_views = [
        'vw_daily_transaction_volume',
        'vw_high_risk_customers',
        'vw_abnormal_frequency'
    ]
    
    print("\nVerifying views...")
    
    with engine.connect() as conn:
        for view_name in expected_views:
            result = conn.execute(text("""
                SELECT COUNT(*) 
                FROM information_schema.views 
                WHERE table_schema = 'public' 
                  AND table_name = :view_name
            """), {"view_name": view_name})
            
            count = result.scalar()
            
            if count == 1:
                print(f"  ✓ View '{view_name}' exists")
            else:
                raise AssertionError(f"View '{view_name}' was not created")


def verify_indexes_created(engine) -> None:
    """Verify that supporting indexes were created successfully.
    
    Args:
        engine: SQLAlchemy engine
    """
    expected_indexes = [
        'idx_fact_trans_date_channel',
        'idx_dim_customer_risk_current',
        'idx_fact_trans_customer_date'
    ]
    
    print("\nVerifying indexes...")
    
    with engine.connect() as conn:
        for index_name in expected_indexes:
            result = conn.execute(text("""
                SELECT COUNT(*) 
                FROM pg_indexes 
                WHERE schemaname = 'public' 
                  AND indexname = :index_name
            """), {"index_name": index_name})
            
            count = result.scalar()
            
            if count == 1:
                print(f"  ✓ Index '{index_name}' exists")
            else:
                print(f"  ⚠ Index '{index_name}' may not exist (could be pre-existing)")


def main():
    """Main execution function."""
    print("=" * 70)
    print("Analytics Views Application Script")
    print("=" * 70)
    
    try:
        # Get connection string
        conn_string = get_connection_string()
        print(f"\nConnecting to database...")
        
        # Create engine
        engine = create_engine(conn_string)
        
        # Test connection
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        print("  ✓ Database connection successful")
        
        # Get SQL file path
        script_dir = Path(__file__).parent
        sql_file = script_dir.parent / 'config' / 'schema' / '06_create_analytics_views.sql'
        
        # Apply SQL file
        print(f"\nApplying analytics views from: {sql_file}")
        apply_sql_file(engine, sql_file)
        
        # Verify views were created
        verify_views_created(engine)
        
        # Verify indexes were created
        verify_indexes_created(engine)
        
        print("\n" + "=" * 70)
        print("✓ Analytics views applied successfully!")
        print("=" * 70)
        print("\nCreated views:")
        print("  - vw_daily_transaction_volume: Daily transaction volume by channel")
        print("  - vw_high_risk_customers: Customers with high risk ratings")
        print("  - vw_abnormal_frequency: Customers with unusual transaction patterns")
        print("\nYou can now query these views for analytics and reporting.")
        
        return 0
        
    except FileNotFoundError as e:
        print(f"\n✗ Error: {e}")
        return 1
        
    except SQLAlchemyError as e:
        print(f"\n✗ Database error: {e}")
        return 1
        
    except Exception as e:
        print(f"\n✗ Unexpected error: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == '__main__':
    sys.exit(main())

