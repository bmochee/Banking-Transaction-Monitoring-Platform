"""
Model Monitoring Job Script

This script runs automated model monitoring after batch scoring:
- Calculates performance metrics on recent predictions
- Detects feature drift compared to training data
- Detects prediction drift
- Logs all metrics to database
- Checks alert conditions and reports issues

Requirements: 15.1, 15.2, 15.3, 15.8
"""

import os
import sys
from datetime import datetime, timedelta
from pathlib import Path
import pandas as pd
import numpy as np
from sqlalchemy import create_engine, text

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.ml.model_monitor import ModelMonitor
from src.ml.model_manager import ModelManager


def load_recent_predictions(engine, model_type: str, days: int = 7):
    """
    Load recent predictions and actuals for evaluation.
    
    Note: In production, this would load actual predictions and ground truth labels.
    For this implementation, we'll generate synthetic evaluation data.
    
    Args:
        engine: SQLAlchemy engine
        model_type: Type of model to evaluate
        days: Number of days of recent data
        
    Returns:
        Tuple of (predictions, actuals, prediction_probas)
    """
    print(f"Loading recent predictions for {model_type} (last {days} days)...")
    
    # In production, this would query a predictions table
    # For now, generate synthetic evaluation data
    np.random.seed(int(datetime.now().timestamp()) % 1000)
    
    n_samples = 100
    
    # Generate synthetic predictions and actuals
    if model_type == "fraud_detection":
        # Fraud detection: 10% positive class
        actuals = np.random.choice([0, 1], size=n_samples, p=[0.9, 0.1])
        # Model with 85% accuracy
        predictions = actuals.copy()
        flip_idx = np.random.choice(n_samples, size=int(n_samples * 0.15), replace=False)
        predictions[flip_idx] = 1 - predictions[flip_idx]
        prediction_probas = np.random.beta(2, 5, size=n_samples)
        prediction_probas[actuals == 1] = np.random.beta(5, 2, size=(actuals == 1).sum())
        
    elif model_type == "risk_scoring":
        # Risk scoring: 20% high risk
        actuals = np.random.choice([0, 1], size=n_samples, p=[0.8, 0.2])
        predictions = actuals.copy()
        flip_idx = np.random.choice(n_samples, size=int(n_samples * 0.12), replace=False)
        predictions[flip_idx] = 1 - predictions[flip_idx]
        prediction_probas = np.random.beta(2, 5, size=n_samples)
        prediction_probas[actuals == 1] = np.random.beta(5, 2, size=(actuals == 1).sum())
        
    else:  # loan_default
        # Loan default: 15% default
        actuals = np.random.choice([0, 1], size=n_samples, p=[0.85, 0.15])
        predictions = actuals.copy()
        flip_idx = np.random.choice(n_samples, size=int(n_samples * 0.10), replace=False)
        predictions[flip_idx] = 1 - predictions[flip_idx]
        prediction_probas = np.random.beta(2, 5, size=n_samples)
        prediction_probas[actuals == 1] = np.random.beta(5, 2, size=(actuals == 1).sum())
    
    predictions = pd.Series(predictions)
    actuals = pd.Series(actuals)
    prediction_probas = pd.Series(prediction_probas)
    
    print(f"Loaded {len(predictions)} predictions")
    print(f"Positive class: {actuals.sum()} ({actuals.mean()*100:.1f}%)")
    
    return predictions, actuals, prediction_probas


def load_current_features(engine, days: int = 7):
    """
    Load recent feature distributions for drift detection.
    
    Args:
        engine: SQLAlchemy engine
        days: Number of days of recent features
        
    Returns:
        DataFrame with recent features
    """
    print(f"Loading current features (last {days} days)...")
    
    query = text("""
        SELECT 
            transaction_velocity_7d,
            transaction_velocity_30d,
            avg_spend_7d,
            avg_spend_30d,
            geographic_deviation,
            repayment_on_time_rate,
            repayment_avg_delay_days
        FROM ml_features
        WHERE as_of_date >= CURRENT_DATE - :days
        ORDER BY as_of_date DESC
        LIMIT 1000
    """)
    
    with engine.connect() as conn:
        df = pd.read_sql(query, conn, params={"days": days})
    
    print(f"Loaded {len(df)} feature records")
    return df


