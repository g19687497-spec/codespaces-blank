CREATE_PIPELINE_ISSUES = """
CREATE TABLE IF NOT EXISTS pipeline_issues (
    id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    detected_at   TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    source_table  TEXT NOT NULL,
    issue_type    TEXT NOT NULL CHECK (issue_type IN ('schema_drift', 'pipeline_failure', 'data_quality', 'stale_data')),
    affected_assets JSONB NOT NULL DEFAULT '[]',
    severity      TEXT NOT NULL CHECK (severity IN ('critical', 'high', 'medium')),
    status        TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'fix_proposed', 'fix_applied', 'validated')),
    raw_metadata  JSONB NOT NULL DEFAULT '{}',
    created_at    TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at    TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
"""
