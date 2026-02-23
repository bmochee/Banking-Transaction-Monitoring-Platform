# Machine Learning Implementation Guide

## Overview

The Banking Transaction Monitoring Platform includes a complete ML pipeline for fraud detection, risk scoring, and loan default prediction. This document describes the implementation, usage, and monitoring of ML models.

## Components

### 1. Model Manager (`src/ml/model_manager.py`)

The `ModelManager` class handles the complete ML model lifecycle:

**Features:**
- Training with time-based validation splits (prevents data leakage)
- Model versioning and persistence using joblib
- Support for multiple model types (fraud detection, risk scoring, loan default)
- Batch prediction scoring
- Model listing and version management

**Supported Algorithms:**
- Random Forest (fraud detection)
- Gradient Boosting (risk scoring)
- Logistic Regression (loan default)

**Usage Example:**
```python
from src.ml.model_manager import ModelManager

# Initialize
manager = ModelManager(model_dir="models")

# Train model
model, metrics = manager.train_model(
    model_type='fraud_detection',
    features=features_df,
    labels=labels_series,
    timestamp_column='as_of_date'  # For temporal ordering
)

# Save model
model_path = manager.save_model(
    model=model,
    model_type='fraud_detection',
    version='1.0',
    metadata={'metrics': metrics, 'training_date': '2024-01-15'}
)

# Load model
model, metadata = manager.load_model(
    model_type='fraud_detection',
    version='1.0'
)

# Batch prediction
predictions = manager.batch_predict(model, test_features)
```

### 2. Model Monitor (`src/ml/model_monitor.py`)

The `ModelMonitor` class provides comprehensive model monitoring:

**Features:**
- Performance metrics calculation (accuracy, precision, recall, F1, AUC-ROC)
- Feature drift detection using KS test and PSI
- Prediction drift detection for concept drift
- Metrics logging to database
- Alert generation on performance degradation

**Drift Detection Methods:**
- **Kolmogorov-Smirnov (KS) Test**: Statistical test for distribution differences
- **Population Stability Index (PSI)**: Measures distribution shift
  - PSI < 0.1: No significant change
  - PSI 0.1-0.2: Moderate change
  - PSI > 0.2: Significant change

**Usage Example:**
```python
from src.ml.model_monitor import ModelMonitor

# Initialize
monitor = ModelMonitor(connection_string)

# Calculate performance metrics
metrics = monitor.calculate_performance_metrics(
    predictions=predictions,
    actuals=actuals,
    prediction_probas=probabilities
)

# Log metrics to database
log_id = monitor.log_metrics(
    model_name='fraud_detection',
    model_version='1.0',
    metrics=metrics
)

# Detect feature drift
drift_results = monitor.detect_feature_drift(
    current_features=current_df,
    reference_features=reference_df
)

# Check alert conditions
alerts = monitor.check_alert_conditions(
    metrics=metrics,
    thresholds={'accuracy': 0.75, 'f1_score': 0.70}
)
```

### 3. Feature Engineer (`src/ml/feature_engineer.py`)

The `FeatureEngineer` class generates behavioral features for ML models:

**Features Generated:**
- Transaction velocity (7-day and 30-day windows)
- Average spend patterns (7-day and 30-day windows)
- Geographic deviation from typical locations
- Repayment behavior metrics

**Key Property:** All features use strict temporal ordering to prevent data leakage (only historical data before as_of_date).

## Scripts

### Training Script (`scripts/train_initial_models.py`)

Trains initial versions (v1.0) of all three models:

```bash
python scripts/train_initial_models.py
```

**What it does:**
1. Loads customer data from warehouse
2. Generates features using FeatureEngineer
3. Creates synthetic labels for demonstration
4. Trains all three model types
5. Saves models with version 1.0 and metadata

**Output:**
- `models/fraud_detection/fraud_detection_v1.0.joblib`
- `models/risk_scoring/risk_scoring_v1.0.joblib`
- `models/loan_default/loan_default_v1.0.joblib`
- Corresponding metadata files

### Monitoring Script (`scripts/run_model_monitoring.py`)

Runs automated model monitoring:

```bash
python scripts/run_model_monitoring.py
```

**What it does:**
1. Loads recent predictions and actuals
2. Calculates performance metrics
3. Checks alert conditions
4. Detects feature drift
5. Detects prediction drift
6. Logs all results to database

**Database Tables Updated:**
- `model_performance_log`: Performance metrics over time
- `model_drift_log`: Drift detection results

### Test Script (`scripts/test_ml_components.py`)

Tests ML components without requiring database:

```bash
python scripts/test_ml_components.py
```

## Database Schema

### model_performance_log

Stores model performance metrics over time:

