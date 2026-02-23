# Airflow UI Beginner's Guide

Welcome to Apache Airflow! This guide will walk you through the Airflow UI and show you everything you can do with your Banking Transaction Monitoring Platform.

## Table of Contents
1. [Understanding the Main Dashboard](#understanding-the-main-dashboard)
2. [Exploring Your DAGs](#exploring-your-dags)
3. [Triggering a DAG Run](#triggering-a-dag-run)
4. [Monitoring Execution](#monitoring-execution)
5. [Viewing Logs](#viewing-logs)
6. [Understanding Task States](#understanding-task-states)
7. [Common Actions](#common-actions)
8. [Troubleshooting](#troubleshooting)

---

## Understanding the Main Dashboard

When you first login to http://localhost:8080, you'll see the **DAGs** page (main dashboard).

### What You See

**Top Navigation Bar:**
- **DAGs** - Main page showing all your workflows (you're here!)
- **Browse** - Access to detailed views (task instances, jobs, logs, etc.)
- **Admin** - Administrative functions (connections, variables, users)
- **Docs** - Link to Airflow documentation
- **Security** - User and role management

**DAG List:**
You should see 3 DAGs (workflows):

1. **etl_pipeline_dag**
   - Purpose: Daily ETL pipeline for banking data
   - Schedule: Daily at 2:00 AM
   - Tags: etl, banking, daily

2. **feature_engineering_dag**
   - Purpose: Calculate ML features from transaction data
   - Schedule: Daily at 4:00 AM (after ETL)
   - Tags: feature-engineering, ml, daily

3. **ml_pipeline_dag**
   - Purpose: Train ML models and generate predictions
   - Schedule: Daily at 5:00 AM (after features)
   - Tags: ml, training, scoring, daily

### DAG List Columns Explained

For each DAG, you'll see:

- **Toggle (Pause/Unpause)** - Switch on left side
  - **Paused** (gray): DAG won't run on schedule
  - **Unpaused** (blue): DAG will run on schedule
  
- **DAG Name** - Click to see DAG details

- **Owner** - Who owns this DAG (usually "banking-platform")

- **Runs** - Colored circles showing recent execution history
  - 🟢 Green = Success
  - 🔴 Red = Failed
  - 🟡 Yellow = Running
  - ⚪ Gray = Queued/Not started

- **Schedule** - When the DAG runs automatically

- **Last Run** - Timestamp of most recent execution

- **Next Run** - When it will run next (if unpaused)

- **Recent Tasks** - Quick view of task states

- **Actions** - Quick action buttons (more on this later)

---

## Exploring Your DAGs

Let's explore a DAG in detail. Click on **etl_pipeline_dag** to open it.

### DAG Detail Views

You'll see several tabs at the top:

#### 1. **Grid View** (Default)
Shows a calendar-like grid of DAG runs over time.

**What You See:**
- **Left side**: List of tasks in the DAG
- **Top**: Timeline of DAG runs (each column is one run)
- **Colored squares**: Task states for each run

**How to Use:**
- Click on any colored square to see task details
- Hover over squares to see quick info
- Use date picker to navigate to different time periods

#### 2. **Graph View** (Most Useful for Understanding Flow)
Shows the DAG structure as a flowchart.

**What You See:**
- **Boxes**: Individual tasks
- **Arrows**: Dependencies between tasks
- **Colors**: Curren

## 3. Understanding DAG Views

### Grid View (Default)
The Grid view shows a calendar-like view of DAG runs:

**What you see:**
- Each row = one DAG run
- Each column = one task
- Colors indicate status:
  - ⬜ White/Gray = Not yet run
  - 🟡 Yellow = Running
  - 🟢 Green = Success
  - 🔴 Red = Failed
  - 🟠 Orange = Upstream failed
  - 🟣 Purple = Skipped

**What you can do:**
- Click on a colored square to see task details
- Click on a row to see the entire DAG run
- Scroll left/right to see more runs
- Use the date picker to jump to specific dates

### Graph View
Shows the visual structure of your DAG:

**What you see:**
- Boxes = Tasks
- Arrows = Dependencies (which task runs after which)
- Colors = Same as Grid view

**What you can do:**
- See the flow of your pipeline at a glance
- Click on a task box to see details
- Understand dependencies visually
- Zoom in/out with mouse wheel

**Example for ETL Pipeline DAG:**
```
extract_raw_data 
    ↓
validate_schema 
    ↓
cleanse_data 
    ↓
check_quality 
    ↓
load_dimensions 
    ↓
load_facts
```

### Code View
Shows the actual Python code of your DAG:

**What you see:**
- The complete DAG definition
- Task definitions
- Dependencies
- Configuration

**What you can do:**
- Review the code without leaving the UI
- Copy code snippets
- Understand what each task does

### Calendar View
Shows DAG runs on a calendar:

**What you see:**
- Monthly calendar
- Days with runs highlighted
- Color indicates success/failure

**What you can do:**
- See patterns over time
- Identify days with failures
- Click on a day to see runs

## 4. Working with DAGs

### Pausing and Unpausing DAGs

**What it means:**
- **Paused** (toggle OFF): DAG won't run on schedule
- **Unpaused** (toggle ON): DAG will run on schedule

**How to do it:**
1. Find the toggle switch next to the DAG name
2. Click to toggle between paused/unpaused
3. Blue = Unpaused, Gray = Paused

**When to use:**
- Pause during maintenance
- Pause to prevent automatic runs
- Unpause when ready for production

### Manually Triggering a DAG

**What it does:**
Runs the DAG immediately, regardless of schedule

**How to do it:**
1. Click the ▶ (play) button next to the DAG name
2. (Optional) Add configuration in JSON format
3. Click "Trigger"

**Example configurations:**
```json
{
  "start_date": "2024-01-01",
  "end_date": "2024-01-31"
}
```

**When to use:**
- Testing the DAG
- Running for a specific date range
- Reprocessing data
- Manual backfills

### Viewing DAG Run Details

**How to do it:**
1. Click on any colored square in Grid view
2. Or click on a DAG run date

**What you'll see:**
- Run ID
- Start time
- End time
- Duration
- Status
- Configuration used

### Viewing Task Logs

**How to do it:**
1. Click on a task (colored square)
2. Click "Log" button in the popup
3. Or click "Task Instance Details" → "Log"

**What you'll see:**
- Complete output from the task
- Print statements
- Errors and stack traces
- Timestamps

**Tips:**
- Use Ctrl+F to search logs
- Look for "ERROR" or "Exception" for problems
- Check timestamps to see how long each step took

### Clearing Task Instances

**What it does:**
Resets task status so it can be run again

**How to do it:**
1. Click on a task
2. Click "Clear" button
3. Choose options:
   - Clear only this task
   - Clear downstream tasks
   - Clear upstream tasks

**When to use:**
- After fixing a bug
- To rerun failed tasks
- To reprocess data

### Marking Tasks as Success/Failed

**What it does:**
Manually sets task status without running it

**How to do it:**
1. Click on a task
2. Click "Mark Success" or "Mark Failed"

**When to use:**
- Skip a task that's not needed
- Mark as success if you fixed data manually
- Mark as failed to stop downstream tasks

## 5. Monitoring and Troubleshooting

### Checking DAG Run Status

**Quick check:**
- Look at the Grid view
- Green row = All tasks succeeded
- Red in row = At least one task failed

**Detailed check:**
1. Click on the DAG run
2. View "Task Instance Details"
3. Check duration and status

### Finding Failed Tasks

**Method 1: Visual scan**
- Look for red squares in Grid view
- Red = Failed task

**Method 2: Filter**
1. Go to "Browse" → "Task Instances"
2. Filter by State = "failed"
3. Filter by DAG ID

### Reading Error Messages

**How to find errors:**
1. Click on failed task (red square)
2. Click "Log"
3. Scroll to bottom (most recent)
4. Look for lines with "ERROR" or "Exception"

**Common error patterns:**
```
ERROR - <error message>
Traceback (most recent call last):
  <stack trace>
Exception: <detailed error>
```

### Understanding Task Dependencies

**Why tasks wait:**
- Tasks wait for upstream tasks to complete
- If upstream fails, downstream won't run

**How to check:**
1. Go to Graph view
2. Follow arrows from failed task
3. See which downstream tasks are blocked

### Retry Behavior

**What happens when a task fails:**
1. Task fails
2. Airflow waits (retry_delay)
3. Tries again (up to max_retries)
4. If still fails, marks as failed

**Your DAGs are configured with:**
- 3 retries
- 5 minute initial delay
- Exponential backoff (5min, 10min, 20min)

**How to see retries:**
1. Click on task
2. Look at "Try Number" field
3. View logs for each attempt

## 6. Common Tasks for Your Banking Platform

### Task 1: Run the ETL Pipeline

**Purpose:** Load and process banking transaction data

**Steps:**
1. Go to DAGs page
2. Find `etl_pipeline_dag`
3. Click ▶ (play button)
4. Click "Trigger"
5. Monitor in Grid view

**Expected duration:** 5-15 minutes

**What it does:**
- Extracts data from raw zone
- Validates schema
- Cleanses data
- Checks quality
- Loads dimensions
- Loads facts

**Success indicators:**
- All 6 tasks turn green
- No red squares
- Check logs for "✓" symbols

### Task 2: Run Feature Engineering

**Purpose:** Calculate ML features from transaction data

**Prerequisites:** ETL pipeline must complete first

**Steps:**
1. Wait for ETL to complete (all green)
2. Find `feature_engineering_dag`
3. Click ▶ (play button)
4. Click "Trigger"

**Expected duration:** 10-20 minutes

**What it does:**
- Waits for ETL completion
- Calculates transaction velocity
- Calculates average spend
- Calculates geographic deviation
- Calculates repayment behavior
- Stores features

**Success indicators:**
- `wait_for_etl` task completes
- All calculation tasks run in parallel
- `store_features` completes
- Check database for new features

### Task 3: Run ML Pipeline

**Purpose:** Train models or score transactions

**Prerequisites:** Feature engineering must complete first

**Steps:**
1. Wait for feature engineering to complete
2. Find `ml_pipeline_dag`
3. Click ▶ (play button)
4. Click "Trigger"

**Expected duration:** 15-30 minutes

**What it does:**
- Waits for features
- Decides: training (Sunday) or scoring (other days)
- Trains models (if Sunday) or scores transactions
- Monitors model performance
- Checks for drift

**Success indicators:**
- `wait_for_features` completes
- Training or scoring completes
- Monitoring tasks complete
- Check logs for metrics

### Task 4: View Pipeline Execution History

**Steps:**
1. Click on any DAG
2. Go to Grid view
3. Scroll through runs
4. Click on runs to see details

**What to look for:**
- Success rate (how many green vs red)
- Duration trends (getting slower?)
- Failure patterns (same task failing?)

### Task 5: Check Data Quality Violations

**Steps:**
1. Run ETL pipeline
2. Click on `check_quality` task
3. View logs
4. Look for violation counts

**Or query database:**
```sql
SELECT * FROM data_quality_violations 
ORDER BY created_at DESC 
LIMIT 10;
```

### Task 6: Monitor Model Performance

**Steps:**
1. Run ML pipeline
2. Click on `monitor_performance` task
3. View logs for metrics
4. Check for accuracy, precision, recall

**Or query database:**
```sql
SELECT * FROM model_performance_log 
ORDER BY evaluation_date DESC 
LIMIT 10;
```

## 7. Advanced Features

### Variables
Store configuration values accessible to all DAGs

**How to use:**
1. Go to "Admin" → "Variables"
2. Click "+" to add new variable
3. Enter Key and Value
4. Use in DAG code: `Variable.get('key_name')`

**Example variables for your platform:**
- `raw_data_path`: Path to raw data
- `dq_error_threshold_percent`: Quality threshold
- `models_path`: Path to ML models

### Connections
Store database and service connection details

**How to use:**
1. Go to "Admin" → "Connections"
2. Click "+" to add connection
3. Fill in connection details
4. Use in DAG code: `BaseHook.get_connection('conn_id')`

**Your platform connections:**
- `banking_postgres`: Data warehouse connection
- Already configured in docker-compose

### XCom (Cross-Communication)
Share data between tasks

**What it is:**
- Tasks can "push" data
- Other tasks can "pull" that data
- Stored in Airflow database

**How to see XCom data:**
1. Click on a task
2. Click "XCom" tab
3. View pushed values

**Example in your DAGs:**
- ETL pushes `execution_id`
- Downstream tasks pull it for tracking

### Task Groups
Organize related tasks visually

**What it does:**
- Groups tasks in Graph view
- Makes complex DAGs easier to read
- Tasks still run independently

**In your DAGs:**
- Feature calculations could be grouped
- Model training tasks could be grouped

### Sensors
Tasks that wait for conditions

**What they do:**
- Poll for a condition
- Wait until condition is met
- Then allow downstream tasks to run

**In your DAGs:**
- `wait_for_etl`: External Task Sensor
- Waits for ETL DAG to complete
- Then starts feature engineering

### Branching
Choose which tasks to run based on conditions

**What it does:**
- Evaluates a condition
- Runs different tasks based on result

**In your ML DAG:**
- `decide_training_or_scoring`: Branch Operator
- Checks if it's Sunday
- Runs training OR scoring (not both)

## 8. Best Practices

### DO's

✅ **Monitor regularly**
- Check DAGs daily
- Review failures promptly
- Track duration trends

✅ **Use meaningful names**
- Clear task names
- Descriptive DAG IDs
- Helpful descriptions

✅ **Test before production**
- Trigger manually first
- Check logs carefully
- Verify data quality

✅ **Keep DAGs simple**
- One DAG = one workflow
- Clear dependencies
- Avoid complex logic

✅ **Document your DAGs**
- Add docstrings
- Comment complex logic
- Update README files

### DON'Ts

❌ **Don't ignore failures**
- Always investigate red tasks
- Fix root causes
- Don't just retry blindly

❌ **Don't run too frequently**
- Respect system resources
- Use appropriate schedules
- Avoid overlapping runs

❌ **Don't store large data in XCom**
- XCom is for small values
- Use files for large data
- Use database for persistence

❌ **Don't modify running DAGs**
- Pause before making changes
- Test changes separately
- Deploy during maintenance windows

❌ **Don't skip monitoring**
- Set up alerts
- Check logs regularly
- Track metrics over time

## 9. Troubleshooting Common Issues

### Issue: DAG not appearing

**Check:**
1. File in correct directory (`dags/`)
2. No syntax errors (`python dags/your_dag.py`)
3. Scheduler is running
4. Wait 30-60 seconds for parsing

### Issue: Task stuck in "running"

**Check:**
1. View task logs
2. Check for infinite loops
3. Verify database connectivity
4. Check resource usage

**Fix:**
1. Clear task instance
2. Restart scheduler if needed
3. Fix underlying issue

### Issue: All tasks failing

**Check:**
1. Database connection
2. Environment variables
3. File permissions
4. Resource availability

**Fix:**
1. Verify services are running
2. Check docker-compose logs
3. Restart containers if needed

### Issue: Slow performance

**Check:**
1. Task duration in logs
2. Database query performance
3. Resource usage (CPU, memory)
4. Concurrent task limits

**Fix:**
1. Optimize slow queries
2. Increase resources
3. Adjust parallelism settings
4. Add indexes to database

## 10. Quick Reference

### Keyboard Shortcuts
- `?` - Show help
- `r` - Refresh page
- `Esc` - Close modals

### Task States
- ⬜ `none` - Not yet scheduled
- 🟡 `queued` - Waiting to run
- 🟡 `running` - Currently executing
- 🟢 `success` - Completed successfully
- 🔴 `failed` - Failed after retries
- 🟠 `upstream_failed` - Upstream task failed
- 🟣 `skipped` - Intentionally skipped
- ⚫ `removed` - Task removed from DAG

### Important URLs
- **Main UI**: http://localhost:8080
- **API Docs**: http://localhost:8080/api/v1/ui/
- **Health Check**: http://localhost:8080/health

### Useful CLI Commands
```bash
# List all DAGs
docker exec airflow-scheduler airflow dags list

# Trigger a DAG
docker exec airflow-scheduler airflow dags trigger etl_pipeline_dag

# List DAG runs
docker exec airflow-scheduler airflow dags list-runs -d etl_pipeline_dag

# View task logs
docker exec airflow-scheduler airflow tasks logs etl_pipeline_dag extract_raw_data <date>

# Test a task
docker exec airflow-scheduler airflow tasks test etl_pipeline_dag extract_raw_data <date>
```

## 11. Next Steps

Now that you understand the Airflow UI, here's what to do next:

1. **Explore Your DAGs**
   - Click through each DAG
   - View the Graph view
   - Read the Code view
   - Understand the flow

2. **Run a Test Pipeline**
   - Trigger `etl_pipeline_dag`
   - Monitor execution
   - Check logs
   - Verify data in database

3. **Set Up Monitoring**
   - Run `python scripts/monitor_airflow_pipelines.py`
   - Check data quality metrics
   - Review model performance

4. **Enable Scheduled Runs**
   - Unpause DAGs when ready
   - Monitor first scheduled run
   - Adjust schedules if needed

5. **Configure Alerts**
   - Set up email alerts
   - Test alert delivery
   - Document alert procedures

## 12. Getting Help

### In the UI
- Click `?` for help
- Hover over icons for tooltips
- Check "Docs" link in menu

### Documentation
- [Airflow Documentation](https://airflow.apache.org/docs/)
- [Airflow Concepts](https://airflow.apache.org/docs/apache-airflow/stable/concepts/index.html)
- [Airflow UI Guide](https://airflow.apache.org/docs/apache-airflow/stable/ui.html)

### Project Documentation
- `docs/orchestration_testing_guide.md`
- `docs/CHECKPOINT_12_ORCHESTRATION.md`
- `docs/AIRFLOW_SETUP_TROUBLESHOOTING.md`
- `scripts/README.md`

### Community
- [Airflow Slack](https://apache-airflow.slack.com/)
- [Stack Overflow](https://stackoverflow.com/questions/tagged/airflow)
- [GitHub Discussions](https://github.com/apache/airflow/discussions)

## Summary

You now know how to:
- ✅ Navigate the Airflow UI
- ✅ Understand DAG views (Grid, Graph, Code)
- ✅ Trigger and monitor DAGs
- ✅ View logs and troubleshoot issues
- ✅ Work with your banking platform DAGs
- ✅ Use advanced features (Variables, Connections, XCom)
- ✅ Follow best practices
- ✅ Get help when needed

**Start exploring!** The best way to learn is by doing. Trigger your first DAG and watch it run!
