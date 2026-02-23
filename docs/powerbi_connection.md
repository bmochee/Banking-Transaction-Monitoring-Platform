# Power BI Connection to PostgreSQL

This document provides instructions for connecting Power BI Desktop to the Banking Transaction Monitoring Platform's PostgreSQL data warehouse.

## Prerequisites

- Power BI Desktop installed (download from [Microsoft Power BI](https://powerbi.microsoft.com/desktop/))
- Banking Transaction Monitoring Platform running via Docker Compose
- PostgreSQL database accessible on localhost:5432

## Connection Details

### Database Connection Information

When the platform is running locally via Docker Compose, use the following connection details:

```
Server: localhost
Port: 5432
Database: banking_dw
Username: banking_user
Password: banking_pass
```

### Connection String Format

For advanced connection scenarios, use this connection string format:

```
Host=localhost;Port=5432;Database=banking_dw;Username=banking_user;Password=banking_pass
```

## Step-by-Step Connection Guide

### 1. Start the Platform

Ensure the platform is running:

```bash
docker-compose up -d
```

Verify PostgreSQL is accessible:

```bash
docker ps | grep banking-postgres
```

### 2. Open Power BI Desktop

Launch Power BI Desktop on your local machine.

### 3. Get Data from PostgreSQL

1. Click **Home** → **Get Data** → **More...**
2. Search for "PostgreSQL" in the search box
3. Select **PostgreSQL database** and click **Connect**

### 4. Enter Server and Database

In the PostgreSQL database dialog:

- **Server**: `localhost:5432` (or just `localhost`)
- **Database**: `banking_dw`
- Click **OK**

### 5. Choose Data Connectivity Mode

Select one of the following:

- **Import**: Loads data into Power BI (recommended for this platform)
  - Faster query performance
  - Data is cached locally
  - Requires manual or scheduled refresh
  
- **DirectQuery**: Queries database in real-time
  - Always shows latest data
  - Slower performance for complex queries
  - No data size limitations

**Recommendation**: Use **Import** mode for better performance with the local PostgreSQL instance.

### 6. Enter Database Credentials

When prompted for credentials:

1. Select **Database** authentication type
2. Enter:
   - **User name**: `banking_user`
   - **Password**: `banking_pass`
3. Click **Connect**

### 7. Select Tables and Views

The Navigator window will display available tables and views. Key tables to import:

#### Fact Tables
- `fact_transactions` - Transaction records with dimensional references

#### Dimension Tables
- `dim_customer` - Customer information (SCD Type 2)
- `dim_account` - Account details
- `dim_date` - Date dimension for time-based analysis
- `dim_channel` - Transaction channel information

#### Aggregated Views
- `vw_daily_transaction_volume` - Daily transaction volume by channel
- `vw_high_risk_customers` - High-risk customer activity
- `vw_abnormal_frequency` - Abnormal transaction frequency patterns

#### Metadata and Quality Tables
- `etl_execution_log` - ETL pipeline execution history
- `data_quality_violations` - Data quality violation records
- `audit_trail` - Audit log for data access and modifications

#### ML and Monitoring Tables
- `ml_features` - Engineered features for machine learning
- `model_performance_log` - Model performance metrics over time
- `model_drift_log` - Model drift detection results

### 8. Load Data

1. Select the tables/views you want to use
2. Click **Load** to import data into Power BI
3. Wait for the data to load (progress shown in status bar)

## Data Refresh Configuration

### Manual Refresh

To manually refresh data in Power BI Desktop:

1. Click **Home** → **Refresh**
2. Power BI will re-query the PostgreSQL database and update all tables

### Scheduled Refresh (Power BI Service)

If publishing to Power BI Service, configure scheduled refresh:

1. Publish your report to Power BI Service
2. Go to the dataset settings
3. Configure **Scheduled refresh**:
   - **Refresh frequency**: Daily (recommended)
   - **Time zone**: Your local time zone
   - **Time**: After ETL pipeline completion (e.g., 2:00 AM)
4. Configure **Gateway connection** if accessing from Power BI Service

**Note**: For local development, scheduled refresh requires a Power BI Gateway installed on the machine running Docker.

## Connection Timeout Settings

The default connection timeout is 30 seconds. To modify:

1. In Power BI Desktop, go to **File** → **Options and settings** → **Options**
2. Navigate to **CURRENT FILE** → **Data Load**
3. Adjust **Command timeout in minutes** (default: 30 minutes)

For the `.env` configuration:

```bash
POWERBI_CONNECTION_TIMEOUT=30
```

## Troubleshooting

### Cannot Connect to Database

**Issue**: "Unable to connect to the server"

**Solutions**:
1. Verify Docker containers are running:
   ```bash
   docker ps | grep banking-postgres
   ```

2. Check PostgreSQL is listening on port 5432:
   ```bash
   docker logs banking-postgres
   ```

3. Test connection using psql:
   ```bash
   psql -h localhost -p 5432 -U banking_user -d banking_dw
   ```

4. Ensure no firewall is blocking port 5432

### Authentication Failed

**Issue**: "Password authentication failed"

**Solutions**:
1. Verify credentials in `.env` file match what you're entering
2. Check PostgreSQL user exists:
   ```bash
   docker exec -it banking-postgres psql -U banking_user -d banking_dw -c "\du"
   ```

### Tables Not Visible

**Issue**: Navigator shows no tables or views

**Solutions**:
1. Verify database schema is initialized:
   ```bash
   docker exec -it banking-postgres psql -U banking_user -d banking_dw -c "\dt"
   ```

2. Run initialization script if needed:
   ```bash
   docker exec -it banking-postgres psql -U banking_user -d banking_dw -f /docker-entrypoint-initdb.d/init_schema.sql
   ```

3. Check that ETL pipeline has run and loaded data

### Slow Query Performance

**Issue**: Data loading or refresh takes too long

**Solutions**:
1. Use Import mode instead of DirectQuery
2. Filter data to specific date ranges
3. Use aggregated views instead of raw fact tables
4. Check database indexes are created (see `scripts/create_partitions.sql`)

### Connection Drops During Refresh

**Issue**: Connection times out during data refresh

**Solutions**:
1. Increase connection timeout in Power BI options
2. Reduce the amount of data being imported (use date filters)
3. Import tables separately instead of all at once
4. Check Docker container resources (CPU/Memory)

## Security Considerations

### Local Development

For local development with Docker Compose:
- Database is only accessible on localhost
- No external network exposure by default
- Credentials are stored in `.env` file (not committed to git)

### Production Deployment

For production environments:
- Use strong passwords (not the default credentials)
- Enable SSL/TLS for PostgreSQL connections
- Use Power BI Gateway for secure connectivity
- Implement row-level security in Power BI for sensitive data
- Consider using Azure AD authentication if deploying to cloud

## Best Practices

1. **Use Import Mode**: For better performance with local PostgreSQL
2. **Import Aggregated Views**: Use pre-aggregated views for dashboards
3. **Filter Data**: Import only necessary date ranges to reduce data size
4. **Refresh Schedule**: Align with ETL pipeline schedule (daily recommended)
5. **Incremental Refresh**: Configure incremental refresh for large fact tables
6. **Relationships**: Power BI should auto-detect relationships based on foreign keys
7. **Data Types**: Verify data types are correctly detected (especially dates and decimals)

## Next Steps

After establishing the connection:
1. Review the [Power BI Setup Guide](powerbi_setup.md) for dashboard creation
2. Explore sample dashboards and visualizations
3. Customize reports based on your analysis needs

## Additional Resources

- [Power BI Documentation](https://docs.microsoft.com/power-bi/)
- [PostgreSQL Connector Reference](https://docs.microsoft.com/power-bi/connect-data/desktop-connect-postgres)
- [Power BI Gateway Documentation](https://docs.microsoft.com/power-bi/connect-data/service-gateway-onprem)