```sql
CREATE TABLE model_performance_log (
    log_id BIGSERIAL PRIMARY KEY,
    model_name VARCHAR(100) NOT NULL,
    model_version VARCHAR(50) NOT NULL,
    evaluation_date DATE NOT NULL,
    accuracy NUMERIC(5, 4),
    precision_score NUMERIC(5, 4),
    recall NUMERIC(5, 4),
    f1_score NUMERIC(5, 4),
    auc_roc NUMERIC(5, 4),
    sample_size INTEGER,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

### model_drift_log

Stores drift detection results:

```sql
CREATE TABLE model_drift_log (
    drift_id BIGSERIAL PRIMARY KEY,
    model_name VARCHAR(100) NOT NULL,
    model_version VARCHAR(50) NOT NULL,
    check_date DATE NOT NULL,
    drift_type VARCHAR(50) NOT NULL,
    feature_name VARCHAR(100),
    drift_score NUMERIC(10, 6),
    is_significant BOOLEAN NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

## Model Types

### 1. Fraud Detection Model

**Purpose:** Identify fraudulent transactions

**Algorithm:** Random Forest Classifier

**Features Used:**
- Transaction velocity (7d, 30d)
- Average spend (7d, 30d)
- Geographic deviation
- Repayment behavior

**Target:** Binary classification (fraud / not fraud)

**Performance Thresholds:**
- Accuracy: > 0.75
- Precision: > 0.70
- Recall: > 0.65
- F1 Score: > 0.70

### 2. Risk Scoring Model

**Purpose:** Assess customer risk level

**Algorithm:** Gradient Boosting Classifier

**Features Used:**
- Transaction velocity (7d, 30d)
- Average spend (7d, 30d)
- Geographic deviation
- Repayment behavior

**Target:** Binary classification (high risk / low risk)

**Performance Thresholds:**
- Accuracy: > 0.75
- Precision: > 0.70
- Recall: > 0.65
- F1 Score: > 0.70

### 3. Loan Default Prediction Model

**Purpose:** Predict loan default probability

**Algorithm:** Logistic Regression

**Features Used:**
- Transaction velocity (7d, 30d)
- Average spend (7d, 30d)
- Geographic deviation
- Repayment behavior

**Target:** Binary classification (default / no default)

**Performance Thresholds:**
- Accuracy: > 0.75
- Precision: > 0.70
- Recall: > 0.65
- F1 Score: > 0.70

## Workflow

### Initial Setup

1. **Generate Features:**
   ```bash
   python scripts/generate_features.py
   ```

2. **Train Models:**
   ```bash
   python scripts/train_initial_models.py
   ```

3. **Verify Models:**
   ```bash
   python scripts/test_ml_components.py
   ```

### Regular Operations

1. **Batch Scoring:**
   - Load latest features
   - Load trained model
   - Generate predictions
   - Store predictions for monitoring

2. **Model Monitoring:**
   ```bash
   python scripts/run_model_monitoring.py
   ```
   - Run daily or after each batch scoring
   - Reviews performance metrics
   - Detects drift
   - Generates alerts if needed

3. **Model Retraining:**
   - Triggered when:
     - Performance drops below thresholds
     - Significant drift detected
     - New data patterns emerge
   - Process:
     - Generate fresh features
     - Train new model version
     - Evaluate on validation set
     - Deploy if performance improves

## Monitoring and Alerts

### Alert Conditions

Alerts are triggered when:

1. **Performance Degradation:**
   - Accuracy < 0.75
   - Precision < 0.70
   - Recall < 0.65
   - F1 Score < 0.70
   - AUC-ROC < 0.70

2. **Feature Drift:**
   - PSI > 0.2 for any feature
   - KS test p-value < 0.05

3. **Prediction Drift:**
   - Significant shift in prediction distribution
   - PSI > 0.2 for predictions

### Alert Severity Levels

- **Warning:** Metric below threshold but > 80% of threshold
- **Critical:** Metric below 80% of threshold

## Best Practices

### Training

1. **Always use time-based splits** to prevent data leakage
2. **Include timestamp column** for proper temporal ordering
3. **Save metadata** with each model version
4. **Document training parameters** and data characteristics

### Monitoring

1. **Run monitoring regularly** (daily or after batch scoring)
2. **Review drift reports** to understand data changes
3. **Set appropriate thresholds** based on business requirements
4. **Investigate alerts promptly** to prevent degradation

### Model Versioning

1. **Use semantic versioning** (e.g., 1.0, 1.1, 2.0)
2. **Increment major version** for algorithm changes
3. **Increment minor version** for retraining with same algorithm
4. **Keep multiple versions** for rollback capability

### Feature Engineering

1. **Prevent data leakage** by using only historical data
2. **Document feature definitions** clearly
3. **Monitor feature distributions** over time
4. **Add new features incrementally** and test impact

## Troubleshooting

### Model Performance Issues

**Symptom:** Low accuracy or F1 score

**Possible Causes:**
- Insufficient training data
- Class imbalance
- Feature drift
- Concept drift

**Solutions:**
- Collect more training data
- Use class weighting or resampling
- Retrain with recent data
- Add new features

### Drift Detection

**Symptom:** Significant drift detected

**Possible Causes:**
- Seasonal patterns
- Business changes
- Data quality issues
- Population shift

**Solutions:**
- Analyze drift patterns
- Retrain model with recent data
- Adjust feature engineering
- Update business rules

### Prediction Issues

**Symptom:** Unexpected predictions

**Possible Causes:**
- Missing features
- Feature scaling issues
- Model version mismatch
- Data quality problems

**Solutions:**
- Verify feature completeness
- Check feature preprocessing
- Confirm correct model version
- Validate input data quality

## Requirements Mapping

This implementation satisfies the following requirements:

- **10.1:** Support for fraud detection, risk scoring, and loan default models
- **10.2:** Training with time-based validation splits
- **10.3:** Model persistence with versioning
- **10.4:** Time-based validation to prevent data leakage
- **10.5:** Model serialization using joblib
- **10.6:** Batch scoring capability
- **15.1:** Performance metrics tracking
- **15.2:** Feature drift detection using KS test and PSI
- **15.3:** Metrics storage in database
- **15.4:** Alert generation on degradation
- **15.5:** Alert condition checking
- **15.7:** Prediction distribution tracking
- **15.8:** Model versioning with metrics

## Next Steps

1. **Integrate with Airflow** for automated training and monitoring
2. **Add API endpoints** for real-time predictions
3. **Implement A/B testing** for model comparison
4. **Add explainability** features (SHAP, LIME)
5. **Enhance drift detection** with more sophisticated methods
6. **Add automated retraining** triggers
