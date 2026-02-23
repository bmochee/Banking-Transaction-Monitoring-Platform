# Power BI Dashboard Specifications

This document provides detailed specifications for creating Power BI dashboards for the Banking Transaction Monitoring Platform. Each dashboard includes layout recommendations, visualizations, DAX measures, and interactive features.

## Prerequisites

- Power BI Desktop connected to PostgreSQL (see [Power BI Connection Guide](powerbi_connection.md))
- Tables imported: `fact_transactions`, `dim_customer`, `dim_account`, `dim_date`, `dim_channel`
- Views imported: `vw_daily_transaction_volume`, `vw_high_risk_customers`, `vw_abnormal_frequency`
- Metadata tables: `etl_execution_log`, `data_quality_violations`, `model_performance_log`

## Dashboard 1: Transaction Analytics

### Overview
Provides comprehensive view of transaction volume, trends, and channel distribution.

### Key Metrics

#### Total Transaction Volume
```dax
Total Transactions = COUNTROWS(fact_transactions)
```

#### Total Transaction Amount
```dax
Total Amount = SUM(fact_transactions[amount])
```

#### Average Transaction Amount
```dax
Avg Transaction Amount = AVERAGE(fact_transactions[amount])
```

#### Transaction Growth (MoM)
```dax
Transaction Growth % = 
VAR CurrentMonth = [Total Transactions]
VAR PreviousMonth = 
    CALCULATE(
        [Total Transactions],
        DATEADD(dim_date[full_date], -1, MONTH)
    )
RETURN
    DIVIDE(CurrentMonth - PreviousMonth, PreviousMonth, 0) * 100
```

### Visualizations

#### 1. KPI Cards (Top Row)
- **Total Transactions**: Card visual showing `[Total Transactions]`
- **Total Amount**: Card visual showing `[Total Amount]` formatted as currency
- **Avg Transaction**: Card visual showing `[Avg Transaction Amount]`
- **Growth %**: Card visual showing `[Transaction Growth %]` with trend indicator

#### 2. Transaction Volume Over Time (Line Chart)
- **X-Axis**: `dim_date[full_date]`
- **Y-Axis**: `[Total Transactions]`
- **Legend**: `dim_channel[channel_name]`
- **Drill-down**: Year → Quarter → Month → Day

#### 3. Transaction Amount Trend (Area Chart)
- **X-Axis**: `dim_date[full_date]`
- **Y-Axis**: `[Total Amount]`
- **Legend**: `dim_channel[channel_name]`
- **Tooltip**: Add `[Avg Transaction Amount]`

#### 4. Channel Distribution (Donut Chart)
- **Legend**: `dim_channel[channel_name]`
- **Values**: `[Total Transactions]`
- **Data labels**: Show percentage

#### 5. Top Merchant Categories (Bar Chart)
- **Axis**: `fact_transactions[merchant_category]`
- **Values**: `[Total Transactions]`, `[Total Amount]`
- **Sort by**: `[Total Amount]` descending
- **Top N**: Show top 10

#### 6. Transaction Heatmap by Day and Hour
```dax
Hour of Day = HOUR(fact_transactions[created_at])
Day of Week = FORMAT(dim_date[full_date], "dddd")
```
- **Matrix Visual**
- **Rows**: `[Day of Week]`
- **Columns**: `[Hour of Day]`
- **Values**: `[Total Transactions]`
- **Conditional formatting**: Color scale (white to dark blue)

#### 7. Geographic Distribution (Map)
- **Location**: `fact_transactions[location_latitude]`, `fact_transactions[location_longitude]`
- **Size**: `[Total Amount]`
- **Tooltip**: Show merchant category and transaction count

### Filters and Slicers

1. **Date Range Slicer**: `dim_date[full_date]` (Between style)
2. **Channel Slicer**: `dim_channel[channel_name]` (Dropdown)
3. **Account Type Slicer**: `dim_account[account_type]` (List)
4. **Amount Range Slicer**: `fact_transactions[amount]` (Between style)

