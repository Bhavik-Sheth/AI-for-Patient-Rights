from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy import func
from typing import Optional, List

from app.access import case_owner, owned_case
from app.database import get_db
from app.dependencies import require_auth, UserAuth
from app.models.db.complaint_template import ComplaintTemplate
from app.models.db.complaint_draft import ComplaintDraft
from app.models.db.case import Case
from app.models.schemas.template import ComplaintTemplateSchema, TemplateListResponse
from app.models.schemas.draft import (
    DraftCreateRequest, DraftUpdateRequest, DraftStatusUpdateRequest,
    ComplaintDraftDetail, ComplaintDraftSummary
)
from app.services.draft_service import DraftService

router = APIRouter()

@router.get("/templates", response_model=TemplateListResponse)
async def get_templates(
    state_code: Optional[str] = None,
    grievance_type: Optional[str] = None,
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db)
):
    query = select(ComplaintTemplate).filter(ComplaintTemplate.is_active == True)
    
    if state_code:
        query = query.filter((ComplaintTemplate.state_code == state_code) | (ComplaintTemplate.state_code.is_(None)))
    if grievance_type:
        query = query.filter(ComplaintTemplate.grievance_type == grievance_type)
        
    total_query = select(func.count()).select_from(query.subquery())
    total = await db.scalar(total_query)
    
    query = query.limit(limit).offset(offset)
    result = await db.execute(query)
    templates = result.scalars().all()
    
    return TemplateListResponse(templates=templates, total=total)

@router.post("/draft-complaint", response_model=ComplaintDraftDetail)
async def create_draft(
    request: DraftCreateRequest,
    user: UserAuth = Depends(require_auth),
    db: AsyncSession = Depends(get_db)
):
    await owned_case(db, request.case_id, user.user_id)
    try:
        draft = await DraftService.create_draft(
            db, request.case_id, request.template_id, user.user_id, request.variables
        )
        return draft
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.patch("/cases/{case_id}/drafts/{draft_id}", response_model=ComplaintDraftDetail)
async def update_draft(
    case_id: str,
    draft_id: str,
    request: DraftUpdateRequest,
    case: Case = Depends(case_owner),
    db: AsyncSession = Depends(get_db)
):
    try:
        draft = await DraftService.update_draft(
            db, draft_id, case_id, request.variables, request.action
        )
        return draft
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.get("/cases/{case_id}/drafts", response_model=dict)
async def list_drafts(
    case_id: str,
    case: Case = Depends(case_owner),
    db: AsyncSession = Depends(get_db)
):
    query = select(ComplaintDraft).filter(ComplaintDraft.case_id == case_id, ComplaintDraft.deleted == False).order_by(ComplaintDraft.created_at.desc())
    result = await db.execute(query)
    drafts = result.scalars().all()
    
    summaries = []
    for d in drafts:
        # Avoid full template load for summary if possible, but here we do it simply
        from app.services.template_service import TemplateService
        t = await TemplateService.get_template(db, d.template_id)
        summaries.append({
            "draft_id": d.draft_id,
            "template_id": d.template_id,
            "template_name": t.template_name if t else None,
            "authority_name": t.authority_name if t else None,
            "status": d.status,
            "created_at": d.created_at,
            "updated_at": d.updated_at,
            "finalized_at": d.finalized_at
        })
        
    return {"drafts": summaries}

@router.get("/cases/{case_id}/drafts/{draft_id}", response_model=ComplaintDraftDetail)
async def get_draft(
    case_id: str,
    draft_id: str,
    case: Case = Depends(case_owner),
    db: AsyncSession = Depends(get_db)
):
    draft = await DraftService.get_draft(db, draft_id, case_id)
    if not draft:
        raise HTTPException(status_code=404, detail="Draft not found")
    return draft

@router.patch("/cases/{case_id}/drafts/{draft_id}/status", response_model=ComplaintDraftDetail)
async def update_draft_status(
    case_id: str,
    draft_id: str,
    request: DraftStatusUpdateRequest,
    case: Case = Depends(case_owner),
    db: AsyncSession = Depends(get_db)
):
    try:
        draft = await DraftService.update_status(db, draft_id, case_id, request.status)
        return draft
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.delete("/cases/{case_id}/drafts/{draft_id}", status_code=204)
async def delete_draft(
    case_id: str,
    draft_id: str,
    case: Case = Depends(case_owner),
    db: AsyncSession = Depends(get_db)
):
    query = select(ComplaintDraft).filter(ComplaintDraft.draft_id == draft_id, ComplaintDraft.case_id == case_id)
    result = await db.execute(query)
    draft = result.scalars().first()
    
    if not draft:
        raise HTTPException(status_code=404, detail="Draft not found")
        
    draft.deleted = True
    await db.commit()
    return
