"""
Raw functions for querying OpenMetadata ingestion pipeline status
and detecting schema drift via PostgreSQL lineage_nodes table.
No agent logic. No Claude API calls. Just data fetching.
"""

import base64
import hashlib
import json
import os
from contextlib import asynccontextmanager

import asyncpg
import httpx
from dotenv import load_dotenv

load_dotenv()

OM_HOST = os.getenv("OPENMETADATA_HOST", "http://localhost:8585")
OM_JWT = os.getenv("OPENMETADATA_JWT_TOKEN", "")
DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://admin:admin@localhost:5432/data_copilot")

_cached_token: str = ""


async def _get_jwt() -> str:
    global _cached_token
    if _cached_token:
        return _cached_token
    if OM_JWT:
        _cached_token = OM_JWT
        return _cached_token
    async with httpx.AsyncClient(base_url=OM_HOST, timeout=30) as client:
        resp = await client.post(
            "/api/v1/users/login",
            json={
                "email": "admin@open-metadata.org",
                "password": base64.b64encode(b"admin").decode(),
            },
        )
        resp.raise_for_status()
        _cached_token = resp.json()["accessToken"]
    return _cached_token


@asynccontextmanager
async def _om_client():
    token = await _get_jwt()
    async with httpx.AsyncClient(
        base_url=OM_HOST,
        headers={"Authorization": f"Bearer {token}"},
        timeout=30,
    ) as client:
        yield client


def _schema_hash(columns: list[dict]) -> str:
    """Deterministic hash of column name+type pairs, order-insensitive."""
    normalized = sorted(
        (c.get("name", ""), c.get("dataType", ""))
        for c in columns
    )
    return hashlib.sha256(json.dumps(normalized, sort_keys=True).encode()).hexdigest()


async def fetch_pipeline_runs(service_name: str) -> dict:
    """
    Return the last run status and timestamp for ingestion pipelines
    belonging to a service.

    Calls:
      GET /api/v1/ingestionPipelines?service={service_name}
      GET /api/v1/ingestionPipelines/{id}/pipelineStatus?startTs=...&endTs=...

    Returns:
      {
        "service_name": str,
        "pipelines": [
          {
            "name": str,
            "fqn": str,
            "last_status": str,       # "success" | "failed" | "running" | "unknown"
            "last_run_at": str | None,  # ISO timestamp
            "error_message": str | None,
          }
        ]
      }
    """
    async with _om_client() as client:
        r = await client.get(
            "/api/v1/services/ingestionPipelines",
            params={"service": service_name, "limit": 50},
        )
        r.raise_for_status()
        pipelines_data = r.json().get("data", [])

        import time
        from datetime import datetime, timezone

        results = []
        for pipeline in pipelines_data:
            pipeline_id = pipeline["id"]
            pipeline_name = pipeline.get("name", "")
            pipeline_fqn = pipeline.get("fullyQualifiedName", "")

            # Fetch recent pipeline status (last 30 days)
            now_ms = int(time.time() * 1000)
            thirty_days_ms = 30 * 24 * 3600 * 1000
            status_r = await client.get(
                f"/api/v1/services/ingestionPipelines/{pipeline_id}/pipelineStatus",
                params={
                    "startTs": now_ms - thirty_days_ms,
                    "endTs": now_ms,
                    "limit": 1,
                },
            )

            last_status = "unknown"
            last_run_at = None
            error_message = None

            if status_r.status_code == 200:
                status_list = status_r.json().get("data", [])
                if status_list:
                    latest = status_list[0]
                    last_status = latest.get("pipelineState", "unknown").lower()
                    # timestamp is in ms epoch
                    ts_ms = latest.get("startDate") or latest.get("timestamp")
                    if ts_ms:
                        last_run_at = datetime.fromtimestamp(
                            ts_ms / 1000, tz=timezone.utc
                        ).isoformat()
                    # collect failure reasons from task statuses
                    task_errors = [
                        t.get("error", "")
                        for t in latest.get("status", [])
                        if t.get("error")
                    ]
                    if task_errors:
                        error_message = "; ".join(task_errors)

            results.append(
                {
                    "name": pipeline_name,
                    "fqn": pipeline_fqn,
                    "last_status": last_status,
                    "last_run_at": last_run_at,
                    "error_message": error_message,
                }
            )

    return {"service_name": service_name, "pipelines": results}


