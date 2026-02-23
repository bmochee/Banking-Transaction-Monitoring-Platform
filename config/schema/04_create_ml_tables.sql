-- Machine Learning Feature Store and Model Monitoring Tables
-- Requirements: 9.5, 15.1, 15.2, 15.3, 15.7, 15.8

-- ML Feature Store
CREATE TABLE IF NOT EXISTS ml_features (
    feature_id BIGSERIAL PRIMARY KEY,
    customer_id VARCHAR(50) NOT NULL,
    as_of_date DATE NOT NULL,
    transaction_velocity_7d NUMERIC(10, 2),
    transaction_velocity_30d NUMERIC(10, 2),
    avg_spend_7d NUMERIC(15, 2),
    avg_spend_30d NUMERIC(15, 2),
    geographic_deviation NUMERIC(10, 4),
    repayment_on_time_rate NUMERIC(5, 4),
    repayment_avg_delay_days NUMERIC(8, 2),
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(customer_id, as_of_date)
);

CREATE INDEX IF NOT EXISTS idx_ml_features_customer ON ml_features(customer_id);
CREATE INDEX IF NOT EXISTS idx_ml_features_date ON ml_features(as_of_date);

-- Model Performance Logging
CREATE TABLE IF NOT EXISTS model_performance_log (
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

CREATE INDEX IF NOT EXISTS idx_model_perf_name_version ON model_performance_log(model_name, model_version);
CREATE INDEX IF NOT EXISTS idx_model_perf_date ON model_performance_log(evaluation_date);

-- Model Drift Logging
CREATE TABLE IF NOT EXISTS model_drift_log (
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

CREATE INDEX IF NOT EXISTS idx_model_drift_name_version ON model_drift_log(model_name, model_version);
CREATE INDEX IF NOT EXISTS idx_model_drift_significant ON model_drift_log(is_significant);
