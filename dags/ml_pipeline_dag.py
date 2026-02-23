"""
ML Pipeline DAG for Banking Transaction Monitoring Platform

This DAG orchestrates machine learning model training and scoring pipelines.
- Model training: Weekly on Sundays at 6:00 AM
- Batch scoring: Daily at 5:00 AM
- Model monitoring: After each scoring run

Schedule: Daily at 5:00 AM (scoring), Weekly on Sundays at 6:00 AM (training)
Retry Policy: 3 retries with exponential backoff
"""

import os
import sys
from datetime import datetime, timedelta
from pathlib import Path

from airflow import DAG
from airflow.operators.python import PythonOperator, BranchPythonOperator
from airflow.models import Variable
from airflow.utils.dates import days_ago

# Add src directory to Python path for imports
sys.path.insert(0, '/opt/airflow')

# Default arguments for all tasks
default_args = {
    'owner': 'banking-platform',
    'depends_on_past': False,
    'email': [os.getenv('ALERT_EMAIL_TO', 'admin@banking-platform.com')],
    'email_on_failure': True,
    'email_on_retry': False,
    'retries': 3,
    'retry_delay': timedelta(minutes=5),
    'retry_exponential_backoff': True,
    'max_retry_delay': timedelta(minutes=30),
}

# Create DAG
dag = DAG(
    'ml_pipeline_dag',
    default_args=default_args,
    description='ML model training and scoring pipeline',
    schedule_interval='0 5 * * *',  # Daily at 5:00 AM
    start_date=days_ago(1),
    catchup=False,
    tags=['ml', 'training', 'scoring', 'daily'],
)


def decide_training_or_scoring(**context):
    """
    Decide whether to run training or scoring
    
    Training runs weekly on Sundays, scoring runs daily.
    """
    execution_date = context['execution_date']
    
    # Check if it's Sunday (day 6 in Python's weekday())
    is_sunday = execution_date.weekday() == 6
    
    print("=" * 60)
    print("TASK: Decide Training or Scoring")
    print("=" * 60)
    print(f"Execution date: {execution_date}")
    print(f"Day of week: {execution_date.strftime('%A')}")
    print(f"Is Sunday: {is_sunday}")
    
    if is_sunday:
        print("Decision: Run model training")
        print("=" * 60)
        return 'train_fraud_model'
    else:
        print("Decision: Run batch scoring")
        print("=" * 60)
        return 'batch_score'


def train_fraud_model(**context):
    """
    Train fraud detection model
    
    This task trains a fraud detection model using engineered features.
    """
    from src.ml.model_manager import ModelManager
    from src.storage.data_warehouse import DataWarehouse
    import pandas as pd
    
    print("=" * 60)
    print("TASK: Train Fraud Detection Model")
    print("=" * 60)
    
    # Initialize components
    db_url = f"postgresql://{os.getenv('POSTGRES_USER')}:{os.getenv('POSTGRES_PASSWORD')}@" \
             f"{os.getenv('POSTGRES_HOST')}/{os.getenv('POSTGRES_DB')}"
    
    warehouse = DataWarehouse(db_url)
    models_path = Variable.get('models_path', '/opt/airflow/models')
    manager = ModelManager(model_dir=models_path)
    
    # Load features and labels
    print("Loading training data...")
    query = """
        SELECT 
            customer_id,
            as_of_date,
            transaction_velocity_7d,
            transaction_velocity_30d,
            avg_spend_7d,
            avg_spend_30d,
            geographic_deviation,
            repayment_on_time_rate,
            repayment_avg_delay_days
        FROM ml_features
        ORDER BY as_of_date
    """
    
    features_df = pd.read_sql(query, warehouse.engine)
    print(f"Loaded {len(features_df)} feature records")
    
    # For fraud detection, we need labels (this is a placeholder - in production, 
    # you would have actual fraud labels)
    # Here we'll create synthetic labels based on suspicious patterns
    features_df['is_fraud'] = (
        (features_df['transaction_velocity_7d'] > features_df['transaction_velocity_7d'].quantile(0.95)) |
        (features_df['geographic_deviation'] > features_df['geographic_deviation'].quantile(0.95))
    ).astype(int)
    
    # Prepare features and labels
    feature_columns = [
        'transaction_velocity_7d', 'transaction_velocity_30d',
        'avg_spend_7d', 'avg_spend_30d', 'geographic_deviation',
        'repayment_on_time_rate', 'repayment_avg_delay_days'
    ]
    
    X = features_df[feature_columns].fillna(0)
    y = features_df['is_fraud']
    
    print(f"Training set size: {len(X)}")
    print(f"Fraud rate: {y.mean():.2%}")
    
    # Train model
    print("\nTraining fraud detection model...")
    model_config = {
        'model_type': 'random_forest',
        'n_estimators': 100,
        'max_depth': 10,
        'random_state': 42
    }
    
    model = manager.train_model(
        model_type='fraud_detection',
        features=X,
        labels=y,
        config=model_config
    )
    
    # Save model
    version = context['execution_date'].strftime('%Y%m%d')
    metadata = {
        'training_date': str(context['execution_date'].date()),
        'training_samples': len(X),
        'fraud_rate': float(y.mean()),
        'features': feature_columns
    }
    
    manager.save_model(model, 'fraud_detection', version, metadata)
    
    print(f"\n✓ Fraud detection model trained and saved (version: {version})")
    print("=" * 60)