async def check_schema_diff(fqn: str, db: asyncpg.Pool) -> dict:
    """
    Compare the current OpenMetadata schema for a table against the
    last_schema_hash stored in the lineage_nodes table.

    Returns:
      {
        "fqn": str,
        "drifted": bool,
        "current_hash": str,
        "stored_hash": str | None,
        "changed_columns": list[str],   # columns present in current but not stored hash
      }

    Note: changed_columns lists column names whose name+type pair changed.
    On first call (no stored hash), drifted is False and stored_hash is None.
    """
    # 1. Fetch current columns from OM
    token = await _get_jwt()
    async with httpx.AsyncClient(
        base_url=OM_HOST,
        headers={"Authorization": f"Bearer {token}"},
        timeout=30,
    ) as client:
        r = await client.get(f"/api/v1/tables/name/{fqn}")
        r.raise_for_status()
        table_data = r.json()

    current_columns = table_data.get("columns", [])
    current_hash = _schema_hash(current_columns)

    # 2. Look up stored hash in lineage_nodes
    row = await db.fetchrow(
        "SELECT last_schema_hash FROM lineage_nodes WHERE fqn = $1",
        fqn,
    )
    stored_hash = row["last_schema_hash"] if row else None

    if stored_hash is None:
        return {
            "fqn": fqn,
            "drifted": False,
            "current_hash": current_hash,
            "stored_hash": None,
            "changed_columns": [],
        }

    if current_hash == stored_hash:
        return {
            "fqn": fqn,
            "drifted": False,
            "current_hash": current_hash,
            "stored_hash": stored_hash,
            "changed_columns": [],
        }

    # 3. Find which columns changed — compare name+dataType pairs
    # We don't have the old column list, only the hash, so report all current
    # columns as "potentially changed" since the hash differs.
    # For a richer diff, callers should store full column JSON in schema_history.
    changed_columns = [
        f"{c.get('name')}:{c.get('dataType')}" for c in current_columns
    ]

    return {
        "fqn": fqn,
        "drifted": True,
        "current_hash": current_hash,
        "stored_hash": stored_hash,
        "changed_columns": changed_columns,
    }


# ── Self-test ─────────────────────────────────────────────────────────────────

async def _test():
    service = "prod_postgres"

    print(f"=== fetch_pipeline_runs({service!r}) ===")
    result = await fetch_pipeline_runs(service)
    print(f"  service  : {result['service_name']}")
    if result["pipelines"]:
        for p in result["pipelines"]:
            print(f"  pipeline : {p['name']}")
            print(f"    status : {p['last_status']}")
            print(f"    last_run: {p['last_run_at']}")
            print(f"    error  : {p['error_message']}")
    else:
        print("  (no ingestion pipelines found for this service)")

    print()
    print("=== check_schema_diff(fct_revenue, db) ===")
    pool = await asyncpg.create_pool(DATABASE_URL, min_size=1, max_size=3)
    try:
        diff = await check_schema_diff(
            "prod_postgres.prod.public.fct_revenue", pool
        )
        print(f"  fqn          : {diff['fqn']}")
        print(f"  drifted      : {diff['drifted']}")
        print(f"  current_hash : {diff['current_hash'][:16]}…")
        print(f"  stored_hash  : {diff['stored_hash']}")
        print(f"  changed_cols : {diff['changed_columns']}")
    finally:
        await pool.close()


if __name__ == "__main__":
    import asyncio
    asyncio.run(_test())
