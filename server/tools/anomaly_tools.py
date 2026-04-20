"""
Raw functions for querying OpenMetadata data quality test results.
No agent logic. No Claude API calls. Just data fetching.
"""

import base64
import os
from contextlib import asynccontextmanager
from urllib.parse import quote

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


async def detect_data_anomaly(fqn: str) -> list[dict]:
    """
    Return all failed data quality test cases for a table FQN.

    Calls:
      GET /api/v1/dataQuality/testCases?entityLink=<#E::table::{fqn}>&limit=50

    Returns a list of failed tests:
      [
        {
          "name": str,
          "fqn": str,
          "entity_link": str,
          "status": str,          # "Failed" | "Aborted"
          "description": str,
          "test_definition": str,
          "last_result": str | None,
        }
      ]
    """
    # entityLink format: <#E::table::{fqn}>
    entity_link = f"<#E::table::{fqn}>"

    async with _om_client() as client:
        r = await client.get(
            "/api/v1/dataQuality/testCases",
            params={
                "entityLink": entity_link,
                "limit": 50,
                "includeAllTests": True,
            },
        )
        r.raise_for_status()
        test_cases = r.json().get("data", [])

        import time
        now_ms = int(time.time() * 1000)
        # Cover 400 days back to include demo data seeded ~1 year ago
        lookback_ms = 400 * 24 * 3600 * 1000
        seven_days_ms = 7 * 24 * 3600 * 1000

        failed: list[dict] = []
        for tc in test_cases:
            tc_fqn = tc.get("fullyQualifiedName", "")
            tc_name = tc.get("name", "")

            # Fetch latest test result for this test case
            last_result_text = None
            last_status = "unknown"

            result_r = await client.get(
                f"/api/v1/dataQuality/testCases/{quote(tc_fqn, safe='')}/testCaseResult",
                params={
                    "limit": 1,
                    "startTs": now_ms - lookback_ms,
                    "endTs": now_ms + seven_days_ms,  # buffer for demo data seeded slightly in future
                },
            )
            if result_r.status_code == 200:
                results = result_r.json().get("data", [])
                if results:
                    latest = results[0]
                    last_status = latest.get("testCaseStatus", "unknown")
                    last_result_text = latest.get("result", "")

            if last_status in ("Failed", "Aborted"):
                test_def = tc.get("testDefinition", {})
                failed.append(
                    {
                        "name": tc_name,
                        "fqn": tc_fqn,
                        "entity_link": tc.get("entityLink", entity_link),
                        "status": last_status,
                        "description": tc.get("description", ""),
                        "test_definition": (
                            test_def.get("displayName")
                            or test_def.get("name")
                            or ""
                            if isinstance(test_def, dict)
                            else str(test_def)
                        ),
                        "last_result": last_result_text,
                    }
                )

    return failed


# ── Self-test ─────────────────────────────────────────────────────────────────

async def _test():
    test_fqn = "prod_postgres.prod.public.fct_revenue"

    print(f"=== detect_data_anomaly({test_fqn!r}) ===")
    failed_tests = await detect_data_anomaly(test_fqn)

    if not failed_tests:
        print("  (no failed test cases found)")
    else:
        for t in failed_tests:
            print(f"  test      : {t['name']}")
            print(f"  fqn       : {t['fqn']}")
            print(f"  status    : {t['status']}")
            print(f"  definition: {t['test_definition']}")
            print(f"  result    : {t['last_result']}")
            print()


if __name__ == "__main__":
    import asyncio
    asyncio.run(_test())
