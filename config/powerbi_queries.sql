-- Power BI Sample Queries for Banking Transaction Monitoring Platform
-- These queries can be used in Power BI's "Get Data" -> "PostgreSQL" -> "Advanced Options" -> "SQL Statement"

-- ============================================================================
-- DASHBOARD 1: TRANSACTION ANALYTICS
-- ============================================================================

-- Query 1: Transaction Summary by Channel and Date
-- Use this for the main transaction volume chart
SELECT 
    d.full_date,
    d.year,
    d.month,
    d.quarter,
    d.day_of_week,
    c.channel_name,
    c.channel_type,
    COUNT(f.transaction_sk) as transaction_count,
    SUM(f.amount) as total_amount,
    AVG(f.amount) as avg_amount,
    MIN(f.amount) as min_amount,
    MAX(f.amount) as max_amount
FROM fact_transactions f
INNER JOIN dim_date d ON f.date_sk = d.date_sk
INNER JOIN dim_channel c ON f.channel_sk = c.channel_sk
GROUP BY d.full_date, d.year, d.month, d.quarter, d.day_of_week, c.channel_name, c.channel_type
ORDER BY d.full_date, c.channel_name;

-- Query 2: Merchant Category Analysis
-- Use this for top merchant categories visualization
SELECT 
    f.merchant_category,
    COUNT(f.transaction_sk) as transaction_count,
    SUM(f.amount) as total_amount,
    AVG(f.amount) as avg_amount,
    COUNT(DISTINCT f.customer_sk) as unique_customers
FROM fact_transactions f
WHERE f.merchant_category IS NOT NULL
GROUP BY f.merchant_category
ORDER BY total_amount DESC;

-- Query 3: Transaction Heatmap Data (Day of Week and Hour)
-- Use this for heatmap visualization
SELECT 
    TO_CHAR(d.full_date, 'Day') as day_of_week,
    EXTRACT(HOUR FROM f.created_at) as hour_of_day,
    COUNT(f.transaction_sk) as transaction_count,
    SUM(f.amount) as total_amount
FROM fact_transactions f
INNER JOIN dim_date d ON f.date_sk = d.date_sk
GROUP BY TO_CHAR(d.full_date, 'Day'), EXTRACT(HOUR FROM f.created_at)
ORDER BY 
    CASE TO_CHAR(d.full_date, 'Day')
        WHEN 'Monday   ' THEN 1
        WHEN 'Tuesday  ' THEN 2
        WHEN 'Wednesday' THEN 3
        WHEN 'Thursday ' THEN 4
        WHEN 'Friday   ' THEN 5
        WHEN 'Saturday ' THEN 6
        WHEN 'Sunday   ' THEN 7
    END,
    hour_of_day;

-- Query 4: Geographic Transaction Distribution
-- Use this for map visualization
SELECT 
    f.location_latitude,
    f.location_longitude,
    f.merchant_category,
    COUNT(f.transaction_sk) as transaction_count,
    SUM(f.amount) as total_amount,
    AVG(f.amount) as avg_amount
FROM fact_transactions f
WHERE f.location_latitude IS NOT NULL 
  AND f.location_longitude IS NOT NULL
GROUP BY f.location_latitude, f.location_longitude, f.merchant_category
HAVING COUNT(f.transaction_sk) >= 5;

-- ============================================================================
-- DASHBOARD 2: DATA QUALITY METRICS
-- ============================================================================

-- Query 5: Data Quality Violations Summary
-- Use this for violation trend and severity analysis
SELECT 
    DATE(dqv.created_at) as violation_date,
    dqv.rule_name,
    dqv.severity,
    COUNT(*) as violation_count,
    STRING_AGG(DISTINCT dqv.record_identifier, ', ') as sample_records
FROM data_quality_violations dqv
GROUP BY DATE(dqv.created_at), dqv.rule_name, dqv.severity
ORDER BY violation_date DESC, violation_count DESC;

