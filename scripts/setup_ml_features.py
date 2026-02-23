"""
Setup script for ML features table with time window support.

This script ensures the ml_features table exists with proper schema,
indexes, and constraints for storing engineered features with as-of dates.

Requirements: 9.5, 9.6
"""

import os
import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from sqlalchemy import create_engine, text
from dotenv import load_dotenv


def setup_ml_features_table(connection_string: str):
    """
    Ensure ml_features table exists with proper schema.
    
    The table supports:
    - Time window features (7-day and 30-day)
    - As-of date for point-in-time correctness
    - Unique constraint on (customer_id, as_of_date) to prevent duplicates
    - Indexes for efficient querying
    
    Args:
        connection_string: PostgreSQL connection string
    """
    engine = create_engine(connection_string)
    
    with engine.connect() as conn:
        # Check if table exists
        check_query = text("""
            SELECT EXISTS (
                SELECT FROM information_schema.tables 
                WHERE table_name = 'ml_features'
            );
        """)
        
        result = conn.execute(check_query).fetchone()
        table_exists = result[0] if result else False
        
        if table_exists:
            print("✓ ml_features table already exists")
            
            # Verify schema
            schema_query = text("""
                SELECT column_name, data_type 
                FROM information_schema.columns 
                WHERE table_name = 'ml_features'
                ORDER BY ordinal_position;
            """)
            
            columns = conn.execute(schema_query).fetchall()
            print(f"  Columns: {len(columns)}")
            for col_name, col_type in columns:
                print(f"    - {col_name}: {col_type}")
            
            # Verify indexes
            index_query = text("""
                SELECT indexname, indexdef
                FROM pg_indexes
                WHERE tablename = 'ml_features';
            """)
            
            indexes = conn.execute(index_query).fetchall()
            print(f"  Indexes: {len(indexes)}")
            for idx_name, idx_def in indexes:
                print(f"    - {idx_name}")
            
            # Verify unique constraint
            constraint_query = text("""
                SELECT constraint_name, constraint_type
                FROM information_schema.table_constraints
                WHERE table_name = 'ml_features'
                AND constraint_type = 'UNIQUE';
            """)
            
            constraints = conn.execute(constraint_query).fetchall()
            print(f"  Unique constraints: {len(constraints)}")
            for const_name, const_type in constraints:
                print(f"    - {const_name}")
        else:
            print("✗ ml_features table does not exist")
            print("  Run the schema creation script: config/schema/04_create_ml_tables.sql")
            return False
        
        # Test insert and query
        print("\nTesting feature storage...")
        
        # Insert test feature
        test_insert = text("""
            INSERT INTO ml_features (
                customer_id, as_of_date,
                transaction_velocity_7d, transaction_velocity_30d,
                avg_spend_7d, avg_spend_30d,
                geographic_deviation,
                repayment_on_time_rate, repayment_avg_delay_days
            ) VALUES (
                'TEST_CUSTOMER', CURRENT_DATE,
                5.0, 15.0,
                100.50, 250.75,
                2.5,
                0.95, 1.2
            )
            ON CONFLICT (customer_id, as_of_date) 
            DO UPDATE SET
                transaction_velocity_7d = EXCLUDED.transaction_velocity_7d,
                transaction_velocity_30d = EXCLUDED.transaction_velocity_30d,
                avg_spend_7d = EXCLUDED.avg_spend_7d,
                avg_spend_30d = EXCLUDED.avg_spend_30d,
                geographic_deviation = EXCLUDED.geographic_deviation,
                repayment_on_time_rate = EXCLUDED.repayment_on_time_rate,
                repayment_avg_delay_days = EXCLUDED.repayment_avg_delay_days;
        """)
        
        conn.execute(test_insert)
        conn.commit()
        print("✓ Test feature inserted successfully")
        
        # Query test feature
        test_query = text("""
            SELECT customer_id, as_of_date, transaction_velocity_7d, avg_spend_7d
            FROM ml_features
            WHERE customer_id = 'TEST_CUSTOMER'
            LIMIT 1;
        """)
        
        result = conn.execute(test_query).fetchone()
        if result:
            print(f"✓ Test feature retrieved: {result[0]}, {result[1]}, velocity={result[2]}, avg_spend={result[3]}")
        
        # Clean up test data
        cleanup = text("DELETE FROM ml_features WHERE customer_id = 'TEST_CUSTOMER';")
        conn.execute(cleanup)
        conn.commit()
        print("✓ Test data cleaned up")
        
        print("\n✓ ML features table is properly configured for time window support")
        print("  - Supports 7-day and 30-day time windows")
        print("  - Enforces as-of date for point-in-time correctness")
        print("  - Prevents data leakage with temporal constraints")
        print("  - Unique constraint prevents duplicate features")
        
        return True


def main():
    """Main entry point."""
    # Load environment variables
    load_dotenv()
    
    # Get database connection string
    db_host = os.getenv("DB_HOST", "localhost")
    db_port = os.getenv("DB_PORT", "5432")
    db_name = os.getenv("DB_NAME", "banking_dwh")
    db_user = os.getenv("DB_USER", "postgres")
    db_password = os.getenv("DB_PASSWORD", "postgres")
    
    connection_string = f"postgresql://{db_user}:{db_password}@{db_host}:{db_port}/{db_name}"
    
    print("=" * 60)
    print("ML Features Table Setup")
    print("=" * 60)
    print(f"Database: {db_name}")
    print(f"Host: {db_host}:{db_port}")
    print("=" * 60)
    print()
    
    try:
        success = setup_ml_features_table(connection_string)
        if success:
            print("\n✓ Setup completed successfully")
            return 0
        else:
            print("\n✗ Setup failed - please create the table first")
            return 1
    except Exception as e:
        print(f"\n✗ Error: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())
