-- Masked Views for Analytics
-- Provides PII-masked views of sensitive tables for analytics and non-production use
-- Requirements: 13.4, 13.8

-- Masked Customer View
-- Masks full_name to show only first character of each name part
CREATE OR REPLACE VIEW vw_customers_masked AS
SELECT
    customer_sk,
    customer_id,
    CONCAT(
        SUBSTRING(SPLIT_PART(full_name, ' ', 1), 1, 1), '*** ',
        SUBSTRING(SPLIT_PART(full_name, ' ', 2), 1, 1), '***'
    ) AS full_name,
    -- Mask date of birth to show only year
    EXTRACT(YEAR FROM date_of_birth)::VARCHAR || '-XX-XX' AS date_of_birth,
    income_bracket,
    risk_rating,
    kyc_status,
    effective_date,
    expiration_date,
    is_current,
    created_at,
    updated_at
FROM dim_customer;

COMMENT ON VIEW vw_customers_masked IS 'Masked view of customer dimension for analytics - PII fields are masked';


-- Masked Account View
-- Masks account_id to show only last 4 characters
CREATE OR REPLACE VIEW vw_accounts_masked AS
SELECT
    account_sk,
    CONCAT('****', RIGHT(account_id, 4)) AS account_id,
    account_type,
    account_status,
    opening_date,
    CONCAT('C-****', RIGHT(customer_id, 4)) AS customer_id,
    created_at
FROM dim_account;

COMMENT ON VIEW vw_accounts_masked IS 'Masked view of account dimension for analytics - account numbers are masked';


-- Masked Transaction Fact View
-- Provides transaction data with masked account references
CREATE OR REPLACE VIEW vw_transactions_masked AS
SELECT
    ft.transaction_sk,
    ft.transaction_id,
    ft.customer_sk,
    ft.account_sk,
    ft.date_sk,
    ft.channel_sk,
    -- Round amounts to nearest 100 for additional privacy
    ROUND(ft.amount / 100) * 100 AS amount_rounded,
    ft.merchant_category,
    -- Mask precise location, keep only general area (round to 1 decimal place)
    ROUND(ft.location_latitude::numeric, 1) AS location_latitude_approx,
    ROUND(ft.location_longitude::numeric, 1) AS location_longitude_approx,
    ft.execution_id,
    ft.created_at
FROM fact_transactions ft;

COMMENT ON VIEW vw_transactions_masked IS 'Masked view of transaction fact for analytics - amounts rounded and locations approximated';


-- Anonymized Customer Analytics View
-- Completely removes PII for advanced analytics
CREATE OR REPLACE VIEW vw_customers_anonymized AS
SELECT
    customer_sk,
    -- Use hash of customer_id instead of actual ID
    MD5(customer_id)::VARCHAR AS customer_hash,
    income_bracket,
    risk_rating,
    kyc_status,
    -- Age bracket instead of date of birth
    CASE
        WHEN EXTRACT(YEAR FROM AGE(date_of_birth)) < 25 THEN '18-24'
        WHEN EXTRACT(YEAR FROM AGE(date_of_birth)) < 35 THEN '25-34'
        WHEN EXTRACT(YEAR FROM AGE(date_of_birth)) < 45 THEN '35-44'
        WHEN EXTRACT(YEAR FROM AGE(date_of_birth)) < 55 THEN '45-54'
        WHEN EXTRACT(YEAR FROM AGE(date_of_birth)) < 65 THEN '55-64'
        ELSE '65+'
    END AS age_bracket,
    effective_date,
    expiration_date,
    is_current
FROM dim_customer;

COMMENT ON VIEW vw_customers_anonymized IS 'Anonymized customer view for analytics - all PII removed, only demographic segments retained';


-- High-Risk Customer Summary (Masked)
-- Aggregated view of high-risk customers with masked PII
CREATE OR REPLACE VIEW vw_high_risk_customers_masked AS
SELECT
    c.customer_sk,
    CONCAT(SUBSTRING(c.full_name, 1, 1), '***') AS masked_name,
    c.risk_rating,
    c.income_bracket,
    COUNT(DISTINCT ft.transaction_sk) AS transaction_count,
    ROUND(SUM(ft.amount), 2) AS total_transaction_amount,
    ROUND(AVG(ft.amount), 2) AS avg_transaction_amount,
    MAX(ft.created_at) AS last_transaction_date
FROM dim_customer c
LEFT JOIN fact_transactions ft ON c.customer_sk = ft.customer_sk
WHERE c.is_current = TRUE
  AND c.risk_rating IN ('High', 'Critical')
GROUP BY c.customer_sk, c.full_name, c.risk_rating, c.income_bracket;

COMMENT ON VIEW vw_high_risk_customers_masked IS 'High-risk customer summary with masked PII for monitoring';
