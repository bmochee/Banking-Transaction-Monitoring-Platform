"""Audit Logger Demo - Demonstrates audit logging functionality.

This example shows how to use the AuditLogger to record data access,
modifications, and security events for compliance and monitoring.
"""

import os
from datetime import datetime
from src.security.audit_logger import AuditLogger
from src.storage.data_warehouse import DataWarehouse


def main():
    """Demonstrate AuditLogger functionality."""
    
    # Get database connection string from environment
    db_url = os.getenv(
        'DATABASE_URL',
        'postgresql://banking_user:banking_pass@localhost:5432/banking_dw'
    )
    
    # Initialize components
    print("Initializing AuditLogger...")
    data_warehouse = DataWarehouse(db_url)
    audit_logger = AuditLogger(data_warehouse)
    
    print("\n" + "="*70)
    print("AUDIT LOGGER DEMONSTRATION")
    print("="*70)
    
    # Example 1: Log data access event
    print("\n1. Logging Data Access Event")
    print("-" * 70)
    
    access_audit_id = audit_logger.log_access(
        user='analyst@bank.com',
        resource='dim_customer',
        action='read',
        resource_id='CUST-12345',
        ip_address='192.168.1.100',
        details={
            'query': 'SELECT * FROM dim_customer WHERE customer_id = ?',
            'reason': 'Customer profile review'
        }
    )
    print(f"✓ Access event logged with audit_id: {access_audit_id}")
    print(f"  User: analyst@bank.com")
    print(f"  Resource: dim_customer")
    print(f"  Action: read")
    
    # Example 2: Log data modification event
    print("\n2. Logging Data Modification Event")
    print("-" * 70)
    
    mod_audit_id = audit_logger.log_modification(
        user='etl_pipeline',
        table='fact_transactions',
        operation='insert',
        affected_rows=1523,
        execution_id='etl_20240115_103045',
        details={
            'source_file': 'transactions_20240115.csv',
            'processing_time_seconds': 45.2
        }
    )
    print(f"✓ Modification event logged with audit_id: {mod_audit_id}")
    print(f"  User: etl_pipeline")
    print(f"  Table: fact_transactions")
    print(f"  Operation: insert")
    print(f"  Affected rows: 1523")
    
    # Example 3: Log security event
    print("\n3. Logging Security Event")
    print("-" * 70)
    
    security_audit_id = audit_logger.log_security_event(
        user='unauthorized_user@external.com',
        event_type='unauthorized_access',
        resource='dim_customer',
        resource_id='CUST-67890',
        ip_address='203.0.113.42',
        details={
            'reason': 'User lacks required role: data_analyst',
            'attempted_action': 'read',
            'severity': 'high',
            'blocked': True
        }
    )
    print(f"✓ Security event logged with audit_id: {security_audit_id}")
    print(f"  User: unauthorized_user@external.com")
    print(f"  Event type: unauthorized_access")
    print(f"  Severity: high")
    
    # Example 4: Query audit trail
    print("\n4. Querying Audit Trail")
    print("-" * 70)
    
    # Query by user
    print("\nQuerying events for 'analyst@bank.com':")
    analyst_records = audit_logger.query_audit_trail({
        'user_id': 'analyst@bank.com',
        'limit': 5
    })
    print(f"  Found {len(analyst_records)} record(s)")
    for record in analyst_records:
        print(f"  - {record['timestamp']}: {record['action']} on {record['resource_type']}")
    
    # Query by resource type
    print("\nQuerying events for 'fact_transactions' table:")
    table_records = audit_logger.query_audit_trail({
        'resource_type': 'fact_transactions',
        'limit': 5
    })
    print(f"  Found {len(table_records)} record(s)")
    for record in table_records:
        print(f"  - {record['timestamp']}: {record['user_id']} performed {record['action']}")
    
    # Query security events
    print("\nQuerying security events:")
    security_records = audit_logger.query_audit_trail({
        'action': 'security_unauthorized_access',
        'limit': 5
    })
    print(f"  Found {len(security_records)} record(s)")
    for record in security_records:
        details = record.get('details', {})
        severity = details.get('severity', 'unknown') if isinstance(details, dict) else 'unknown'
        print(f"  - {record['timestamp']}: {record['user_id']} - Severity: {severity}")
    
    # Example 5: Query with time range
    print("\n5. Querying with Time Range")
    print("-" * 70)
    
    from datetime import timedelta
    now = datetime.now()
    start_time = now - timedelta(hours=1)
    end_time = now
    
    recent_records = audit_logger.query_audit_trail({
        'start_time': start_time,
        'end_time': end_time,
        'limit': 10
    })
    print(f"  Found {len(recent_records)} record(s) in the last hour")
    
    # Summary
    print("\n" + "="*70)
    print("AUDIT TRAIL SUMMARY")
    print("="*70)
    
    all_records = audit_logger.query_audit_trail({'limit': 100})
    print(f"\nTotal audit records: {len(all_records)}")
    
    # Count by action type
    action_counts = {}
    for record in all_records:
        action = record['action']
        action_counts[action] = action_counts.get(action, 0) + 1
    
    print("\nEvents by action type:")
    for action, count in sorted(action_counts.items()):
        print(f"  {action}: {count}")
    
    # Cleanup
    data_warehouse.close()
    print("\n✓ Demo completed successfully!")


if __name__ == '__main__':
    try:
        main()
    except Exception as e:
        print(f"\n✗ Error: {e}")
        import traceback
        traceback.print_exc()
