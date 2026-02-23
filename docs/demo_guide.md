# Banking Transaction Monitoring Platform - Demo Guide

## Overview

This guide provides instructions for running the complete platform demonstration. The demo showcases all major features including data loading, ETL pipelines, feature engineering, ML models, fraud detection, and monitoring.

## Demo Scenario

**Scenario**: Detecting Fraudulent Transactions in Real-Time

The demo simulates a banking environment where:
1. Customer transaction data is continuously ingested
2. Data quality rules are enforced during ETL
3. Behavioral features are calculated for each customer
4. ML models predict fraud risk for transactions
5. High-risk transactions are flagged for review
6. Platform health and data quality are monitored

## Prerequisites

Before running the demo, ensure:

- Docker and Docker Compose are installed
- All services are running (`docker-compose up -d`)
- Database is initialized (`bash scripts/init_db.sh`)
- Sample data is available (Dataset folder)
- At least 8GB RAM available
- Ports 5432, 8080, 8000, 3000 are available

## Quick Demo (5 Minutes)

For a quick demonstration of key features:

```bash
# Run automated demo script
bash scripts/demo_complete_workflow.sh
```

This script will:
1. Check environment and services
2. Load sample data
3. Run ETL pipeline
4. Calculate ML features
5. Demonstrate fraud detection
6. Show monitoring capabilities

## Detailed Demo (15 Minutes)

For a more detailed walkthrough with explanations:

### Step 1: Environment Setup (2 minutes)

**Check Services**:
```bash
# View all services
docker-compose ps

# Check API health
curl http://localhost:8000/health

# Check database
docker-compose exec postgres pg_isready -U banking_user
```

**Expected Output**:
- All services show "Up" status
- API returns `{"status": "healthy"}`
- Database returns "accepting connections"

### Step 2: Data Overview (2 minutes)

**Explore Sample Data**:
```bash
# View data files
ls -lh Dataset/

# Check data statistics
wc -l Dataset/*.csv

# Preview customer data
head -5 Dataset/customers.csv

# Preview transaction data
head -5 Dataset/transactions.csv
```

**Sample Data Includes**:
- **Customers**: 1,000+ customer profiles with demographics and risk ratings
- **Accounts**: 1,500+ bank accounts linked to customers
- **Transactions**: 10,000+ transaction records with amounts, channels, and timestamps
- **Loans**: 500+ loan records with repayment history
- **Reference Data**: Account types, branches, merchant categories

### Step 3: Data Loading (3 minutes)

**Load Data into Warehouse**:
```bash
# Run initial data load
bash scripts/run_initial_load.sh
```

**Verify Data in Warehouse**:
```bash
# Check transaction count
docker-compose exec postgres psql -U banking_user -d banking_dw -c "
  SELECT COUNT(*) as transaction_count FROM fact_transactions;
"

# Check customer count
docker-compose exec postgres psql -U banking_user -d banking_dw -c "
  SELECT COUNT(*) as customer_count FROM dim_customer WHERE is_current = TRUE;
"

# View sample transactions
docker-compose exec postgres psql -U banking_user -d banking_dw -c "
  SELECT 
    t.transaction_id,
    c.customer_id,
    t.amount,
    ch.channel_name,
    d.full_date
  FROM fact_transactions t
  JOIN dim_customer c ON t.customer_sk = c.customer_sk
  JOIN dim_channel ch ON t.channel_sk = ch.channel_sk
  JOIN dim_date d ON t.date_sk = d.date_sk
  LIMIT 10;
"
```

**Expected Results**:
- Thousands of transactions loaded
- Hundreds of customers loaded
- Data properly linked across dimension tables

### Step 4: ETL Pipeline (3 minutes)

**Trigger ETL Pipeline**:
```bash
# Trigger via Airflow
bash scripts/trigger_etl_pipeline.sh

# Or trigger via Airflow UI
# Navigate to: http://localhost:8080
# Click on "etl_pipeline_dag"
# Click "Trigger DAG" button
```

**Monitor Pipeline Execution**:
```bash
# Check execution log
docker-compose exec postgres psql -U banking_user -d banking_dw -c "
  SELECT 
    execution_id,
    pipeline_name,
    status,
    records_processed,
    records_rejected,
    start_time,
    end_time,
    end_time - start_time as duration
  FROM etl_execution_log
  ORDER BY start_time DESC
  LIMIT 5;
"

# Check data quality violations
docker-compose exec postgres psql -U banking_user -d banking_dw -c "
  SELECT 
    rule_name,
    severity,
    COUNT(*) as violation_count
  FROM data_quality_violations
  WHERE created_at > NOW() - INTERVAL '1 hour'
  GROUP BY rule_name, severity
  ORDER BY violation_count DESC;
"
```

**Expected Results**:
- Pipeline completes successfully
- Records processed count matches input
- Few or no data quality violations
- Execution time under 2 minutes

### Step 5: Feature Engineering (2 minutes)

**Trigger Feature Engineering**:
```bash
# Trigger feature engineering pipeline
bash scripts/trigger_feature_engineering.sh
```