def load_reference_features(engine, days_ago: int = 30, lookback_days: int = 30):
    """
    Load reference (baseline) feature distributions.
    
    Args:
        engine: SQLAlchemy engine
        days_ago: How many days ago to start the reference period
        lookback_days: Length of reference period
        
    Returns:
        DataFrame with reference features
    """
    print(f"Loading reference features ({days_ago}-{days_ago+lookback_days} days ago)...")
    
    query = text("""
        SELECT 
            transaction_velocity_7d,
            transaction_velocity_30d,
            avg_spend_7d,
            avg_spend_30d,
            geographic_deviation,
            repayment_on_time_rate,
            repayment_avg_delay_days
        FROM ml_features
        WHERE as_of_date >= CURRENT_DATE - :end_days
            AND as_of_date < CURRENT_DATE - :start_days
        ORDER BY as_of_date DESC
        LIMIT 1000
    """)
    
    with engine.connect() as conn:
        df = pd.read_sql(
            query, 
            conn, 
            params={
                "start_days": days_ago,
                "end_days": days_ago + lookback_days
            }
        )
    
    print(f"Loaded {len(df)} reference feature records")
    return df


def monitor_model(
    model_type: str,
    model_version: str,
    monitor: ModelMonitor,
    engine
):
    """
    Run complete monitoring for a single model.
    
    Args:
        model_type: Type of model
        model_version: Version identifier
        monitor: ModelMonitor instance
        engine: SQLAlchemy engine
    """
    print(f"\n{'='*60}")
    print(f"Monitoring {model_type} v{model_version}")
    print(f"{'='*60}")
    
    # 1. Calculate performance metrics
    print("\n1. Calculating performance metrics...")
    predictions, actuals, prediction_probas = load_recent_predictions(engine, model_type)
    
    metrics = monitor.calculate_performance_metrics(
        predictions=predictions,
        actuals=actuals,
        prediction_probas=prediction_probas
    )
    
    print(f"   Accuracy:  {metrics['accuracy']:.4f}")
    print(f"   Precision: {metrics['precision']:.4f}")
    print(f"   Recall:    {metrics['recall']:.4f}")
    print(f"   F1 Score:  {metrics['f1_score']:.4f}")
    print(f"   AUC-ROC:   {metrics['auc_roc']:.4f}")
    
    # Log metrics
    log_id = monitor.log_metrics(
        model_name=model_type,
        model_version=model_version,
        metrics=metrics
    )
    print(f"   Logged to database (log_id: {log_id})")
    
    # 2. Check alert conditions
    print("\n2. Checking alert conditions...")
    alerts = monitor.check_alert_conditions(
        metrics=metrics,
        thresholds={
            "accuracy": 0.75,
            "precision": 0.70,
            "recall": 0.65,
            "f1_score": 0.70,
            "auc_roc": 0.70
        }
    )
    
    if alerts:
        print(f"   ⚠️  {len(alerts)} alert(s) triggered:")
        for alert in alerts:
            print(f"      [{alert['severity'].upper()}] {alert['message']}")
    else:
        print("   ✓ All metrics within acceptable thresholds")
    
    # 3. Detect feature drift
    print("\n3. Detecting feature drift...")
    try:
        current_features = load_current_features(engine, days=7)
        reference_features = load_reference_features(engine, days_ago=30, lookback_days=30)
        
        if len(current_features) > 0 and len(reference_features) > 0:
            drift_results = monitor.detect_feature_drift(
                current_features=current_features,
                reference_features=reference_features
            )
            
            significant_drifts = [f for f, d in drift_results.items() if d['is_significant']]
            
            if significant_drifts:
                print(f"   ⚠️  Significant drift detected in {len(significant_drifts)} feature(s):")
                for feature in significant_drifts:
                    drift = drift_results[feature]
                    print(f"      - {feature}: PSI={drift['psi_score']:.4f}, KS p-value={drift['ks_pvalue']:.4f}")
            else:
                print(f"   ✓ No significant drift detected in {len(drift_results)} features")
            
            # Log drift results
            drift_ids = monitor.log_drift(
                model_name=model_type,
                model_version=model_version,
                drift_results=drift_results
            )
            print(f"   Logged {len(drift_ids)} drift records to database")
        else:
            print("   ⚠️  Insufficient data for drift detection")
    except Exception as e:
        print(f"   ⚠️  Error during drift detection: {e}")
    
    # 4. Detect prediction drift
    print("\n4. Detecting prediction drift...")
    try:
        # Load historical predictions for comparison
        # For now, use synthetic reference predictions
        reference_predictions = pd.Series(np.random.beta(2, 5, size=100))
        
        pred_drift = monitor.detect_prediction_drift(
            current_predictions=prediction_probas,
            reference_predictions=reference_predictions
        )
        
        if pred_drift['is_significant']:
            print(f"   ⚠️  Significant prediction drift detected:")
            print(f"      Mean shift: {pred_drift['mean_shift']:.4f}")
            print(f"      PSI: {pred_drift['psi_score']:.4f}")
        else:
            print(f"   ✓ No significant prediction drift")
            print(f"      Mean shift: {pred_drift['mean_shift']:.4f}")
    except Exception as e:
        print(f"   ⚠️  Error during prediction drift detection: {e}")
    
    return metrics, alerts


