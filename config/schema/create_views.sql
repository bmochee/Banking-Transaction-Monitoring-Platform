-- Aggregated Views for Power BI and Analytics
-- These views provide pre-computed aggregations for common queries

-- ============================================================================
-- View 1: Daily Transaction Volume by Channel
-- ============================================================================
CREATE OR REPLACE VIEW vw_daily_transaction_volume AS
SELECT 
    d.full_date AS transaction_date,
    d.year,
    d.month,
    d.quarter,
    d.day_of_week,
    d.is_weekend,
    c.channel_name,
    c.channel_type,
    COUNT(f.transaction_sk) AS transaction_count,
    SUM(f.amount) AS total_amount,
    AVG(f.amount) AS average_amount,
    MIN(f.amount) AS min_amount,
    MAX(f.amount) AS max_amount,
    COUNT(DISTINCT f.customer_sk) AS unique_customers,
    COUNT(DISTINCT f.merchant_category) AS unique_categories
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
    c.channel_name,
    c.channel_type
ORDER BY d.full_date DESC, c.channel_name;

COMMENT ON VIEW vw_daily_transaction_volume IS 
'Daily transaction volume aggregated by channel. Used for transaction analytics dashboard.';


-- ============================================================================
-- View 2: High-Risk Customer Activity
-- ============================================================================
CREATE OR REPLACE VIEW vw_high_risk_customers AS
SELECT 
    c.customer_id,
    c.customer_sk,
    c.full_name,
    c.risk_rating,
    c.income_bracket,
    c.kyc_status,
    c.effective_date,
    c.expiration_date,
    c.is_current,
    COUNT(f.transaction_sk) AS transaction_count,
    SUM(f.amount) AS total_amount,
    AVG(f.amount) AS average_amount,
    MAX(f.amount) AS max_transaction_amount,
    MIN(d.full_date) AS first_transaction_date,
    MAX(d.full_date) AS last_transaction_date,
    COUNT(DISTINCT f.merchant_category) AS unique_merchant_categories,
    COUNT(DISTINCT dc.channel_name) AS unique_channels_used,
    -- Calculate days since last transaction
    CURRENT_DATE - MAX(d.full_date) AS days_since_last_transaction,
    -- Calculate transaction frequency (transactions per day)
    CASE 
        WHEN MAX(d.full_date) - MIN(d.full_date) > 0 
        THEN COUNT(f.transaction_sk)::NUMERIC / (MAX(d.full_date) - MIN(d.full_date))
        ELSE COUNT(f.transaction_sk)::NUMERIC
    END AS transactions_per_day
FROM dim_customer c
LEFT JOIN fact_transactions f ON c.customer_sk = f.customer_sk
LEFT JOIN dim_date d ON f.date_sk = d.date_sk
LEFT JOIN dim_channel dc ON f.channel_sk = dc.channel_sk
WHERE c.is_current = TRUE
    AND (c.risk_rating IN ('HIGH', 'VERY_HIGH', 'high', 'very_high') 
         OR c.risk_rating IS NULL)  -- Include customers without risk rating
GROUP BY 
    c.customer_id,
    c.customer_sk,
    c.full_name,
    c.risk_rating,
    c.income_bracket,
    c.kyc_status,
    c.effective_date,
    c.expiration_date,
    c.is_current
HAVING COUNT(f.transaction_sk) > 0  -- Only include customers with transactions
ORDER BY total_amount DESC NULLS LAST;

COMMENT ON VIEW vw_high_risk_customers IS 
'High-risk customer activity summary. Includes transaction counts, amounts, and behavioral metrics.';