**View Generated Features**:
```bash
# Check feature count
docker-compose exec postgres psql -U banking_user -d banking_dw -c "
  SELECT COUNT(*) as feature_count FROM ml_features;
"

# View sample features
docker-compose exec postgres psql -U banking_user -d banking_dw -c "
  SELECT 
    customer_id,
    as_of_date,
    transaction_velocity_7d,
    transaction_velocity_30d,
    avg_spend_7d,
    avg_spend_30d,
    geographic_deviation,
    repayment_on_time_rate
  FROM ml_features
  ORDER BY transaction_velocity_7d DESC
  LIMIT 10;
"
```

**Expected Results**:
- Features calculated for all active customers
- Velocity and spend metrics populated
- Geographic deviation calculated
- Repayment metrics available for customers with loans

### Step 6: ML Model Training (2 minutes)

**Train Models**:
```bash
# Train all models
python scripts/train_initial_models.py
```

**Check Model Performance**:
```bash
# View model metrics
docker-compose exec postgres psql -U banking_user -d banking_dw -c "
  SELECT 
    model_name,
    model_version,
    evaluation_date,
    accuracy,
    precision_score,
    recall,
    f1_score,
    auc_roc
  FROM model_performance_log
  ORDER BY evaluation_date DESC;
"

# Check model files
ls -lh models/fraud_detection/
ls -lh models/risk_scoring/
ls -lh models/default_prediction/
```

**Expected Results**:
- Three models trained successfully
- Accuracy >80% for all models
- Model files saved with version numbers
- Performance metrics logged

### Step 7: Fraud Detection Demo (3 minutes)

**Get Authentication Token**:
```bash
# Login to get token
TOKEN=$(curl -s -X POST "http://localhost:8000/auth/token" \
  -d "username=admin&password=admin" \
  | jq -r '.access_token')

echo "Token: $TOKEN"
```

**Get Customer Risk Score**:
```bash
# Get risk score for a customer
curl -s "http://localhost:8000/api/v1/customers/CUST_001/risk" \
  -H "Authorization: Bearer $TOKEN" \
  | jq '.'
```

**Expected Response**:
```json
{
  "customer_id": "CUST_001",
  "risk_rating": "HIGH",
  "risk_score": 0.85,
  "factors": {
    "transaction_velocity_7d": 25,
    "transaction_velocity_30d": 95,
    "avg_spend_7d": 1250.00,
    "avg_spend_30d": 1100.00,
    "geographic_deviation": 0.75,
    "repayment_on_time_rate": 0.60
  },
  "last_updated": "2024-01-15T10:30:45Z"
}
```

**Predict Fraud for Transaction**:
```bash
# Predict fraud for a suspicious transaction
curl -s -X POST "http://localhost:8000/api/v1/fraud/predict" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "customer_id": "CUST_001",
    "amount": 5000.00,
    "channel": "ONLINE",
    "merchant_category": "ELECTRONICS",
    "location_latitude": 37.7749,
    "location_longitude": -122.4194,
    "timestamp": "2024-01-15T10:30:45Z"
  }' \
  | jq '.'
```

**Expected Response**:
```json
{
  "transaction_id": "TXN_PRED_12345",
  "fraud_probability": 0.85,
  "fraud_prediction": "FRAUD",
  "confidence": 0.92,
  "risk_factors": [
    "High transaction amount compared to customer average",
    "Unusual geographic location",
    "High transaction velocity in last 24 hours"
  ],
  "model_version": "fraud_detection_v1.0",
  "prediction_timestamp": "2024-01-15T10:30:50Z"
}
```

**Interpretation**:
- **fraud_probability**: 0.85 (85% chance of fraud)
- **fraud_prediction**: "FRAUD" (flagged as fraudulent)
- **confidence**: 0.92 (92% confidence in prediction)
- **risk_factors**: Specific reasons for fraud flag

## Demo Scenarios

### Scenario 1: Normal Transaction

**Transaction Details**:
- Amount: $50.00
- Channel: ATM
- Location: Customer's home city
- Time: During business hours

**Expected Result**:
- fraud_probability: <0.3
- fraud_prediction: "LEGITIMATE"
- No risk factors flagged

### Scenario 2: Suspicious Transaction

**Transaction Details**:
- Amount: $5,000.00
- Channel: ONLINE
- Location: Foreign country
- Time: 3 AM

**Expected Result**:
- fraud_probability: >0.7
- fraud_prediction: "FRAUD"
- Multiple risk factors:
  - High amount
  - Unusual location
  - Unusual time
  - High velocity

### Scenario 3: Borderline Transaction

**Transaction Details**:
- Amount: $500.00
- Channel: MOBILE
- Location: Nearby city
- Time: Evening

**Expected Result**:
- fraud_probability: 0.4-0.6
- fraud_prediction: "REVIEW"
- Some risk factors flagged
- Requires manual review

## Monitoring and Dashboards

### Airflow UI

**Access**: http://localhost:8080 (admin/admin)