### Interactions

- Enable cross-filtering between all visuals
- Clicking on a channel filters all other visuals
- Date slicer affects all time-based visuals
- Drill-through to transaction details page

---

## Dashboard 2: Data Quality Metrics

### Overview
Monitors data quality violations, ETL execution status, and pipeline health.

### Key Metrics

#### Data Quality Score
```dax
Data Quality Score = 
VAR TotalRecords = [Total Transactions]
VAR ViolationCount = COUNTROWS(data_quality_violations)
RETURN
    (1 - DIVIDE(ViolationCount, TotalRecords, 0)) * 100
```

#### Critical Violations
```dax
Critical Violations = 
CALCULATE(
    COUNTROWS(data_quality_violations),
    data_quality_violations[severity] = "CRITICAL"
)
```

#### Pipeline Success Rate
```dax
Pipeline Success Rate = 
VAR TotalRuns = COUNTROWS(etl_execution_log)
VAR SuccessfulRuns = 
    CALCULATE(
        COUNTROWS(etl_execution_log),
        etl_execution_log[status] = "SUCCESS"
    )
RETURN
    DIVIDE(SuccessfulRuns, TotalRuns, 0) * 100
```

#### Average Processing Time
```dax
Avg Processing Time (min) = 
AVERAGEX(
    etl_execution_log,
    DATEDIFF(
        etl_execution_log[start_time],
        etl_execution_log[end_time],
        MINUTE
    )
)
```

### Visualizations

#### 1. KPI Cards (Top Row)
- **Data Quality Score**: Card with `[Data Quality Score]` (target: >95%)
- **Critical Violations**: Card with `[Critical Violations]` (alert if >0)
- **Success Rate**: Card with `[Pipeline Success Rate]` (target: >99%)
- **Avg Processing Time**: Card with `[Avg Processing Time (min)]`

#### 2. Violation Trend Over Time (Line Chart)
- **X-Axis**: `data_quality_violations[created_at]` (by date)
- **Y-Axis**: Count of violations
- **Legend**: `data_quality_violations[severity]`
- **Colors**: Critical (red), Warning (orange), Info (blue)

#### 3. Violations by Rule (Bar Chart)
- **Axis**: `data_quality_violations[rule_name]`
- **Values**: Count of violations
- **Sort by**: Count descending
- **Conditional formatting**: Highlight critical rules

#### 4. Violations by Severity (Donut Chart)
- **Legend**: `data_quality_violations[severity]`
- **Values**: Count of violations
- **Data labels**: Show count and percentage

#### 5. ETL Execution Timeline (Gantt Chart)
- **Task**: `etl_execution_log[pipeline_name]`
- **Start Date**: `etl_execution_log[start_time]`
- **End Date**: `etl_execution_log[end_time]`
- **Status**: Color by `etl_execution_log[status]`

#### 6. Records Processed vs Rejected (Stacked Bar)
- **Axis**: `etl_execution_log[execution_id]` (last 10 runs)
- **Values**: `etl_execution_log[records_processed]`, `etl_execution_log[records_rejected]`
- **Colors**: Processed (green), Rejected (red)

#### 7. Pipeline Performance Matrix
- **Table Visual**
- **Columns**: Pipeline Name, Last Run, Status, Records Processed, Records Rejected, Duration
- **Conditional formatting**: Status (green for success, red for failure)

### Filters and Slicers

1. **Date Range**: `data_quality_violations[created_at]`
2. **Severity**: `data_quality_violations[severity]`
3. **Pipeline**: `etl_execution_log[pipeline_name]`
4. **Status**: `etl_execution_log[status]`

### Alerts

Configure data alerts for:
- Data Quality Score < 95%
- Critical Violations > 0
- Pipeline Success Rate < 99%

---

## Dashboard 3: Risk Analytics

### Overview
Identifies high-risk customers, suspicious patterns, and abnormal transaction behavior.

### Key Metrics

