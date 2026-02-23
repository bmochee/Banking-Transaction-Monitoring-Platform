#!/bin/bash
# Complete Workflow Demo Script
# This script demonstrates the complete Banking Transaction Monitoring Platform workflow
# from data generation through fraud detection

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Function to print colored output
print_header() {
    echo -e "\n${BLUE}=========================================="
    echo -e "$1"
    echo -e "==========================================${NC}\n"
}

print_success() {
    echo -e "${GREEN}✓ $1${NC}"
}

print_warning() {
    echo -e "${YELLOW}⚠ $1${NC}"
}

print_error() {
    echo -e "${RED}✗ $1${NC}"
}

print_info() {
    echo -e "${BLUE}ℹ $1${NC}"
}

# Function to wait for user input
wait_for_user() {
    echo -e "\n${YELLOW}Press Enter to continue...${NC}"
    read
}

# Function to check if service is running
check_service() {
    local service=$1
    if docker-compose ps | grep -q "$service.*Up"; then
        return 0
    else
        return 1
    fi
}

# Main demo workflow
main() {
    print_header "Banking Transaction Monitoring Platform - Complete Demo"
    
    echo "This demo will walk you through the complete platform workflow:"
    echo "  1. Environment setup and health checks"
    echo "  2. Data generation and loading"
    echo "  3. ETL pipeline execution"
    echo "  4. Feature engineering"
    echo "  5. ML model training and scoring"
    echo "  6. Fraud detection demonstration"
    echo "  7. Data quality and monitoring"
    echo ""
    echo "Estimated time: 10-15 minutes"
    echo ""
    
    wait_for_user
    
    # Step 1: Check environment
    print_header "Step 1: Environment Setup and Health Checks"
    
    print_info "Checking Docker services..."
    if ! docker-compose ps > /dev/null 2>&1; then
        print_error "Docker Compose is not running"
        print_info "Starting services..."
        docker-compose up -d
        sleep 10
    fi
    
    # Check each service
    services=("postgres" "airflow-webserver" "airflow-scheduler" "api")
    for service in "${services[@]}"; do
        if check_service "$service"; then
            print_success "$service is running"
        else
            print_warning "$service is not running, starting..."
            docker-compose up -d "$service"
            sleep 5
        fi
    done
    
    print_info "Waiting for services to be fully ready..."
    sleep 10
    
    # Check API health
    print_info "Checking API health..."
    if curl -s http://localhost:8000/health | grep -q "healthy"; then
        print_success "API is healthy"
    else
        print_warning "API health check failed, but continuing..."
    fi
    
    # Check database
    print_info "Checking database connection..."
    if docker-compose exec -T postgres pg_isready -U banking_user > /dev/null 2>&1; then
        print_success "Database is ready"
    else
        print_error "Database is not ready"
        exit 1
    fi
    
    wait_for_user
    
    # Step 2: Data generation
    print_header "Step 2: Data Generation and Loading"
    
    print_info "Checking for sample data..."
    if [ -d "Dataset" ] && [ -f "Dataset/customers.csv" ]; then
        print_success "Sample data found in Dataset folder"
        
        # Show data statistics
        echo ""
        echo "Data Statistics:"
        echo "  - Customers: $(wc -l < Dataset/customers.csv) records"
        echo "  - Accounts: $(wc -l < Dataset/accounts.csv) records"
        echo "  - Transactions: $(wc -l < Dataset/transactions.csv) records"
        if [ -f "Dataset/loans.csv" ]; then
            echo "  - Loans: $(wc -l < Dataset/loans.csv) records"
        fi
    else
        print_warning "Sample data not found, generating..."
        bash scripts/generate_sample_data.sh
    fi
    
    print_info "Initializing database schema..."
    bash scripts/init_db.sh
    print_success "Database schema initialized"
    
    print_info "Loading data into warehouse..."
    bash scripts/run_initial_load.sh
    print_success "Data loaded successfully"
    
    # Verify data in warehouse
    print_info "Verifying data in warehouse..."
    TRANSACTION_COUNT=$(docker-compose exec -T postgres psql -U banking_user -d banking_dw -t -c "SELECT COUNT(*) FROM fact_transactions;" | tr -d ' ')
    CUSTOMER_COUNT=$(docker-compose exec -T postgres psql -U banking_user -d banking_dw -t -c "SELECT COUNT(*) FROM dim_customer WHERE is_current = TRUE;" | tr -d ' ')
    
    echo ""
    echo "Warehouse Statistics:"
    echo "  - Transactions: $TRANSACTION_COUNT"
    echo "  - Customers: $CUSTOMER_COUNT"
    
    wait_for_user
    
    # Step 3: ETL Pipeline
    print_header "Step 3: ETL Pipeline Execution"
    
    print_info "The ETL pipeline processes data through three zones:"
    echo "  1. Raw Zone: Immutable original data"
    echo "  2. Cleaned Zone: Validated and standardized data"
    echo "  3. Curated Zone: Dimensional model in PostgreSQL"
    echo ""
    
    print_info "Triggering ETL pipeline via Airflow..."
    bash scripts/trigger_etl_pipeline.sh
    
    print_info "Waiting for pipeline to complete (this may take 1-2 minutes)..."
    sleep 30
    
    # Check pipeline status
    print_info "Checking pipeline execution status..."
    LATEST_EXECUTION=$(docker-compose exec -T postgres psql -U banking_user -d banking_dw -t -c "
        SELECT execution_id FROM etl_execution_log 
        ORDER BY start_time DESC LIMIT 1;" | tr -d ' ')
    
    if [ -n "$LATEST_EXECUTION" ]; then
        print_success "Latest execution: $LATEST_EXECUTION"
        
        # Get execution details
        docker-compose exec -T postgres psql -U banking_user -d banking_dw -c "
            SELECT 
                execution_id,
                pipeline_name,
                status,
                records_processed,
                records_rejected,
                start_time,
                end_time
            FROM etl_execution_log
            WHERE execution_id = '$LATEST_EXECUTION';"
    fi
    
    wait_for_user
    
    # Step 4: Feature Engineering
    print_header "Step 4: Feature Engineering for Machine Learning"
    
    print_info "Feature engineering calculates behavioral features:"
    echo "  - Transaction velocity (7-day and 30-day windows)"
    echo "  - Average spend patterns"
    echo "  - Geographic deviation from typical locations"
    echo "  - Repayment behavior metrics"
    echo ""
    
    print_info "Triggering feature engineering pipeline..."
    bash scripts/trigger_feature_engineering.sh
    
    print_info "Waiting for feature calculation (this may take 1-2 minutes)..."
    sleep 30
    
    # Check features
    print_info "Checking generated features..."
    FEATURE_COUNT=$(docker-compose exec -T postgres psql -U banking_user -d banking_dw -t -c "SELECT COUNT(*) FROM ml_features;" | tr -d ' ')
    
    if [ "$FEATURE_COUNT" -gt 0 ]; then
        print_success "Generated $FEATURE_COUNT feature records"
        
        # Show sample features
        echo ""
        echo "Sample Features:"
        docker-compose exec -T postgres psql -U banking_user -d banking_dw -c "
            SELECT 
                customer_id,
                transaction_velocity_7d,
                avg_spend_7d,
                geographic_deviation
            FROM ml_features
            LIMIT 5;"
    else
        print_warning "No features generated yet"
    fi
    
    wait_for_user
    
    # Step 5: ML Model Training
    print_header "Step 5: Machine Learning Model Training and Scoring"
    
    print_info "The platform includes three ML models:"
    echo "  1. Fraud Detection: Identifies fraudulent transactions"
    echo "  2. Risk Scoring: Assesses customer risk levels"
    echo "  3. Loan Default Prediction: Predicts loan defaults"
    echo ""
    
    print_info "Checking for trained models..."
    if [ -d "models/fraud_detection" ] && [ "$(ls -A models/fraud_detection)" ]; then
        print_success "Fraud detection model found"
    else
        print_info "Training models (this may take 2-3 minutes)..."
        python scripts/train_initial_models.py
        print_success "Models trained successfully"
    fi
    
    # Check model performance
    print_info "Checking model performance metrics..."
    docker-compose exec -T postgres psql -U banking_user -d banking_dw -c "
        SELECT 
            model_name,
            model_version,
            accuracy,
            precision_score,
            recall,
            f1_score
        FROM model_performance_log
        ORDER BY evaluation_date DESC
        LIMIT 3;"
    
    wait_for_user
    
    # Step 6: Fraud Detection Demo
    print_header "Step 6: Fraud Detection Demonstration"
    
    print_info "Let's demonstrate fraud detection with sample transactions..."
    echo ""
    
    # Get a sample customer
    SAMPLE_CUSTOMER=$(docker-compose exec -T postgres psql -U banking_user -d banking_dw -t -c "
        SELECT customer_id FROM dim_customer 
        WHERE is_current = TRUE 
        LIMIT 1;" | tr -d ' ')
    
    if [ -n "$SAMPLE_CUSTOMER" ]; then
        print_info "Using customer: $SAMPLE_CUSTOMER"
        
        # Get customer risk score
        print_info "Fetching customer risk score..."
        curl -s "http://localhost:8000/api/v1/customers/$SAMPLE_CUSTOMER/risk" \
            -H "Authorization: Bearer $(curl -s -X POST http://localhost:8000/auth/token \
                -d 'username=admin&password=admin' | jq -r '.access_token')" \
            | jq '.'
        
        echo ""
        print_info "Predicting fraud for a high-value transaction..."
        
        # Predict fraud for suspicious transaction
        curl -s -X POST "http://localhost:8000/api/v1/fraud/predict" \
            -H "Authorization: Bearer $(curl -s -X POST http://localhost:8000/auth/token \
                -d 'username=admin&password=admin' | jq -r '.access_token')" \
            -H "Content-Type: application/json" \
            -d "{
                \"customer_id\": \"$SAMPLE_CUSTOMER\",
                \"amount\": 5000.00,
                \"channel\": \"ONLINE\",
                \"merchant_category\": \"ELECTRONICS\",
                \"location_latitude\": 37.7749,
                \"location_longitude\": -122.4194,
                \"timestamp\": \"$(date -u +%Y-%m-%dT%H:%M:%SZ)\"
            }" | jq '.'
    fi
    
    wait_for_user
    
    # Step 7: Data Quality and Monitoring
    print_header "Step 7: Data Quality and Monitoring"
    
    print_info "Checking data quality metrics..."
    curl -s "http://localhost:8000/api/v1/quality/metrics" \
        -H "Authorization: Bearer $(curl -s -X POST http://localhost:8000/auth/token \
            -d 'username=admin&password=admin' | jq -r '.access_token')" \
        | jq '.'
    
    echo ""
    print_info "Checking pipeline status..."
    curl -s "http://localhost:8000/api/v1/pipeline/status" \
        -H "Authorization: Bearer $(curl -s -X POST http://localhost:8000/auth/token \
            -d 'username=admin&password=admin' | jq -r '.access_token')" \
        | jq '.'
    
    echo ""
    print_info "Checking data quality violations..."
    docker-compose exec -T postgres psql -U banking_user -d banking_dw -c "
        SELECT 
            rule_name,
            severity,
            COUNT(*) as violation_count
        FROM data_quality_violations
        WHERE created_at > NOW() - INTERVAL '24 hours'
        GROUP BY rule_name, severity
        ORDER BY violation_count DESC
        LIMIT 10;"
    
    wait_for_user
    
    # Final summary
    print_header "Demo Complete!"
    
    print_success "You've successfully completed the platform demo!"
    echo ""
    echo "What you've seen:"
    echo "  ✓ Data loading from raw sources to dimensional warehouse"
    echo "  ✓ ETL pipeline with data quality enforcement"
    echo "  ✓ Feature engineering for machine learning"
    echo "  ✓ ML model training and fraud detection"
    echo "  ✓ Real-time API for risk scoring and predictions"
    echo "  ✓ Comprehensive monitoring and data quality tracking"
    echo ""
    echo "Next steps:"
    echo "  1. Explore Airflow UI: http://localhost:8080 (admin/admin)"
    echo "  2. Try API endpoints: http://localhost:8000/docs"
    echo "  3. View web dashboard: http://localhost:3000"
    echo "  4. Connect Power BI: See docs/POWERBI_QUICK_START.md"
    echo "  5. Review documentation: docs/"
    echo ""
    echo "For more information:"
    echo "  - README.md: Quick start and setup"
    echo "  - docs/architecture.md: System architecture"
    echo "  - docs/api_documentation.md: API reference"
    echo "  - docs/operations_guide.md: Operations and troubleshooting"
    echo "  - docs/developer_guide.md: Development guide"
    echo ""
    
    print_success "Thank you for trying the Banking Transaction Monitoring Platform!"
}

# Run main function
main
