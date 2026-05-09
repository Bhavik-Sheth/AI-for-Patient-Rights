from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.schemas.query import QueryRequest
from app.database import get_db
from app.dependencies import get_current_user, UserAuth
from app.services.case_service import CaseService
from app.services.query_pipeline import QueryPipeline
from app.middleware.rate_limiter import rate_limiter
from typing import Optional

router = APIRouter()

@router.post("")
async def submit_query(
    request: QueryRequest,
    user: Optional[UserAuth] = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    is_anonymous = not user or not user.is_authenticated
    user_id = user.user_id if user else None
    
    # 1. Rate Limiting Check
    await rate_limiter.check_rate_limit(user_id or request.session_id, is_anonymous)
    
    # Check case cap if creating a new case anonymously
    if is_anonymous and not request.case_id:
         await rate_limiter.check_anonymous_case_cap(request.session_id)
    
    # 2. Case Management
    case = await CaseService.get_or_create_case(
        db=db,
        user_id=user_id,
        state_code=request.state_code,
        case_id=request.case_id,
        session_id=request.session_id
    )
    
    if is_anonymous and not request.case_id:
        await rate_limiter.increment_anonymous_case(request.session_id)

    # 3. Stream LLM Response
    async def generate():
        # First yield the case_id so frontend can update its URL
        yield f'{{"case_id": "{case.case_id}"}}\n'
        
        # Then yield the LLM stream
        async for chunk in QueryPipeline.process_query_stream(request, case.case_id, db):
            yield chunk

    return StreamingResponse(generate(), media_type="application/x-ndjson")
