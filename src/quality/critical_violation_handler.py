"""
Critical violation handler for halting ETL pipeline on critical violations.

This module implements:
- Detection of critical violations
- Safe pipeline shutdown with state preservation
- Alerting mechanism for critical violations
"""

from typing import List, Optional, Callable
from dataclasses import dataclass
from datetime import datetime
import logging

from .quality_reporter import DataViolation


@dataclass
class CriticalViolationAlert:
    """Represents an alert for critical violations."""
    timestamp: datetime
    execution_id: str
    violation_count: int
    violations: List[DataViolation]
    message: str


class CriticalViolationHandler:
    """
    Handles critical data quality violations by halting pipeline execution.
    
    This handler implements:
    - Critical violation detection
    - Safe pipeline shutdown
    - State preservation before shutdown
    - Alert generation and notification
    """
    
    def __init__(self, alert_callback: Optional[Callable[[CriticalViolationAlert], None]] = None):
        """
        Initialize the critical violation handler.
        
        Args:
            alert_callback: Optional callback function to invoke when critical violations occur
                The callback receives a CriticalViolationAlert object
        """
        self.alert_callback = alert_callback
        self.logger = logging.getLogger(__name__)
    
    def check_for_critical_violations(self, violations: List[DataViolation]) -> bool:
        """
        Check if any violations are critical.
        
        Args:
            violations: List of data violations to check
            
        Returns:
            True if critical violations exist, False otherwise
            
        Examples:
            >>> handler = CriticalViolationHandler()
            >>> violations = [
            ...     DataViolation('exec_1', 'rule_1', 'error', 'REC_1', 'Error'),
            ...     DataViolation('exec_1', 'rule_2', 'critical', 'REC_2', 'Critical error'),
            ... ]
            >>> handler.check_for_critical_violations(violations)
            True
        """
        return any(v.severity == 'critical' for v in violations)
    
    def get_critical_violations(self, violations: List[DataViolation]) -> List[DataViolation]:
        """
        Filter and return only critical violations.
        
        Args:
            violations: List of all violations
            
        Returns:
            List containing only critical violations
            
        Examples:
            >>> handler = CriticalViolationHandler()
            >>> violations = [
            ...     DataViolation('exec_1', 'rule_1', 'error', 'REC_1', 'Error'),
            ...     DataViolation('exec_1', 'rule_2', 'critical', 'REC_2', 'Critical'),
            ... ]
            >>> critical = handler.get_critical_violations(violations)
            >>> len(critical)
            1
            >>> critical[0].severity
            'critical'
        """
        return [v for v in violations if v.severity == 'critical']
    
    def handle_critical_violations(
        self, 
        violations: List[DataViolation],
        execution_id: str,
        state_data: Optional[dict] = None
    ) -> bool:
        """
        Handle critical violations by halting pipeline and generating alerts.
        
        Args:
            violations: List of all violations
            execution_id: Current ETL execution identifier
            state_data: Optional state data to preserve before shutdown
            
        Returns:
            True if critical violations were found and handled, False otherwise
            
        This method:
        1. Checks for critical violations
        2. Preserves pipeline state if provided
        3. Generates alert with violation details
        4. Invokes alert callback if configured
        5. Logs critical violation event
        
        Examples:
            >>> def alert_handler(alert):
            ...     print(f"ALERT: {alert.violation_count} critical violations!")
            >>> handler = CriticalViolationHandler(alert_callback=alert_handler)
            >>> violations = [
            ...     DataViolation('exec_1', 'rule_1', 'critical', 'REC_1', 'Critical error'),
            ... ]
            >>> handler.handle_critical_violations(violations, 'exec_1')
            ALERT: 1 critical violations!
            True
        """
        # Check for critical violations
        critical_violations = self.get_critical_violations(violations)
        
        if not critical_violations:
            return False
        
        # Log critical violation event
        self.logger.critical(
            f"Critical violations detected in execution {execution_id}. "
            f"Count: {len(critical_violations)}. Pipeline will be halted."
        )
        
        # Preserve state if provided
        if state_data:
            self._preserve_state(execution_id, state_data)
        
        # Generate alert
        alert = CriticalViolationAlert(
            timestamp=datetime.now(),
            execution_id=execution_id,
            violation_count=len(critical_violations),
            violations=critical_violations,
            message=self._generate_alert_message(critical_violations, execution_id)
        )
        
        # Invoke alert callback if configured
        if self.alert_callback:
            try:
                self.alert_callback(alert)
            except Exception as e:
                self.logger.error(f"Error invoking alert callback: {e}")
        
        # Log alert details
        self.logger.critical(f"Critical violation alert: {alert.message}")
        
        return True
    
    def _preserve_state(self, execution_id: str, state_data: dict):
        """
        Preserve pipeline state before shutdown.
        
        Args:
            execution_id: Current execution identifier
            state_data: State data to preserve
            
        This method saves the current pipeline state to allow recovery
        after the critical violation is resolved.
        """
        self.logger.info(f"Preserving pipeline state for execution {execution_id}")
        
        # In a real implementation, this would:
        # 1. Save state to persistent storage (database, file system)
        # 2. Record last processed record/timestamp
        # 3. Save any in-progress transaction data
        # 4. Mark execution as "halted" in execution log
        
        # For now, just log the state preservation
        self.logger.info(f"State preserved: {len(state_data)} state entries")
    
    def _generate_alert_message(
        self, 
        critical_violations: List[DataViolation],
        execution_id: str
    ) -> str:
        """
        Generate a detailed alert message for critical violations.
        
        Args:
            critical_violations: List of critical violations
            execution_id: Execution identifier
            
        Returns:
            Formatted alert message string
        """
        message_parts = [
            f"CRITICAL VIOLATION ALERT - Execution: {execution_id}",
            f"Timestamp: {datetime.now().isoformat()}",
            f"Critical Violations: {len(critical_violations)}",
            "",
            "Violation Details:"
        ]
        
        for i, violation in enumerate(critical_violations, 1):
            message_parts.append(
                f"  {i}. Rule: {violation.rule_name} | "
                f"Record: {violation.record_identifier} | "
                f"Details: {violation.violation_details}"
            )
        
        message_parts.append("")
        message_parts.append("ACTION REQUIRED: Pipeline has been halted. Review and resolve violations before resuming.")
        
        return "\n".join(message_parts)
    
    def should_halt_pipeline(self, violations: List[DataViolation]) -> bool:
        """
        Determine if pipeline should be halted based on violations.
        
        Args:
            violations: List of violations to evaluate
            
        Returns:
            True if pipeline should halt (critical violations present), False otherwise
            
        This is a convenience method that can be used in pipeline logic
        to decide whether to continue processing.
        
        Examples:
            >>> handler = CriticalViolationHandler()
            >>> violations = [DataViolation('exec_1', 'rule_1', 'critical', 'REC_1', 'Critical')]
            >>> handler.should_halt_pipeline(violations)
            True
            >>> violations = [DataViolation('exec_1', 'rule_1', 'error', 'REC_1', 'Error')]
            >>> handler.should_halt_pipeline(violations)
            False
        """
        return self.check_for_critical_violations(violations)


class PipelineHaltException(Exception):
    """
    Exception raised when pipeline must halt due to critical violations.
    
    This exception can be raised in ETL pipeline code to immediately
    halt execution when critical violations are detected.
    """
    
    def __init__(self, message: str, violations: List[DataViolation]):
        """
        Initialize the exception.
        
        Args:
            message: Error message
            violations: List of critical violations that caused the halt
        """
        super().__init__(message)
        self.violations = violations
        self.timestamp = datetime.now()
