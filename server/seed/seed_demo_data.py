"""
Seed the DataCopilot demo scenario into a running OpenMetadata instance.

Scenario: "Revenue Dashboard Broken — Schema Drift Cascade"
  raw_orders → stg_orders → fct_revenue → Revenue Dashboard
  fct_revenue.price is seeded as VARCHAR (was INT) to simulate the drift.

Run from the repo root:
  python -m server.seed.seed_demo_data
"""

import base64
import sys
import httpx

OM_HOST = "http://localhost:8585"
OM_EMAIL = "admin@open-metadata.org"
OM_PASSWORD = "admin"

# FQNs — built up as entities are created
SVC_NAME = "prod_postgres"
DB_FQN = f"{SVC_NAME}.prod"
SCHEMA_FQN = f"{DB_FQN}.public"
RAW_FQN = f"{SCHEMA_FQN}.raw_orders"
STG_FQN = f"{SCHEMA_FQN}.stg_orders"
FCT_FQN = f"{SCHEMA_FQN}.fct_revenue"

DASH_SVC_NAME = "prod_bi"
DASH_FQN = f"{DASH_SVC_NAME}.revenue_dashboard"

client = httpx.Client(base_url=OM_HOST, timeout=30)


# ── Auth ─────────────────────────────────────────────────────────────────────

def get_jwt() -> str:
    resp = client.post(
        "/api/v1/users/login",
        json={
            "email": OM_EMAIL,
            "password": base64.b64encode(OM_PASSWORD.encode()).decode(),
        },
    )
    resp.raise_for_status()
    return resp.json()["accessToken"]