**Features to Explore**:
1. **DAGs**: View all pipeline workflows
2. **Graph View**: See task dependencies
3. **Tree View**: See execution history
4. **Logs**: View detailed task logs
5. **Admin**: Manage connections and variables

**Demo Actions**:
- Trigger ETL pipeline manually
- View task execution logs
- Check pipeline success rate
- Monitor task duration

### API Documentation

**Access**: http://localhost:8000/docs

**Features to Explore**:
1. **Interactive API**: Try endpoints directly
2. **Request/Response Schemas**: See data models
3. **Authentication**: Test JWT tokens
4. **Error Responses**: See error handling

**Demo Actions**:
- Try transaction summary endpoint
- Test fraud prediction
- Check data quality metrics
- View pipeline status

### Web Dashboard

**Access**: http://localhost:3000

**Features to Explore**:
1. **Platform Overview**: Key metrics
2. **Transaction Activity**: Volume trends
3. **Data Quality**: Violation trends
4. **Model Performance**: Accuracy charts

### Power BI Dashboards

**Setup**: See [Power BI Quick Start](POWERBI_QUICK_START.md)

**Dashboards Available**:
1. **Transaction Analytics**: Volume, trends, channels
2. **Data Quality Metrics**: Violations, pipeline status
3. **Risk Analytics**: High-risk customers, patterns
4. **Model Performance**: Accuracy, drift detection

## Expected Outputs

### Data Quality Report

```
Execution ID: etl_20240115_103045
Status: SUCCESS
Records Processed: 10,000
Records Rejected: 25
Rejection Rate: 0.25%

Violations by Rule:
- non_negative_amount: 3 (ERROR)
- account_exists: 2 (CRITICAL)
- threshold_exceeded: 15 (WARNING)
- structuring_detected: 5 (WARNING)

Quality Score: 99.75%
```

### Model Performance Summary

```
Fraud Detection Model v1.0:
- Accuracy: 92.5%
- Precision: 89.3%
- Recall: 94.1%
- F1 Score: 91.6%
- AUC-ROC: 0.95

Risk Scoring Model v1.0:
- Accuracy: 88.7%
- Precision: 85.2%
- Recall: 90.3%
- F1 Score: 87.7%

Default Prediction Model v1.0:
- Accuracy: 86.4%
- Precision: 82.1%
- Recall: 88.9%
- F1 Score: 85.4%
```

### Pipeline Execution Summary

```
Pipeline: etl_pipeline_dag
Execution: etl_20240115_103045
Start Time: 2024-01-15 10:30:45
End Time: 2024-01-15 10:32:30
Duration: 1 minute 45 seconds
Status: SUCCESS

Tasks:
✓ extract_raw_data (15s)
✓ validate_schema (10s)
✓ cleanse_data (20s)
✓ check_quality (15s)
✓ load_dimensions (25s)
✓ load_facts (20s)

Records Processed: 10,000
Records Rejected: 25
Quality Score: 99.75%
```

## Troubleshooting

### Demo Script Fails

**Problem**: `demo_complete_workflow.sh` exits with error

**Solutions**:
1. Check all services are running: `docker-compose ps`
2. Check logs: `docker-compose logs`
3. Restart services: `docker-compose restart`
4. Run steps manually instead of using script

### No Data in Warehouse

**Problem**: Queries return 0 records

**Solutions**:
1. Run initial load: `bash scripts/run_initial_load.sh`
2. Check Dataset folder exists: `ls -lh Dataset/`
3. Check database connection: `docker-compose exec postgres pg_isready`

### API Returns 401 Unauthorized

**Problem**: API calls fail with authentication error

**Solutions**:
1. Get new token: `curl -X POST http://localhost:8000/auth/token -d "username=admin&password=admin"`
2. Check token expiration (tokens expire after 1 hour)
3. Verify API is running: `curl http://localhost:8000/health`

### Models Not Found

**Problem**: Fraud prediction fails with "model not available"

**Solutions**:
1. Train models: `python scripts/train_initial_models.py`
2. Check model files: `ls -lh models/fraud_detection/`
3. Check feature data: `SELECT COUNT(*) FROM ml_features;`

## Next Steps

After completing the demo:

1. **Explore Documentation**:
   - [Architecture](architecture.md) - System design
   - [API Documentation](api_documentation.md) - API reference
   - [Operations Guide](operations_guide.md) - Operations and troubleshooting
   - [Developer Guide](developer_guide.md) - Development guide

2. **Customize Platform**:
   - Add new data sources
   - Create custom ML models
   - Build custom dashboards
   - Extend API endpoints

3. **Deploy to Production**:
   - Configure production environment
   - Set up monitoring and alerting
   - Implement backup procedures
   - Configure security settings

4. **Integrate with Systems**:
   - Connect to real data sources
   - Integrate with existing tools
   - Set up CI/CD pipeline
   - Configure external authentication

## Support

For questions or issues:
- Check [Troubleshooting Guide](../README.md#troubleshooting)
- Review [Operations Guide](operations_guide.md)
- Open an issue on GitHub
- Contact the development team

---

**Last Updated**: 2024-01-15  
**Version**: 1.0.0
