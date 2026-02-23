# Banking Transaction Monitoring API

REST API for the Banking Transaction Monitoring Platform providing endpoints for transaction monitoring, risk assessment, fraud detection, data quality metrics, and pipeline status.

## Features

- **Transaction Monitoring**: Query customer transaction summaries and patterns
- **Risk Assessment**: Retrieve customer risk scores and contributing factors
- **Fraud Detection**: Real-time fraud prediction for transactions
- **Data Quality**: Monitor data quality metrics and violations
- **Pipeline Status**: Track ETL pipeline executions and health
- **JWT Authentication**: Secure API access with role-based permissions
- **Auto-generated Documentation**: Swagger UI and ReDoc interfaces

## Quick Start

### 1. Install Dependencies

```bash
pip install -r requirements.txt
```

### 2. Set Environment Variables

```bash
export DB_HOST=localhost
export DB_PORT=5432
export DB_NAME=banking_dwh
export DB_USER=postgres
export DB_PASSWORD=postgres
export JWT_SECRET_KEY=your-secret-key-change-in-production
export API_PORT=8000
```

### 3. Run the API Server

```bash
# From the src/api directory
python main.py

# Or using uvicorn directly
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

The API will be available at:
- API: http://localhost:8000
- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

## Authentication

Most endpoints require JWT authentication. Follow these steps:

### 1. Obtain Access Token

```bash
curl -X POST "http://localhost:8000/api/v1/auth/token" \
  -H "Content-Type: application/x-www-form-urlencoded" \
  -d "username=admin&password=admin123"
```

Response:
```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "token_type": "bearer"
}
```

### 2. Use Token in Requests

Include the token in the Authorization header:

```bash
curl -X GET "http://localhost:8000/api/v1/pipelines/status" \
  -H "Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..."
```

### Default Users

| Username | Password | Role | Permissions |
|----------|----------|------|-------------|
| admin | admin123 | admin | Full system access |
| analyst | analyst123 | analyst | Read-only analytics |
| engineer | engineer123 | data_engineer | ETL and data operations |
| auditor | auditor123 | auditor | Audit and compliance |

## API Endpoints

### Authentication

#### POST /api/v1/auth/token
Obtain JWT access token.

**Request:**
```bash
curl -X POST "http://localhost:8000/api/v1/auth/token" \
  -H "Content-Type: application/x-www-form-urlencoded" \
  -d "username=admin&password=admin123"
```

#### GET /api/v1/auth/me
Get current user information.

**Request:**
```bash
curl -X GET "http://localhost:8000/api/v1/auth/me" \
  -H "Authorization: Bearer <token>"
```

### Health Checks

#### GET /health
Health check endpoint for container monitoring.

**Request:**
```bash
curl -X GET "http://localhost:8000/health"
```

**Response:**
```json
{
  "status": "healthy",
  "timestamp": "2024-01-15T10:30:45",
  "services": {
    "api": "healthy",
    "database": "healthy"
  }
}
```

#### GET /ready
Readiness probe for container orchestration.

### Transactions

#### POST /api/v1/transactions/summary
Get transaction summary for a customer.

**Requires:** READ_CUSTOMER_DATA permission

**Request:**
```bash
curl -X POST "http://localhost:8000/api/v1/transactions/summary" \
  -H "Authorization: Bearer <token>" \
  -H "Content-Type: application/json" \
  -d '{
    "customer_id": "CUST001",
    "start_date": "2024-01-01",
    "end_date": "2024-01-31"
  }'
```

**Response:**
```json
{
  "customer_id": "CUST001",
  "start_date": "2024-01-01",
  "end_date": "2024-01-31",
  "total_transactions": 45,
  "total_amount": 12500.50,
  "average_amount": 277.79,
  "channels_used": ["ATM", "Online", "Mobile"],
  "merchant_categories": ["Retail", "Groceries", "Gas"]
}
```

### Risk Assessment

#### GET /api/v1/customers/{customer_id}/risk-score
Get risk score for a customer.

**Requires:** READ_CUSTOMER_DATA permission

**Request:**
```bash
curl -X GET "http://localhost:8000/api/v1/customers/CUST001/risk-score" \
  -H "Authorization: Bearer <token>"
