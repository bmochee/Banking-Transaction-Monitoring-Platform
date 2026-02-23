"""FastAPI Server for Banking Transaction Monitoring Platform.

This module implements REST API endpoints for:
- Customer transaction summaries
- Risk score retrieval
- Fraud prediction
- Data quality metrics
- Pipeline status monitoring

Requirements: 10.7, 7.6, 13.1
"""

from datetime import date, datetime, timedelta
from typing import Dict, Optional, List
from fastapi import FastAPI, HTTPException, Depends, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel, Field
import os
from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError

# Import platform components
import sys
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from storage.data_warehouse import DataWarehouse
from security.access_control import AccessControlManager, Permission
from ml.model_manager import ModelManager

# Import authentication
from api.auth import (
    Token, authenticate_user, create_access_token,
    get_current_active_user, require_permission, User,
    ACCESS_TOKEN_EXPIRE_MINUTES
)


# Pydantic models for request/response validation
class TransactionSummaryRequest(BaseModel):
    """Request model for transaction summary endpoint."""
    customer_id: str = Field(..., description="Customer identifier", example="CUST001")
    start_date: date = Field(..., description="Start date for summary period", example="2024-01-01")
    end_date: date = Field(..., description="End date for summary period", example="2024-01-31")


class TransactionSummaryResponse(BaseModel):
    """Response model for transaction summary."""
    customer_id: str = Field(example="CUST001")
    start_date: date = Field(example="2024-01-01")
    end_date: date = Field(example="2024-01-31")
    total_transactions: int = Field(example=45)
    total_amount: float = Field(example=12500.50)
    average_amount: float = Field(example=277.79)
    channels_used: List[str] = Field(example=["ATM", "Online", "Mobile"])
    merchant_categories: List[str] = Field(example=["Retail", "Groceries", "Gas"])


class RiskScoreResponse(BaseModel):
    """Response model for risk score."""
    customer_id: str = Field(example="CUST001")
    risk_rating: str = Field(example="medium")
    risk_score: Optional[float] = Field(None, example=0.65)
    contributing_factors: List[str] = Field(example=["High transaction velocity", "Multiple channels"])
    last_updated: datetime = Field(example="2024-01-15T10:30:00")


class FraudPredictionRequest(BaseModel):
    """Request model for fraud prediction."""
    transaction_id: str = Field(..., example="TXN123456")
    customer_id: str = Field(..., example="CUST001")
    amount: float = Field(..., example=5000.00)
    merchant_category: str = Field(..., example="Electronics")
    channel: str = Field(..., example="online")
    location_latitude: Optional[float] = Field(None, example=40.7128)
    location_longitude: Optional[float] = Field(None, example=-74.0060)


class FraudPredictionResponse(BaseModel):
    """Response model for fraud prediction."""
    transaction_id: str = Field(example="TXN123456")
    fraud_probability: float = Field(example=0.23)
    is_fraudulent: bool = Field(example=False)
    confidence: str = Field(example="high")
    risk_factors: List[str] = Field(example=["High transaction amount", "Online channel"])


class DataQualityMetricsResponse(BaseModel):
    """Response model for data quality metrics."""
    execution_id: str = Field(example="etl_20240115_103045")
    pipeline_name: str = Field(example="ETL Pipeline")
    total_violations: int = Field(example=15)
    violations_by_severity: Dict[str, int] = Field(example={"critical": 2, "error": 5, "warning": 8})
    violations_by_rule: Dict[str, int] = Field(example={"non_negative_amount": 5, "account_exists": 2})
    data_quality_score: float = Field(example=98.5)
    timestamp: datetime = Field(example="2024-01-15T10:30:45")


class PipelineStatusResponse(BaseModel):
    """Response model for pipeline status."""
    pipeline_name: str = Field(example="ETL Pipeline")
    last_execution_id: str = Field(example="etl_20240115_103045")
    status: str = Field(example="success")
    start_time: datetime = Field(example="2024-01-15T10:00:00")
    end_time: Optional[datetime] = Field(None, example="2024-01-15T10:30:45")
    records_processed: Optional[int] = Field(None, example=15000)
    records_rejected: Optional[int] = Field(None, example=23)
    error_message: Optional[str] = Field(None, example=None)