#### High-Risk Customer Count
```dax
High Risk Customers = 
CALCULATE(
    DISTINCTCOUNT(dim_customer[customer_id]),
    dim_customer[risk_rating] = "HIGH",
    dim_customer[is_current] = TRUE
)
```

#### Suspicious Transaction Count
```dax
Suspicious Transactions = 
CALCULATE(
    COUNTROWS(fact_transactions),
    fact_transactions[amount] > 10000
)
```

#### Average Risk Score
```dax
Avg Risk Score = 
CALCULATE(
    AVERAGE(dim_customer[risk_rating_numeric]),
    dim_customer[is_current] = TRUE
)
```

Note: Create calculated column for numeric risk rating:
```dax
risk_rating_numeric = 
SWITCH(
    dim_customer[risk_rating],
    "LOW", 1,
    "MEDIUM", 2,
    "HIGH", 3,
    0
)
```

#### Structuring Pattern Detection
```dax
Potential Structuring = 
CALCULATE(
    DISTINCTCOUNT(fact_transactions[customer_sk]),
    FILTER(
        SUMMARIZE(
            fact_transactions,
            fact_transactions[customer_sk],
            dim_date[full_date],
            "DailyCount", COUNTROWS(fact_transactions),
            "DailyAmount", SUM(fact_transactions[amount])
        ),
        [DailyCount] >= 3 && [DailyAmount] >= 9000 && [DailyAmount] < 10000
    )
)
```

### Visualizations

#### 1. KPI Cards (Top Row)
- **High-Risk Customers**: Card with `[High Risk Customers]`
- **Suspicious Transactions**: Card with `[Suspicious Transactions]`
- **Avg Risk Score**: Card with `[Avg Risk Score]`
- **Potential Structuring**: Card with `[Potential Structuring]`

#### 2. Risk Distribution (Donut Chart)
- **Legend**: `dim_customer[risk_rating]`
- **Values**: Count of customers (where `is_current = TRUE`)
- **Colors**: Low (green), Medium (yellow), High (red)

#### 3. High-Risk Customer Activity (Table)
- **Columns**: Customer ID, Risk Rating, Transaction Count, Total Amount, Last Transaction Date
- **Filter**: `dim_customer[risk_rating] = "HIGH"`
- **Sort by**: Total Amount descending
- **Conditional formatting**: Highlight amounts > $50,000

#### 4. Transaction Amount Distribution (Histogram)
- **X-Axis**: `fact_transactions[amount]` (binned)
- **Y-Axis**: Count of transactions
- **Highlight**: Transactions near $10,000 threshold

#### 5. Abnormal Frequency Patterns (Scatter Chart)
- **X-Axis**: Transaction Count (7-day window)
- **Y-Axis**: Average Transaction Amount
- **Details**: Customer ID
- **Size**: Total Amount
- **Color**: Risk Rating
- **Outliers**: Highlight customers with unusual patterns

#### 6. Rapid Transfer Detection (Timeline)
```dax
Transactions Per Hour = 
CALCULATE(
    COUNTROWS(fact_transactions),
    FILTER(
        ALL(fact_transactions),
        fact_transactions[customer_sk] = EARLIER(fact_transactions[customer_sk]) &&
        DATEDIFF(
            EARLIER(fact_transactions[created_at]),
            fact_transactions[created_at],
            HOUR
        ) <= 1
    )
)
```
- **Line Chart**: Show customers with >5 transactions per hour
- **X-Axis**: Time
- **Y-Axis**: Transaction count
- **Legend**: Customer ID

#### 7. Geographic Risk Heatmap (Map)
- **Location**: Transaction location
- **Size**: Count of high-risk transactions
- **Color**: Average risk score
- **Tooltip**: Show customer count and total amount

### Filters and Slicers

1. **Date Range**: `dim_date[full_date]`
2. **Risk Rating**: `dim_customer[risk_rating]`
3. **Amount Threshold**: Slider for minimum transaction amount
4. **Customer ID**: Search box for specific customer

### Drill-Through Pages

Create drill-through page for customer details:
- Customer profile information
- Transaction history
- Risk rating changes over time (SCD Type 2)
- Suspicious pattern indicators

