"""Verify PostgreSQL connection. Run from server/db/: python verify_connection.py"""
import asyncio
import asyncpg
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from db.connection import DATABASE_URL


async def verify() -> None:
    print(f"Connecting to: {DATABASE_URL}")
    try:
        conn = await asyncpg.connect(DATABASE_URL)
        version = await conn.fetchval("SELECT version()")
        await conn.close()
        print(f"OK — {version}")
    except Exception as e:
        print(f"FAILED — {e}")
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(verify())
