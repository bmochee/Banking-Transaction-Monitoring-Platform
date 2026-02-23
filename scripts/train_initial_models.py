"""
Train Initial ML Models Script

This script trains the initial versions (v1.0) of all three ML models:
- Fraud detection model
- Customer risk scoring model  
- Loan default prediction model

Requirements: 10.1, 10.2, 10.3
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

from src.ml.model_manager import ModelManager
from src.ml.feature_engineer import FeatureEngineer


def load_training_data(engine, as_of_date: datetime, lookback_days: int = 90):
    """
    Load training data from data warehouse.
    
    Args:
        engine: SQLAlchemy engine
        as_of_date: Date to generate features as of
        lookback_days: Days of historical data to include
        
    Returns:
        Tuple of (features_df, labels_dict)
    """
    print(f"Loading training data as of {as_of_date.date()}...")
    
    # Get list of customers
    customer_query = text("""
        SELECT DISTINCT customer_id
        FROM dim_customer
        WHERE is_current = TRUE
        LIMIT 1000
    """)
    
    with engine.connect() as conn:
        customers = pd.read_sql(customer_query, conn)
    
    customer_ids = customers['customer_id'].tolist()
    print(f"Found {len(customer_ids)} customers")
    
    # Generate features
    print("Generating features...")
    feature_engineer = FeatureEngineer(str(engine.url))
    features = feature_engineer.generate_feature_set(customer_ids, as_of_date)
    feature_engineer.close()
    
    print(f"Generated {len(features)} feature records")
    
    # Generate synthetic labels for demonstration
    # In production, these would come from actual fraud cases, risk assessments, and loan outcomes
    print("Generating synthetic labels...")
    
    np.random.seed(42)
    
    # Fraud labels: Higher velocity and spend = higher fraud probability
    fraud_score = (
        features['transaction_velocity_7d'] / (features['transaction_velocity_30d'] + 1) +
        features['avg_spend_7d'] / (features['avg_spend_30d'] + 1) +
        features['geographic_deviation'] / 100
    )
    fraud_labels = (fraud_score > fraud_score.quantile(0.9)).astype(int)
    
    # Risk labels: Higher velocity and geographic deviation = higher risk
    risk_score = (
        features['transaction_velocity_30d'] / 10 +
        features['geographic_deviation'] / 50
    )
    risk_labels = (risk_score > risk_score.quantile(0.8)).astype(int)
    
    # Default labels: Lower spend and higher velocity = higher default risk
    default_score = (
        features['transaction_velocity_30d'] / (features['avg_spend_30d'] + 1) * 100
    )
    default_labels = (default_score > default_score.quantile(0.85)).astype(int)
    
    labels = {
        'fraud_detection': fraud_labels,
        'risk_scoring': risk_labels,
        'loan_default': default_labels
    }
    
    print(f"Fraud cases: {fraud_labels.sum()} ({fraud_labels.mean()*100:.1f}%)")
    print(f"High risk: {risk_labels.sum()} ({risk_labels.mean()*100:.1f}%)")
    print(f"Default risk: {default_labels.sum()} ({default_labels.mean()*100:.1f}%)")
    
    return features, labels


def train_and_save_models(features: pd.DataFrame, labels: dict, model_manager: ModelManager):
    """
    Train all three models and save with version 1.0.
    
    Args:
        features: Feature DataFrame
        labels: Dictionary of label Series for each model type
        model_manager: ModelManager instance
    """
    # Prepare features (drop non-feature columns)
    feature_cols = [
        'transaction_velocity_7d',
        'transaction_velocity_30d',
        'avg_spend_7d',
        'avg_spend_30d',
        'geographic_deviation',
        'repayment_on_time_rate',
        'repayment_avg_delay_days'
    ]
    
    X = features[feature_cols].fillna(0)  # Fill NaN with 0 for training
    
    # Add timestamp column for temporal ordering
    X['as_of_date'] = pd.to_datetime(features['as_of_date'])
    
    results = {}
    
    # Train each model type
    for model_type, y in labels.items():
        print(f"\n{'='*60}")
        print(f"Training {model_type} model...")
        print(f"{'='*60}")
        
        # Train model
        model, metrics = model_manager.train_model(
            model_type=model_type,
            features=X.copy(),
            labels=y,
            timestamp_column='as_of_date'
        )
        
        # Print metrics
        print(f"\nValidation Metrics:")
        print(f"  Accuracy:  {metrics['accuracy']:.4f}")
        print(f"  Precision: {metrics['precision']:.4f}")
        print(f"  Recall:    {metrics['recall']:.4f}")
        print(f"  F1 Score:  {metrics['f1_score']:.4f}")
        print(f"  AUC-ROC:   {metrics['auc_roc']:.4f}")
        print(f"  Train size: {metrics['train_size']}")
        print(f"  Val size:   {metrics['val_size']}")
        
        # Prepare metadata
        metadata = {
            "metrics": metrics,
            "training_date": datetime.now().isoformat(),
            "feature_columns": feature_cols,
            "n_samples": len(X),
            "class_distribution": {
                "positive": int(y.sum()),
                "negative": int(len(y) - y.sum())
            }
        }
        
        # Save model with version 1.0
        model_path = model_manager.save_model(
            model=model,
            model_type=model_type,
            version="1.0",
            metadata=metadata
        )
        
        print(f"\nModel saved to: {model_path}")
        
        results[model_type] = {
            "model": model,
            "metrics": metrics,
            "path": model_path
        }
    
    return results


def main():
    """Main execution function."""
    print("="*60)
    print("Training Initial ML Models (v1.0)")
    print("="*60)
    
    # Get database connection
    db_host = os.getenv("DB_HOST", "localhost")
    db_port = os.getenv("DB_PORT", "5432")
    db_name = os.getenv("DB_NAME", "banking_dwh")
    db_user = os.getenv("DB_USER", "postgres")
    db_password = os.getenv("DB_PASSWORD", "postgres")
    
    connection_string = f"postgresql://{db_user}:{db_password}@{db_host}:{db_port}/{db_name}"
    engine = create_engine(connection_string)
    
    # Initialize model manager
    model_manager = ModelManager(model_dir="models")
    
    try:
        # Load training data (use data as of 30 days ago to have recent data for validation)
        as_of_date = datetime.now() - timedelta(days=30)
        features, labels = load_training_data(engine, as_of_date)
        
        # Train and save models
        results = train_and_save_models(features, labels, model_manager)
        
        print("\n" + "="*60)
        print("Training Complete!")
        print("="*60)
        print("\nTrained models:")
        for model_type, result in results.items():
            print(f"  - {model_type} v1.0: {result['path']}")
        
        print("\nYou can now use these models for batch scoring.")
        
    except Exception as e:
        print(f"\nError during training: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
