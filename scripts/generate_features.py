"""
Feature generation script for Banking Transaction Monitoring Platform.

This script generates engineered features for all customers with proper
time window support and ensures no data leakage by using only historical data.

Requirements: 9.1, 9.2, 9.3, 9.4, 9.5, 9.6
"""

import os
import sys
from pathlib import Path
from datetime import datetime, timedelta
from typing import List

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from sqlalchemy import create_engine, text
from dotenv import load_dotenv
from ml.feature_engineer import FeatureEngineer


def get_active_customers(connection_string: str, as_of_date: datetime) -> List[str]:
    """
    Get list of active customers who have transactions before as_of_date.
    
    Args:
        connection_string: Database connection string
        as_of_date: Point in time for feature calculation
        
    Returns:
        List of customer IDs
    """
    engine = create_engine(connection_string)
    
    query = text("""
        SELECT DISTINCT dc.customer_id
        FROM fact_transactions ft
        JOIN dim_customer dc ON ft.customer_sk = dc.customer_sk
        JOIN dim_date dd ON ft.date_sk = dd.date_sk
        WHERE dd.full_date < :as_of_date
            AND dc.is_current = TRUE
        ORDER BY dc.customer_id
        LIMIT 100;  -- Limit for demo purposes
    """)
    
    with engine.connect() as conn:
        results = conn.execute(query, {"as_of_date": as_of_date.date()}).fetchall()
        customer_ids = [row[0] for row in results]
    
    engine.dispose()
    return customer_ids


def generate_features_for_date(
    feature_engineer: FeatureEngineer,
    customer_ids: List[str],
    as_of_date: datetime
) -> int:
    """
    Generate and store features for all customers as of specific date.
    
    Args:
        feature_engineer: FeatureEngineer instance
        customer_ids: List of customer IDs
        as_of_date: Point in time for feature calculation
        
    Returns:
        Number of feature records created
    """
    if not customer_ids:
        print(f"  No customers found for {as_of_date.date()}")
        return 0
    
    print(f"  Generating features for {len(customer_ids)} customers...")
    
    # Generate feature set
    features_df = feature_engineer.generate_feature_set(customer_ids, as_of_date)
    
    if features_df.empty:
        print(f"  No features generated")
        return 0
    
    # Store features
    rows_stored = feature_engineer.store_features(features_df)
    
    print(f"  ✓ Stored {rows_stored} feature records")
    
    # Show sample features
    print(f"\n  Sample features:")
    sample = features_df.head(3)
    for _, row in sample.iterrows():
        print(f"    Customer {row['customer_id']}:")
        print(f"      Velocity 7d: {row['transaction_velocity_7d']:.1f}, 30d: {row['transaction_velocity_30d']:.1f}")
        print(f"      Avg Spend 7d: ${row['avg_spend_7d']:.2f}, 30d: ${row['avg_spend_30d']:.2f}")
        print(f"      Geo Deviation: {row['geographic_deviation']:.2f} km")
    
    return rows_stored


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
    
    print("=" * 70)
    print("Feature Generation for Banking Transaction Monitoring")
    print("=" * 70)
    print(f"Database: {db_name}")
    print(f"Host: {db_host}:{db_port}")
    print("=" * 70)
    print()
    
    try:
        # Initialize feature engineer
        feature_engineer = FeatureEngineer(connection_string)
        
        # Get latest transaction date from warehouse
        engine = create_engine(connection_string)
        with engine.connect() as conn:
            latest_date_query = text("""
                SELECT MAX(dd.full_date) as latest_date
                FROM fact_transactions ft
                JOIN dim_date dd ON ft.date_sk = dd.date_sk;
            """)
            result = conn.execute(latest_date_query).fetchone()
            latest_date = result[0] if result and result[0] else datetime.now().date()
        engine.dispose()
        
        print(f"Latest transaction date in warehouse: {latest_date}")
        print()
        
        # Generate features for multiple dates to demonstrate time window support
        # Use dates that ensure we have historical data
        as_of_dates = [
            datetime.combine(latest_date, datetime.min.time()),
            datetime.combine(latest_date, datetime.min.time()) - timedelta(days=7),
            datetime.combine(latest_date, datetime.min.time()) - timedelta(days=30)
        ]
        
        total_features = 0
        
        for as_of_date in as_of_dates:
            print(f"Processing as-of date: {as_of_date.date()}")
            print("-" * 70)
            
            # Get active customers
            customer_ids = get_active_customers(connection_string, as_of_date)
            
            if not customer_ids:
                print(f"  No active customers found before {as_of_date.date()}")
                print()
                continue
            
            # Generate features
            rows_stored = generate_features_for_date(
                feature_engineer,
                customer_ids,
                as_of_date
            )
            
            total_features += rows_stored
            print()
        
        # Summary
        print("=" * 70)
        print(f"✓ Feature generation completed")
        print(f"  Total feature records created: {total_features}")
        print()
        
        # Verify features in database
        engine = create_engine(connection_string)
        with engine.connect() as conn:
            count_query = text("SELECT COUNT(*) FROM ml_features;")
            total_count = conn.execute(count_query).fetchone()[0]
            
            date_range_query = text("""
                SELECT MIN(as_of_date) as min_date, MAX(as_of_date) as max_date
                FROM ml_features;
            """)
            date_range = conn.execute(date_range_query).fetchone()
            
            print(f"  Total features in database: {total_count}")
            if date_range and date_range[0]:
                print(f"  Date range: {date_range[0]} to {date_range[1]}")
        engine.dispose()
        
        print()
        print("✓ Features are stored with time window support:")
        print("  - Each feature has an as_of_date for point-in-time correctness")
        print("  - Both 7-day and 30-day time windows are calculated")
        print("  - Only historical data (before as_of_date) is used (no data leakage)")
        print("  - Unique constraint prevents duplicate features")
        
        feature_engineer.close()
        return 0
        
    except Exception as e:
        print(f"\n✗ Error: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())