def train_risk_model(**context):
    """
    Train customer risk scoring model
    
    This task trains a risk scoring model to assess customer risk levels.
    """
    from src.ml.model_manager import ModelManager
    from src.storage.data_warehouse import DataWarehouse
    import pandas as pd
    
    print("=" * 60)
    print("TASK: Train Risk Scoring Model")
    print("=" * 60)
    
    # Initialize components
    db_url = f"postgresql://{os.getenv('POSTGRES_USER')}:{os.getenv('POSTGRES_PASSWORD')}@" \
             f"{os.getenv('POSTGRES_HOST')}/{os.getenv('POSTGRES_DB')}"
    
    warehouse = DataWarehouse(db_url)
    models_path = Variable.get('models_path', '/opt/airflow/models')
    manager = ModelManager(model_dir=models_path)
    
    # Load features
    print("Loading training data...")
    query = """
        SELECT 
            f.*,
            c.risk_rating
        FROM ml_features f
        JOIN dim_customer c ON f.customer_id = c.customer_id AND c.is_current = true
        ORDER BY f.as_of_date
    """
    
    features_df = pd.read_sql(query, warehouse.engine)
    print(f"Loaded {len(features_df)} feature records")
    
    # Map risk ratings to numeric values
    risk_mapping = {'low': 0, 'medium': 1, 'high': 2}
    features_df['risk_score'] = features_df['risk_rating'].map(risk_mapping).fillna(1)
    
    # Prepare features and labels
    feature_columns = [
        'transaction_velocity_7d', 'transaction_velocity_30d',
        'avg_spend_7d', 'avg_spend_30d', 'geographic_deviation',
        'repayment_on_time_rate', 'repayment_avg_delay_days'
    ]
    
    X = features_df[feature_columns].fillna(0)
    y = features_df['risk_score']
    
    print(f"Training set size: {len(X)}")
    print(f"Risk distribution: {y.value_counts().to_dict()}")
    
    # Train model
    print("\nTraining risk scoring model...")
    model_config = {
        'model_type': 'gradient_boosting',
        'n_estimators': 100,
        'learning_rate': 0.1,
        'random_state': 42
    }
    
    model = manager.train_model(
        model_type='risk_scoring',
        features=X,
        labels=y,
        config=model_config
    )
    
    # Save model
    version = context['execution_date'].strftime('%Y%m%d')
    metadata = {
        'training_date': str(context['execution_date'].date()),
        'training_samples': len(X),
        'features': feature_columns
    }
    
    manager.save_model(model, 'risk_scoring', version, metadata)
    
    print(f"\n✓ Risk scoring model trained and saved (version: {version})")
    print("=" * 60)


