"""One turn of the case agent. This version only answers; the agent loop (M3 Task 6) replaces it."""
from collections.abc import AsyncIterator

from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.contract import AgentRequest, DoneEvent, Event, StatusEvent


async def run_turn(request: AgentRequest, db: AsyncSession) -> AsyncIterator[Event]:
    yield StatusEvent(stage="understanding")
    yield DoneEvent(reason="complete")
