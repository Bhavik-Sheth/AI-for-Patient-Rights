from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy import desc, func
from app.models.db.case import Case, CaseTimelineEvent, QueryLog
from app.models.schemas.case import (
    CaseListResponse, CaseDetailResponse, CaseSummaryResponse, 
    CaseCreateRequest, CaseUpdateRequest, TimelineEventResponse, QueryLogResponse
)
from app.database import get_db
from app.dependencies import require_auth, UserAuth
from typing import Optional
import json

router = APIRouter()

@router.post("", response_model=CaseSummaryResponse)
async def create_case(request: CaseCreateRequest, user: UserAuth = Depends(require_auth), db: AsyncSession = Depends(get_db)):
    new_case = Case(
        user_id=user.user_id,
        name=request.name or "New Case",
        state_code=request.state_code,
        session_id=request.session_id
    )
    db.add(new_case)
    await db.commit()
    await db.refresh(new_case)
    
    # Add timeline event
    event = CaseTimelineEvent(
        case_id=new_case.case_id,
        event_type="case_created",
        event_data=json.dumps({"name": new_case.name})
    )
    db.add(event)
    await db.commit()
    
    return new_case

@router.get("", response_model=CaseListResponse)
async def list_cases(
    status: Optional[str] = Query(None),
    limit: int = Query(10, ge=1, le=100),
    offset: int = Query(0, ge=0),
    user: UserAuth = Depends(require_auth),
    db: AsyncSession = Depends(get_db)
):
    query = select(Case).filter(Case.user_id == user.user_id)
    if status:
        query = query.filter(Case.status == status)
        
    total_query = select(func.count()).select_from(query.subquery())
    total = await db.scalar(total_query)
    
    query = query.order_by(desc(Case.last_activity)).limit(limit).offset(offset)
    result = await db.execute(query)
    cases = result.scalars().all()
    
    return CaseListResponse(cases=cases, total=total)

@router.get("/{case_id}", response_model=CaseDetailResponse)
async def get_case(case_id: str, user: UserAuth = Depends(require_auth), db: AsyncSession = Depends(get_db)):
    # In a real app we'd want to eager load relations, but doing explicit queries here for simplicity
    result = await db.execute(select(Case).filter(Case.case_id == case_id, Case.user_id == user.user_id))
    case = result.scalars().first()
    
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")
        
    queries_result = await db.execute(select(QueryLog).filter(QueryLog.case_id == case_id).order_by(QueryLog.created_at))
    queries = queries_result.scalars().all()
    
    from app.services.enforcement_service import EnforcementService
    enforcement_data = await EnforcementService.get_case_enforcement(db, case_id)
    
    from app.models.db.case_suggested_actions import CaseSuggestedActions
    suggestion_result = await db.execute(
        select(CaseSuggestedActions)
        .filter(CaseSuggestedActions.case_id == case_id)
        .order_by(desc(CaseSuggestedActions.generated_at))
    )
    latest_suggestion = suggestion_result.scalars().first()
    
    suggestion_data = None
    if latest_suggestion:
        from app.models.schemas.suggestion import SuggestionResponse
        suggestion_data = SuggestionResponse(
            suggestion_id=latest_suggestion.suggestion_id,
            case_id=latest_suggestion.case_id,
            suggested_actions=latest_suggestion.suggested_actions,
            generated_at=latest_suggestion.generated_at
        )

    # Fetch complaint drafts
    from app.models.db.complaint_draft import ComplaintDraft
    from app.services.template_service import TemplateService
    
    drafts_result = await db.execute(
        select(ComplaintDraft)
        .filter(ComplaintDraft.case_id == case_id, ComplaintDraft.deleted == False)
        .order_by(desc(ComplaintDraft.created_at))
    )
    drafts = drafts_result.scalars().all()
    
    draft_summaries = []
    for d in drafts:
        t = await TemplateService.get_template(db, d.template_id)
        draft_summaries.append({
            "draft_id": d.draft_id,
            "template_name": t.template_name if t else "Unknown Template",
            "authority_name": t.authority_name if t else "Unknown Authority",
            "status": d.status,
            "created_at": d.created_at
        })

    # Fetch attachments
    from app.models.db.case_attachment import CaseAttachment
    
    attachments_result = await db.execute(
        select(CaseAttachment)
        .filter(CaseAttachment.case_id == case_id, CaseAttachment.deleted == False, CaseAttachment.upload_confirmed == True)
        .order_by(desc(CaseAttachment.created_at))
    )
    attachments = attachments_result.scalars().all()
    
    attachment_summaries = []
    for a in attachments:
        attachment_summaries.append({
            "attachment_id": a.id,
            "original_filename": a.original_filename,
            "file_type": a.file_type,
            "file_size_bytes": a.file_size_bytes,
            "notes": a.notes,
            "created_at": a.created_at
        })
    
    response = CaseDetailResponse(
        case_id=case.case_id,
        name=case.name,
        state_code=case.state_code,
        hospital_type=case.hospital_type,
        grievance_type=case.grievance_type,
        status=case.status,
        last_activity=case.last_activity,
        created_at=case.created_at,
        queries=[
            QueryLogResponse(
                query_id=q.query_id,
                user_query=q.user_query,
                llm_response=q.llm_response,
                created_at=q.created_at
            ) for q in queries
        ],
        enforcement=enforcement_data,
        suggested_actions=suggestion_data,
        drafts=draft_summaries,
        attachments=attachment_summaries
    )
    return response

@router.patch("/{case_id}", response_model=CaseSummaryResponse)
async def update_case(case_id: str, request: CaseUpdateRequest, user: UserAuth = Depends(require_auth), db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Case).filter(Case.case_id == case_id, Case.user_id == user.user_id))
    case = result.scalars().first()

    if not case:
        raise HTTPException(status_code=404, detail="Case not found")

    if request.name is not None:
        case.name = request.name
    if request.status is not None:
        case.status = request.status
        
    await db.commit()
    await db.refresh(case)
    return case

@router.get("/{case_id}/timeline", response_model=list[TimelineEventResponse])
async def get_timeline(case_id: str, user: UserAuth = Depends(require_auth), db: AsyncSession = Depends(get_db)):
    # Verify access
    result = await db.execute(select(Case).filter(Case.case_id == case_id, Case.user_id == user.user_id))
    if not result.scalars().first():
        raise HTTPException(status_code=404, detail="Case not found")
        
    events_result = await db.execute(
        select(CaseTimelineEvent)
        .filter(CaseTimelineEvent.case_id == case_id)
        .order_by(CaseTimelineEvent.created_at)
    )
    return events_result.scalars().all()