def h(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


# ── Helpers ──────────────────────────────────────────────────────────────────

def put(path: str, payload: dict, token: str) -> dict:
    resp = client.put(path, json=payload, headers=h(token))
    if resp.status_code not in (200, 201):
        print(f"  ERROR {resp.status_code} {path}: {resp.text[:300]}")
        resp.raise_for_status()
    return resp.json()


def post(path: str, payload: dict, token: str) -> dict:
    resp = client.post(path, json=payload, headers=h(token))
    if resp.status_code == 409:
        # Already exists — return empty dict, caller handles it
        return {"_conflict": True}
    if resp.status_code not in (200, 201):
        print(f"  ERROR {resp.status_code} {path}: {resp.text[:300]}")
        resp.raise_for_status()
    return resp.json()


def get_id(path: str, token: str) -> str:
    resp = client.get(path, headers=h(token))
    resp.raise_for_status()
    return resp.json()["id"]


def get_fqn(path: str, token: str) -> str:
    resp = client.get(path, headers=h(token))
    resp.raise_for_status()
    return resp.json()["fullyQualifiedName"]


# ── Column helper ─────────────────────────────────────────────────────────────

def col(name: str, dtype: str, pos: int, desc: str = "") -> dict:
    return {
        "name": name,
        "dataType": dtype,
        "dataTypeDisplay": dtype.lower(),
        "description": desc,
        "ordinalPosition": pos,
    }


# ── Step 1: PostgreSQL database service ──────────────────────────────────────

def create_db_service(token: str) -> None:
    print("1. Creating database service 'prod_postgres' …")
    data = put("/api/v1/services/databaseServices", {
        "name": SVC_NAME,
        "serviceType": "Postgres",
        "connection": {
            "config": {
                "type": "Postgres",
                "username": "admin",
                "authType": {"password": "admin"},
                "hostPort": "localhost:5432",
                "database": "data_copilot",
            }
        },
    }, token)
    print(f"   id: {data['id']}")


# ── Step 2: Database ──────────────────────────────────────────────────────────

def create_database(token: str) -> None:
    print("2. Creating database 'prod' …")
    # OM API accepts service *name* (not ID) for the 'service' field
    data = put("/api/v1/databases", {
        "name": "prod",
        "service": SVC_NAME,
    }, token)
    print(f"   FQN: {data['fullyQualifiedName']}")


# ── Step 3: Schema ────────────────────────────────────────────────────────────

def create_schema(token: str) -> None:
    print("3. Creating schema 'public' …")
    data = put("/api/v1/databaseSchemas", {
        "name": "public",
        "database": DB_FQN,
    }, token)
    print(f"   FQN: {data['fullyQualifiedName']}")


# ── Step 4: Tables ────────────────────────────────────────────────────────────

def create_tables(token: str) -> tuple[str, str, str]:
    print("4. Creating table 'raw_orders' …")
    raw = put("/api/v1/tables", {
        "name": "raw_orders",
        "databaseSchema": SCHEMA_FQN,
        "columns": [
            col("order_id", "INT", 1, "Primary key"),
            col("price", "INT", 2, "Order price in cents"),
            col("created_at", "TIMESTAMP", 3, "Row creation time"),
        ],
    }, token)
    print(f"   FQN: {raw['fullyQualifiedName']}")

    print("5. Creating table 'stg_orders' …")
    stg = put("/api/v1/tables", {
        "name": "stg_orders",
        "databaseSchema": SCHEMA_FQN,
        "columns": [
            col("order_id", "INT", 1, "Primary key"),
            col("price", "INT", 2, "Cleaned price"),
            col("revenue", "FLOAT", 3, "Derived revenue"),
        ],
    }, token)
    print(f"   FQN: {stg['fullyQualifiedName']}")

    print("6. Creating table 'fct_revenue' (price as VARCHAR ← schema drift) …")
    fct = put("/api/v1/tables", {
        "name": "fct_revenue",
        "databaseSchema": SCHEMA_FQN,
        "description": "⚠️ SCHEMA DRIFT: price column changed from INT to STRING at 11:02 PM",
        "columns": [
            col("order_id", "INT", 1, "Primary key"),
            # Intentionally STRING (TEXT) to simulate the schema drift
            col("price", "TEXT", 2, "SCHEMA DRIFT: was INT, now STRING — breaks revenue aggregation"),
        ],
    }, token)
    print(f"   FQN: {fct['fullyQualifiedName']}")

    return raw["id"], stg["id"], fct["id"]


# ── Step 5: Lineage edges (table → table) ─────────────────────────────────────

def add_lineage(from_id: str, from_type: str, to_id: str, to_type: str, token: str) -> None:
    resp = client.put("/api/v1/lineage", json={
        "edge": {
            "fromEntity": {"id": from_id, "type": from_type},
            "toEntity": {"id": to_id, "type": to_type},
        }
    }, headers=h(token))
    if resp.status_code in (200, 201):
        print(f"   ✓ lineage {from_id[:8]}…→{to_id[:8]}…")
    else:
        print(f"   ✗ lineage {resp.status_code}: {resp.text[:200]}")


# ── Step 6: Dashboard ─────────────────────────────────────────────────────────

def create_dashboard_service(token: str) -> None:
    print("7. Creating dashboard service 'prod_bi' …")
    data = put("/api/v1/services/dashboardServices", {
        "name": DASH_SVC_NAME,
        "serviceType": "Superset",
        "connection": {
            "config": {
                "type": "Superset",
                "hostPort": "http://localhost:8088",
                "connection": {
                    "provider": "db",
                    "username": "admin",
                    "password": "admin",
                },
            }
        },
    }, token)
    print(f"   id: {data['id']}")


def create_dashboard(token: str) -> str:
    print("8. Creating dashboard 'Revenue Dashboard' …")
    data = put("/api/v1/dashboards", {
        "name": "revenue_dashboard",
        "displayName": "Revenue Dashboard",
        "description": "Executive revenue overview — currently broken due to schema drift in fct_revenue",
        "service": DASH_SVC_NAME,
        "charts": [],
    }, token)
    print(f"   FQN: {data['fullyQualifiedName']}")
    return data["id"]


# ── Step 7: Data quality test ─────────────────────────────────────────────────

def create_quality_test(token: str) -> None:
    print("9. Creating test suite for fct_revenue …")
    suite = put("/api/v1/dataQuality/testSuites/executable", {
        "name": "fct_revenue_quality_suite",
        "description": "Quality checks for fct_revenue",
        "executableEntityReference": FCT_FQN,
    }, token)
    # Executable test suite FQN is always <table_fqn>.testSuite
    suite_fqn = f"{FCT_FQN}.testSuite"
    print(f"   suite FQN: {suite_fqn}")

    print("10. Creating test case 'price_type_check' …")
    col_link = f"<#E::table::{FCT_FQN}::columns::price>"
    tc_name = "price_type_check"
    tc_fqn = f"{FCT_FQN}.price.{tc_name}"

    tc_data = post("/api/v1/dataQuality/testCases", {
        "name": tc_name,
        "description": "Column type changed from INT to STRING — breaks SUM(price) aggregation",
        # Must be FQN, not UUID
        "testSuite": suite_fqn,
        "entityLink": col_link,
        # Must be definition name string, not UUID
        "testDefinition": "columnValuesToBeNotNull",
        "parameterValues": [],
    }, token)

    if tc_data.get("_conflict"):
        # Already exists — use precomputed FQN
        print(f"   test case already exists, using FQN: {tc_fqn}")
    else:
        tc_fqn = tc_data.get("fullyQualifiedName", tc_fqn)
        print(f"   test case FQN: {tc_fqn}")

    print("11. Recording FAILED test result …")
    from urllib.parse import quote
    resp = client.put(
        f"/api/v1/dataQuality/testCases/{quote(tc_fqn, safe='')}/testCaseResult",
        json={
            "result": "Column type changed from INT to STRING — downstream SUM(price) fails",
            "testResultValue": [{"name": "actualType", "value": "TEXT"}],
            "testCaseStatus": "Failed",
            "timestamp": 1745193600000,  # 2026-04-21 00:00:00 UTC
        },
        headers=h(token),
    )
    if resp.status_code in (200, 201, 409):
        print("   ✓ FAILED result recorded")
    else:
        print(f"   WARN: test result {resp.status_code}: {resp.text[:200]}")


# ── Main ──────────────────────────────────────────────────────────────────────

def main() -> None:
    token = get_jwt()

    create_db_service(token)
    create_database(token)
    create_schema(token)

    raw_id, stg_id, fct_id = create_tables(token)

    print("Adding lineage: raw_orders → stg_orders → fct_revenue …")
    add_lineage(raw_id, "table", stg_id, "table", token)
    add_lineage(stg_id, "table", fct_id, "table", token)

    create_dashboard_service(token)
    dash_id = create_dashboard(token)

    print("Adding lineage: fct_revenue → Revenue Dashboard …")
    add_lineage(fct_id, "table", dash_id, "dashboard", token)

    create_quality_test(token)

    print("\nSeed complete")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        import traceback
        traceback.print_exc()
        print(f"\nFATAL: {exc}", file=sys.stderr)
        sys.exit(1)