class HealthResponse(BaseModel):
    """Response model for health check."""
    status: str = Field(example="healthy")
    timestamp: datetime = Field(example="2024-01-15T10:30:45")
    services: Dict[str, str] = Field(example={"api": "healthy", "database": "healthy"})


# Initialize FastAPI app
app = FastAPI(
    title="Banking Transaction Monitoring API",
    description="""
    REST API for Banking Transaction Monitoring Platform
    
    ## Features
    
    * **Transaction Monitoring**: Query customer transaction summaries and patterns
    * **Risk Assessment**: Retrieve customer risk scores and contributing factors
    * **Fraud Detection**: Real-time fraud prediction for transactions
    * **Data Quality**: Monitor data quality metrics and violations
    * **Pipeline Status**: Track ETL pipeline executions and health
    
    ## Authentication
    
    Most endpoints require JWT authentication. Use the `/api/v1/auth/token` endpoint
    to obtain an access token, then include it in the Authorization header:
    
    ```
    Authorization: Bearer <your_token>
    ```
    
    ### Default Users
    
    - **admin** / admin123 - Full system access
    - **analyst** / analyst123 - Read-only analytics access
    - **engineer** / engineer123 - ETL and data operations
    - **auditor** / auditor123 - Audit and compliance access
    
    ## Rate Limiting
    
    API requests are rate-limited to prevent abuse. Contact your administrator
    if you need higher limits.
    
    ## Support
    
    For API support, contact the platform team or refer to the documentation
    at `/docs` (Swagger UI) or `/redoc` (ReDoc).
    """,
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    contact={
        "name": "Platform Team",
        "email": "platform@example.com",
    },
    license_info={
        "name": "Proprietary",
    },
)

# Add CORS middleware for web dashboard access
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, specify exact origins
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Dependency injection for database connection
def get_db_connection():
    """Get database connection string from environment."""
    # Use DATABASE_URL if available (set in docker-compose)
    db_url = os.getenv("DATABASE_URL")
    if db_url:
        return db_url
    
    # Otherwise construct from individual variables
    db_host = os.getenv("POSTGRES_HOST", "localhost")
    db_port = os.getenv("POSTGRES_PORT", "5432")
    db_name = os.getenv("POSTGRES_DB", "banking_dw")
    db_user = os.getenv("POSTGRES_USER", "banking_user")
    db_password = os.getenv("POSTGRES_PASSWORD", "banking_pass")
    
    return f"postgresql://{db_user}:{db_password}@{db_host}:{db_port}/{db_name}"


def get_data_warehouse():
    """Dependency to get DataWarehouse instance."""
    connection_string = get_db_connection()
    return DataWarehouse(connection_string)


def get_access_control():
    """Dependency to get AccessControlManager instance."""
    return AccessControlManager()


def get_model_manager():
    """Dependency to get ModelManager instance."""
    model_dir = os.getenv("MODEL_DIR", "models")
    return ModelManager(model_dir)


# API Endpoints

@app.get("/", tags=["Root"])
async def root():
    """Root endpoint with API information."""
    return {
        "name": "Banking Transaction Monitoring API",
        "version": "1.0.0",
        "status": "running",
        "docs": "/docs",
        "authentication": "JWT Bearer token required for protected endpoints"
    }


@app.post("/api/v1/auth/token", response_model=Token, tags=["Authentication"])
async def login(form_data: OAuth2PasswordRequestForm = Depends()):
    """
    Login endpoint to obtain JWT access token.
    
    Use the token in subsequent requests with Authorization header:
    Authorization: Bearer <token>
    
    Default users:
    - admin/admin123 (full access)
    - analyst/analyst123 (read-only analytics)
    - engineer/engineer123 (ETL and data operations)
    - auditor/auditor123 (audit and compliance)
    """
    user = authenticate_user(form_data.username, form_data.password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={"sub": user.username, "roles": user.roles},
        expires_delta=access_token_expires
    )
    
    return Token(access_token=access_token, token_type="bearer")


@app.get("/api/v1/auth/me", response_model=User, tags=["Authentication"])
async def read_users_me(current_user: User = Depends(get_current_active_user)):
    """Get current user information."""
    return current_user


