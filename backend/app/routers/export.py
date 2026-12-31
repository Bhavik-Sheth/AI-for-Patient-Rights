from fastapi import APIRouter, Depends
from pydantic import BaseModel
from typing import List
from sqlalchemy.ext.asyncio import AsyncSession
from app.access import case_owner
from app.database import get_db
from app.services.pdf_service import PdfService

router = APIRouter(tags=["export"], dependencies=[Depends(case_owner)])

class ExportIncludeFlags(BaseModel):
    query_thread: bool = True
    enforcement_timeline: bool = True
    complaint_drafts: List[str] = []
    legal_basis: bool = True
    sources_cited: bool = True
    wiki_entries: bool = False
    attachments: bool = True

class ExportRequest(BaseModel):
    include: ExportIncludeFlags

@router.post("/{case_id}/export")
async def export_case(case_id: str, req: ExportRequest, db: AsyncSession = Depends(get_db)):
    return await PdfService.export_case(db, case_id, req.include.model_dump())
