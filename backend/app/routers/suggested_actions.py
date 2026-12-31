from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.access import case_owner
from app.database import get_db
from app.models.db.case import Case
from app.models.schemas.suggestion import (
    SuggestActionsRequest, SuggestionResponse, AcknowledgeRequest, AcknowledgeResponse
)
from app.services.suggestion_service import SuggestionService

router = APIRouter()

@router.post("/{case_id}/suggest-actions", response_model=SuggestionResponse)
async def generate_suggested_actions(
    case_id: str,
    request: SuggestActionsRequest,
    case: Case = Depends(case_owner),
    db: AsyncSession = Depends(get_db)
):
    suggestion_db = await SuggestionService.generate_suggestions(db, case_id)
    
    return SuggestionResponse(
        suggestion_id=suggestion_db.suggestion_id,
        case_id=suggestion_db.case_id,
        suggested_actions=suggestion_db.suggested_actions,
        generated_at=suggestion_db.generated_at
    )

@router.post("/{case_id}/acknowledge", response_model=AcknowledgeResponse)
async def acknowledge_suggestions(
    case_id: str,
    request: AcknowledgeRequest,
    case: Case = Depends(case_owner),
    db: AsyncSession = Depends(get_db)
):
    result = await SuggestionService.acknowledge_suggestions(
        db, case_id, request.suggestion_id, request.patient_edited_actions
    )
    
    if not result:
        raise HTTPException(status_code=404, detail="Suggestion not found or already acknowledged.")
        
    return AcknowledgeResponse(**result)