-- ============================================================================
-- View 3: Abnormal Transaction Frequency Patterns
-- ============================================================================
CREATE OR REPLACE VIEW vw_abnormal_frequency AS
WITH customer_daily_stats AS (
    -- Calculate daily transaction statistics per customer
    SELECT 
        f.customer_sk,
        c.customer_id,
        c.risk_rating,
        d.full_date AS transaction_date,
        COUNT(f.transaction_sk) AS daily_transaction_count,
        SUM(f.amount) AS daily_total_amount,
        AVG(f.amount) AS daily_avg_amount,
        MAX(f.amount) AS daily_max_amount,
        MIN(f.amount) AS daily_min_amount,
        COUNT(DISTINCT f.merchant_category) AS daily_unique_categories,
        COUNT(DISTINCT dc.channel_name) AS daily_unique_channels
    FROM fact_transactions f
    INNER JOIN dim_customer c ON f.customer_sk = c.customer_sk
    INNER JOIN dim_date d ON f.date_sk = d.date_sk
    INNER JOIN dim_channel dc ON f.channel_sk = dc.channel_sk
    WHERE c.is_current = TRUE
    GROUP BY 
        f.customer_sk,
        c.customer_id,
        c.risk_rating,
        d.full_date
),
customer_averages AS (
    -- Calculate average daily statistics per customer
    SELECT 
        customer_sk,
        customer_id,
        AVG(daily_transaction_count) AS avg_daily_transactions,
        STDDEV(daily_transaction_count) AS stddev_daily_transactions,
        AVG(daily_total_amount) AS avg_daily_amount,
        STDDEV(daily_total_amount) AS stddev_daily_amount
    FROM customer_daily_stats
    GROUP BY customer_sk, customer_id
)
SELECT 
    cds.customer_sk,
    cds.customer_id,
    cds.risk_rating,
    cds.transaction_date,
    cds.daily_transaction_count,
    cds.daily_total_amount,
    cds.daily_avg_amount,
    cds.daily_max_amount,
    cds.daily_unique_categories,
    cds.daily_unique_channels,
    ca.avg_daily_transactions,
    ca.avg_daily_amount,
    -- Calculate deviation from average (z-score)
    CASE 
        WHEN ca.stddev_daily_transactions > 0 
        THEN (cds.daily_transaction_count - ca.avg_daily_transactions) / ca.stddev_daily_transactions
        ELSE 0
    END AS transaction_count_zscore,
    CASE 
        WHEN ca.stddev_daily_amount > 0 
        THEN (cds.daily_total_amount - ca.avg_daily_amount) / ca.stddev_daily_amount
        ELSE 0
    END AS transaction_amount_zscore,
    -- Flag abnormal patterns
    CASE 
        WHEN cds.daily_transaction_count >= 10 THEN 'High Frequency'
        WHEN cds.daily_transaction_count >= ca.avg_daily_transactions * 3 THEN 'Unusual Frequency'
        WHEN cds.daily_total_amount >= 9000 AND cds.daily_total_amount < 10000 
             AND cds.daily_transaction_count >= 3 THEN 'Potential Structuring'
        WHEN cds.daily_total_amount >= ca.avg_daily_amount * 5 THEN 'Unusual Amount'
        ELSE 'Normal'
    END AS pattern_flag,
    -- Calculate risk score (0-100)
    LEAST(100, GREATEST(0, 
        (cds.daily_transaction_count / NULLIF(ca.avg_daily_transactions, 0) * 20) +
        (cds.daily_total_amount / NULLIF(ca.avg_daily_amount, 0) * 20) +
        (CASE WHEN cds.daily_unique_channels > 2 THEN 20 ELSE 0 END) +
        (CASE WHEN cds.risk_rating IN ('HIGH', 'high') THEN 40 ELSE 0 END)
    )) AS abnormality_score
FROM customer_daily_stats cds
INNER JOIN customer_averages ca ON cds.customer_sk = ca.customer_sk
WHERE 
    -- Filter to only abnormal patterns
    cds.daily_transaction_count >= 5  -- At least 5 transactions in a day
    OR cds.daily_transaction_count >= ca.avg_daily_transactions * 2  -- 2x average
    OR cds.daily_total_amount >= 9000  -- Near reporting threshold
    OR cds.daily_total_amount >= ca.avg_daily_amount * 3  -- 3x average amount
ORDER BY 
    abnormality_score DESC,
    cds.transaction_date DESC,
    cds.daily_transaction_count DESC;

COMMENT ON VIEW vw_abnormal_frequency IS 
'Detects abnormal transaction frequency patterns including high velocity, structuring, and unusual amounts.';