def train_default_model(**context):
    """
    Train loan default prediction model
    
    This task trains a model to predict loan defaults.
    """
    from src.ml.model_manager import ModelManager
    from src.storage.data_warehouse import DataWarehouse
    import pandas as pd
    
    print("=" * 60)
    print("TASK: Train Default Prediction Model")
    print("=" * 60)
    
    # Initialize components
    db_url = f"postgresql://{os.getenv('POSTGRES_USER')}:{os.getenv('POSTGRES_PASSWORD')}@" \
             f"{os.getenv('POSTGRES_HOST')}/{os.getenv('POSTGRES_DB')}"
    
    warehouse = DataWarehouse(db_url)
    models_path = Variable.get('models_path', '/opt/airflow/models')
    manager = ModelManager(model_dir=models_path)
    
    # Load features with loan data
    print("Loading training data...")
    query = """
        SELECT 
            f.*,
            l.default_flag
        FROM ml_features f
        JOIN loans l ON f.customer_id = l.customer_id
        WHERE f.repayment_on_time_rate IS NOT NULL
        ORDER BY f.as_of_date
    """
    
    try:
        features_df = pd.read_sql(query, warehouse.engine)
        print(f"Loaded {len(features_df)} feature records with loan data")
    except Exception as e:
        print(f"Warning: Could not load loan data: {e}")
        print("Skipping default prediction model training")
        return
    
    if len(features_df) == 0:
        print("No loan data available. Skipping default prediction model training")
        return
    
    # Prepare features and labels
    feature_columns = [
        'transaction_velocity_7d', 'transaction_velocity_30d',
        'avg_spend_7d', 'avg_spend_30d', 'geographic_deviation',
        'repayment_on_time_rate', 'repayment_avg_delay_days'
    ]
    
    X = features_df[feature_columns].fillna(0)
    y = features_df['default_flag']
    
    print(f"Training set size: {len(X)}")
    print(f"Default rate: {y.mean():.2%}")
    
    # Train model
    print("\nTraining default prediction model...")
    model_config = {
        'model_type': 'xgboost',
        'n_estimators': 100,
        'max_depth': 6,
        'random_state': 42
    }
    
    model = manager.train_model(
        model_type='default_prediction',
        features=X,
        labels=y,
        config=model_config
    )
    
    # Save model
    version = context['execution_date'].strftime('%Y%m%d')
    metadata = {
        'training_date': str(context['execution_date'].date()),
        'training_samples': len(X),
        'default_rate': float(y.mean()),
        'features': feature_columns
    }
    
    manager.save_model(model, 'default_prediction', version, metadata)
    
    print(f"\n✓ Default prediction model trained and saved (version: {version})")
    print("=" * 60)


def batch_score(**context):
    """
    Batch score new transactions and customers
    
    This task generates predictions for all customers using the latest models.
    """
    from src.ml.model_manager import ModelManager
    from src.storage.data_warehouse import DataWarehouse
    import pandas as pd
    
    print("=" * 60)
    print("TASK: Batch Score")
    print("=" * 60)
    
    # Initialize components
    db_url = f"postgresql://{os.getenv('POSTGRES_USER')}:{os.getenv('POSTGRES_PASSWORD')}@" \
             f"{os.getenv('POSTGRES_HOST')}/{os.getenv('POSTGRES_DB')}"
    
    warehouse = DataWarehouse(db_url)
    models_path = Variable.get('models_path', '/opt/airflow/models')
    manager = ModelManager(model_dir=models_path)
    
    # Load latest features
    print("Loading features for scoring...")
    query = """
        SELECT *
        FROM ml_features
        WHERE as_of_date = (SELECT MAX(as_of_date) FROM ml_features)
    """
    
    features_df = pd.read_sql(query, warehouse.engine)
    print(f"Loaded {len(features_df)} feature records")
    
    if len(features_df) == 0:
        print("No features available for scoring. Skipping.")
        return
    
    # Prepare features
    feature_columns = [
        'transaction_velocity_7d', 'transaction_velocity_30d',
        'avg_spend_7d', 'avg_spend_30d', 'geographic_deviation',
        'repayment_on_time_rate', 'repayment_avg_delay_days'
    ]
    
    X = features_df[feature_columns].fillna(0)
    
    # Load and score with fraud detection model
    print("\nScoring with fraud detection model...")
    try:
        fraud_model = manager.load_model('fraud_detection', 'latest')
        fraud_predictions = manager.batch_predict(fraud_model, X)
        features_df['fraud_score'] = fraud_predictions
        print(f"  ✓ Generated {len(fraud_predictions)} fraud predictions")
    except Exception as e:
        print(f"  Warning: Could not score with fraud model: {e}")
        features_df['fraud_score'] = 0.0
    
    # Load and score with risk scoring model
    print("\nScoring with risk scoring model...")
    try:
        risk_model = manager.load_model('risk_scoring', 'latest')
        risk_predictions = manager.batch_predict(risk_model, X)
        features_df['risk_score'] = risk_predictions
        print(f"  ✓ Generated {len(risk_predictions)} risk predictions")
    except Exception as e:
        print(f"  Warning: Could not score with risk model: {e}")
        features_df['risk_score'] = 1.0
    
    # Save predictions
    predictions_df = features_df[['customer_id', 'as_of_date', 'fraud_score', 'risk_score']]
    predictions_df['scored_at'] = datetime.now()
    
    predictions_df.to_sql(
        'ml_predictions',
        warehouse.engine,
        if_exists='append',
        index=False,
        method='multi'
    )
    
    print(f"\n✓ Saved {len(predictions_df)} predictions to ml_predictions table")
    print("=" * 60)