-- Query 6: ETL Execution Log with Metrics
-- Use this for pipeline performance monitoring
SELECT 
    eel.execution_id,
    eel.pipeline_name,
    eel.start_time,
    eel.end_time,
    eel.status,
    eel.records_processed,
    eel.records_rejected,
    EXTRACT(EPOCH FROM (eel.end_time - eel.start_time))/60 as duration_minutes,
    CASE 
        WHEN eel.records_processed > 0 
        THEN ROUND((eel.records_rejected::numeric / eel.records_processed::numeric) * 100, 2)
        ELSE 0 
    END as rejection_rate_percent,
    eel.error_message
FROM etl_execution_log eel
ORDER BY eel.start_time DESC
LIMIT 100;

-- Query 7: Data Quality Score Over Time
-- Use this for quality score trend
SELECT 
    DATE(eel.start_time) as execution_date,
    eel.pipeline_name,
    SUM(eel.records_processed) as total_processed,
    SUM(eel.records_rejected) as total_rejected,
    ROUND(
        (1 - (SUM(eel.records_rejected)::numeric / NULLIF(SUM(eel.records_processed)::numeric, 0))) * 100,
        2
    ) as quality_score
FROM etl_execution_log eel
WHERE eel.status = 'SUCCESS'
GROUP BY DATE(eel.start_time), eel.pipeline_name
ORDER BY execution_date DESC;

-- Query 8: Violation Details by Execution
-- Use this for drill-down analysis
SELECT 
    dqv.execution_id,
    eel.pipeline_name,
    eel.start_time,
    dqv.rule_name,
    dqv.severity,
    COUNT(*) as violation_count,
    STRING_AGG(dqv.violation_details, ' | ') as details_sample
FROM data_quality_violations dqv
INNER JOIN etl_execution_log eel ON dqv.execution_id = eel.execution_id
GROUP BY dqv.execution_id, eel.pipeline_name, eel.start_time, dqv.rule_name, dqv.severity
ORDER BY eel.start_time DESC, violation_count DESC;

-- ============================================================================
-- DASHBOARD 3: RISK ANALYTICS
-- ============================================================================

-- Query 9: High-Risk Customer Activity
-- Use this for risk customer analysis
SELECT 
    c.customer_id,
    c.full_name,
    c.risk_rating,
    c.income_bracket,
    c.kyc_status,
    c.effective_date,
    c.is_current,
    COUNT(f.transaction_sk) as transaction_count,
    SUM(f.amount) as total_amount,
    AVG(f.amount) as avg_amount,
    MAX(d.full_date) as last_transaction_date,
    MIN(d.full_date) as first_transaction_date
FROM dim_customer c
LEFT JOIN fact_transactions f ON c.customer_sk = f.customer_sk
LEFT JOIN dim_date d ON f.date_sk = d.date_sk
WHERE c.is_current = TRUE
GROUP BY c.customer_id, c.full_name, c.risk_rating, c.income_bracket, 
         c.kyc_status, c.effective_date, c.is_current
ORDER BY 
    CASE c.risk_rating 
        WHEN 'HIGH' THEN 1 
        WHEN 'MEDIUM' THEN 2 
        WHEN 'LOW' THEN 3 
    END,
    total_amount DESC NULLS LAST;

-- Query 10: Suspicious Transaction Patterns
-- Use this for structuring and rapid transfer detection
SELECT 
    f.customer_sk,
    c.customer_id,
    c.risk_rating,
    DATE(f.created_at) as transaction_date,
    COUNT(f.transaction_sk) as daily_transaction_count,
    SUM(f.amount) as daily_total_amount,
    AVG(f.amount) as daily_avg_amount,
    MAX(f.amount) as daily_max_amount,
    MIN(f.amount) as daily_min_amount,
    CASE 
        WHEN COUNT(f.transaction_sk) >= 3 
         AND SUM(f.amount) >= 9000 
         AND SUM(f.amount) < 10000 
        THEN 'Potential Structuring'
        WHEN COUNT(f.transaction_sk) >= 10 
        THEN 'High Frequency'
        WHEN MAX(f.amount) >= 50000 
        THEN 'Large Transaction'
        ELSE 'Normal'
    END as pattern_flag
