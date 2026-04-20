from server.db.connection import get_pool
from server.models.pipeline_issue import CREATE_PIPELINE_ISSUES
from server.models.agent_task import CREATE_AGENT_TASKS
from server.models.lineage_node import CREATE_LINEAGE_NODES
from server.models.chat_message import CREATE_CHAT_MESSAGES
from server.models.proposed_fix import CREATE_PROPOSED_FIXES


async def init_db() -> None:
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute(CREATE_PIPELINE_ISSUES)
        await conn.execute(CREATE_AGENT_TASKS)
        await conn.execute(CREATE_LINEAGE_NODES)
        await conn.execute(CREATE_CHAT_MESSAGES)
        await conn.execute(CREATE_PROPOSED_FIXES)
