-- Run once: psql -d data_copilot -f server/db/schema.sql

CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE pipeline_runs (
    id            SERIAL PRIMARY KEY,
    pipeline_name VARCHAR(100) NOT NULL,
    started_at    TIMESTAMP NOT NULL,
    finished_at   TIMESTAMP,
    status        VARCHAR(20) NOT NULL,
    error_message TEXT,
    log_output    TEXT
);

CREATE TABLE schema_history (
    id          SERIAL PRIMARY KEY,
    table_fqn   VARCHAR(300) NOT NULL,
    column_name VARCHAR(100) NOT NULL,
    data_type   VARCHAR(50)  NOT NULL,
    recorded_at TIMESTAMP    NOT NULL DEFAULT NOW(),
    is_current  BOOLEAN      NOT NULL DEFAULT TRUE,
    changed_by  VARCHAR(100)
);

CREATE TABLE incidents (
    id                 SERIAL PRIMARY KEY,
    detected_at        TIMESTAMP NOT NULL,
    failure_type       VARCHAR(50),
    affected_table     VARCHAR(300),
    root_cause_summary TEXT,
    fix_applied        TEXT,
    resolved_at        TIMESTAMP,
    embedding          VECTOR(384)
);
CREATE INDEX ON incidents USING ivfflat (embedding vector_cosine_ops);

CREATE TABLE response_cache (
    id            SERIAL PRIMARY KEY,
    query_hash    VARCHAR(64) UNIQUE,
    query_text    TEXT,
    response_json JSONB,
    cached_at     TIMESTAMP DEFAULT NOW()
);

CREATE TABLE pipeline_source_sql (
    id            SERIAL PRIMARY KEY,
    pipeline_name VARCHAR(100) NOT NULL,
    source_sql    TEXT NOT NULL,
    created_at    TIMESTAMP DEFAULT NOW()
);