FROM fact_transactions f
INNER JOIN dim_customer c ON f.customer_sk = c.customer_sk
WHERE c.is_current = TRUE
GROUP BY f.customer_sk, c.customer_id, c.risk_rating, DATE(f.created_at)
HAVING COUNT(f.transaction_sk) >= 3 
    OR SUM(f.amount) >= 9000
    OR MAX(f.amount) >= 50000
ORDER BY daily_transaction_count DESC, daily_total_amount DESC;

-- Query 11: Transaction Amount Distribution
-- Use this for histogram and outlier detection
SELECT 
    CASE 
        WHEN f.amount < 100 THEN '0-100'
        WHEN f.amount < 500 THEN '100-500'
        WHEN f.amount < 1000 THEN '500-1K'
        WHEN f.amount < 5000 THEN '1K-5K'
        WHEN f.amount < 10000 THEN '5K-10K'
        WHEN f.amount < 50000 THEN '10K-50K'
        ELSE '50K+'
    END as amount_range,
    COUNT(*) as transaction_count,
    SUM(f.amount) as total_amount,
    AVG(f.amount) as avg_amount
FROM fact_transactions f
GROUP BY 
    CASE 
        WHEN f.amount < 100 THEN '0-100'
        WHEN f.amount < 500 THEN '100-500'
        WHEN f.amount < 1000 THEN '500-1K'
        WHEN f.amount < 5000 THEN '1K-5K'
        WHEN f.amount < 10000 THEN '5K-10K'
        WHEN f.amount < 50000 THEN '10K-50K'
        ELSE '50K+'
    END
ORDER BY 
    CASE 
        WHEN f.amount < 100 THEN 1
        WHEN f.amount < 500 THEN 2
        WHEN f.amount < 1000 THEN 3
        WHEN f.amount < 5000 THEN 4
        WHEN f.amount < 10000 THEN 5
        WHEN f.amount < 50000 THEN 6
        ELSE 7
    END;

-- Query 12: Customer Risk Profile Changes (SCD Type 2)
-- Use this for tracking risk rating changes over time
SELECT 
    c.customer_id,
    c.full_name,
    c.risk_rating,
    c.effective_date,
    c.expiration_date,
    c.is_current,
    COALESCE(c.expiration_date, CURRENT_DATE) - c.effective_date as days_in_rating,
    LAG(c.risk_rating) OVER (PARTITION BY c.customer_id ORDER BY c.effective_date) as previous_rating
FROM dim_customer c
ORDER BY c.customer_id, c.effective_date DESC;

-- ============================================================================
-- DASHBOARD 4: MODEL PERFORMANCE
-- ============================================================================

-- Query 13: Model Performance Metrics Over Time
-- Use this for performance trend analysis
SELECT 
    mpl.model_name,
    mpl.model_version,
    mpl.evaluation_date,
    mpl.accuracy,
    mpl.precision_score,
    mpl.recall,
    mpl.f1_score,
    mpl.auc_roc,
    mpl.sample_size,
    LAG(mpl.accuracy) OVER (PARTITION BY mpl.model_name ORDER BY mpl.evaluation_date) as previous_accuracy,
    mpl.accuracy - LAG(mpl.accuracy) OVER (PARTITION BY mpl.model_name ORDER BY mpl.evaluation_date) as accuracy_change
FROM model_performance_log mpl
ORDER BY mpl.model_name, mpl.evaluation_date DESC;

-- Query 14: Model Drift Detection Summary
-- Use this for drift monitoring
SELECT 
    mdl.model_name,
    mdl.model_version,
    mdl.check_date,
    mdl.drift_type,
    mdl.feature_name,
    mdl.drift_score,
    mdl.is_significant,
    COUNT(*) OVER (PARTITION BY mdl.model_name, mdl.check_date) as total_features_checked,
    SUM(CASE WHEN mdl.is_significant THEN 1 ELSE 0 END) OVER (PARTITION BY mdl.model_name, mdl.check_date) as significant_drifts