@app.get("/health", response_model=HealthResponse, tags=["Health"])
async def health_check(dw: DataWarehouse = Depends(get_data_warehouse)):
    """
    Health check endpoint for container health monitoring.
    
    Checks:
    - API service status
    - Database connectivity
    
    Requirements: 7.6
    """
    services = {"api": "healthy"}
    
    # Check database connectivity
    try:
        with dw.engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        services["database"] = "healthy"
    except Exception as e:
        services["database"] = f"unhealthy: {str(e)}"
    
    overall_status = "healthy" if all(s == "healthy" for s in services.values()) else "degraded"
    
    return HealthResponse(
        status=overall_status,
        timestamp=datetime.now(),
        services=services
    )


@app.get("/ready", tags=["Health"])
async def readiness_check(dw: DataWarehouse = Depends(get_data_warehouse)):
    """
    Readiness probe endpoint for container orchestration.
    
    Verifies that the service is ready to accept requests.
    
    Requirements: 7.6
    """
    try:
        # Check database connectivity
        with dw.engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        
        return {"status": "ready", "timestamp": datetime.now()}
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Service not ready: {str(e)}"
        )


@app.post("/api/v1/transactions/summary", response_model=TransactionSummaryResponse, tags=["Transactions"])
async def get_transaction_summary(
    request: TransactionSummaryRequest,
    dw: DataWarehouse = Depends(get_data_warehouse),
    current_user: User = Depends(require_permission(Permission.READ_CUSTOMER_DATA))
):
    """
    Get transaction summary for a customer within a date range.
    
    Returns aggregated transaction statistics including:
    - Total transaction count
    - Total and average amounts
    - Channels used
    - Merchant categories
    
    Requires: READ_CUSTOMER_DATA permission
    Requirements: 10.7
    """
    try:
        # Query transactions for customer within date range
        query = text("""
            SELECT 
                COUNT(*) as total_transactions,
                SUM(ft.amount) as total_amount,
                AVG(ft.amount) as average_amount,
                ARRAY_AGG(DISTINCT dc.channel_name) as channels,
                ARRAY_AGG(DISTINCT ft.merchant_category) as categories
            FROM fact_transactions ft
            JOIN dim_customer dcust ON ft.customer_sk = dcust.customer_sk
            JOIN dim_channel dc ON ft.channel_sk = dc.channel_sk
            JOIN dim_date dd ON ft.date_sk = dd.date_sk
            WHERE dcust.customer_id = :customer_id
                AND dcust.is_current = TRUE
                AND dd.full_date BETWEEN :start_date AND :end_date
        """)
        
        with dw.engine.connect() as conn:
            result = conn.execute(query, {
                'customer_id': request.customer_id,
                'start_date': request.start_date,
                'end_date': request.end_date
            }).fetchone()
            
            if not result or result[0] == 0:
                return TransactionSummaryResponse(
                    customer_id=request.customer_id,
                    start_date=request.start_date,
                    end_date=request.end_date,
                    total_transactions=0,
                    total_amount=0.0,
                    average_amount=0.0,
                    channels_used=[],
                    merchant_categories=[]
                )
            
            return TransactionSummaryResponse(
                customer_id=request.customer_id,
                start_date=request.start_date,
                end_date=request.end_date,
                total_transactions=result[0],
                total_amount=float(result[1] or 0),
                average_amount=float(result[2] or 0),
                channels_used=[c for c in (result[3] or []) if c],
                merchant_categories=[cat for cat in (result[4] or []) if cat]
            )
    
    except SQLAlchemyError as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Database error: {str(e)}"
        )


