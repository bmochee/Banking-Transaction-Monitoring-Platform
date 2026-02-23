"""
Business rule validator for banking transaction monitoring.

This module implements validation logic for banking business rules including:
- Transaction amount validation
- Account relationship validation
- Transaction threshold monitoring
- Suspicious pattern detection (structuring, rapid transfers)
"""

from typing import Tuple, Optional, List, Set, Dict
from datetime import datetime, timedelta
from dataclasses import dataclass


@dataclass
class Transaction:
    """Represents a banking transaction."""
    transaction_id: str
    customer_id: str
    from_account: str
    to_account: str
    amount: float
    timestamp: datetime
    channel: str
    merchant_category: Optional[str] = None
    location: Optional[str] = None


class BusinessRuleValidator:
    """
    Enforces banking business rules and detects suspicious patterns.
    
    This validator implements core banking compliance rules including:
    - Non-negative transaction amounts
    - Account existence validation
    - Transaction threshold monitoring
    - Structuring pattern detection
    - Rapid transfer detection
    """
    
    def __init__(self):
        """Initialize the business rule validator."""
        pass
    
    def validate_transaction_amount(self, amount: float) -> Tuple[bool, Optional[str]]:
        """
        Ensure transaction amounts are non-negative.
        
        Args:
            amount: Transaction amount to validate
            
        Returns:
            Tuple of (is_valid, error_message)
            - is_valid: True if amount is non-negative, False otherwise
            - error_message: None if valid, error description if invalid
            
        Examples:
            >>> validator = BusinessRuleValidator()
            >>> validator.validate_transaction_amount(100.50)
            (True, None)
            >>> validator.validate_transaction_amount(-50.00)
            (False, 'Transaction amount must be non-negative, got: -50.0')
        """
        if amount < 0:
            return False, f"Transaction amount must be non-negative, got: {amount}"
        return True, None
    
    def validate_account_relationship(
        self, 
        from_account: str, 
        to_account: str, 
        account_registry: Set[str]
    ) -> Tuple[bool, Optional[str]]:
        """
        Ensure both source and destination accounts exist in the account registry.
        
        Args:
            from_account: Source account identifier
            to_account: Destination account identifier
            account_registry: Set of valid account identifiers
            
        Returns:
            Tuple of (is_valid, error_message)
            - is_valid: True if both accounts exist, False otherwise
            - error_message: None if valid, error description if invalid
            
        Examples:
            >>> validator = BusinessRuleValidator()
            >>> accounts = {'ACC001', 'ACC002', 'ACC003'}
            >>> validator.validate_account_relationship('ACC001', 'ACC002', accounts)
            (True, None)
            >>> validator.validate_account_relationship('ACC001', 'ACC999', accounts)
            (False, 'Destination account does not exist: ACC999')
        """
        if from_account not in account_registry:
            return False, f"Source account does not exist: {from_account}"
        
        if to_account not in account_registry:
            return False, f"Destination account does not exist: {to_account}"
        
        return True, None
    
    def check_transaction_threshold(
        self, 
        amount: float, 
        customer_id: str, 
        threshold_config: Dict
    ) -> Tuple[bool, Optional[str]]:
        """
        Check if transaction exceeds configured thresholds for the customer segment.
        
        Args:
            amount: Transaction amount
            customer_id: Customer identifier
            threshold_config: Dictionary mapping customer segments to thresholds
                Example: {
                    'default': 10000.0,
                    'high_risk': 5000.0,
                    'vip': 50000.0,
                    'customer_segments': {
                        'CUST001': 'high_risk',
                        'CUST002': 'vip'
                    }
                }
            
        Returns:
            Tuple of (is_within_threshold, warning_message)
            - is_within_threshold: True if within threshold, False if exceeded
            - warning_message: None if within threshold, warning if exceeded
            
        Examples:
            >>> validator = BusinessRuleValidator()
            >>> config = {'default': 10000.0, 'customer_segments': {}}
            >>> validator.check_transaction_threshold(5000.0, 'CUST001', config)
            (True, None)
            >>> validator.check_transaction_threshold(15000.0, 'CUST001', config)
            (False, 'Transaction amount 15000.0 exceeds threshold 10000.0 for customer CUST001')
        """
        # Get customer segment
        customer_segments = threshold_config.get('customer_segments', {})
        segment = customer_segments.get(customer_id, 'default')
        
        # Get threshold for segment
        threshold = threshold_config.get(segment, threshold_config.get('default', float('inf')))
        
        if amount > threshold:
            return False, f"Transaction amount {amount} exceeds threshold {threshold} for customer {customer_id}"
        
        return True, None
    
    def detect_structuring(
        self, 
        transactions: List[Transaction], 
        time_window: timedelta,
        reporting_threshold: float = 10000.0,
        structuring_margin: float = 0.1
    ) -> List[str]:
        """
        Detect structuring patterns: multiple transactions just below reporting threshold
        within a short time window.
        
        Structuring (also known as smurfing) is a money laundering technique where large
        amounts are broken into smaller transactions to avoid reporting requirements.
        
        Args:
            transactions: List of transactions to analyze
            time_window: Time window to check for patterns (e.g., timedelta(hours=24))
            reporting_threshold: Regulatory reporting threshold (default: 10000.0)
            structuring_margin: Margin below threshold to consider suspicious (default: 0.1 = 10%)
            
        Returns:
            List of suspicious customer IDs
            
        Algorithm:
            1. Group transactions by customer
            2. For each customer, find transactions within time_window
            3. Check if multiple transactions are just below threshold
            4. Flag customer if pattern detected
            
        Examples:
            >>> validator = BusinessRuleValidator()
            >>> txns = [
            ...     Transaction('T1', 'C1', 'A1', 'A2', 9500, datetime(2024,1,1,10,0), 'ATM'),
            ...     Transaction('T2', 'C1', 'A1', 'A3', 9800, datetime(2024,1,1,11,0), 'ATM'),
            ...     Transaction('T3', 'C1', 'A1', 'A4', 9700, datetime(2024,1,1,12,0), 'ATM'),
            ... ]
            >>> validator.detect_structuring(txns, timedelta(hours=24))
            ['C1']
        """
        suspicious_customers = []
        
        # Group transactions by customer
        customer_transactions: Dict[str, List[Transaction]] = {}
        for txn in transactions:
            if txn.customer_id not in customer_transactions:
                customer_transactions[txn.customer_id] = []
            customer_transactions[txn.customer_id].append(txn)
        
        # Analyze each customer's transactions
        for customer_id, customer_txns in customer_transactions.items():
            # Sort by timestamp
            sorted_txns = sorted(customer_txns, key=lambda t: t.timestamp)
            
            # Check for structuring patterns
            for i, txn in enumerate(sorted_txns):
                # Find transactions within time window
                window_start = txn.timestamp
                window_end = window_start + time_window
                
                # Collect transactions in window that are just below threshold
                suspicious_txns = []
                lower_bound = reporting_threshold * (1 - structuring_margin)
                
                for other_txn in sorted_txns[i:]:
                    if other_txn.timestamp > window_end:
                        break
                    
                    if lower_bound <= other_txn.amount < reporting_threshold:
                        suspicious_txns.append(other_txn)
                
                # Flag if multiple transactions just below threshold
                if len(suspicious_txns) >= 3:
                    if customer_id not in suspicious_customers:
                        suspicious_customers.append(customer_id)
                    break
        
        return suspicious_customers
    
    def detect_rapid_transfers(
        self, 
        transactions: List[Transaction], 
        velocity_threshold: int,
        time_window: timedelta = timedelta(hours=1)
    ) -> List[str]:
        """
        Detect rapid transfer patterns: high transaction velocity within a time window.
        
        Rapid transfers can indicate money laundering, account takeover, or other
        suspicious activity.
        
        Args:
            transactions: List of transactions to analyze
            velocity_threshold: Maximum number of transactions allowed in time window
            time_window: Time window to check velocity (default: 1 hour)
            
        Returns:
            List of suspicious customer IDs
            
        Algorithm:
            1. Group transactions by customer
            2. For each customer, use sliding window to count transactions
            3. Flag customer if velocity exceeds threshold
            
        Examples:
            >>> validator = BusinessRuleValidator()
            >>> txns = [
            ...     Transaction('T1', 'C1', 'A1', 'A2', 100, datetime(2024,1,1,10,0), 'ATM'),
            ...     Transaction('T2', 'C1', 'A1', 'A3', 200, datetime(2024,1,1,10,10), 'ATM'),
            ...     Transaction('T3', 'C1', 'A1', 'A4', 300, datetime(2024,1,1,10,20), 'ATM'),
            ...     Transaction('T4', 'C1', 'A1', 'A5', 400, datetime(2024,1,1,10,30), 'ATM'),
            ...     Transaction('T5', 'C1', 'A1', 'A6', 500, datetime(2024,1,1,10,40), 'ATM'),
            ... ]
            >>> validator.detect_rapid_transfers(txns, velocity_threshold=3)
            ['C1']
        """
        suspicious_customers = []
        
        # Group transactions by customer
        customer_transactions: Dict[str, List[Transaction]] = {}
        for txn in transactions:
            if txn.customer_id not in customer_transactions:
                customer_transactions[txn.customer_id] = []
            customer_transactions[txn.customer_id].append(txn)
        
        # Analyze each customer's transaction velocity
        for customer_id, customer_txns in customer_transactions.items():
            # Sort by timestamp
            sorted_txns = sorted(customer_txns, key=lambda t: t.timestamp)
            
            # Use sliding window to check velocity
            for i, txn in enumerate(sorted_txns):
                window_start = txn.timestamp
                window_end = window_start + time_window
                
                # Count transactions in window
                count = 0
                for other_txn in sorted_txns[i:]:
                    if other_txn.timestamp > window_end:
                        break
                    count += 1
                
                # Flag if velocity exceeds threshold
                if count > velocity_threshold:
                    if customer_id not in suspicious_customers:
                        suspicious_customers.append(customer_id)
                    break
        
        return suspicious_customers