```

**Response:**
```json
{
  "customer_id": "CUST001",
  "risk_rating": "medium",
  "risk_score": 0.65,
  "contributing_factors": [
    "High transaction velocity",
    "Multiple channels"
  ],
  "last_updated": "2024-01-15T10:30:00"
}
```

### Fraud Detection

#### POST /api/v1/fraud/predict
Get fraud prediction for a transaction.

**Requires:** READ_MODEL_PREDICTIONS permission

**Request:**
```bash
curl -X POST "http://localhost:8000/api/v1/fraud/predict" \
  -H "Authorization: Bearer <token>" \
  -H "Content-Type: application/json" \
  -d '{
    "transaction_id": "TXN123456",
    "customer_id": "CUST001",
    "amount": 5000.00,
    "merchant_category": "Electronics",
    "channel": "online",
    "location_latitude": 40.7128,
    "location_longitude": -74.0060
  }'
```

**Response:**
```json
{
  "transaction_id": "TXN123456",
  "fraud_probability": 0.23,
  "is_fraudulent": false,
  "confidence": "high",
  "risk_factors": [
    "High transaction amount",
    "Online channel"
  ]
}
```

### Data Quality

#### GET /api/v1/data-quality/metrics
Get data quality metrics.

**Requires:** READ_QUALITY_REPORTS permission

**Request:**
```bash
curl -X GET "http://localhost:8000/api/v1/data-quality/metrics" \
  -H "Authorization: Bearer <token>"
```

**Response:**
```json
{
  "execution_id": "etl_20240115_103045",
  "pipeline_name": "ETL Pipeline",
  "total_violations": 15,
  "violations_by_severity": {
    "critical": 2,
    "error": 5,
    "warning": 8
  },
  "violations_by_rule": {
    "non_negative_amount": 5,
    "account_exists": 2
  },
  "data_quality_score": 98.5,
  "timestamp": "2024-01-15T10:30:45"
}
```

### Pipeline Status

#### GET /api/v1/pipelines/status
Get ETL pipeline status.

**Requires:** READ_ANALYTICS_VIEWS permission

**Request:**
```bash
curl -X GET "http://localhost:8000/api/v1/pipelines/status" \
  -H "Authorization: Bearer <token>"
```

**Response:**
```json
[
  {
    "pipeline_name": "ETL Pipeline",
    "last_execution_id": "etl_20240115_103045",
    "status": "success",
    "start_time": "2024-01-15T10:00:00",
    "end_time": "2024-01-15T10:30:45",
    "records_processed": 15000,
    "records_rejected": 23,
    "error_message": null
  }
]
```

## Error Handling

The API uses standard HTTP status codes:

- **200 OK**: Request successful
- **400 Bad Request**: Invalid request parameters
- **401 Unauthorized**: Missing or invalid authentication
- **403 Forbidden**: Insufficient permissions
- **404 Not Found**: Resource not found
- **500 Internal Server Error**: Server error

Error responses include details:

```json
{
  "detail": "User does not have required permission: READ_CUSTOMER_DATA"
}
```

## CORS Configuration

CORS is enabled for all origins in development. For production, configure specific origins:

```python
app.add_middleware(
    CORSMiddleware,
    allow_origins=["https://yourdomain.com"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
```

## Rate Limiting

Consider implementing rate limiting for production:

```python
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address

limiter = Limiter(key_func=get_remote_address)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

@app.get("/api/v1/transactions/summary")
@limiter.limit("10/minute")
async def get_transaction_summary(...):
    ...
```

## Testing

Test the API using the interactive documentation:

1. Open http://localhost:8000/docs
2. Click "Authorize" and enter credentials
3. Try out endpoints with example data

Or use curl/Postman with the examples above.

## Deployment

### Docker

```dockerfile
FROM python:3.10-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY src/ ./src/
WORKDIR /app/src/api

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
```

### Docker Compose

```yaml
services:
  api:
    build: .
    ports:
      - "8000:8000"
    environment:
      - DB_HOST=postgres
      - DB_PORT=5432
      - DB_NAME=banking_dwh
      - DB_USER=postgres
      - DB_PASSWORD=postgres
      - JWT_SECRET_KEY=your-secret-key
    depends_on:
      - postgres
```

## Security Considerations

1. **Change default passwords** in production
2. **Use strong JWT secret key** (generate with `openssl rand -hex 32`)
3. **Enable HTTPS** in production
4. **Implement rate limiting** to prevent abuse
5. **Configure CORS** for specific origins only
6. **Use environment variables** for sensitive configuration
7. **Enable API logging** for audit trails
8. **Implement request validation** (already done with Pydantic)

## Support

For issues or questions:
- Check the interactive documentation at `/docs`
- Review the main project README
- Contact the platform team

## License

Proprietary - Banking Transaction Monitoring Platform
