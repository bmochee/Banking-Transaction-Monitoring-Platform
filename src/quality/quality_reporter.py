"""
Data quality reporter for logging violations and generating quality reports.

This module implements functionality for:
- Logging individual data quality violations
- Generating summary quality reports
- Aggregating violations by execution
- Storing violations in the database
"""

from typing import Dict, List, Optional
from dataclasses import dataclass
from datetime import datetime
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine


@dataclass
class DataViolation:
    """Represents a data quality violation."""
    execution_id: str
    rule_name: str
    severity: str  # 'warning', 'error', 'critical'
    record_identifier: Optional[str] = None
    violation_details: Optional[str] = None


@dataclass
class QualityReport:
    """Represents a data quality report."""
    execution_id: str
    total_violations: int
    violations_by_rule: Dict[str, int]
    violations_by_severity: Dict[str, int]
    critical_violations: int
    error_violations: int
    warning_violations: int
    timestamp: datetime


class DataQualityReporter:
    """
    Generates data quality reports and logs violations.
    
    This reporter implements:
    - Individual violation logging to database
    - Summary report generation
    - Violation aggregation by execution
    - Severity-based categorization
    """
    
    def __init__(self, connection_string: Optional[str] = None):
        """
        Initialize the data quality reporter.
        
        Args:
            connection_string: Database connection string (optional)
                If None, violations are stored in memory only
        """
        self.connection_string = connection_string
        self.engine: Optional[Engine] = None
        
        if connection_string:
            self.engine = create_engine(connection_string)
        
        # In-memory storage for violations (used when no database connection)
        self.violations: List[DataViolation] = []
    
    def log_violation(self, violation: DataViolation):
        """
        Log an individual data quality violation.
        
        Args:
            violation: DataViolation object containing violation details
            
        Stores the violation in the database (if connected) and in memory.
        
        Examples:
            >>> reporter = DataQualityReporter()
            >>> violation = DataViolation(
            ...     execution_id='etl_20240101_100000',
            ...     rule_name='non_negative_amount',
            ...     severity='error',
            ...     record_identifier='TXN_12345',
            ...     violation_details='Transaction amount is negative: -100.50'
            ... )
            >>> reporter.log_violation(violation)
        """
        # Store in memory
        self.violations.append(violation)
        
        # Store in database if connected
        if self.engine:
            with self.engine.connect() as conn:
                query = text("""
                    INSERT INTO data_quality_violations 
                    (execution_id, rule_name, severity, record_identifier, violation_details)
                    VALUES (:execution_id, :rule_name, :severity, :record_identifier, :violation_details)
                """)
                
                conn.execute(query, {
                    'execution_id': violation.execution_id,
                    'rule_name': violation.rule_name,
                    'severity': violation.severity,
                    'record_identifier': violation.record_identifier,
                    'violation_details': violation.violation_details
                })
                conn.commit()
    
    def generate_quality_report(self, validation_results: List[DataViolation]) -> QualityReport:
        """
        Generate a comprehensive data quality report from validation results.
        
        Args:
            validation_results: List of DataViolation objects
            
        Returns:
            QualityReport object with aggregated statistics
            
        The report includes:
        - Total violation count
        - Violations grouped by rule name
        - Violations grouped by severity
        - Counts for each severity level
        
        Examples:
            >>> reporter = DataQualityReporter()
            >>> violations = [
            ...     DataViolation('exec_1', 'non_negative_amount', 'error', 'TXN_1', 'Negative amount'),
            ...     DataViolation('exec_1', 'non_negative_amount', 'error', 'TXN_2', 'Negative amount'),
            ...     DataViolation('exec_1', 'account_exists', 'critical', 'TXN_3', 'Account not found'),
            ... ]
            >>> report = reporter.generate_quality_report(violations)
            >>> report.total_violations
            3
            >>> report.violations_by_severity['error']
            2
            >>> report.violations_by_severity['critical']
            1
        """
        # Aggregate violations
        total_violations = len(validation_results)
        
        violations_by_rule: Dict[str, int] = {}
        violations_by_severity: Dict[str, int] = {}
        
        critical_count = 0
        error_count = 0
        warning_count = 0
        
        # Get execution_id from first violation (assume all same execution)
        execution_id = validation_results[0].execution_id if validation_results else 'unknown'
        
        for violation in validation_results:
            # Count by rule
            rule_name = violation.rule_name
            violations_by_rule[rule_name] = violations_by_rule.get(rule_name, 0) + 1
            
            # Count by severity
            severity = violation.severity
            violations_by_severity[severity] = violations_by_severity.get(severity, 0) + 1
            
            # Count specific severity levels
            if severity == 'critical':
                critical_count += 1
            elif severity == 'error':
                error_count += 1
            elif severity == 'warning':
                warning_count += 1
        
        return QualityReport(
            execution_id=execution_id,
            total_violations=total_violations,
            violations_by_rule=violations_by_rule,
            violations_by_severity=violations_by_severity,
            critical_violations=critical_count,
            error_violations=error_count,
            warning_violations=warning_count,
            timestamp=datetime.now()
        )
    
    def get_violation_summary(self, execution_id: str) -> Dict:
        """
        Get a summary of violations for a specific execution.
        
        Args:
            execution_id: ETL execution identifier
            
        Returns:
            Dictionary containing violation summary:
            - total_violations: Total count
            - violations_by_rule: Dict mapping rule names to counts
            - violations_by_severity: Dict mapping severity levels to counts
            - violations: List of all violations for this execution
            
        Examples:
            >>> reporter = DataQualityReporter()
            >>> violation = DataViolation('exec_1', 'non_negative_amount', 'error', 'TXN_1', 'Negative')
            >>> reporter.log_violation(violation)
            >>> summary = reporter.get_violation_summary('exec_1')
            >>> summary['total_violations']
            1
            >>> summary['violations_by_rule']['non_negative_amount']
            1
        """
        # Filter violations for this execution
        execution_violations = [
            v for v in self.violations 
            if v.execution_id == execution_id
        ]
        
        # If database is connected, also query from database
        if self.engine:
            with self.engine.connect() as conn:
                query = text("""
                    SELECT rule_name, severity, record_identifier, violation_details
                    FROM data_quality_violations
                    WHERE execution_id = :execution_id
                """)
                
                result = conn.execute(query, {'execution_id': execution_id})
                
                for row in result:
                    violation = DataViolation(
                        execution_id=execution_id,
                        rule_name=row[0],
                        severity=row[1],
                        record_identifier=row[2],
                        violation_details=row[3]
                    )
                    # Add to list if not already present
                    if violation not in execution_violations:
                        execution_violations.append(violation)
        
        # Aggregate violations
        violations_by_rule: Dict[str, int] = {}
        violations_by_severity: Dict[str, int] = {}
        
        for violation in execution_violations:
            rule_name = violation.rule_name
            violations_by_rule[rule_name] = violations_by_rule.get(rule_name, 0) + 1
            
            severity = violation.severity
            violations_by_severity[severity] = violations_by_severity.get(severity, 0) + 1
        
        return {
            'execution_id': execution_id,
            'total_violations': len(execution_violations),
            'violations_by_rule': violations_by_rule,
            'violations_by_severity': violations_by_severity,
            'violations': execution_violations
        }
    
    def clear_violations(self):
        """Clear in-memory violations (for testing purposes)."""
        self.violations = []
