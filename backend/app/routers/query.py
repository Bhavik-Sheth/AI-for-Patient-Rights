from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.schemas.query import QueryRequest
from app.database import get_db
from app.dependencies import require_auth, UserAuth
from app.services.case_service import CaseService
from app.services.query_pipeline import QueryPipeline

router = APIRouter()

@router.post("")
async def submit_query(
    request: QueryRequest,
    user: UserAuth = Depends(require_auth),
    db: AsyncSession = Depends(get_db)
):
    # 1. Case Management (404 for a case that is not the caller's)
    case = await CaseService.get_or_create_case(
        db=db,
        user_id=user.user_id,
        state_code=request.state_code,
        case_id=request.case_id,
        session_id=request.session_id
    )
    
    # 2. Stream LLM Response
    async def generate():
        # First yield the case_id so frontend can update its URL
        yield f'{{"case_id": "{case.case_id}"}}\n'
        
        # Then yield the LLM stream
        async for chunk in QueryPipeline.process_query_stream(request, case.case_id, db):
            yield chunk

    return StreamingResponse(generate(), media_type="application/x-ndjson")
