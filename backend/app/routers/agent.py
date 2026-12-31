"""POST /agent: one turn of the case agent, as a stream of events. Sign-in is optional.

Nothing about a guest is stored or logged here.
"""
import logging
from collections.abc import AsyncIterator

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.contract import AgentRequest, DoneEvent, ErrorEvent, to_line
from app.agent.limits import check_rate
from app.agent.loop import run_turn
from app.database import get_db
from app.dependencies import get_current_user
from app.services.redaction import request_names

logger = logging.getLogger(__name__)

router = APIRouter(tags=["agent"])


# get_current_user is here only so that a bad token gets 401
@router.post("", dependencies=[Depends(get_current_user), Depends(check_rate)])
async def agent_turn(request: AgentRequest, db: AsyncSession = Depends(get_db)):
    if not request.consent:
        raise HTTPException(status_code=403, detail="consent_required")
    return StreamingResponse(
        _lines(request, db), media_type="application/x-ndjson", headers={"Cache-Control": "no-store"}
    )


async def _lines(request: AgentRequest, db: AsyncSession) -> AsyncIterator[bytes]:
    # Every model call made during this turn redacts the names on file, whatever it passes itself
    request_names.set(tuple(request.case.names()))
    try:
        async for event in run_turn(request, db):
            yield to_line(event)
    except Exception as e:
        # The type only: the message can hold what the user typed
        logger.error("Agent turn failed: %s", type(e).__name__)
        yield to_line(ErrorEvent(code="internal"))
        yield to_line(DoneEvent(reason="error"))
