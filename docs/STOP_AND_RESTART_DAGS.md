# How to Stop and Restart DAGs

Quick reference guide for stopping running DAGs and triggering fresh runs.

## Method 1: Using Airflow UI (Easiest)

### Stop Running DAGs:

1. **Go to Airflow UI**: http://localhost:8080
2. **Find your DAG**: Click on `etl_pipeline_dag`
3. **Pause the DAG**: Toggle the switch to OFF (gray)
4. **Stop running instances**:
   - Go to Grid view
   - Click on the running DAG run (yellow/orange squares)
   - Click "Mark Failed" button
   - Confirm

### Trigger Fresh Run:

1. **Unpause the DAG**: Toggle switch to ON (blue)
2. **Click the Play button** (▶) next to DAG name
3. **Click "Trigger"**
4. **Monitor in Grid view**

## Method 2: Using Command Line

### Stop All Running Workflows:

```cmd
# 1. Pause the DAG (prevents new runs)
docker exec airflow-scheduler airflow dags pause etl_pipeline_dag

# 2. Restart scheduler (stops all running tasks)
docker restart airflow-scheduler

# 3. Wait for scheduler to restart (15 seconds)
timeout /t 15

# 4. Unpause the DAG
docker exec airflow-scheduler airflow dags unpause etl_pipeline_dag
```

### Trigger Fresh Run:

```cmd
# Using the trigger script
python scripts/trigger_dag.py etl

# Or directly with Airflow CLI
docker exec airflow-scheduler airflow dags trigger etl_pipeline_dag
```

## Method 3: Using Our Scripts (Recommended)

### Stop and Restart:

```cmd
# Stop all workflows
python scripts/stop_dag.py etl_pipeline_dag

# Trigger fresh run
python scripts/trigger_dag.py etl
```

## Quick Commands Reference

### Check DAG Status:
```cmd
# List all DAG runs
docker exec airflow-scheduler airflow dags list-runs -d etl_pipeline_dag

# Check if DAG is paused
docker exec airflow-scheduler airflow dags list | findstr etl_pipeline_dag
```

### Pause/Unpause:
```cmd
# Pause
docker exec airflow-scheduler airflow dags pause etl_pipeline_dag

# Unpause
docker exec airflow-scheduler airflow dags unpause etl_pipeline_dag
```

### Trigger:
```cmd
# Trigger with default config
python scripts/trigger_dag.py etl

# Trigger with custom date range
python scripts/trigger_dag.py etl --start-date 2024-01-01 --end-date 2024-01-31
```

### Monitor:
```cmd
# Check status
docker exec airflow-scheduler airflow dags list-runs -d etl_pipeline_dag --state running

# View logs
docker logs airflow-scheduler --tail 50

# Use monitoring script
python scripts/monitor_airflow_pipelines.py
```

## What Each Method Does

### Pausing a DAG:
- ✅ Prevents new scheduled runs
- ❌ Does NOT stop currently running tasks
- Use when: You want to prevent future runs but let current ones finish

### Restarting Scheduler:
- ✅ Stops all running tasks immediately
- ✅ Clears the queue
- ⚠️ Tasks will show as "failed" (expected)
- Use when: You need to stop everything NOW

### Marking as Failed:
- ✅ Stops specific DAG run
- ✅ Stops downstream tasks
- ❌ Does NOT stop currently executing task
- Use when: You want to stop one specific run

## Common Scenarios

### Scenario 1: "I want to stop everything and start fresh"

```cmd
# 1. Pause
docker exec airflow-scheduler airflow dags pause etl_pipeline_dag

# 2. Restart scheduler
docker restart airflow-scheduler

# 3. Wait
timeout /t 15

# 4. Unpause
docker exec airflow-scheduler airflow dags unpause etl_pipeline_dag

# 5. Trigger fresh
python scripts/trigger_dag.py etl
```

### Scenario 2: "I want to stop one specific run"

**In UI:**
1. Go to DAG
2. Click on the run
3. Click "Mark Failed"

**Or CLI:**
```cmd
docker exec airflow-scheduler airflow dags list-runs -d etl_pipeline_dag --state running
# Note the run_id
# Then mark it as failed in the UI
```

### Scenario 3: "I want to prevent scheduled runs but allow manual triggers"

```cmd
# Just pause the DAG
docker exec airflow-scheduler airflow dags pause etl_pipeline_dag

# Manual triggers will still work
python scripts/trigger_dag.py etl
```

### Scenario 4: "I made code changes and want to test"

```cmd
# 1. Pause DAG
docker exec airflow-scheduler airflow dags pause etl_pipeline_dag

# 2. Restart scheduler to pick up code changes
docker restart airflow-scheduler

# 3. Wait
timeout /t 15

# 4. Unpause
docker exec airflow-scheduler airflow dags unpause etl_pipeline_dag

# 5. Trigger test run
python scripts/trigger_dag.py etl
```

## Troubleshooting

### "DAG won't stop running"

**Solution**: Restart the scheduler
```cmd
docker restart airflow-scheduler
```

### "New trigger isn't picking up my code changes"

**Solution**: Restart scheduler to reload DAG files
```cmd
docker restart airflow-scheduler
timeout /t 15
python scripts/trigger_dag.py etl
```

### "I see multiple runs of the same DAG"

**Explanation**: 
- Scheduled runs (automatic)
- Manual runs (triggered by you)

**Solution**: Pause DAG to stop scheduled runs
```cmd
docker exec airflow-scheduler airflow dags pause etl_pipeline_dag
```

### "Tasks are stuck in 'running' state"

**Solution**: Restart scheduler
```cmd
docker restart airflow-scheduler
```

## Best Practices

✅ **DO:**
- Pause DAG before making code changes
- Restart scheduler after code changes
- Use monitoring script to check status
- Trigger fresh runs after fixes

❌ **DON'T:**
- Don't restart scheduler while important runs are executing
- Don't trigger multiple runs simultaneously
- Don't forget to unpause after pausing
- Don't modify running DAG code without restarting scheduler

## Summary

**Quickest way to stop and restart:**
1. Pause DAG
2. Restart scheduler
3. Wait 15 seconds
4. Unpause DAG
5. Trigger fresh run

**Commands:**
```cmd
docker exec airflow-scheduler airflow dags pause etl_pipeline_dag
docker restart airflow-scheduler
timeout /t 15
docker exec airflow-scheduler airflow dags unpause etl_pipeline_dag
python scripts/trigger_dag.py etl
```

Done! 🎉