@app.get("/api/v1/customers/{customer_id}/risk-score", response_model=RiskScoreResponse, tags=["Risk"])
async def get_risk_score(
    customer_id: str,
    dw: DataWarehouse = Depends(get_data_warehouse),
    mm: ModelManager = Depends(get_model_manager),
    current_user: User = Depends(require_permission(Permission.READ_CUSTOMER_DATA))
):
    """
    Get current risk score and rating for a customer.
    
    Returns:
    - Current risk rating from dimension table
    - ML-based risk score (if available)
    - Contributing risk factors
    
    Requires: READ_CUSTOMER_DATA permission
    Requirements: 10.7
    """
    try:
        # Query customer risk rating
        query = text("""
            SELECT customer_id, risk_rating, income_bracket, kyc_status, updated_at
            FROM dim_customer
            WHERE customer_id = :customer_id AND is_current = TRUE
        """)
        
        with dw.engine.connect() as conn:
            result = conn.execute(query, {'customer_id': customer_id}).fetchone()
            
            if not result:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Customer {customer_id} not found"
                )
            
            risk_rating = result[1]
            income_bracket = result[2]
            kyc_status = result[3]
            updated_at = result[4]
            
            # Determine contributing factors
            contributing_factors = []
            if risk_rating in ['high', 'very_high']:
                contributing_factors.append(f"High risk rating: {risk_rating}")
            if kyc_status != 'verified':
                contributing_factors.append(f"KYC status: {kyc_status}")
            if income_bracket in ['low', 'very_low']:
                contributing_factors.append(f"Income bracket: {income_bracket}")
            
            # Try to get ML-based risk score (if model exists)
            risk_score = None
            try:
                # Check if risk scoring model exists
                latest_version = mm.get_latest_version("risk_scoring")
                if latest_version:
                    # In a real implementation, we would load features and score
                    # For now, return None to indicate ML score not available
                    risk_score = None
            except:
                pass
            
            return RiskScoreResponse(
                customer_id=customer_id,
                risk_rating=risk_rating,
                risk_score=risk_score,
                contributing_factors=contributing_factors if contributing_factors else ["No significant risk factors"],
                last_updated=updated_at
            )
    
    except HTTPException:
        raise
    except SQLAlchemyError as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Database error: {str(e)}"
        )


@app.post("/api/v1/fraud/predict", response_model=FraudPredictionResponse, tags=["Fraud Detection"])
async def get_fraud_prediction(
    request: FraudPredictionRequest,
    mm: ModelManager = Depends(get_model_manager),
    current_user: User = Depends(require_permission(Permission.READ_MODEL_PREDICTIONS))
):
    """
    Get fraud prediction for a transaction.
    
    Uses trained fraud detection model to score transaction.
    Returns fraud probability and risk factors.
    
    Requires: READ_MODEL_PREDICTIONS permission
    Requirements: 10.7
    """
    try:
        # Try to load fraud detection model
        latest_version = mm.get_latest_version("fraud_detection")
        
        if not latest_version:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Fraud detection model not available"
            )
        
        model, metadata = mm.load_model("fraud_detection", latest_version)
        
        # In a real implementation, we would:
        # 1. Engineer features from the transaction
        # 2. Score using the model
        # 3. Return prediction
        
        # For now, return a mock response
        # This would be replaced with actual feature engineering and scoring
        import pandas as pd
        
        # Mock feature engineering (would use FeatureEngineer in production)
        features = pd.DataFrame({
            'amount': [request.amount],
            'channel_encoded': [hash(request.channel) % 10],
            'merchant_category_encoded': [hash(request.merchant_category) % 20]
        })
        
        # Get prediction
        fraud_prob = float(mm.batch_predict(model, features, return_proba=True).iloc[0])
        is_fraudulent = fraud_prob > 0.5
        
        # Determine confidence level
        if fraud_prob > 0.8 or fraud_prob < 0.2:
            confidence = "high"
        elif fraud_prob > 0.6 or fraud_prob < 0.4:
            confidence = "medium"
        else:
            confidence = "low"
        
        # Identify risk factors
        risk_factors = []
        if request.amount > 10000:
            risk_factors.append("High transaction amount")
        if request.channel == "online":
            risk_factors.append("Online channel (higher risk)")
        if not request.location_latitude or not request.location_longitude:
            risk_factors.append("Missing location data")
        
        if not risk_factors:
            risk_factors = ["No significant risk factors detected"]
        
        return FraudPredictionResponse(
            transaction_id=request.transaction_id,
            fraud_probability=fraud_prob,
            is_fraudulent=is_fraudulent,
            confidence=confidence,
            risk_factors=risk_factors
        )
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Prediction error: {str(e)}"
        )


