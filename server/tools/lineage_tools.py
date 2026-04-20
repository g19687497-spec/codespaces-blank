"""
Raw functions for querying OpenMetadata lineage and table metadata.
No agent logic. No Claude API calls. Just data fetching.
"""

import base64
import os
from contextlib import asynccontextmanager

import httpx
from dotenv import load_dotenv

load_dotenv()

OM_HOST = os.getenv("OPENMETADATA_HOST", "http://localhost:8585")
OM_JWT = os.getenv("OPENMETADATA_JWT_TOKEN", "")

_cached_token: str = ""


async def _get_jwt() -> str:
    global _cached_token
    if _cached_token:
        return _cached_token
    if OM_JWT:
        _cached_token = OM_JWT
        return _cached_token
    # Login with default admin credentials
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


async def lineage_graph_query(fqn: str) -> dict:
    """
    Return upstream and downstream lineage nodes for a table FQN.

    Calls:
      GET /api/v1/tables/name/{fqn}        → resolves FQN to UUID
      GET /api/v1/lineage/table/{id}       → fetches lineage graph

    Returns:
      {
        "entity_fqn": str,
        "upstream": [{"fqn": str, "name": str, "type": str}],
        "downstream": [{"fqn": str, "name": str, "type": str}],
        "edges": [{"from_fqn": str, "to_fqn": str}],
      }
    """
    async with _om_client() as client:
        # Resolve FQN → UUID
        r = await client.get(f"/api/v1/tables/name/{fqn}")
        r.raise_for_status()
        table_data = r.json()
        table_id = table_data["id"]

        # Fetch lineage graph
        r = await client.get(
            f"/api/v1/lineage/table/{table_id}",
            params={"upstreamDepth": 3, "downstreamDepth": 3},
        )
        r.raise_for_status()
        raw = r.json()

    # Index all nodes by id
    nodes_by_id: dict[str, dict] = {}
    for node in raw.get("nodes", []):
        nodes_by_id[node["id"]] = node
    # Include the root entity itself
    root_entity = raw.get("entity", {})
    if root_entity.get("id"):
        nodes_by_id[root_entity["id"]] = root_entity

    def _node_summary(node: dict) -> dict:
        return {
            "fqn": node.get("fullyQualifiedName", node.get("name", "")),
            "name": node.get("name", ""),
            "type": node.get("type", "table"),
        }

    root_id = root_entity.get("id", "")

    upstream = []
    downstream = []
    edges = []

    for edge in raw.get("upstreamEdges", []):
        from_id = edge.get("fromEntity", "")
        to_id = edge.get("toEntity", "")
        from_node = nodes_by_id.get(from_id, {})
        to_node = nodes_by_id.get(to_id, {})
        from_fqn = from_node.get("fullyQualifiedName", from_id)
        to_fqn = to_node.get("fullyQualifiedName", to_id)
        edges.append({"from_fqn": from_fqn, "to_fqn": to_fqn})
        if from_id != root_id:
            upstream.append(_node_summary(from_node))

    for edge in raw.get("downstreamEdges", []):
        from_id = edge.get("fromEntity", "")
        to_id = edge.get("toEntity", "")
        from_node = nodes_by_id.get(from_id, {})
        to_node = nodes_by_id.get(to_id, {})
        from_fqn = from_node.get("fullyQualifiedName", from_id)
        to_fqn = to_node.get("fullyQualifiedName", to_id)
        edges.append({"from_fqn": from_fqn, "to_fqn": to_fqn})
        if to_id != root_id:
            downstream.append(_node_summary(to_node))

    # Deduplicate
    seen: set[str] = set()
    unique_upstream = []
    for n in upstream:
        if n["fqn"] not in seen:
            seen.add(n["fqn"])
            unique_upstream.append(n)

    seen = set()
    unique_downstream = []
    for n in downstream:
        if n["fqn"] not in seen:
            seen.add(n["fqn"])
            unique_downstream.append(n)

    return {
        "entity_fqn": fqn,
        "upstream": unique_upstream,
        "downstream": unique_downstream,
        "edges": edges,
    }


async def get_table_metadata(fqn: str) -> dict:
    """
    Return column list with name and dataType for a table FQN.

    Calls:
      GET /api/v1/tables/name/{fqn}

    Returns:
      {
        "fqn": str,
        "name": str,
        "description": str,
        "columns": [{"name": str, "dataType": str, "description": str}],
        "owner": str | None,
        "tags": [str],
      }
    """
    async with _om_client() as client:
        r = await client.get(f"/api/v1/tables/name/{fqn}")
        r.raise_for_status()
        data = r.json()

    columns = [
        {
            "name": col.get("name", ""),
            "dataType": col.get("dataType", ""),
            "description": col.get("description", ""),
        }
        for col in data.get("columns", [])
    ]

    owner = None
    if data.get("owner"):
        owner = data["owner"].get("displayName") or data["owner"].get("name")

    tags = [
        t.get("tagFQN", "")
        for t in data.get("tags", [])
        if t.get("tagFQN")
    ]

    return {
        "fqn": data.get("fullyQualifiedName", fqn),
        "name": data.get("name", ""),
        "description": data.get("description", ""),
        "columns": columns,
        "owner": owner,
        "tags": tags,
    }


# ── Self-test ─────────────────────────────────────────────────────────────────

async def _test():
    test_fqn = "prod_postgres.prod.public.fct_revenue"

    print(f"=== lineage_graph_query({test_fqn!r}) ===")
    lineage = await lineage_graph_query(test_fqn)
    print(f"  entity_fqn : {lineage['entity_fqn']}")
    print(f"  upstream   : {[n['fqn'] for n in lineage['upstream']]}")
    print(f"  downstream : {[n['fqn'] for n in lineage['downstream']]}")
    print(f"  edges      : {lineage['edges']}")

    print()
    print(f"=== get_table_metadata({test_fqn!r}) ===")
    meta = await get_table_metadata(test_fqn)
    print(f"  name       : {meta['name']}")
    print(f"  description: {meta['description'][:80] if meta['description'] else ''}")
    print(f"  columns    :")
    for col in meta["columns"]:
        print(f"    {col['name']} ({col['dataType']})")


if __name__ == "__main__":
    import asyncio
    asyncio.run(_test())
