import json
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Optional

from app.access import case_owner, owned_case
from app.database import get_db
from app.dependencies import require_auth, UserAuth
from app.models.schemas.enforcement import (
    EnforceRequest, EnforcementPathwayResponse, StepUpdateRequest, StepUpdateResponse
)
from app.services.enforcement_service import EnforcementService
from app.models.db.case import Case, CaseTimelineEvent

router = APIRouter()

@router.post("/enforce", response_model=EnforcementPathwayResponse)
async def load_enforcement_pathway(
    request: EnforceRequest, 
    user: UserAuth = Depends(require_auth), 
    db: AsyncSession = Depends(get_db)
):
    await owned_case(db, request.case_id, user.user_id)
    pathway = await EnforcementService.resolve_pathway(db, request.grievance_type, request.state_code)
    
    if not pathway:
        raise HTTPException(status_code=404, detail="No enforcement pathway found for this grievance type and state.")
    
    # Initialize progress rows
    await EnforcementService.initialize_progress(db, request.case_id, pathway)
    
    # Add timeline event
    event = CaseTimelineEvent(
        case_id=request.case_id,
        event_type="enforcement_pathway_loaded",
        event_data=json.dumps({"pathway_name": pathway.pathway_name})
    )
    db.add(event)
    await db.commit()
    
    # Return formatted response
    response = await EnforcementService.get_case_enforcement(db, request.case_id)
    return response

@router.patch("/cases/{case_id}/enforcement/steps/{step_id}", response_model=StepUpdateResponse)
async def update_enforcement_step(
    case_id: str, 
    step_id: str, 
    request: StepUpdateRequest, 
    case: Case = Depends(case_owner), 
    db: AsyncSession = Depends(get_db)
):
    progress, next_progress = await EnforcementService.advance_step(
        db, case_id, step_id, request.status, request.notes
    )
    
    if not progress:
        raise HTTPException(status_code=404, detail="Enforcement step not found for this case.")
        
    # Log timeline event
    event = CaseTimelineEvent(
        case_id=case_id,
        event_type=f"enforcement_step_{request.status}",
        event_data=json.dumps({"step_id": step_id})
    )
    db.add(event)
    await db.commit()
    
    updated_step_data = {
        "step_id": progress.step_id,
        "status": progress.status,
        "completed_at": progress.completed_at.isoformat() if progress.completed_at else None
    }
    
    next_step_data = None
    if next_progress:
        # compute deadline
        deadlines = EnforcementService.compute_deadline_fields(next_progress.step, next_progress)
        next_step_data = {
            "step_id": next_progress.step_id,
            "step_order": next_progress.step.step_order,
            "status": next_progress.status,
            "deadline_date": deadlines["deadline_date"]
        }
        
    return StepUpdateResponse(
        updated_step=updated_step_data,
        next_step_activated=next_step_data
    )

@router.get("/cases/{case_id}/enforcement", response_model=Optional[EnforcementPathwayResponse])
async def get_enforcement(
    case_id: str,
    case: Case = Depends(case_owner), 
    db: AsyncSession = Depends(get_db)
):
    response = await EnforcementService.get_case_enforcement(db, case_id)
    return response
