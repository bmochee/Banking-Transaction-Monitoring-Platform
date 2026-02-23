"""
Model Monitor Module for Banking Transaction Monitoring Platform

This module implements model performance monitoring and drift detection including:
- Performance metrics tracking (accuracy, precision, recall, F1, AUC-ROC)
- Feature drift detection using KS test and PSI
- Prediction distribution tracking for concept drift
- Alert generation on performance degradation

Requirements: 15.1, 15.2, 15.3, 15.4, 15.5, 15.7
"""

from datetime import datetime, date
from typing import Dict, List, Optional, Tuple
import pandas as pd
import numpy as np
from scipy import stats
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine


class ModelMonitor:
    """
    Monitors ML model performance and detects drift over time.
    
    Capabilities:
    - Calculate performance metrics (accuracy, precision, recall, F1, AUC-ROC)
    - Detect feature drift using statistical tests (KS test, PSI)
    - Detect prediction drift for concept drift monitoring
    - Log metrics to database for historical tracking
    - Check alert conditions and trigger alerts on degradation
    """
    
    def __init__(self, connection_string: str):
        """
        Initialize ModelMonitor with database connection.
        
        Args:
            connection_string: PostgreSQL connection string
        """
        self.engine = create_engine(connection_string)
    
    def calculate_performance_metrics(
        self,
        predictions: pd.Series,
        actuals: pd.Series,
        prediction_probas: Optional[pd.Series] = None
    ) -> Dict[str, float]:
        """
        Calculate model performance metrics.
        
        Computes accuracy, precision, recall, F1 score, and optionally AUC-ROC.
        
        Args:
            predictions: Predicted class labels
            actuals: Actual class labels
            prediction_probas: Optional prediction probabilities for AUC-ROC
            
        Returns:
            Dictionary with metric names and values
            
        Requirements: 15.1, 15.3
        """
        from sklearn.metrics import (
            accuracy_score, precision_score, recall_score, 
            f1_score, roc_auc_score
        )
        
        # Ensure same length
        if len(predictions) != len(actuals):
            raise ValueError("Predictions and actuals must have same length")
        
        # Calculate metrics
        metrics = {
            "accuracy": float(accuracy_score(actuals, predictions)),
            "precision": float(precision_score(actuals, predictions, average='binary', zero_division=0)),
            "recall": float(recall_score(actuals, predictions, average='binary', zero_division=0)),
            "f1_score": float(f1_score(actuals, predictions, average='binary', zero_division=0)),
            "sample_size": len(predictions)
        }
        
        # Calculate AUC-ROC if probabilities provided
        if prediction_probas is not None and len(np.unique(actuals)) > 1:
            try:
                metrics["auc_roc"] = float(roc_auc_score(actuals, prediction_probas))
            except ValueError:
                metrics["auc_roc"] = 0.0
        else:
            metrics["auc_roc"] = 0.0
        
        return metrics
    
    def detect_feature_drift(
        self,
        current_features: pd.DataFrame,
        reference_features: pd.DataFrame,
        significance_level: float = 0.05
    ) -> Dict[str, Dict]:
        """
        Detect distribution shifts in features using statistical tests.
        
        Uses Kolmogorov-Smirnov (KS) test for continuous features and
        Population Stability Index (PSI) as an additional metric.
        
        Args:
            current_features: Current feature distribution
            reference_features: Reference (baseline) feature distribution
            significance_level: P-value threshold for significance (default 0.05)
            
        Returns:
            Dictionary mapping feature names to drift metrics
            
        Requirements: 15.2
        """
        drift_results = {}
        
        # Check each feature
        for column in current_features.columns:
            if column not in reference_features.columns:
                continue
            
            current = current_features[column].dropna()
            reference = reference_features[column].dropna()
            
            if len(current) == 0 or len(reference) == 0:
                continue
            
            # Kolmogorov-Smirnov test
            ks_statistic, ks_pvalue = stats.ks_2samp(reference, current)
            
            # Population Stability Index (PSI)
            psi_score = self._calculate_psi(reference, current)
            
            # Determine if drift is significant
            is_significant = (ks_pvalue < significance_level) or (psi_score > 0.2)
            
            drift_results[column] = {
                "ks_statistic": float(ks_statistic),
                "ks_pvalue": float(ks_pvalue),
                "psi_score": float(psi_score),
                "is_significant": bool(is_significant),
                "drift_type": "feature_drift"
            }
        
        return drift_results
    
    def _calculate_psi(
        self,
        reference: pd.Series,
        current: pd.Series,
        n_bins: int = 10
    ) -> float:
        """
        Calculate Population Stability Index (PSI).
        
        PSI measures the shift in distribution between two datasets.
        PSI < 0.1: No significant change
        PSI 0.1-0.2: Moderate change
        PSI > 0.2: Significant change
        
        Args:
            reference: Reference distribution
            current: Current distribution
            n_bins: Number of bins for discretization
            
        Returns:
            PSI score
        """
        # Create bins based on reference distribution
        try:
            bins = np.percentile(reference, np.linspace(0, 100, n_bins + 1))
            bins = np.unique(bins)  # Remove duplicates
            
            if len(bins) < 2:
                return 0.0
            
            # Calculate distributions
            ref_counts, _ = np.histogram(reference, bins=bins)
            curr_counts, _ = np.histogram(current, bins=bins)
            
            # Convert to proportions
            ref_props = ref_counts / len(reference)
            curr_props = curr_counts / len(current)
            
            # Avoid division by zero
            ref_props = np.where(ref_props == 0, 0.0001, ref_props)
            curr_props = np.where(curr_props == 0, 0.0001, curr_props)
            
            # Calculate PSI
            psi = np.sum((curr_props - ref_props) * np.log(curr_props / ref_props))
            
            return float(psi)
        except Exception:
            return 0.0
    
    def detect_prediction_drift(
        self,
        current_predictions: pd.Series,
        reference_predictions: pd.Series
    ) -> Dict[str, float]:
        """
        Detect drift in prediction distributions (concept drift).
        
        Compares distribution statistics between current and reference predictions.
        
        Args:
            current_predictions: Current prediction distribution
            reference_predictions: Reference prediction distribution
            
        Returns:
            Dictionary with drift metrics
            
        Requirements: 15.7
        """
        # Calculate distribution statistics
        current_stats = {
            "mean": float(current_predictions.mean()),
            "std": float(current_predictions.std()),
            "median": float(current_predictions.median()),
            "q25": float(current_predictions.quantile(0.25)),
            "q75": float(current_predictions.quantile(0.75))
        }
        
        reference_stats = {
            "mean": float(reference_predictions.mean()),
            "std": float(reference_predictions.std()),
            "median": float(reference_predictions.median()),
            "q25": float(reference_predictions.quantile(0.25)),
            "q75": float(reference_predictions.quantile(0.75))
        }
        
        # Calculate KS test for prediction distributions
        ks_statistic, ks_pvalue = stats.ks_2samp(reference_predictions, current_predictions)
        
        # Calculate PSI for predictions
        psi_score = self._calculate_psi(reference_predictions, current_predictions)
        
        drift_metrics = {
            "current_mean": current_stats["mean"],
            "reference_mean": reference_stats["mean"],
            "mean_shift": current_stats["mean"] - reference_stats["mean"],
            "current_std": current_stats["std"],
            "reference_std": reference_stats["std"],
            "ks_statistic": float(ks_statistic),
            "ks_pvalue": float(ks_pvalue),
            "psi_score": float(psi_score),
            "is_significant": bool(ks_pvalue < 0.05 or psi_score > 0.2)
        }
        
        return drift_metrics
    
    def log_metrics(
        self,
        model_name: str,
        model_version: str,
        metrics: Dict[str, float],
        evaluation_date: Optional[date] = None
    ) -> int:
        """
        Store model evaluation metrics in database.
        
        Logs metrics to model_performance_log table for historical tracking.
        
        Args:
            model_name: Name of the model
            model_version: Version identifier
            metrics: Dictionary of metric values
            evaluation_date: Date of evaluation (defaults to today)
            
        Returns:
            Log ID of inserted record
            
        Requirements: 15.1, 15.3, 15.8
        """
        if evaluation_date is None:
            evaluation_date = datetime.now().date()
        
        insert_query = text("""
            INSERT INTO model_performance_log (
                model_name, model_version, evaluation_date,
                accuracy, precision_score, recall, f1_score, auc_roc, sample_size
            )
            VALUES (
                :model_name, :model_version, :evaluation_date,
                :accuracy, :precision, :recall, :f1_score, :auc_roc, :sample_size
            )
            RETURNING log_id
        """)
        
        with self.engine.connect() as conn:
            result = conn.execute(
                insert_query,
                {
                    "model_name": model_name,
                    "model_version": model_version,
                    "evaluation_date": evaluation_date,
                    "accuracy": metrics.get("accuracy"),
                    "precision": metrics.get("precision"),
                    "recall": metrics.get("recall"),
                    "f1_score": metrics.get("f1_score"),
                    "auc_roc": metrics.get("auc_roc"),
                    "sample_size": metrics.get("sample_size")
                }
            )
            conn.commit()
            log_id = result.fetchone()[0]
        
        return log_id
    
    def log_drift(
        self,
        model_name: str,
        model_version: str,
        drift_results: Dict[str, Dict],
        check_date: Optional[date] = None
    ) -> List[int]:
        """
        Store drift detection results in database.
        
        Logs drift metrics to model_drift_log table.
        
        Args:
            model_name: Name of the model
            model_version: Version identifier
            drift_results: Dictionary mapping feature names to drift metrics
            check_date: Date of drift check (defaults to today)
            
        Returns:
            List of drift log IDs
            
        Requirements: 15.2
        """
        if check_date is None:
            check_date = datetime.now().date()
        
        insert_query = text("""
            INSERT INTO model_drift_log (
                model_name, model_version, check_date,
                drift_type, feature_name, drift_score, is_significant
            )
            VALUES (
                :model_name, :model_version, :check_date,
                :drift_type, :feature_name, :drift_score, :is_significant
            )
            RETURNING drift_id
        """)
        
        drift_ids = []
        
        with self.engine.connect() as conn:
            for feature_name, drift_info in drift_results.items():
                result = conn.execute(
                    insert_query,
                    {
                        "model_name": model_name,
                        "model_version": model_version,
                        "check_date": check_date,
                        "drift_type": drift_info.get("drift_type", "feature_drift"),
                        "feature_name": feature_name,
                        "drift_score": drift_info.get("psi_score", drift_info.get("ks_statistic", 0.0)),
                        "is_significant": drift_info.get("is_significant", False)
                    }
                )
                drift_ids.append(result.fetchone()[0])
            
            conn.commit()
        
        return drift_ids
    
    def check_alert_conditions(
        self,
        metrics: Dict[str, float],
        thresholds: Dict[str, float]
    ) -> List[Dict]:
        """
        Check if metrics breach alert thresholds.
        
        Compares current metrics against defined thresholds and generates
        alerts for any breaches.
        
        Args:
            metrics: Current metric values
            thresholds: Threshold values for each metric
            
        Returns:
            List of alert dictionaries
            
        Requirements: 15.4, 15.5
        """
        alerts = []
        
        # Default thresholds if not provided
        default_thresholds = {
            "accuracy": 0.7,
            "precision": 0.6,
            "recall": 0.6,
            "f1_score": 0.6,
            "auc_roc": 0.65
        }
        
        # Merge with provided thresholds
        thresholds = {**default_thresholds, **thresholds}
        
        # Check each metric
        for metric_name, threshold in thresholds.items():
            if metric_name in metrics:
                value = metrics[metric_name]
                
                # Alert if below threshold
                if value < threshold:
                    alerts.append({
                        "metric": metric_name,
                        "value": value,
                        "threshold": threshold,
                        "severity": "critical" if value < threshold * 0.8 else "warning",
                        "message": f"{metric_name} ({value:.4f}) is below threshold ({threshold:.4f})"
                    })
        
        return alerts
    
    def get_performance_history(
        self,
        model_name: str,
        model_version: Optional[str] = None,
        days: int = 30
    ) -> pd.DataFrame:
        """
        Retrieve historical performance metrics for a model.
        
        Args:
            model_name: Name of the model
            model_version: Optional version filter
            days: Number of days of history to retrieve
            
        Returns:
            DataFrame with historical metrics
        """
        query = text("""
            SELECT 
                log_id, model_name, model_version, evaluation_date,
                accuracy, precision_score, recall, f1_score, auc_roc, sample_size,
                created_at
            FROM model_performance_log
            WHERE model_name = :model_name
                AND (:model_version IS NULL OR model_version = :model_version)
                AND evaluation_date >= CURRENT_DATE - :days
            ORDER BY evaluation_date DESC
        """)
        
        with self.engine.connect() as conn:
            df = pd.read_sql(
                query,
                conn,
                params={
                    "model_name": model_name,
                    "model_version": model_version,
                    "days": days
                }
            )
        
        return df
    
    def get_drift_history(
        self,
        model_name: str,
        model_version: Optional[str] = None,
        days: int = 30,
        significant_only: bool = False
    ) -> pd.DataFrame:
        """
        Retrieve historical drift detection results.
        
        Args:
            model_name: Name of the model
            model_version: Optional version filter
            days: Number of days of history to retrieve
            significant_only: If True, only return significant drift events
            
        Returns:
            DataFrame with drift history
        """
        query = text("""
            SELECT 
                drift_id, model_name, model_version, check_date,
                drift_type, feature_name, drift_score, is_significant,
                created_at
            FROM model_drift_log
            WHERE model_name = :model_name
                AND (:model_version IS NULL OR model_version = :model_version)
                AND check_date >= CURRENT_DATE - :days
                AND (:significant_only = FALSE OR is_significant = TRUE)
            ORDER BY check_date DESC, feature_name
        """)
        
        with self.engine.connect() as conn:
            df = pd.read_sql(
                query,
                conn,
                params={
                    "model_name": model_name,
                    "model_version": model_version,
                    "days": days,
                    "significant_only": significant_only
                }
            )
        
        return df
    
    def close(self):
        """Close database connection."""
        self.engine.dispose()