def monitor_performance(**context):
    """
    Monitor model performance metrics
    
    This task calculates and logs model performance metrics.
    """
    from src.ml.model_monitor import ModelMonitor
    from src.storage.data_warehouse import DataWarehouse
    import pandas as pd
    
    print("=" * 60)
    print("TASK: Monitor Model Performance")
    print("=" * 60)
    
    # Initialize components
    db_url = f"postgresql://{os.getenv('POSTGRES_USER')}:{os.getenv('POSTGRES_PASSWORD')}@" \
             f"{os.getenv('POSTGRES_HOST')}/{os.getenv('POSTGRES_DB')}"
    
    warehouse = DataWarehouse(db_url)
    monitor = ModelMonitor(db_url)
    
    # Get recent predictions and actuals (if available)
    print("Calculating performance metrics...")
    
    # For fraud detection model
    try:
        query = """
            SELECT 
                p.fraud_score as prediction,
                CASE 
                    WHEN f.transaction_velocity_7d > (SELECT percentile_cont(0.95) WITHIN GROUP (ORDER BY transaction_velocity_7d) FROM ml_features)
                    THEN 1 ELSE 0 
                END as actual
            FROM ml_predictions p
            JOIN ml_features f ON p.customer_id = f.customer_id AND p.as_of_date = f.as_of_date
            WHERE p.scored_at >= NOW() - INTERVAL '7 days'
        """
        
        results_df = pd.read_sql(query, warehouse.engine)
        
        if len(results_df) > 0:
            # Convert probabilities to binary predictions
            predictions = (results_df['prediction'] > 0.5).astype(int)
            actuals = results_df['actual']
            
            metrics = monitor.calculate_performance_metrics(predictions, actuals)
            
            # Log metrics
            monitor.log_metrics(
                model_name='fraud_detection',
                model_version='latest',
                metrics=metrics,
                timestamp=datetime.now()
            )
            
            print(f"\nFraud Detection Model Metrics:")
            print(f"  Accuracy: {metrics.get('accuracy', 0):.4f}")
            print(f"  Precision: {metrics.get('precision', 0):.4f}")
            print(f"  Recall: {metrics.get('recall', 0):.4f}")
            print(f"  F1 Score: {metrics.get('f1_score', 0):.4f}")
        else:
            print("No recent predictions available for performance monitoring")
    
    except Exception as e:
        print(f"Warning: Could not calculate performance metrics: {e}")
    
    print("\n✓ Performance monitoring completed")
    print("=" * 60)