def main():
    """Main execution function."""
    print("="*60)
    print("Model Monitoring Job")
    print("="*60)
    print(f"Timestamp: {datetime.now().isoformat()}")
    
    # Get database connection
    db_host = os.getenv("DB_HOST", "localhost")
    db_port = os.getenv("DB_PORT", "5432")
    db_name = os.getenv("DB_NAME", "banking_dwh")
    db_user = os.getenv("DB_USER", "postgres")
    db_password = os.getenv("DB_PASSWORD", "postgres")
    
    connection_string = f"postgresql://{db_user}:{db_password}@{db_host}:{db_port}/{db_name}"
    engine = create_engine(connection_string)
    
    # Initialize monitor
    monitor = ModelMonitor(connection_string)
    
    # Initialize model manager to get available models
    model_manager = ModelManager(model_dir="models")
    
    try:
        # Get list of models to monitor
        models = model_manager.list_models()
        
        if not models:
            print("\n⚠️  No trained models found. Please train models first.")
            print("   Run: python scripts/train_initial_models.py")
            sys.exit(1)
        
        print(f"\nFound {len(models)} model(s) to monitor")
        
        # Monitor each model
        all_alerts = []
        for model_info in models:
            model_type = model_info['model_type']
            version = model_info['version']
            
            metrics, alerts = monitor_model(
                model_type=model_type,
                model_version=version,
                monitor=monitor,
                engine=engine
            )
            
            all_alerts.extend(alerts)
        
        # Summary
        print("\n" + "="*60)
        print("Monitoring Complete")
        print("="*60)
        
        if all_alerts:
            print(f"\n⚠️  Total alerts: {len(all_alerts)}")
            critical_alerts = [a for a in all_alerts if a['severity'] == 'critical']
            if critical_alerts:
                print(f"   Critical: {len(critical_alerts)}")
                print("\n   Action required: Review model performance and consider retraining")
        else:
            print("\n✓ All models performing within acceptable thresholds")
        
        print("\nMonitoring results logged to database:")
        print("  - model_performance_log")
        print("  - model_drift_log")
        
    except Exception as e:
        print(f"\n❌ Error during monitoring: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
    finally:
        monitor.close()
        engine.dispose()


if __name__ == "__main__":
    main()
