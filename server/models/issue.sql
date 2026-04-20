CREATE TABLE pipeline_issues (
    id UUID PRIMARY KEY,
    detected_at TIMESTAMP NOT NULL,
    source_table VARCHAR(255) NOT NULL,
    issue_type VARCHAR(255) NOT NULL,
    severity VARCHAR(50) NOT NULL,
    status VARCHAR(50) NOT NULL
    
);