# Banking Transaction Monitoring Platform - API Documentation

## Table of Contents

- [Overview](#overview)
- [Base URL](#base-url)
- [Authentication](#authentication)
- [Authorization](#authorization)
- [Error Handling](#error-handling)
- [Rate Limiting](#rate-limiting)
- [API Endpoints](#api-endpoints)
- [Request/Response Examples](#requestresponse-examples)
- [Error Codes](#error-codes)
- [Best Practices](#best-practices)

## Overview

The Banking Transaction Monitoring Platform provides a RESTful API built with FastAPI. The API exposes platform capabilities including transaction analytics, risk scoring, fraud detection, data quality metrics, and pipeline monitoring.

### Key Features

- **RESTful Design**: Standard HTTP methods (GET, POST)
- **JSON Format**: All requests and responses use JSON
- **JWT Authentication**: Secure token-based authentication
- **Role-Based Authorization**: Access control based on user roles
- **OpenAPI Documentation**: Interactive API docs at `/docs`
- **Automatic Validation**: Request/response validation with Pydantic
- **Error Handling**: Consistent error responses with detailed messages

### API Specifications

- **Framework**: FastAPI 0.104+
- **Server**: Uvicorn (ASGI)
- **Authentication**: JWT (JSON Web Tokens)
- **Authorization**: Role-Based Access Control (RBAC)
- **Documentation**: OpenAPI 3.0 (Swagger UI)

## Base URL

**Local Development**:
```
http://localhost:8000
```

**Production** (if deployed):
```
https://api.banking-platform.example.com
```

All endpoints are prefixed with `/api/v1` for versioning:
```
http://localhost:8000/api/v1/{endpoint}
```

## Authentication

### Overview

The API uses JWT (JSON Web Tokens) for authentication. Clients must obtain a token by logging in, then include the token in subsequent requests.

### Login Endpoint

**POST** `/auth/token`

Obtain an access token by providing username and password.

**Request Body** (form-data):
```
username: string (required)
password: string (required)
```

**Response**:
```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "token_type": "bearer",
  "expires_in": 3600
}
```

**Example**:
```bash
curl -X POST "http://localhost:8000/auth/token" \
  -H "Content-Type: application/x-www-form-urlencoded" \
  -d "username=admin&password=admin"
```

### Using the Token

Include the token in the `Authorization` header for all authenticated requests:

```
Authorization: Bearer <access_token>
```

**Example**:
```bash
curl -X GET "http://localhost:8000/api/v1/transactions/summary?customer_id=CUST_001" \
  -H "Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..."
```

### Token Expiration

- Tokens expire after 1 hour (3600 seconds)
- Expired tokens return `401 Unauthorized`
- Obtain a new token by logging in again

### Default Users

**Admin User**:
- Username: `admin`
- Password: `admin`
- Role: `admin`
- Permissions: Full access to all endpoints

**Analyst User**:
- Username: `analyst`
- Password: `analyst`
- Role: `analyst`
- Permissions: Read-only access to analytics endpoints

**Data Engineer User**:
- Username: `engineer`
- Password: `engineer`
- Role: `data_engineer`
- Permissions: Access to pipeline and data quality endpoints

## Authorization

### Role-Based Access Control

The API enforces role-based access control (RBAC). Each endpoint requires specific permissions based on user roles.

### Roles and Permissions

| Role | Permissions |
|------|-------------|
| **admin** | Full access to all endpoints |
| **analyst** | Read access to transactions, risk scores, analytics |
| **data_engineer** | Access to pipeline status, data quality, ETL operations |
| **auditor** | Read-only access to audit trail and lineage |

### Permission Denied

If a user attempts to access an endpoint without proper permissions:

**Response**: `403 Forbidden`
```json
{
  "detail": "Insufficient permissions to access this resource"
}
```

## Error Handling

### Standard Error Response

All errors return a consistent JSON structure:

```json
{
  "detail": "Error message describing what went wrong",
  "error_code": "ERROR_CODE",
  "timestamp": "2024-01-15T10:30:45Z"
}
```

### HTTP Status Codes

| Status Code | Meaning | When It Occurs |
|-------------|---------|----------------|
| 200 | OK | Successful request |
| 201 | Created | Resource successfully created |
| 400 | Bad Request | Invalid request parameters |
| 401 | Unauthorized | Missing or invalid authentication token |
| 403 | Forbidden | Insufficient permissions |
| 404 | Not Found | Resource not found |
| 422 | Unprocessable Entity | Validation error in request body |
| 429 | Too Many Requests | Rate limit exceeded |
| 500 | Internal Server Error | Server-side error |
| 503 | Service Unavailable | Service temporarily unavailable |

### Error Examples

**400 Bad Request**:
```json
{
  "detail": "Invalid date format. Expected YYYY-MM-DD",
  "error_code": "INVALID_DATE_FORMAT"
}
```

**401 Unauthorized**:
```json
{
  "detail": "Could not validate credentials",
  "error_code": "INVALID_CREDENTIALS"
}
```

**404 Not Found**:
```json
{
  "detail": "Customer with ID 'CUST_999' not found",
  "error_code": "CUSTOMER_NOT_FOUND"
}
```

**500 Internal Server Error**:
```json
{
  "detail": "An unexpected error occurred. Please try again later.",
  "error_code": "INTERNAL_ERROR"
}
```

## Rate Limiting

### Limits

- **Default**: 100 requests per minute per IP address
- **Authenticated**: 1000 requests per minute per user
- **Burst**: Up to 20 requests in 1 second

### Rate Limit Headers

Responses include rate limit information in headers:

```
X-RateLimit-Limit: 100
X-RateLimit-Remaining: 95
X-RateLimit-Reset: 1642248645
```

### Rate Limit Exceeded

**Response**: `429 Too Many Requests`
```json
{
  "detail": "Rate limit exceeded. Please try again in 60 seconds.",
  "error_code": "RATE_LIMIT_EXCEEDED",
  "retry_after": 60
}
```


## API Endpoints

### Health and Status

#### GET /health

Check if the API server is running and healthy.

**Authentication**: Not required

**Response**:
```json
{
  "status": "healthy",
  "timestamp": "2024-01-15T10:30:45Z",
  "version": "1.0.0",
  "database": "connected"
}
```

**Example**:
```bash
curl http://localhost:8000/health
```

---

#### GET /ready

Check if the API server is ready to accept requests (database connection verified).

**Authentication**: Not required

**Response**:
```json
{
  "status": "ready",
  "timestamp": "2024-01-15T10:30:45Z",
  "database": "connected",
  "services": {
    "postgres": "healthy",
    "airflow": "healthy"
  }
}
```

**Example**:
```bash
curl http://localhost:8000/ready
```

---

### Authentication

#### POST /auth/token

Obtain an access token for authentication.

**Authentication**: Not required

**Request Body** (form-data):
- `username` (string, required): User's username
- `password` (string, required): User's password

**Response**:
```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "token_type": "bearer",
  "expires_in": 3600
}
```

**Example**:
```bash
curl -X POST "http://localhost:8000/auth/token" \
  -H "Content-Type: application/x-www-form-urlencoded" \
  -d "username=admin&password=admin"
```

---

#### GET /auth/me

Get current authenticated user information.

**Authentication**: Required

**Response**:
```json
{
  "username": "admin",
  "email": "admin@example.com",
  "role": "admin",
  "is_active": true
}
```

**Example**:
```bash
curl -X GET "http://localhost:8000/auth/me" \
  -H "Authorization: Bearer <token>"
```

---

### Transaction Analytics

#### GET /api/v1/transactions/summary

Get transaction summary for a customer within a date range.

**Authentication**: Required  
**Required Role**: `analyst`, `admin`

**Query Parameters**:
- `customer_id` (string, required): Customer identifier
- `start_date` (string, required): Start date (YYYY-MM-DD)
- `end_date` (string, required): End date (YYYY-MM-DD)

**Response**:
```json
{
  "customer_id": "CUST_001",
  "start_date": "2024-01-01",
  "end_date": "2024-01-31",
  "transaction_count": 45,
  "total_amount": 12500.50,
  "average_amount": 277.79,
  "channels": {
    "ATM": 15,
    "ONLINE": 20,
    "MOBILE": 10
  },
  "merchant_categories": {
    "GROCERY": 8,
    "RESTAURANT": 12,
    "RETAIL": 15,
    "UTILITIES": 10
  }
}
```

**Example**:
```bash
curl -X GET "http://localhost:8000/api/v1/transactions/summary?customer_id=CUST_001&start_date=2024-01-01&end_date=2024-01-31" \
  -H "Authorization: Bearer <token>"
```

**Error Responses**:
- `400`: Invalid date format
- `404`: Customer not found
- `422`: Missing required parameters

---

### Risk Scoring

#### GET /api/v1/customers/{customer_id}/risk

Get current risk score and contributing factors for a customer.

**Authentication**: Required  
**Required Role**: `analyst`, `admin`

**Path Parameters**:
- `customer_id` (string, required): Customer identifier

**Response**:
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
  "last_updated": "2024-01-15T10:30:45Z",
  "effective_date": "2024-01-15",
  "expiration_date": null,
  "is_current": true
}
```

**Example**:
```bash
curl -X GET "http://localhost:8000/api/v1/customers/CUST_001/risk" \
  -H "Authorization: Bearer <token>"
```

**Error Responses**:
- `404`: Customer not found
- `404`: No risk score available for customer

---

### Fraud Detection

#### POST /api/v1/fraud/predict

Get fraud prediction for a transaction.

**Authentication**: Required  
**Required Role**: `analyst`, `data_engineer`, `admin`

**Request Body**:
```json
{
  "customer_id": "CUST_001",
  "amount": 5000.00,
  "channel": "ONLINE",
  "merchant_category": "ELECTRONICS",
  "location_latitude": 37.7749,
  "location_longitude": -122.4194,
  "timestamp": "2024-01-15T10:30:45Z"
}
```

**Response**:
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

**Example**:
```bash
curl -X POST "http://localhost:8000/api/v1/fraud/predict" \
  -H "Authorization: Bearer <token>" \
  -H "Content-Type: application/json" \
  -d '{
    "customer_id": "CUST_001",
    "amount": 5000.00,
    "channel": "ONLINE",
    "merchant_category": "ELECTRONICS",
    "location_latitude": 37.7749,
    "location_longitude": -122.4194,
    "timestamp": "2024-01-15T10:30:45Z"
  }'
```

**Error Responses**:
- `400`: Invalid request data
- `404`: Customer not found
- `422`: Validation error in request body
- `503`: ML model not available

---

### Data Quality

#### GET /api/v1/quality/metrics

Get data quality metrics for latest or specific execution.

**Authentication**: Required  
**Required Role**: `data_engineer`, `admin`

**Query Parameters**:
- `execution_id` (string, optional): Specific execution ID (defaults to latest)

**Response**:
```json
{
  "execution_id": "etl_20240115_103045",
  "pipeline_name": "etl_pipeline",
  "start_time": "2024-01-15T10:30:45Z",
  "end_time": "2024-01-15T10:45:30Z",
  "status": "SUCCESS",
  "records_processed": 10000,
  "records_rejected": 25,
  "rejection_rate": 0.0025,
  "violations": {
    "schema_violations": 5,
    "null_violations": 8,
    "business_rule_violations": 12
  },
  "violation_details": [
    {
      "rule_name": "non_negative_amount",
      "severity": "ERROR",
      "count": 3,
      "sample_records": ["TXN_001", "TXN_045", "TXN_089"]
    },
    {
      "rule_name": "account_exists",
      "severity": "CRITICAL",
      "count": 2,
      "sample_records": ["TXN_023", "TXN_067"]
    }
  ],
  "quality_score": 0.9975
}
```

**Example**:
```bash
# Get latest metrics
curl -X GET "http://localhost:8000/api/v1/quality/metrics" \
  -H "Authorization: Bearer <token>"

# Get specific execution metrics
curl -X GET "http://localhost:8000/api/v1/quality/metrics?execution_id=etl_20240115_103045" \
  -H "Authorization: Bearer <token>"
```

**Error Responses**:
- `404`: Execution not found
- `404`: No quality metrics available

---

### Pipeline Status

#### GET /api/v1/pipeline/status

Get current status of all ETL pipelines.

**Authentication**: Required  
**Required Role**: `data_engineer`, `admin`

**Response**:
```json
{
  "timestamp": "2024-01-15T10:30:45Z",
  "pipelines": [
    {
      "pipeline_name": "etl_pipeline",
      "status": "RUNNING",
      "last_execution": {
        "execution_id": "etl_20240115_103045",
        "start_time": "2024-01-15T10:30:45Z",
        "end_time": null,
        "status": "RUNNING",
        "progress": 0.65
      },
      "next_scheduled_run": "2024-01-16T10:30:00Z",
      "success_rate_24h": 0.95
    },
    {
      "pipeline_name": "feature_engineering",
      "status": "SUCCESS",
      "last_execution": {
        "execution_id": "feature_20240115_093000",
        "start_time": "2024-01-15T09:30:00Z",
        "end_time": "2024-01-15T09:45:30Z",
        "status": "SUCCESS",
        "records_processed": 5000
      },
      "next_scheduled_run": "2024-01-16T09:30:00Z",
      "success_rate_24h": 1.0
    },
    {
      "pipeline_name": "ml_pipeline",
      "status": "SUCCESS",
      "last_execution": {
        "execution_id": "ml_20240115_080000",
        "start_time": "2024-01-15T08:00:00Z",
        "end_time": "2024-01-15T08:30:15Z",
        "status": "SUCCESS",
        "models_trained": 3
      },
      "next_scheduled_run": "2024-01-22T08:00:00Z",
      "success_rate_24h": 1.0
    }
  ],
  "overall_health": "HEALTHY"
}
```

**Example**:
```bash
curl -X GET "http://localhost:8000/api/v1/pipeline/status" \
  -H "Authorization: Bearer <token>"
```

**Error Responses**:
- `503`: Unable to connect to Airflow

---


## Request/Response Examples

### Complete Workflow Example

This example demonstrates a complete workflow: authenticate, check pipeline status, get transaction summary, and check fraud prediction.

#### Step 1: Authenticate

```bash
# Get access token
TOKEN=$(curl -X POST "http://localhost:8000/auth/token" \
  -H "Content-Type: application/x-www-form-urlencoded" \
  -d "username=admin&password=admin" \
  | jq -r '.access_token')

echo "Token: $TOKEN"
```

#### Step 2: Check Pipeline Status

```bash
# Check if pipelines are healthy
curl -X GET "http://localhost:8000/api/v1/pipeline/status" \
  -H "Authorization: Bearer $TOKEN" \
  | jq '.'
```

#### Step 3: Get Transaction Summary

```bash
# Get customer transaction summary
curl -X GET "http://localhost:8000/api/v1/transactions/summary?customer_id=CUST_001&start_date=2024-01-01&end_date=2024-01-31" \
  -H "Authorization: Bearer $TOKEN" \
  | jq '.'
```

#### Step 4: Check Risk Score

```bash
# Get customer risk score
curl -X GET "http://localhost:8000/api/v1/customers/CUST_001/risk" \
  -H "Authorization: Bearer $TOKEN" \
  | jq '.'
```

#### Step 5: Predict Fraud

```bash
# Predict fraud for a new transaction
curl -X POST "http://localhost:8000/api/v1/fraud/predict" \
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

#### Step 6: Check Data Quality

```bash
# Get latest data quality metrics
curl -X GET "http://localhost:8000/api/v1/quality/metrics" \
  -H "Authorization: Bearer $TOKEN" \
  | jq '.'
```

### Python Client Example

```python
import requests
from datetime import datetime, timedelta

# Base URL
BASE_URL = "http://localhost:8000"

# Authenticate
def get_token(username, password):
    response = requests.post(
        f"{BASE_URL}/auth/token",
        data={"username": username, "password": password}
    )
    response.raise_for_status()
    return response.json()["access_token"]

# Get transaction summary
def get_transaction_summary(token, customer_id, start_date, end_date):
    headers = {"Authorization": f"Bearer {token}"}
    params = {
        "customer_id": customer_id,
        "start_date": start_date,
        "end_date": end_date
    }
    response = requests.get(
        f"{BASE_URL}/api/v1/transactions/summary",
        headers=headers,
        params=params
    )
    response.raise_for_status()
    return response.json()

# Get risk score
def get_risk_score(token, customer_id):
    headers = {"Authorization": f"Bearer {token}"}
    response = requests.get(
        f"{BASE_URL}/api/v1/customers/{customer_id}/risk",
        headers=headers
    )
    response.raise_for_status()
    return response.json()

# Predict fraud
def predict_fraud(token, transaction_data):
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json"
    }
    response = requests.post(
        f"{BASE_URL}/api/v1/fraud/predict",
        headers=headers,
        json=transaction_data
    )
    response.raise_for_status()
    return response.json()

# Main workflow
if __name__ == "__main__":
    # Authenticate
    token = get_token("admin", "admin")
    print(f"Authenticated successfully")
    
    # Get transaction summary
    end_date = datetime.now().date()
    start_date = end_date - timedelta(days=30)
    summary = get_transaction_summary(
        token,
        "CUST_001",
        start_date.isoformat(),
        end_date.isoformat()
    )
    print(f"Transaction Summary: {summary}")
    
    # Get risk score
    risk = get_risk_score(token, "CUST_001")
    print(f"Risk Score: {risk['risk_score']}, Rating: {risk['risk_rating']}")
    
    # Predict fraud for a new transaction
    transaction = {
        "customer_id": "CUST_001",
        "amount": 5000.00,
        "channel": "ONLINE",
        "merchant_category": "ELECTRONICS",
        "location_latitude": 37.7749,
        "location_longitude": -122.4194,
        "timestamp": datetime.now().isoformat()
    }
    prediction = predict_fraud(token, transaction)
    print(f"Fraud Prediction: {prediction['fraud_prediction']}, "
          f"Probability: {prediction['fraud_probability']}")
```

### JavaScript/Node.js Client Example

```javascript
const axios = require('axios');

const BASE_URL = 'http://localhost:8000';

// Authenticate
async function getToken(username, password) {
  const response = await axios.post(`${BASE_URL}/auth/token`, 
    new URLSearchParams({
      username: username,
      password: password
    })
  );
  return response.data.access_token;
}

// Get transaction summary
async function getTransactionSummary(token, customerId, startDate, endDate) {
  const response = await axios.get(`${BASE_URL}/api/v1/transactions/summary`, {
    headers: { Authorization: `Bearer ${token}` },
    params: {
      customer_id: customerId,
      start_date: startDate,
      end_date: endDate
    }
  });
  return response.data;
}

// Get risk score
async function getRiskScore(token, customerId) {
  const response = await axios.get(
    `${BASE_URL}/api/v1/customers/${customerId}/risk`,
    { headers: { Authorization: `Bearer ${token}` } }
  );
  return response.data;
}

// Predict fraud
async function predictFraud(token, transactionData) {
  const response = await axios.post(
    `${BASE_URL}/api/v1/fraud/predict`,
    transactionData,
    { headers: { Authorization: `Bearer ${token}` } }
  );
  return response.data;
}

// Main workflow
async function main() {
  try {
    // Authenticate
    const token = await getToken('admin', 'admin');
    console.log('Authenticated successfully');
    
    // Get transaction summary
    const endDate = new Date().toISOString().split('T')[0];
    const startDate = new Date(Date.now() - 30*24*60*60*1000)
      .toISOString().split('T')[0];
    const summary = await getTransactionSummary(
      token, 'CUST_001', startDate, endDate
    );
    console.log('Transaction Summary:', summary);
    
    // Get risk score
    const risk = await getRiskScore(token, 'CUST_001');
    console.log(`Risk Score: ${risk.risk_score}, Rating: ${risk.risk_rating}`);
    
    // Predict fraud
    const transaction = {
      customer_id: 'CUST_001',
      amount: 5000.00,
      channel: 'ONLINE',
      merchant_category: 'ELECTRONICS',
      location_latitude: 37.7749,
      location_longitude: -122.4194,
      timestamp: new Date().toISOString()
    };
    const prediction = await predictFraud(token, transaction);
    console.log(`Fraud Prediction: ${prediction.fraud_prediction}, ` +
                `Probability: ${prediction.fraud_probability}`);
  } catch (error) {
    console.error('Error:', error.response?.data || error.message);
  }
}

main();
```

## Error Codes

### Authentication Errors

| Error Code | HTTP Status | Description | Solution |
|------------|-------------|-------------|----------|
| `INVALID_CREDENTIALS` | 401 | Username or password incorrect | Verify credentials |
| `TOKEN_EXPIRED` | 401 | Access token has expired | Obtain new token |
| `TOKEN_INVALID` | 401 | Access token is malformed or invalid | Obtain new token |
| `USER_INACTIVE` | 401 | User account is inactive | Contact administrator |

### Authorization Errors

| Error Code | HTTP Status | Description | Solution |
|------------|-------------|-------------|----------|
| `INSUFFICIENT_PERMISSIONS` | 403 | User lacks required role | Request access from administrator |
| `RESOURCE_FORBIDDEN` | 403 | Resource access denied | Check resource permissions |

### Validation Errors

| Error Code | HTTP Status | Description | Solution |
|------------|-------------|-------------|----------|
| `INVALID_DATE_FORMAT` | 400 | Date format incorrect | Use YYYY-MM-DD format |
| `INVALID_CUSTOMER_ID` | 400 | Customer ID format invalid | Check customer ID format |
| `MISSING_REQUIRED_FIELD` | 422 | Required field missing | Include all required fields |
| `INVALID_FIELD_VALUE` | 422 | Field value out of range | Check field constraints |

### Resource Errors

| Error Code | HTTP Status | Description | Solution |
|------------|-------------|-------------|----------|
| `CUSTOMER_NOT_FOUND` | 404 | Customer does not exist | Verify customer ID |
| `EXECUTION_NOT_FOUND` | 404 | Execution ID not found | Check execution ID |
| `RISK_SCORE_NOT_AVAILABLE` | 404 | No risk score for customer | Wait for risk calculation |
| `MODEL_NOT_AVAILABLE` | 503 | ML model not loaded | Contact administrator |

### System Errors

| Error Code | HTTP Status | Description | Solution |
|------------|-------------|-------------|----------|
| `DATABASE_ERROR` | 500 | Database connection failed | Check database status |
| `INTERNAL_ERROR` | 500 | Unexpected server error | Retry or contact support |
| `SERVICE_UNAVAILABLE` | 503 | Service temporarily down | Retry after delay |

### Rate Limiting Errors

| Error Code | HTTP Status | Description | Solution |
|------------|-------------|-------------|----------|
| `RATE_LIMIT_EXCEEDED` | 429 | Too many requests | Wait and retry |

## Best Practices

### Authentication

1. **Store Tokens Securely**
   - Never store tokens in plain text
   - Use secure storage (environment variables, key vaults)
   - Don't commit tokens to version control

2. **Token Refresh**
   - Implement automatic token refresh before expiration
   - Handle 401 errors by obtaining new token
   - Use refresh tokens if available

3. **Logout**
   - Clear tokens on logout
   - Implement token revocation if needed

### Error Handling

1. **Check HTTP Status Codes**
   - Always check response status before processing
   - Handle different error types appropriately
   - Implement retry logic for transient errors (500, 503)

2. **Parse Error Messages**
   - Extract `detail` field for user-friendly messages
   - Log `error_code` for debugging
   - Include `timestamp` in error logs

3. **Graceful Degradation**
   - Provide fallback behavior for non-critical errors
   - Show user-friendly error messages
   - Log detailed errors for debugging

### Performance

1. **Pagination**
   - Use pagination for large result sets
   - Limit page size to reasonable values (e.g., 100)
   - Cache results when appropriate

2. **Caching**
   - Cache frequently accessed data (risk scores, reference data)
   - Respect cache headers (Cache-Control, ETag)
   - Implement cache invalidation strategy

3. **Batch Requests**
   - Batch multiple requests when possible
   - Use bulk endpoints if available
   - Avoid excessive API calls in loops

### Security

1. **HTTPS Only**
   - Always use HTTPS in production
   - Never send tokens over HTTP
   - Validate SSL certificates

2. **Input Validation**
   - Validate all input data client-side
   - Sanitize user input to prevent injection
   - Use parameterized queries

3. **Rate Limiting**
   - Respect rate limits
   - Implement exponential backoff for retries
   - Monitor rate limit headers

### Monitoring

1. **Log API Calls**
   - Log all API requests and responses
   - Include request ID for tracing
   - Monitor error rates and latency

2. **Health Checks**
   - Regularly check `/health` endpoint
   - Monitor service availability
   - Set up alerts for downtime

3. **Metrics**
   - Track API usage metrics
   - Monitor response times
   - Analyze error patterns

## Interactive API Documentation

### Swagger UI

Access interactive API documentation at:

```
http://localhost:8000/docs
```

Features:
- Browse all endpoints
- View request/response schemas
- Try out endpoints directly
- See example requests and responses
- Download OpenAPI specification

### ReDoc

Alternative documentation interface at:

```
http://localhost:8000/redoc
```

Features:
- Clean, readable documentation
- Searchable endpoint list
- Detailed schema documentation
- Code samples in multiple languages

## Support

For API support:
- Check [Troubleshooting Guide](../README.md#troubleshooting)
- Review [Configuration Guide](CONFIGURATION.md)
- Open an issue on GitHub
- Contact the development team

## Changelog

### Version 1.0.0 (2024-01-15)
- Initial API release
- Transaction analytics endpoints
- Risk scoring endpoints
- Fraud prediction endpoints
- Data quality endpoints
- Pipeline status endpoints
- JWT authentication
- RBAC authorization

---

**Last Updated**: 2024-01-15  
**API Version**: 1.0.0  
**Documentation Version**: 1.0.0