---

## Dashboard 4: Model Performance

### Overview
Tracks machine learning model accuracy, drift detection, and prediction quality.

### Key Metrics

#### Model Accuracy
```dax
Latest Accuracy = 
CALCULATE(
    MAX(model_performance_log[accuracy]),
    TOPN(1, model_performance_log, model_performance_log[evaluation_date], DESC)
)
```

#### Accuracy Trend
```dax
Accuracy Change = 
VAR CurrentAccuracy = [Latest Accuracy]
VAR PreviousAccuracy = 
    CALCULATE(
        MAX(model_performance_log[accuracy]),
        TOPN(1, 
            FILTER(
                model_performance_log,
                model_performance_log[evaluation_date] < MAX(model_performance_log[evaluation_date])
            ),
            model_performance_log[evaluation_date],
            DESC
        )
    )
RETURN
    CurrentAccuracy - PreviousAccuracy
```

#### Drift Alerts
```dax
Active Drift Alerts = 
CALCULATE(
    COUNTROWS(model_drift_log),
    model_drift_log[is_significant] = TRUE,
    model_drift_log[check_date] >= TODAY() - 7
)
```

#### Model Version
```dax
Current Model Version = 
CALCULATE(
    MAX(model_performance_log[model_version]),
    TOPN(1, model_performance_log, model_performance_log[evaluation_date], DESC)
)
```

### Visualizations

#### 1. KPI Cards (Top Row)
- **Accuracy**: Card with `[Latest Accuracy]` formatted as percentage
- **Precision**: Card with latest precision score
- **Recall**: Card with latest recall score
- **F1 Score**: Card with latest F1 score
- **Drift Alerts**: Card with `[Active Drift Alerts]`

#### 2. Model Performance Over Time (Line Chart)
- **X-Axis**: `model_performance_log[evaluation_date]`
- **Y-Axis**: Multiple lines for accuracy, precision, recall, F1
- **Legend**: Metric name
- **Reference line**: Target threshold (e.g., 0.95 for accuracy)

#### 3. Model Comparison (Clustered Bar Chart)
- **Axis**: `model_performance_log[model_name]`
- **Values**: Latest accuracy, precision, recall, F1
- **Legend**: Metric type
- **Filter**: Latest evaluation date only

#### 4. Drift Detection Timeline (Line Chart)
- **X-Axis**: `model_drift_log[check_date]`
- **Y-Axis**: `model_drift_log[drift_score]`
- **Legend**: `model_drift_log[feature_name]`
- **Markers**: Highlight significant drift points

#### 5. Feature Drift Heatmap (Matrix)
- **Rows**: `model_drift_log[feature_name]`
- **Columns**: `model_drift_log[check_date]`
- **Values**: `model_drift_log[drift_score]`
- **Conditional formatting**: Color scale (green to red)

#### 6. Model Performance by Version (Table)
- **Columns**: Model Name, Version, Evaluation Date, Accuracy, Precision, Recall, F1, Sample Size
- **Sort by**: Evaluation Date descending
- **Conditional formatting**: Highlight best performing versions

#### 7. Prediction Distribution (Histogram)
- **X-Axis**: Prediction score bins (0-0.1, 0.1-0.2, etc.)
- **Y-Axis**: Count of predictions
- **Compare**: Current vs previous week
- **Alert**: Significant distribution shift

### Filters and Slicers

1. **Date Range**: `model_performance_log[evaluation_date]`
2. **Model Name**: `model_performance_log[model_name]`
3. **Model Version**: `model_performance_log[model_version]`
4. **Drift Significance**: `model_drift_log[is_significant]`

### Alerts

Configure alerts for:
- Accuracy drops below 90%
- Significant drift detected (is_significant = TRUE)
- F1 score drops below 0.85

---

## Common DAX Measures Library

Create these measures in a separate "Measures" table for reuse across dashboards:

### Time Intelligence

