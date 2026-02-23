-- Metadata Tables for ETL Tracking, Lineage, Audit, and Data Quality
-- Requirements: 14.1, 14.2, 14.4, 14.5

-- ETL Execution Tracking
CREATE TABLE IF NOT EXISTS etl_execution_log (
    execution_id VARCHAR(100) PRIMARY KEY,
    pipeline_name VARCHAR(100) NOT NULL,
    start_time TIMESTAMP NOT NULL,
    end_time TIMESTAMP,
    status VARCHAR(20) NOT NULL,
    records_processed INTEGER,
    records_rejected INTEGER,
    error_message TEXT,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Data Lineage Tracking
CREATE TABLE IF NOT EXISTS data_lineage (
    lineage_id SERIAL PRIMARY KEY,
    source_path VARCHAR(500) NOT NULL,
    destination_path VARCHAR(500) NOT NULL,
    transformation_type VARCHAR(100) NOT NULL,
    execution_id VARCHAR(100) NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (execution_id) REFERENCES etl_execution_log(execution_id)
);

-- Audit Trail
CREATE TABLE IF NOT EXISTS audit_trail (
    audit_id BIGSERIAL PRIMARY KEY,
    user_id VARCHAR(100) NOT NULL,
    resource_type VARCHAR(100) NOT NULL,
    resource_id VARCHAR(200),
    action VARCHAR(50) NOT NULL,
    timestamp TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    ip_address VARCHAR(45),
    details JSONB
);

CREATE INDEX IF NOT EXISTS idx_audit_user ON audit_trail(user_id);
CREATE INDEX IF NOT EXISTS idx_audit_timestamp ON audit_trail(timestamp);
CREATE INDEX IF NOT EXISTS idx_audit_resource ON audit_trail(resource_type, resource_id);

-- Data Quality Violations
CREATE TABLE IF NOT EXISTS data_quality_violations (
    violation_id BIGSERIAL PRIMARY KEY,
    execution_id VARCHAR(100) NOT NULL,
    rule_name VARCHAR(100) NOT NULL,
    severity VARCHAR(20) NOT NULL,
    record_identifier VARCHAR(200),
    violation_details TEXT,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (execution_id) REFERENCES etl_execution_log(execution_id)
);

CREATE INDEX IF NOT EXISTS idx_dq_execution ON data_quality_violations(execution_id);
CREATE INDEX IF NOT EXISTS idx_dq_severity ON data_quality_violations(severity);
