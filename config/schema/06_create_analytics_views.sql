-- Analytics Views for Banking Transaction Monitoring Data Warehouse
-- Requirements: 8.1, 8.2, 8.3, 8.5

-- View: vw_daily_transaction_volume
-- Aggregates daily transaction volume by channel for analytics
-- Validates: Property 19 - Daily transaction volume aggregation
CREATE OR REPLACE VIEW vw_daily_transaction_volume AS
SELECT 
    d.full_date,
    d.year,
    d.month,
    d.quarter,
    d.day_of_week,
    d.is_weekend,
    c.channel_id,
    c.channel_name,
    c.channel_type,
    COUNT(f.transaction_sk) AS transaction_count,
    SUM(f.amount) AS total_volume,
    AVG(f.amount) AS avg_transaction_amount,
    MIN(f.amount) AS min_transaction_amount,
    MAX(f.amount) AS max_transaction_amount,
    STDDEV(f.amount) AS stddev_transaction_amount
FROM fact_transactions f
INNER JOIN dim_date d ON f.date_sk = d.date_sk
INNER JOIN dim_channel c ON f.channel_sk = c.channel_sk
GROUP BY 
    d.full_date,
    d.year,
    d.month,
    d.quarter,
    d.day_of_week,
    d.is_weekend,
    c.channel_id,
    c.channel_name,
    c.channel_type;

-- Create indexes to support view performance
CREATE INDEX IF NOT EXISTS idx_fact_trans_date_channel 
    ON fact_transactions(date_sk, channel_sk);

-- View: vw_high_risk_customers
-- Identifies customers with high risk ratings for monitoring
-- Validates: Property 20 - High-risk customer filtering
CREATE OR REPLACE VIEW vw_high_risk_customers AS
SELECT 
    c.customer_sk,
    c.customer_id,
    c.full_name,
    c.risk_rating,
    c.income_bracket,
    c.kyc_status,
    c.effective_date,
    COUNT(f.transaction_sk) AS transaction_count,
    SUM(f.amount) AS total_transaction_volume,
    AVG(f.amount) AS avg_transaction_amount,
    MAX(f.amount) AS max_transaction_amount,
    MAX(f.created_at) AS last_transaction_date
FROM dim_customer c
LEFT JOIN fact_transactions f ON c.customer_sk = f.customer_sk
WHERE c.is_current = TRUE
  AND c.risk_rating IN ('high', 'critical', 'HIGH', 'CRITICAL')
GROUP BY 
    c.customer_sk,
    c.customer_id,
    c.full_name,
    c.risk_rating,
    c.income_bracket,
    c.kyc_status,
    c.effective_date;

-- Create index to support high-risk customer queries
CREATE INDEX IF NOT EXISTS idx_dim_customer_risk_current 
    ON dim_customer(risk_rating, is_current) 
    WHERE is_current = TRUE;

-- View: vw_abnormal_frequency
-- Identifies customers with unusual transaction patterns (frequency-based)
-- Validates: Property 21 - Abnormal frequency detection
CREATE OR REPLACE VIEW vw_abnormal_frequency AS
WITH customer_transaction_stats AS (
    -- Calculate per-customer transaction frequency over last 30 days
    SELECT 
        c.customer_sk,
        c.customer_id,
        c.full_name,
        c.risk_rating,
        COUNT(f.transaction_sk) AS transaction_count_30d,
        COUNT(DISTINCT d.full_date) AS active_days_30d,
        CAST(COUNT(f.transaction_sk) AS NUMERIC) / NULLIF(COUNT(DISTINCT d.full_date), 0) AS avg_daily_frequency
    FROM dim_customer c
    LEFT JOIN fact_transactions f ON c.customer_sk = f.customer_sk
    LEFT JOIN dim_date d ON f.date_sk = d.date_sk
    WHERE c.is_current = TRUE
      AND d.full_date >= CURRENT_DATE - INTERVAL '30 days'
    GROUP BY 
        c.customer_sk,
        c.customer_id,
        c.full_name,
        c.risk_rating
),
frequency_statistics AS (
    -- Calculate overall mean and standard deviation for frequency
    SELECT 
        AVG(avg_daily_frequency) AS mean_frequency,
        STDDEV(avg_daily_frequency) AS stddev_frequency
    FROM customer_transaction_stats
    WHERE avg_daily_frequency IS NOT NULL
)
SELECT 
    cts.customer_sk,
    cts.customer_id,
    cts.full_name,
    cts.risk_rating,
    cts.transaction_count_30d,
    cts.active_days_30d,
    cts.avg_daily_frequency,
    fs.mean_frequency AS population_mean_frequency,
    fs.stddev_frequency AS population_stddev_frequency,
    -- Calculate z-score (number of standard deviations from mean)
    CASE 
        WHEN fs.stddev_frequency > 0 THEN 
            (cts.avg_daily_frequency - fs.mean_frequency) / fs.stddev_frequency
        ELSE 0
    END AS frequency_z_score,
    -- Flag as abnormal if more than 3 standard deviations above mean
    CASE 
        WHEN fs.stddev_frequency > 0 
             AND (cts.avg_daily_frequency - fs.mean_frequency) / fs.stddev_frequency > 3 
        THEN TRUE
        ELSE FALSE
    END AS is_abnormal
FROM customer_transaction_stats cts
CROSS JOIN frequency_statistics fs
WHERE cts.avg_daily_frequency IS NOT NULL
  AND cts.transaction_count_30d >= 5  -- Minimum threshold for statistical significance
ORDER BY frequency_z_score DESC;

-- Create composite index to support abnormal frequency queries
CREATE INDEX IF NOT EXISTS idx_fact_trans_customer_date 
    ON fact_transactions(customer_sk, date_sk);

-- Comments documenting view purposes
COMMENT ON VIEW vw_daily_transaction_volume IS 
'Aggregates daily transaction volume by channel for trend analysis and reporting. Requirement 8.1';

COMMENT ON VIEW vw_high_risk_customers IS 
'Identifies customers with high or critical risk ratings for enhanced monitoring. Requirement 8.2';

COMMENT ON VIEW vw_abnormal_frequency IS 
'Detects customers with unusual transaction frequency patterns using statistical analysis (>3 std dev from mean). Requirement 8.3';