```dax
YTD Transactions = 
TOTALYTD([Total Transactions], dim_date[full_date])

MTD Transactions = 
TOTALMTD([Total Transactions], dim_date[full_date])

Previous Month Transactions = 
CALCULATE(
    [Total Transactions],
    DATEADD(dim_date[full_date], -1, MONTH)
)

Same Period Last Year = 
CALCULATE(
    [Total Transactions],
    SAMEPERIODLASTYEAR(dim_date[full_date])
)
```

### Ranking

```dax
Customer Rank by Amount = 
RANKX(
    ALL(dim_customer),
    [Total Amount],
    ,
    DESC,
    DENSE
)

Top 10 Customers = 
IF([Customer Rank by Amount] <= 10, "Top 10", "Others")
```

### Conditional Formatting

```dax
Status Color = 
SWITCH(
    TRUE(),
    [Data Quality Score] >= 95, "Green",
    [Data Quality Score] >= 90, "Yellow",
    "Red"
)

Risk Color = 
SWITCH(
    dim_customer[risk_rating],
    "LOW", "#00FF00",
    "MEDIUM", "#FFFF00",
    "HIGH", "#FF0000",
    "#CCCCCC"
)
```

---

## Relationships

Ensure the following relationships are configured in Power BI:

1. `fact_transactions[customer_sk]` → `dim_customer[customer_sk]` (Many-to-One)
2. `fact_transactions[account_sk]` → `dim_account[account_sk]` (Many-to-One)
3. `fact_transactions[date_sk]` → `dim_date[date_sk]` (Many-to-One)
4. `fact_transactions[channel_sk]` → `dim_channel[channel_sk]` (Many-to-One)
5. `fact_transactions[execution_id]` → `etl_execution_log[execution_id]` (Many-to-One)
6. `data_quality_violations[execution_id]` → `etl_execution_log[execution_id]` (Many-to-One)

Set all relationships to:
- **Cardinality**: Many-to-One (or One-to-Many depending on direction)
- **Cross filter direction**: Single (or Both for dimension tables)
- **Make this relationship active**: Yes

---

## Performance Optimization

### 1. Use Aggregated Views

Import aggregated views instead of raw fact tables when possible:
- `vw_daily_transaction_volume` instead of `fact_transactions` for daily trends
- `vw_high_risk_customers` instead of joining fact and dimension tables

### 2. Reduce Data Volume

Apply filters during import:
```
WHERE created_at >= DATEADD(month, -12, GETDATE())
```

### 3. Use Calculated Columns Sparingly

Prefer measures over calculated columns for better performance.

### 4. Optimize DAX

- Use CALCULATE instead of FILTER when possible
- Avoid iterating functions (SUMX, AVERAGEX) on large tables
- Use variables (VAR) to avoid recalculating expressions

### 5. Configure Incremental Refresh

For large fact tables:
1. Add RangeStart and RangeEnd parameters
2. Configure incremental refresh policy (e.g., refresh last 7 days, keep 2 years)
3. Apply policy to `fact_transactions` table

---

## Publishing and Sharing

### Publish to Power BI Service

1. Click **File** → **Publish** → **Publish to Power BI**
2. Select workspace
3. Configure dataset settings:
   - Data source credentials
   - Scheduled refresh
   - Gateway connection (if needed)

### Share Dashboards

1. Create dashboard from report visuals
2. Click **Share** and enter email addresses
3. Configure permissions (view only or edit)
4. Enable **Allow recipients to share**

### Embed in Web Application

For embedding in the web dashboard:
1. Get embed code from Power BI Service
2. Configure embed token authentication
3. Add iframe to web dashboard HTML

---

## Next Steps

1. Connect Power BI Desktop to PostgreSQL
2. Import required tables and views
3. Create relationships between tables
4. Build measures from DAX library
5. Create visualizations following specifications above
6. Configure filters and interactions
7. Test dashboard with sample data
8. Publish to Power BI Service (optional)
9. Share with stakeholders

For detailed connection instructions, see [Power BI Connection Guide](powerbi_connection.md).
