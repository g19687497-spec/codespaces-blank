CREATE_PROPOSED_FIXES = """
CREATE TABLE IF NOT EXISTS proposed_fixes (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    issue_id    UUID NOT NULL REFERENCES pipeline_issues(id) ON DELETE CASCADE,
    fix_type    TEXT NOT NULL CHECK (fix_type IN ('sql_patch', 'dbt_model_patch', 'pipeline_retry', 'schema_cast')),
    fix_content TEXT NOT NULL,
    applied     BOOLEAN NOT NULL DEFAULT FALSE,
    validated   BOOLEAN NOT NULL DEFAULT FALSE,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
"""