@app.get("/api/v1/data-quality/metrics", response_model=DataQualityMetricsResponse, tags=["Data Quality"])
async def get_data_quality_metrics(
    execution_id: Optional[str] = None,
    dw: DataWarehouse = Depends(get_data_warehouse),
    current_user: User = Depends(require_permission(Permission.READ_QUALITY_REPORTS))
):
    """
    Get data quality metrics for latest or specific execution.
    
    Returns:
    - Total violation count
    - Violations by severity and rule
    - Overall data quality score
    
    Requires: READ_QUALITY_REPORTS permission
    Requirements: 10.7
    """
    try:
        # If no execution_id provided, get latest
        if not execution_id:
            query = text("""
                SELECT execution_id
                FROM etl_execution_log
                WHERE status = 'success'
                ORDER BY end_time DESC
                LIMIT 1
            """)
            
            with dw.engine.connect() as conn:
                result = conn.execute(query).fetchone()
                if not result:
                    raise HTTPException(
                        status_code=status.HTTP_404_NOT_FOUND,
                        detail="No completed executions found"
                    )
                execution_id = result[0]
        
        # Get execution summary
        summary = dw.get_execution_summary(execution_id)
        
        if not summary:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Execution {execution_id} not found"
            )
        
        # Get violations by rule
        violations_df = dw.get_data_quality_violations(execution_id=execution_id, limit=1000)
        
        violations_by_rule = {}
        if not violations_df.empty:
            violations_by_rule = violations_df.groupby('rule_name').size().to_dict()
        
        # Calculate data quality score (100 - violation rate)
        total_records = summary.get('records_processed', 0)
        total_violations = summary.get('violation_count', 0)
        
        if total_records > 0:
            quality_score = max(0, 100 - (total_violations / total_records * 100))
        else:
            quality_score = 100.0
        
        return DataQualityMetricsResponse(
            execution_id=execution_id,
            pipeline_name=summary['pipeline_name'],
            total_violations=total_violations,
            violations_by_severity=summary['violations_by_severity'],
            violations_by_rule=violations_by_rule,
            data_quality_score=round(quality_score, 2),
            timestamp=summary['end_time'] or summary['start_time']
        )
    
    except HTTPException:
        raise
    except SQLAlchemyError as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Database error: {str(e)}"
        )


@app.get("/api/v1/pipelines/status", response_model=List[PipelineStatusResponse], tags=["Pipelines"])
async def get_pipeline_status(
    pipeline_name: Optional[str] = None,
    dw: DataWarehouse = Depends(get_data_warehouse),
    current_user: User = Depends(require_permission(Permission.READ_ANALYTICS_VIEWS))
):
    """
    Get status of ETL pipelines.
    
    Returns latest execution status for all pipelines or specific pipeline.
    
    Requires: READ_ANALYTICS_VIEWS permission
    Requirements: 10.7
    """
    try:
        # Query latest execution for each pipeline
        if pipeline_name:
            query = text("""
                SELECT DISTINCT ON (pipeline_name)
                    pipeline_name, execution_id, status, start_time, end_time,
                    records_processed, records_rejected, error_message
                FROM etl_execution_log
                WHERE pipeline_name = :pipeline_name
                ORDER BY pipeline_name, start_time DESC
            """)
            params = {'pipeline_name': pipeline_name}
        else:
            query = text("""
                SELECT DISTINCT ON (pipeline_name)
                    pipeline_name, execution_id, status, start_time, end_time,
                    records_processed, records_rejected, error_message
                FROM etl_execution_log
                ORDER BY pipeline_name, start_time DESC
            """)
            params = {}
        
        with dw.engine.connect() as conn:
            result = conn.execute(query, params).fetchall()
            
            if not result:
                return []
            
            pipelines = []
            for row in result:
                pipelines.append(PipelineStatusResponse(
                    pipeline_name=row[0],
                    last_execution_id=row[1],
                    status=row[2],
                    start_time=row[3],
                    end_time=row[4],
                    records_processed=row[5],
                    records_rejected=row[6],
                    error_message=row[7]
                ))
            
            return pipelines
    
    except SQLAlchemyError as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Database error: {str(e)}"
        )


# Error handlers
@app.exception_handler(404)
async def not_found_handler(request, exc):
    """Handle 404 errors."""
    return JSONResponse(
        status_code=404,
        content={"detail": "Resource not found"}
    )


@app.exception_handler(500)
async def internal_error_handler(request, exc):
    """Handle 500 errors."""
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error"}
    )


if __name__ == "__main__":
    import uvicorn
    
    # Run server
    port = int(os.getenv("API_PORT", "8000"))
    uvicorn.run(app, host="0.0.0.0", port=port)