FROM model_drift_log mdl
ORDER BY mdl.check_date DESC, mdl.model_name, mdl.drift_score DESC;

-- Query 15: Latest Model Performance by Model Type
-- Use this for model comparison
WITH latest_evaluations AS (
    SELECT 
        model_name,
        MAX(evaluation_date) as latest_date
    FROM model_performance_log
    GROUP BY model_name
)
SELECT 
    mpl.model_name,
    mpl.model_version,
    mpl.evaluation_date,
    mpl.accuracy,
    mpl.precision_score,
    mpl.recall,
    mpl.f1_score,
    mpl.auc_roc,
    mpl.sample_size,
    RANK() OVER (ORDER BY mpl.accuracy DESC) as accuracy_rank
FROM model_performance_log mpl
INNER JOIN latest_evaluations le 
    ON mpl.model_name = le.model_name 
    AND mpl.evaluation_date = le.latest_date
ORDER BY mpl.accuracy DESC;

-- Query 16: Feature Drift Heatmap Data
-- Use this for drift heatmap visualization
SELECT 
    mdl.feature_name,
    mdl.check_date,
    mdl.drift_score,
    mdl.is_significant,
    mdl.model_name
FROM model_drift_log mdl
WHERE mdl.check_date >= CURRENT_DATE - INTERVAL '30 days'
ORDER BY mdl.feature_name, mdl.check_date;

-- ============================================================================
-- AGGREGATED VIEWS (Pre-computed for Performance)
-- ============================================================================

-- Query 17: Daily Transaction Volume (Use existing view)
SELECT * FROM vw_daily_transaction_volume
ORDER BY transaction_date DESC;

-- Query 18: High-Risk Customers (Use existing view)
SELECT * FROM vw_high_risk_customers
ORDER BY total_amount DESC;

-- Query 19: Abnormal Frequency Patterns (Use existing view)
SELECT * FROM vw_abnormal_frequency
ORDER BY transaction_count DESC;

-- ============================================================================
-- AUDIT AND LINEAGE QUERIES
-- ============================================================================

-- Query 20: Audit Trail Summary
-- Use this for security and compliance monitoring
SELECT 
    DATE(at.timestamp) as audit_date,
    at.user_id,
    at.resource_type,
    at.action,
    COUNT(*) as action_count,
    COUNT(DISTINCT at.resource_id) as unique_resources
FROM audit_trail at
GROUP BY DATE(at.timestamp), at.user_id, at.resource_type, at.action
ORDER BY audit_date DESC, action_count DESC;

-- Query 21: Data Lineage Tracking
-- Use this for data lineage visualization
SELECT 
    dl.source_path,
    dl.destination_path,
    dl.transformation_type,
    dl.execution_id,
    eel.pipeline_name,
    eel.start_time,
    eel.status
FROM data_lineage dl
INNER JOIN etl_execution_log eel ON dl.execution_id = eel.execution_id
ORDER BY eel.start_time DESC;

-- ============================================================================
-- FEATURE ENGINEERING QUERIES
-- ============================================================================

-- Query 22: ML Features Summary
-- Use this for feature analysis
SELECT 
    mf.customer_id,
    mf.as_of_date,
    mf.transaction_velocity_7d,
    mf.transaction_velocity_30d,
    mf.avg_spend_7d,
    mf.avg_spend_30d,
    mf.geographic_deviation,
    mf.repayment_on_time_rate,
    mf.repayment_avg_delay_days,
    c.risk_rating
FROM ml_features mf
INNER JOIN dim_customer c ON mf.customer_id = c.customer_id AND c.is_current = TRUE
ORDER BY mf.as_of_date DESC, mf.customer_id;

-- ============================================================================
-- NOTES
-- ============================================================================
-- 1. These queries are optimized for Power BI Import mode
-- 2. For large datasets, consider adding WHERE clauses to filter by date range
-- 3. Use these queries in Power BI's "Advanced Options" when connecting
-- 4. Alternatively, import tables directly and create relationships in Power BI
-- 5. For DirectQuery mode, ensure indexes exist on join and filter columns
-- 6. Test query performance before importing large datasets
