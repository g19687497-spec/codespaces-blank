CREATE_LINEAGE_NODES = """
CREATE TABLE IF NOT EXISTS lineage_nodes (
    fqn                TEXT PRIMARY KEY,
    asset_type         TEXT NOT NULL CHECK (asset_type IN ('table', 'pipeline', 'dashboard', 'dbt_model')),
    display_name       TEXT NOT NULL,
    upstream_fqns      TEXT[] NOT NULL DEFAULT '{}',
    downstream_fqns    TEXT[] NOT NULL DEFAULT '{}',
    last_schema_hash   TEXT,
    is_failing         BOOLEAN NOT NULL DEFAULT FALSE
);
"""
