# Power BI Quick Start Guide

Get started with Power BI dashboards for the Banking Transaction Monitoring Platform in 15 minutes.

## Prerequisites Checklist

- [ ] Power BI Desktop installed
- [ ] Platform running: `docker-compose up -d`
- [ ] PostgreSQL accessible on localhost:5432
- [ ] Sample data loaded (ETL pipeline run at least once)

## 5-Minute Setup

### 1. Connect to Database (2 minutes)

1. Open Power BI Desktop
2. **Get Data** → **PostgreSQL database**
3. Enter:
   - Server: `localhost:5432`
   - Database: `banking_dw`
4. Choose **Import** mode
5. Credentials:
   - User: `banking_user`
   - Password: `banking_pass`

### 2. Import Tables (2 minutes)

Select these tables in Navigator:
- ✅ `fact_transactions`
- ✅ `dim_customer`
- ✅ `dim_account`
- ✅ `dim_date`
- ✅ `dim_channel`
- ✅ `vw_daily_transaction_volume`
- ✅ `etl_execution_log`
- ✅ `data_quality_violations`

Click **Load** and wait for import to complete.

### 3. Verify Relationships (1 minute)

1. Click **Model** view (left sidebar)
2. Verify lines connect:
   - `fact_transactions` → `dim_customer`
   - `fact_transactions` → `dim_account`
   - `fact_transactions` → `dim_date`
   - `fact_transactions` → `dim_channel`

If missing, drag columns to create relationships.

## 10-Minute Dashboard

### Create Your First Dashboard

#### Step 1: Add KPI Cards

1. Click **Report** view
2. Drag **Card** visual to canvas
3. Create measure:
   ```dax
   Total Transactions = COUNTROWS(fact_transactions)
   ```
4. Add measure to card
5. Repeat for:
   - `Total Amount = SUM(fact_transactions[amount])`
   - `Avg Amount = AVERAGE(fact_transactions[amount])`

#### Step 2: Add Transaction Trend

1. Drag **Line chart** to canvas
2. X-axis: `dim_date[full_date]`
3. Y-axis: `Total Transactions`
4. Legend: `dim_channel[channel_name]`

#### Step 3: Add Date Slicer

1. Drag **Slicer** to canvas
2. Add: `dim_date[full_date]`
3. Format as "Between" style

#### Step 4: Add Channel Distribution

1. Drag **Donut chart** to canvas
2. Legend: `dim_channel[channel_name]`
3. Values: `Total Transactions`

### Done! 🎉

You now have a functional dashboard. Click **Refresh** to update data.

## Next Steps

### Explore Pre-Built Dashboards

See detailed specifications for 4 complete dashboards:
- 📊 [Transaction Analytics](powerbi_dashboards.md#dashboard-1-transaction-analytics)
- ✅ [Data Quality Metrics](powerbi_dashboards.md#dashboard-2-data-quality-metrics)
- ⚠️ [Risk Analytics](powerbi_dashboards.md#dashboard-3-risk-analytics)
- 🤖 [Model Performance](powerbi_dashboards.md#dashboard-4-model-performance)

### Use Sample Queries

Import data using pre-built SQL queries:
- Open `config/powerbi_queries.sql`
- Copy desired query
- Use in Power BI: **Get Data** → **PostgreSQL** → **Advanced options** → **SQL statement**

### Customize

- Apply themes: **View** → **Themes**
- Add custom visuals: **Visualizations** → **Get more visuals**
- Create bookmarks for different views
- Add drill-through pages for details

## Common Tasks

### Refresh Data

- Manual: Click **Home** → **Refresh** (or press `F5`)
- Scheduled: Publish to Power BI Service and configure refresh schedule

### Share Dashboard

1. **Publish**: **Home** → **Publish** → Select workspace
2. **Share**: In Power BI Service, click **Share** and enter emails

### Export Data

- Right-click any visual → **Export data** → Choose format (Excel, CSV)

## Troubleshooting

### Can't Connect?

```bash
# Check if PostgreSQL is running
docker ps | grep banking-postgres

# Test connection
psql -h localhost -p 5432 -U banking_user -d banking_dw
```

### No Data?

```bash
# Run ETL pipeline to load data
docker exec -it airflow-webserver airflow dags trigger etl_pipeline_dag
```

### Slow Performance?

- Use Import mode (not DirectQuery)
- Import last 3-6 months only
- Use aggregated views (`vw_*` tables)

## Resources

- 📖 [Full Setup Guide](powerbi_setup.md) - Complete instructions
- 📊 [Dashboard Specifications](powerbi_dashboards.md) - Detailed DAX and layouts
- 🔌 [Connection Guide](powerbi_connection.md) - Connection troubleshooting
- 💾 [Sample Queries](../config/powerbi_queries.sql) - Pre-built SQL queries

## Support

For issues:
1. Check [Troubleshooting](powerbi_setup.md#troubleshooting) section
2. Review Docker logs: `docker logs banking-postgres`
3. Verify platform status: `docker-compose ps`

---

**Quick Reference**

| Task | Command/Location |
|------|------------------|
| Start Platform | `docker-compose up -d` |
| Stop Platform | `docker-compose down` |
| View Logs | `docker logs banking-postgres` |
| Test Connection | `psql -h localhost -p 5432 -U banking_user -d banking_dw` |
| Trigger ETL | Airflow UI → DAGs → etl_pipeline_dag → Trigger |
| Refresh Power BI | Press `F5` in Power BI Desktop |

---

**Connection Details**

```
Server: localhost:5432
Database: banking_dw
Username: banking_user
Password: banking_pass
```

Save this for quick reference!
