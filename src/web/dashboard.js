/**
 * Banking Transaction Monitoring Platform - Dashboard JavaScript
 * 
 * Handles:
 * - Real-time data fetching from API
 * - Chart rendering with Chart.js
 * - Dashboard updates and interactions
 */

// Configuration
const API_BASE_URL = 'http://localhost:8000';
const REFRESH_INTERVAL = 30000; // 30 seconds

// Chart instances
let transactionVolumeChart = null;
let channelDistributionChart = null;
let qualityTrendsChart = null;

/**
 * Initialize dashboard on page load
 */
document.addEventListener('DOMContentLoaded', function() {
    console.log('Dashboard initializing...');
    
    // Initialize charts
    initializeCharts();
    
    // Load initial data
    loadDashboardData();
    
    // Set up refresh button
    document.getElementById('refresh-btn').addEventListener('click', function() {
        loadDashboardData();
    });
    
    // Set up auto-refresh
    setInterval(loadDashboardData, REFRESH_INTERVAL);
});

/**
 * Initialize all charts
 */
function initializeCharts() {
    // Transaction Volume Chart
    const transactionCtx = document.getElementById('transactionVolumeChart').getContext('2d');
    transactionVolumeChart = new Chart(transactionCtx, {
        type: 'line',
        data: {
            labels: [],
            datasets: [{
                label: 'Transaction Volume',
                data: [],
                borderColor: '#667eea',
                backgroundColor: 'rgba(102, 126, 234, 0.1)',
                tension: 0.4,
                fill: true
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                title: {
                    display: true,
                    text: 'Daily Transaction Volume',
                    font: { size: 16 }
                },
                legend: {
                    display: false
                }
            },
            scales: {
                y: {
                    beginAtZero: true,
                    title: {
                        display: true,
                        text: 'Number of Transactions'
                    }
                }
            }
        }
    });
    
    // Channel Distribution Chart
    const channelCtx = document.getElementById('channelDistributionChart').getContext('2d');
    channelDistributionChart = new Chart(channelCtx, {
        type: 'doughnut',
        data: {
            labels: [],
            datasets: [{
                data: [],
                backgroundColor: [
                    '#667eea',
                    '#764ba2',
                    '#f093fb',
                    '#4facfe',
                    '#43e97b'
                ]
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                title: {
                    display: true,
                    text: 'Transaction Distribution by Channel',
                    font: { size: 16 }
                },
                legend: {
                    position: 'right'
                }
            }
        }
    });
    
    // Quality Trends Chart
    const qualityCtx = document.getElementById('qualityTrendsChart').getContext('2d');
    qualityTrendsChart = new Chart(qualityCtx, {
        type: 'bar',
        data: {
            labels: [],
            datasets: [
                {
                    label: 'Critical',
                    data: [],
                    backgroundColor: '#dc3545'
                },
                {
                    label: 'Error',
                    data: [],
                    backgroundColor: '#fd7e14'
                },
                {
                    label: 'Warning',
                    data: [],
                    backgroundColor: '#ffc107'
                }
            ]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                title: {
                    display: true,
                    text: 'Data Quality Violations by Severity',
                    font: { size: 16 }
                }
            },
            scales: {
                x: {
                    stacked: true
                },
                y: {
                    stacked: true,
                    beginAtZero: true,
                    title: {
                        display: true,
                        text: 'Number of Violations'
                    }
                }
            }
        }
    });
}

/**
 * Load all dashboard data
 */
async function loadDashboardData() {
    console.log('Loading dashboard data...');
    
    try {
        // Load platform overview metrics
        await loadPlatformOverview();
        
        // Load data quality metrics
        await loadDataQualityMetrics();
        
        // Load pipeline status
        await loadPipelineStatus();
        
        // Load model performance (mock data for now)
        loadModelPerformance();
        
        // Update last updated timestamp
        document.getElementById('last-updated').textContent = new Date().toLocaleString();
        
        console.log('Dashboard data loaded successfully');
    } catch (error) {
        console.error('Error loading dashboard data:', error);
        showError('Failed to load dashboard data. Please check API connection.');
    }
}

/**
 * Load platform overview metrics
 */
async function loadPlatformOverview() {
    try {
        // Get total transactions from database (mock for now)
        // In production, this would query the fact_transactions table
        document.getElementById('total-transactions').textContent = '1,234,567';
        
        // Get high-risk customers count (mock)
        document.getElementById('high-risk-customers').textContent = '42';
        
        // Update transaction volume chart with mock data
        const last7Days = getLast7Days();
        const mockVolumes = [1200, 1350, 1180, 1420, 1390, 1510, 1450];
        
        transactionVolumeChart.data.labels = last7Days;
        transactionVolumeChart.data.datasets[0].data = mockVolumes;
        transactionVolumeChart.update();
        
        // Update channel distribution with mock data
        channelDistributionChart.data.labels = ['ATM', 'Online', 'Branch', 'Mobile', 'POS'];
        channelDistributionChart.data.datasets[0].data = [30, 25, 15, 20, 10];
        channelDistributionChart.update();
        
    } catch (error) {
        console.error('Error loading platform overview:', error);
    }
}

/**
 * Load data quality metrics from API
 */
async function loadDataQualityMetrics() {
    try {
        const response = await fetch(`${API_BASE_URL}/api/v1/data-quality/metrics`);
        
        if (!response.ok) {
            // If API not available, use mock data
            console.warn('API not available, using mock data');
            document.getElementById('data-quality-score').textContent = '98.5%';
            
            // Mock violations data
            const mockViolations = {
                'non_negative_amount': { count: 5, severity: 'error' },
                'account_exists': { count: 2, severity: 'critical' },
                'threshold_check': { count: 12, severity: 'warning' }
            };
            
            updateViolationsTable(mockViolations);
            updateQualityTrendsChart({ critical: 2, error: 5, warning: 12 });
            return;
        }
        
        const data = await response.json();
        
        // Update quality score
        document.getElementById('data-quality-score').textContent = `${data.data_quality_score}%`;
        
        // Update violations table
        updateViolationsTable(data.violations_by_rule);
        
        // Update quality trends chart
        updateQualityTrendsChart(data.violations_by_severity);
        
    } catch (error) {
        console.error('Error loading data quality metrics:', error);
        // Use mock data on error
        document.getElementById('data-quality-score').textContent = '98.5%';
    }
}

/**
 * Update violations table
 */
function updateViolationsTable(violationsByRule) {
    const tbody = document.getElementById('violations-tbody');
    tbody.innerHTML = '';
    
    if (Object.keys(violationsByRule).length === 0) {
        tbody.innerHTML = '<tr><td colspan="3">No violations found</td></tr>';
        return;
    }
    
    for (const [rule, data] of Object.entries(violationsByRule)) {
        const row = document.createElement('tr');
        const count = typeof data === 'object' ? data.count : data;
        const severity = typeof data === 'object' ? data.severity : 'warning';
        
        row.innerHTML = `
            <td>${rule}</td>
            <td><span class="severity-${severity}">${severity.toUpperCase()}</span></td>
            <td>${count}</td>
        `;
        tbody.appendChild(row);
    }
}

/**
 * Update quality trends chart
 */
function updateQualityTrendsChart(violationsBySeverity) {
    const last7Days = getLast7Days();
    
    // Mock trend data (in production, query historical violations)
    const criticalTrend = Array(7).fill(0).map(() => Math.floor(Math.random() * 5));
    const errorTrend = Array(7).fill(0).map(() => Math.floor(Math.random() * 10));
    const warningTrend = Array(7).fill(0).map(() => Math.floor(Math.random() * 15));
    
    qualityTrendsChart.data.labels = last7Days;
    qualityTrendsChart.data.datasets[0].data = criticalTrend;
    qualityTrendsChart.data.datasets[1].data = errorTrend;
    qualityTrendsChart.data.datasets[2].data = warningTrend;
    qualityTrendsChart.update();
}

/**
 * Load pipeline status from API
 */
async function loadPipelineStatus() {
    try {
        const response = await fetch(`${API_BASE_URL}/api/v1/pipelines/status`);
        
        if (!response.ok) {
            // Use mock data if API not available
            console.warn('API not available, using mock pipeline data');
            document.getElementById('pipeline-status').textContent = 'All Running';
            
            const mockPipelines = [
                {
                    pipeline_name: 'ETL Pipeline',
                    status: 'success',
                    start_time: new Date(Date.now() - 3600000).toISOString(),
                    records_processed: 15000,
                    records_rejected: 23
                },
                {
                    pipeline_name: 'Feature Engineering',
                    status: 'success',
                    start_time: new Date(Date.now() - 1800000).toISOString(),
                    records_processed: 5000,
                    records_rejected: 0
                },
                {
                    pipeline_name: 'ML Pipeline',
                    status: 'running',
                    start_time: new Date(Date.now() - 600000).toISOString(),
                    records_processed: null,
                    records_rejected: null
                }
            ];
            
            updatePipelineTable(mockPipelines);
            return;
        }
        
        const pipelines = await response.json();
        
        // Update pipeline status summary
        const allSuccess = pipelines.every(p => p.status === 'success');
        const anyFailed = pipelines.some(p => p.status === 'failed');
        
        if (anyFailed) {
            document.getElementById('pipeline-status').textContent = 'Issues Detected';
        } else if (allSuccess) {
            document.getElementById('pipeline-status').textContent = 'All Healthy';
        } else {
            document.getElementById('pipeline-status').textContent = 'Running';
        }
        
        // Update pipeline table
        updatePipelineTable(pipelines);
        
    } catch (error) {
        console.error('Error loading pipeline status:', error);
        document.getElementById('pipeline-status').textContent = 'Unknown';
    }
}

/**
 * Update pipeline table
 */
function updatePipelineTable(pipelines) {
    const tbody = document.getElementById('pipeline-tbody');
    tbody.innerHTML = '';
    
    if (pipelines.length === 0) {
        tbody.innerHTML = '<tr><td colspan="5">No pipeline executions found</td></tr>';
        return;
    }
    
    for (const pipeline of pipelines) {
        const row = document.createElement('tr');
        const statusClass = `status-${pipeline.status}`;
        const startTime = new Date(pipeline.start_time).toLocaleString();
        
        row.innerHTML = `
            <td>${pipeline.pipeline_name}</td>
            <td><span class="${statusClass}">${pipeline.status.toUpperCase()}</span></td>
            <td>${startTime}</td>
            <td>${pipeline.records_processed !== null ? pipeline.records_processed.toLocaleString() : 'N/A'}</td>
            <td>${pipeline.records_rejected !== null ? pipeline.records_rejected : 'N/A'}</td>
        `;
        tbody.appendChild(row);
    }
}

/**
 * Load model performance metrics (mock data)
 */
function loadModelPerformance() {
    // Mock model performance data
    // In production, this would query model_performance_log table
    
    // Fraud detection model
    document.getElementById('fraud-accuracy').textContent = '0.945';
    document.getElementById('fraud-precision').textContent = '0.923';
    document.getElementById('fraud-recall').textContent = '0.891';
    document.getElementById('fraud-f1').textContent = '0.907';
    
    // Risk scoring model
    document.getElementById('risk-accuracy').textContent = '0.887';
    document.getElementById('risk-precision').textContent = '0.856';
    document.getElementById('risk-recall').textContent = '0.879';
    document.getElementById('risk-f1').textContent = '0.867';
    
    // Loan default model
    document.getElementById('default-accuracy').textContent = '0.912';
    document.getElementById('default-precision').textContent = '0.898';
    document.getElementById('default-recall').textContent = '0.905';
    document.getElementById('default-f1').textContent = '0.901';
}

/**
 * Get last 7 days as labels
 */
function getLast7Days() {
    const days = [];
    for (let i = 6; i >= 0; i--) {
        const date = new Date();
        date.setDate(date.getDate() - i);
        days.push(date.toLocaleDateString('en-US', { month: 'short', day: 'numeric' }));
    }
    return days;
}

/**
 * Show error message
 */
function showError(message) {
    console.error(message);
    // In production, show a toast notification or alert
    alert(message);
}
