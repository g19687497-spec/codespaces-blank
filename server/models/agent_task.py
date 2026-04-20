CREATE_AGENT_TASKS = """
CREATE TABLE IF NOT EXISTS agent_tasks (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    issue_id        UUID REFERENCES pipeline_issues(id) ON DELETE CASCADE,
    agent_type      TEXT NOT NULL CHECK (agent_type IN ('detection', 'root_cause', 'explain', 'fix', 'health_check')),
    input_payload   JSONB NOT NULL DEFAULT '{}',
    output_payload  JSONB NOT NULL DEFAULT '{}',
    status          TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'running', 'success', 'failed')),
    duration_ms     INTEGER,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
"""