def check_drift(**context):
    """
    Check for feature and prediction drift
    
    This task detects distribution shifts in features and predictions.
    """
    from src.ml.model_monitor import ModelMonitor
    from src.storage.data_warehouse import DataWarehouse
    import pandas as pd
    
    print("=" * 60)
    print("TASK: Check for Drift")
    print("=" * 60)
    
    # Initialize components
    db_url = f"postgresql://{os.getenv('POSTGRES_USER')}:{os.getenv('POSTGRES_PASSWORD')}@" \
             f"{os.getenv('POSTGRES_HOST')}/{os.getenv('POSTGRES_DB')}"
    
    warehouse = DataWarehouse(db_url)
    monitor = ModelMonitor(db_url)
    
    # Get current and reference feature distributions
    print("Checking for feature drift...")
    
    try:
        # Current features (last 7 days)
        current_query = """
            SELECT *
            FROM ml_features
            WHERE as_of_date >= CURRENT_DATE - INTERVAL '7 days'
        """
        current_features = pd.read_sql(current_query, warehouse.engine)
        
        # Reference features (30-60 days ago)
        reference_query = """
            SELECT *
            FROM ml_features
            WHERE as_of_date BETWEEN CURRENT_DATE - INTERVAL '60 days' AND CURRENT_DATE - INTERVAL '30 days'
        """
        reference_features = pd.read_sql(reference_query, warehouse.engine)
        
        if len(current_features) > 0 and len(reference_features) > 0:
            # Detect drift
            drift_results = monitor.detect_feature_drift(current_features, reference_features)
            
            print(f"\nFeature Drift Results:")
            for feature, drift_score in drift_results.items():
                status = "⚠ DRIFT DETECTED" if drift_score > 0.1 else "✓ No drift"
                print(f"  {feature}: {drift_score:.4f} - {status}")
            
            # Log significant drift
            for feature, drift_score in drift_results.items():
                if drift_score > 0.1:
                    monitor.log_drift(
                        model_name='fraud_detection',
                        model_version='latest',
                        drift_type='feature_drift',
                        feature_name=feature,
                        drift_score=drift_score,
                        is_significant=True
                    )
        else:
            print("Insufficient data for drift detection")
    
    except Exception as e:
        print(f"Warning: Could not check for drift: {e}")
    
    print("\n✓ Drift checking completed")
    print("=" * 60)


def check_features_data(**context):
    """
    Check if feature engineering has completed and data is available.
    
    This is a simpler alternative to ExternalTaskSensor that just verifies
    features exist in the ml_features table.
    """
    from src.storage.data_warehouse import DataWarehouse
    import pandas as pd
    
    print("=" * 60)
    print("TASK: Check Features Data Availability")
    print("=" * 60)
    
    # Initialize warehouse
    db_url = f"postgresql://{os.getenv('POSTGRES_USER')}:{os.getenv('POSTGRES_PASSWORD')}@" \
             f"{os.getenv('POSTGRES_HOST')}/{os.getenv('POSTGRES_DB')}"
    
    warehouse = DataWarehouse(db_url)
    
    # Check if we have feature data
    query = "SELECT COUNT(*) as count FROM ml_features"
    result = pd.read_sql(query, warehouse.engine)
    count = result['count'].iloc[0]
    
    print(f"Found {count} feature records in warehouse")
    
    if count == 0:
        raise ValueError("No feature data found in warehouse. Feature engineering must run first.")
    
    print("✓ Feature data is available")
    print("=" * 60)


# Check for feature data availability
wait_for_features = PythonOperator(
    task_id='wait_for_features',
    python_callable=check_features_data,
    provide_context=True,
    dag=dag,
)

# Branching task to decide training or scoring
decide_task = BranchPythonOperator(
    task_id='decide_training_or_scoring',
    python_callable=decide_training_or_scoring,
    provide_context=True,
    dag=dag,
)

# Training tasks
train_fraud_task = PythonOperator(
    task_id='train_fraud_model',
    python_callable=train_fraud_model,
    provide_context=True,
    dag=dag,
)

train_risk_task = PythonOperator(
    task_id='train_risk_model',
    python_callable=train_risk_model,
    provide_context=True,
    dag=dag,
)

train_default_task = PythonOperator(
    task_id='train_default_model',
    python_callable=train_default_model,
    provide_context=True,
    dag=dag,
)

# Scoring task
score_task = PythonOperator(
    task_id='batch_score',
    python_callable=batch_score,
    provide_context=True,
    trigger_rule='none_failed_min_one_success',  # Run after either training or direct from decide
    dag=dag,
)

# Monitoring tasks
monitor_task = PythonOperator(
    task_id='monitor_performance',
    python_callable=monitor_performance,
    provide_context=True,
    dag=dag,
)

drift_task = PythonOperator(
    task_id='check_drift',
    python_callable=check_drift,
    provide_context=True,
    dag=dag,
)

# Set up task dependencies
# Wait for features -> Decide -> Either train all models then score, or just score -> Monitor -> Check drift
wait_for_features >> decide_task
decide_task >> train_fraud_task >> train_risk_task >> train_default_task >> score_task
decide_task >> score_task
score_task >> monitor_task >> drift_task
