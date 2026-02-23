# Power BI Setup Guide

Complete guide for setting up Power BI dashboards for the Banking Transaction Monitoring Platform.

## Table of Contents

1. [Prerequisites](#prerequisites)
2. [Installation](#installation)
3. [Connecting to PostgreSQL](#connecting-to-postgresql)
4. [Importing Data](#importing-data)
5. [Creating Relationships](#creating-relationships)
6. [Building Dashboards](#building-dashboards)
7. [Data Refresh](#data-refresh)
8. [Customization](#customization)
9. [Troubleshooting](#troubleshooting)
10. [Best Practices](#best-practices)

---

## Prerequisites

### Software Requirements

- **Power BI Desktop**: Download from [Microsoft Power BI](https://powerbi.microsoft.com/desktop/)
  - Version: Latest stable release (2023 or newer recommended)
  - Operating System: Windows 10 or later
  - RAM: 4GB minimum, 8GB+ recommended
  - Disk Space: 2GB for installation + data storage

- **Banking Platform**: Running via Docker Compose
  ```bash
  docker-compose up -d
  ```

### Knowledge Requirements

- Basic understanding of data visualization concepts
- Familiarity with SQL (helpful but not required)
- Understanding of banking transaction data

### Platform Requirements

- PostgreSQL database accessible on `localhost:5432`
- Sample data loaded (run ETL pipeline at least once)
- Network connectivity to Docker containers

---

## Installation

### Step 1: Download Power BI Desktop

1. Visit [https://powerbi.microsoft.com/desktop/](https://powerbi.microsoft.com/desktop/)
2. Click **Download Free**
3. Choose download option:
   - **Microsoft Store** (recommended for automatic updates)
   - **Download Center** (standalone installer)

### Step 2: Install Power BI Desktop

#### Microsoft Store Installation
1. Open Microsoft Store
2. Search for "Power BI Desktop"
3. Click **Get** or **Install**
4. Wait for installation to complete
5. Launch Power BI Desktop

#### Standalone Installation
1. Run the downloaded `.exe` file
2. Accept license agreement
3. Choose installation location
4. Click **Install**
5. Launch Power BI Desktop after installation

### Step 3: Initial Configuration

1. **Sign in** (optional but recommended):
   - Click **Sign in** in top-right corner
   - Use Microsoft account or organizational account
   - Benefits: Save to cloud, share reports, scheduled refresh

2. **Configure Options**:
   - Go to **File** → **Options and settings** → **Options**
   - **Data Load**: Set command timeout to 30 minutes
   - **Preview features**: Enable any desired preview features
   - **Regional Settings**: Set to your locale

---

## Connecting to PostgreSQL

### Step 1: Verify Platform is Running

Before connecting, ensure the platform is running:

```bash
# Check if containers are running
docker ps | grep banking-postgres

# Test PostgreSQL connection
psql -h localhost -p 5432 -U banking_user -d banking_dw
```

If connection fails, see [Troubleshooting](#troubleshooting).

### Step 2: Connect Power BI to PostgreSQL

1. **Open Power BI Desktop**

2. **Get Data**:
   - Click **Home** → **Get Data** → **More...**
   - Or use keyboard shortcut: `Ctrl + Alt + D`

3. **Select PostgreSQL**:
   - In the search box, type "PostgreSQL"
   - Select **PostgreSQL database**
   - Click **Connect**

4. **Enter Connection Details**:
   ```
   Server: localhost:5432
   Database: banking_dw
   ```
   - Click **OK**

5. **Choose Data Connectivity Mode**:
   - **Import** (recommended): Faster performance, data cached locally
   - **DirectQuery**: Real-time data, slower performance
   - Select **Import** and click **OK**

6. **Enter Credentials**:
   - Authentication type: **Database**
   - User name: `banking_user`
   - Password: `banking_pass`
   - Click **Connect**

7. **Accept Security Warning** (if prompted):
   - Click **Continue** to establish unencrypted connection
   - Note: For production, enable SSL/TLS

### Step 3: Verify Connection

If successful, you'll see the Navigator window with available tables and views.

---

## Importing Data

### Recommended Tables to Import

#### Core Tables (Required)

1. **Fact Tables**:
   - `fact_transactions` - Main transaction data

2. **Dimension Tables**:
   - `dim_customer` - Customer information
   - `dim_account` - Account details
   - `dim_date` - Date dimension
   - `dim_channel` - Transaction channels

#### Aggregated Views (Recommended)

3. **Pre-computed Views**:
   - `vw_daily_transaction_volume` - Daily aggregates
   - `vw_high_risk_customers` - Risk analysis
   - `vw_abnormal_frequency` - Pattern detection

#### Metadata Tables (Optional)

4. **Quality and Monitoring**:
   - `etl_execution_log` - Pipeline execution history
   - `data_quality_violations` - Quality metrics
   - `audit_trail` - Audit logs

5. **ML Tables** (if using ML features):
   - `ml_features` - Engineered features
   - `model_performance_log` - Model metrics
   - `model_drift_log` - Drift detection

### Import Process

#### Option 1: Select Tables in Navigator

1. In the Navigator window, check boxes next to desired tables
2. Click **Load** to import immediately
3. Or click **Transform Data** to clean/modify before loading

#### Option 2: Use Custom SQL Query

For advanced filtering or transformations:

1. In Navigator, click **Advanced options**
2. Enter SQL query in **SQL statement** box:
   ```sql
   SELECT * FROM fact_transactions
   WHERE created_at >= CURRENT_DATE - INTERVAL '90 days'
   ```
3. Click **OK** to preview
4. Click **Load** to import

#### Option 3: Import from SQL File

Use pre-built queries from `config/powerbi_queries.sql`:

1. Open the SQL file in a text editor
2. Copy desired query
3. In Power BI Navigator, use **Advanced options**
4. Paste query into **SQL statement** box
5. Click **OK** and then **Load**

### Data Loading Tips

- **Start Small**: Import last 3-6 months of data initially
- **Use Views**: Aggregated views load faster than raw tables
- **Filter Early**: Apply date filters in SQL query, not in Power BI
- **Monitor Memory**: Large imports may require 8GB+ RAM

---

## Creating Relationships

Power BI should auto-detect relationships based on foreign keys. Verify and adjust as needed.

### Step 1: Open Relationship View

- Click **Model** icon in left sidebar (or press `Ctrl + Alt + M`)
- You'll see a visual representation of tables and relationships

### Step 2: Verify Relationships

Check that these relationships exist:

| From Table | From Column | To Table | To Column | Cardinality |
|------------|-------------|----------|-----------|-------------|
| fact_transactions | customer_sk | dim_customer | customer_sk | Many-to-One |
| fact_transactions | account_sk | dim_account | account_sk | Many-to-One |
| fact_transactions | date_sk | dim_date | date_sk | Many-to-One |
| fact_transactions | channel_sk | dim_channel | channel_sk | Many-to-One |
| fact_transactions | execution_id | etl_execution_log | execution_id | Many-to-One |
| data_quality_violations | execution_id | etl_execution_log | execution_id | Many-to-One |

### Step 3: Create Missing Relationships

If a relationship is missing:

1. **Drag and Drop**:
   - Drag a column from one table to matching column in another
   - Power BI will create the relationship

2. **Or Use Manage Relationships**:
   - Click **Home** → **Manage Relationships**
   - Click **New**
   - Select tables and columns
   - Set cardinality (usually Many-to-One)
   - Set cross filter direction (Single or Both)
   - Click **OK**

### Step 4: Configure Relationship Properties

For each relationship:

1. **Double-click** the relationship line
2. Configure:
   - **Cardinality**: Many-to-One (most common)
   - **Cross filter direction**: 
     - Single: Filters flow one direction
     - Both: Filters flow both directions (use for dimensions)
   - **Make this relationship active**: Yes
3. Click **OK**

### Step 5: Handle SCD Type 2 (dim_customer)

For `dim_customer` with historical tracking:

1. Create relationship on `customer_sk` (surrogate key)
2. Add filter in visuals: `dim_customer[is_current] = TRUE`
3. Or create calculated table for current customers only:
   ```dax
   Current Customers = FILTER(dim_customer, dim_customer[is_current] = TRUE)
   ```

---

## Building Dashboards

### Dashboard 1: Transaction Analytics

Follow the specifications in [Power BI Dashboards Guide](powerbi_dashboards.md).

#### Quick Start Steps

1. **Create New Report Page**:
   - Click **+** at bottom to add new page
   - Rename to "Transaction Analytics"

2. **Add KPI Cards**:
   - Drag **Card** visual from Visualizations pane
   - Add measure: `Total Transactions = COUNTROWS(fact_transactions)`
   - Repeat for Total Amount, Avg Amount

3. **Add Line Chart**:
   - Drag **Line chart** visual
   - X-axis: `dim_date[full_date]`
   - Y-axis: `Total Transactions`
   - Legend: `dim_channel[channel_name]`

4. **Add Slicers**:
   - Drag **Slicer** visual
   - Add `dim_date[full_date]` for date filtering
   - Format as "Between" style

5. **Format and Style**:
   - Apply consistent color theme
   - Add titles to visuals
   - Adjust sizes and positions

### Dashboard 2: Data Quality Metrics

1. **Create Measures**:
   ```dax
   Data Quality Score = 
   VAR TotalRecords = [Total Transactions]
   VAR ViolationCount = COUNTROWS(data_quality_violations)
   RETURN (1 - DIVIDE(ViolationCount, TotalRecords, 0)) * 100
   ```

2. **Add Visualizations**:
   - KPI cards for quality score, violations
   - Line chart for violation trends
   - Bar chart for violations by rule
   - Table for execution log

### Dashboard 3: Risk Analytics

1. **Create Risk Measures**:
   ```dax
   High Risk Customers = 
   CALCULATE(
       DISTINCTCOUNT(dim_customer[customer_id]),
       dim_customer[risk_rating] = "HIGH",
       dim_customer[is_current] = TRUE
   )
   ```

2. **Add Visualizations**:
   - Donut chart for risk distribution
   - Table for high-risk customer activity
   - Scatter chart for abnormal patterns
   - Map for geographic distribution

### Dashboard 4: Model Performance

1. **Create ML Measures**:
   ```dax
   Latest Accuracy = 
   CALCULATE(
       MAX(model_performance_log[accuracy]),
       TOPN(1, model_performance_log, model_performance_log[evaluation_date], DESC)
   )
   ```

2. **Add Visualizations**:
   - Line chart for performance over time
   - Bar chart for model comparison
   - Matrix for drift heatmap

### Tips for Building Dashboards

- **Use Templates**: Start with built-in templates
- **Consistent Layout**: Align visuals using gridlines
- **Color Scheme**: Use consistent colors across dashboards
- **Tooltips**: Add custom tooltips for additional context
- **Drill-through**: Enable drill-through for detailed analysis
- **Bookmarks**: Create bookmarks for different views

---

## Data Refresh

### Manual Refresh

To refresh data in Power BI Desktop:

1. Click **Home** → **Refresh**
2. Or press `F5`
3. Wait for refresh to complete (status shown in bottom-right)

### Scheduled Refresh (Power BI Service)

To set up automatic refresh after publishing:

#### Step 1: Publish Report

1. Click **Home** → **Publish**
2. Select workspace
3. Click **Select**
4. Wait for publish to complete

#### Step 2: Configure Data Source

1. Go to [Power BI Service](https://app.powerbi.com)
2. Navigate to workspace
3. Find dataset (not report)
4. Click **...** → **Settings**

#### Step 3: Set Up Gateway (for local PostgreSQL)

1. Download and install **Power BI Gateway**:
   - [Download Gateway](https://powerbi.microsoft.com/gateway/)
   - Install on machine running Docker
   - Sign in with Power BI account

2. Configure gateway:
   - Add data source (PostgreSQL)
   - Enter connection details
   - Test connection

#### Step 4: Configure Scheduled Refresh

1. In dataset settings, expand **Scheduled refresh**
2. Toggle **Keep your data up to date** to **On**
3. Set refresh frequency:
   - **Daily** (recommended)
   - Time: After ETL pipeline runs (e.g., 2:00 AM)
4. Add email for failure notifications
5. Click **Apply**

### Incremental Refresh (Advanced)

For large fact tables:

1. **Add Parameters**:
   - Go to **Transform Data** → **Manage Parameters**
   - Create `RangeStart` (Date/Time)
   - Create `RangeEnd` (Date/Time)

2. **Filter Table**:
   - Apply filter: `created_at >= RangeStart AND created_at < RangeEnd`

3. **Configure Incremental Refresh**:
   - Right-click table → **Incremental refresh**
   - Archive data: 2 years
   - Refresh data: 7 days
   - Detect data changes: Yes (if supported)

4. **Publish**:
   - Publish to Power BI Service
   - Incremental refresh only works in Service, not Desktop

---

## Customization

### Themes

Apply custom themes for consistent branding:

1. **Use Built-in Themes**:
   - Click **View** → **Themes**
   - Select from gallery

2. **Create Custom Theme**:
   - Create JSON file with color scheme
   - Click **View** → **Themes** → **Browse for themes**
   - Select your JSON file

Example theme JSON:
```json
{
  "name": "Banking Platform",
  "dataColors": ["#1F77B4", "#FF7F0E", "#2CA02C", "#D62728", "#9467BD"],
  "background": "#FFFFFF",
  "foreground": "#000000",
  "tableAccent": "#1F77B4"
}
```

### Custom Visuals

Add custom visuals from AppSource:

1. Click **Visualizations** pane → **...** → **Get more visuals**
2. Search for desired visual (e.g., "Gantt chart", "Word cloud")
3. Click **Add**
4. Visual appears in Visualizations pane

### Conditional Formatting

Apply conditional formatting to tables and matrices:

1. Select table visual
2. Click **Format** pane
3. Expand **Conditional formatting**
4. Choose column and formatting type:
   - Background color
   - Font color
   - Data bars
   - Icons

Example: Color-code risk ratings:
- High = Red
- Medium = Yellow
- Low = Green

### Custom Measures

Create reusable measures:

1. Click **Modeling** → **New Measure**
2. Enter DAX formula
3. Format measure (currency, percentage, etc.)
4. Use in any visual

Store measures in a dedicated "Measures" table for organization.

---

## Troubleshooting

### Connection Issues

#### Problem: "Unable to connect to server"

**Solutions**:
1. Verify Docker containers are running:
   ```bash
   docker ps | grep banking-postgres
   ```

2. Test connection with psql:
   ```bash
   psql -h localhost -p 5432 -U banking_user -d banking_dw
   ```

3. Check firewall settings (allow port 5432)

4. Restart PostgreSQL container:
   ```bash
   docker-compose restart postgres
   ```

#### Problem: "Authentication failed"

**Solutions**:
1. Verify credentials in `.env` file
2. Check PostgreSQL user exists
3. Reset password if needed

### Data Loading Issues

#### Problem: "Query timeout"

**Solutions**:
1. Increase timeout: **File** → **Options** → **Data Load** → **Command timeout**
2. Reduce data volume (add date filter)
3. Use aggregated views instead of raw tables

#### Problem: "Out of memory"

**Solutions**:
1. Close other applications
2. Import smaller date range
3. Use DirectQuery instead of Import
4. Upgrade RAM (8GB+ recommended)

### Relationship Issues

#### Problem: "Relationships not auto-detected"

**Solutions**:
1. Manually create relationships (see [Creating Relationships](#creating-relationships))
2. Verify column names match
3. Check data types are compatible

#### Problem: "Circular dependency detected"

**Solutions**:
1. Review relationship directions
2. Set some relationships to inactive
3. Use USERELATIONSHIP in DAX to activate specific relationships

### Visual Issues

#### Problem: "Blank visuals"

**Solutions**:
1. Check filters (may be filtering out all data)
2. Verify relationships are active
3. Check measure calculations (may return BLANK)
4. Refresh data

#### Problem: "Slow performance"

**Solutions**:
1. Reduce number of visuals per page
2. Optimize DAX measures (avoid iterators)
3. Use aggregated views
4. Enable query reduction: **File** → **Options** → **Query reduction**

---

## Best Practices

### Data Modeling

1. **Star Schema**: Keep fact and dimension tables separate
2. **Surrogate Keys**: Use surrogate keys for relationships
3. **Date Table**: Always use a proper date dimension
4. **Minimize Calculated Columns**: Use measures instead when possible
5. **Data Types**: Ensure correct data types (especially dates and decimals)

### DAX Measures

1. **Use Variables**: Store intermediate calculations in variables
2. **Avoid Iterators**: Use SUM instead of SUMX when possible
3. **Context Transition**: Understand row context vs filter context
4. **Format Measures**: Apply appropriate formatting (currency, percentage)
5. **Descriptive Names**: Use clear, descriptive measure names

### Visualization

1. **Less is More**: Don't overcrowd dashboards
2. **Consistent Colors**: Use same colors for same categories
3. **Clear Titles**: Add descriptive titles to all visuals
4. **Appropriate Chart Types**: Choose right visual for data type
5. **Tooltips**: Add helpful tooltips for context

### Performance

1. **Import Mode**: Use Import for better performance (when possible)
2. **Aggregations**: Use aggregated views for large datasets
3. **Query Folding**: Ensure transformations fold back to database
4. **Reduce Visuals**: Limit visuals per page (5-7 recommended)
5. **Incremental Refresh**: Use for large fact tables

### Security

1. **Row-Level Security**: Implement RLS for sensitive data
2. **Credentials**: Don't share database credentials
3. **Workspace Permissions**: Control access in Power BI Service
4. **Data Sensitivity**: Mark sensitive fields appropriately

### Maintenance

1. **Regular Refresh**: Schedule daily refresh after ETL runs
2. **Monitor Performance**: Check refresh duration and failures
3. **Update Visuals**: Keep dashboards current with business needs
4. **Documentation**: Document measures and calculations
5. **Version Control**: Save .pbix files with version numbers

---

## Example Dashboard Screenshots

### Transaction Analytics Dashboard
```
┌─────────────────────────────────────────────────────────────┐
│  Total Transactions    Total Amount      Avg Transaction    │
│      125,432          $15,234,567          $121.45          │
├─────────────────────────────────────────────────────────────┤
│  Transaction Volume Over Time                               │
│  [Line chart showing daily transactions by channel]         │
├──────────────────────────┬──────────────────────────────────┤
│  Channel Distribution    │  Top Merchant Categories         │
│  [Donut chart]          │  [Bar chart]                     │
├──────────────────────────┴──────────────────────────────────┤
│  Filters: Date Range | Channel | Account Type               │
└─────────────────────────────────────────────────────────────┘
```

### Data Quality Dashboard
```
┌─────────────────────────────────────────────────────────────┐
│  Quality Score    Critical Violations    Success Rate       │
│     98.5%              2                   99.8%            │
├─────────────────────────────────────────────────────────────┤
│  Violation Trend Over Time                                  │
│  [Line chart showing violations by severity]                │
├──────────────────────────┬──────────────────────────────────┤
│  Violations by Rule      │  Pipeline Execution Status       │
│  [Bar chart]            │  [Table with status indicators]  │
└─────────────────────────┴──────────────────────────────────┘
```

---

## Additional Resources

### Documentation

- [Power BI Connection Guide](powerbi_connection.md) - Detailed connection instructions
- [Power BI Dashboards Guide](powerbi_dashboards.md) - Dashboard specifications and DAX
- [Sample SQL Queries](../config/powerbi_queries.sql) - Pre-built queries for import

### Microsoft Resources

- [Power BI Documentation](https://docs.microsoft.com/power-bi/)
- [DAX Reference](https://docs.microsoft.com/dax/)
- [Power BI Community](https://community.powerbi.com/)
- [Power BI Blog](https://powerbi.microsoft.com/blog/)

### Learning Resources

- [Microsoft Learn - Power BI](https://docs.microsoft.com/learn/powerbi/)
- [SQLBI - DAX Patterns](https://www.daxpatterns.com/)
- [Guy in a Cube - YouTube](https://www.youtube.com/channel/UCFp1vaKzpfvoGai0vE5VJ0w)

---

## Next Steps

1. ✅ Install Power BI Desktop
2. ✅ Connect to PostgreSQL database
3. ✅ Import required tables and views
4. ✅ Verify relationships
5. ✅ Create measures from DAX library
6. ✅ Build dashboards following specifications
7. ✅ Configure data refresh
8. ✅ Publish to Power BI Service (optional)
9. ✅ Share with stakeholders

For questions or issues, refer to the [Troubleshooting](#troubleshooting) section or consult the platform documentation.

---

**Last Updated**: February 2026  
**Version**: 1.0  
**Platform**: Banking Transaction Monitoring Platform