-- ============================================================================
-- Additional Helper Views
-- ============================================================================

-- View 4: Customer Transaction Summary (for quick lookups)
CREATE OR REPLACE VIEW vw_customer_transaction_summary AS
SELECT 
    c.customer_id,
    c.customer_sk,
    c.full_name,
    c.risk_rating,
    c.is_current,
    COUNT(f.transaction_sk) AS total_transactions,
    SUM(f.amount) AS lifetime_amount,
    AVG(f.amount) AS average_transaction,
    MAX(f.amount) AS largest_transaction,
    MIN(d.full_date) AS first_transaction_date,
    MAX(d.full_date) AS last_transaction_date,
    COUNT(DISTINCT dc.channel_name) AS channels_used,
    COUNT(DISTINCT f.merchant_category) AS merchant_categories,
    -- Recent activity (last 30 days)
    COUNT(CASE WHEN d.full_date >= CURRENT_DATE - INTERVAL '30 days' THEN 1 END) AS transactions_last_30d,
    SUM(CASE WHEN d.full_date >= CURRENT_DATE - INTERVAL '30 days' THEN f.amount ELSE 0 END) AS amount_last_30d
FROM dim_customer c
LEFT JOIN fact_transactions f ON c.customer_sk = f.customer_sk
LEFT JOIN dim_date d ON f.date_sk = d.date_sk
LEFT JOIN dim_channel dc ON f.channel_sk = dc.channel_sk
WHERE c.is_current = TRUE
GROUP BY 
    c.customer_id,
    c.customer_sk,
    c.full_name,
    c.risk_rating,
    c.is_current;

COMMENT ON VIEW vw_customer_transaction_summary IS 
'Customer-level transaction summary with lifetime and recent activity metrics.';


-- View 5: Merchant Category Analysis
CREATE OR REPLACE VIEW vw_merchant_category_analysis AS
SELECT 
    f.merchant_category,
    COUNT(f.transaction_sk) AS transaction_count,
    SUM(f.amount) AS total_amount,
    AVG(f.amount) AS average_amount,
    MIN(f.amount) AS min_amount,
    MAX(f.amount) AS max_amount,
    COUNT(DISTINCT f.customer_sk) AS unique_customers,
    COUNT(DISTINCT dc.channel_name) AS channels_used,
    -- Calculate percentage of total transactions
    ROUND(COUNT(f.transaction_sk)::NUMERIC / SUM(COUNT(f.transaction_sk)) OVER () * 100, 2) AS pct_of_total_transactions,
    -- Calculate percentage of total amount
    ROUND(SUM(f.amount)::NUMERIC / SUM(SUM(f.amount)) OVER () * 100, 2) AS pct_of_total_amount
FROM fact_transactions f
INNER JOIN dim_channel dc ON f.channel_sk = dc.channel_sk
WHERE f.merchant_category IS NOT NULL
GROUP BY f.merchant_category
ORDER BY total_amount DESC;

COMMENT ON VIEW vw_merchant_category_analysis IS 
'Merchant category analysis with transaction counts, amounts, and percentages.';


-- ============================================================================
-- Grant permissions to banking_user
-- ============================================================================
GRANT SELECT ON vw_daily_transaction_volume TO banking_user;
GRANT SELECT ON vw_high_risk_customers TO banking_user;
GRANT SELECT ON vw_abnormal_frequency TO banking_user;
GRANT SELECT ON vw_customer_transaction_summary TO banking_user;
GRANT SELECT ON vw_merchant_category_analysis TO banking_user;

-- ============================================================================
-- Verification queries
-- ============================================================================
-- Run these to verify views were created successfully:
-- SELECT COUNT(*) FROM vw_daily_transaction_volume;
-- SELECT COUNT(*) FROM vw_high_risk_customers;
-- SELECT COUNT(*) FROM vw_abnormal_frequency;
-- SELECT COUNT(*) FROM vw_customer_transaction_summary;
-- SELECT COUNT(*) FROM vw_merchant_category_analysis;
