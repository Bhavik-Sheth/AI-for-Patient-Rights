from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy import func
from app.access import case_owner
from app.database import get_db
from app.services.attachment_service import AttachmentService
from app.models.db.case_attachment import CaseAttachment

router = APIRouter(tags=["attachments"], dependencies=[Depends(case_owner)])

class UploadUrlRequest(BaseModel):
    original_filename: str
    file_type: str
    file_size_bytes: int = Field(gt=0)

class ConfirmUploadRequest(BaseModel):
    attachment_id: str
    file_size_bytes: int

class UpdateAttachmentRequest(BaseModel):
    notes: str

@router.post("/{case_id}/attachments/upload-url")
async def create_upload_url(case_id: str, req: UploadUrlRequest, db: AsyncSession = Depends(get_db)):
    return await AttachmentService.create_upload_url(db, case_id, req.original_filename, req.file_type, req.file_size_bytes)

@router.post("/{case_id}/attachments/confirm")
async def confirm_upload(case_id: str, req: ConfirmUploadRequest, db: AsyncSession = Depends(get_db)):
    att = await AttachmentService.confirm_upload(db, case_id, req.attachment_id, req.file_size_bytes)
    return {
        "attachment_id": att.id,
        "original_filename": att.original_filename,
        "file_type": att.file_type,
        "file_size_bytes": att.file_size_bytes,
        "notes": att.notes,
        "upload_confirmed": att.upload_confirmed,
        "confirmed_at": att.confirmed_at.isoformat() if att.confirmed_at else None
    }

@router.get("/{case_id}/attachments")
async def list_attachments(case_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(CaseAttachment).filter(
        CaseAttachment.case_id == case_id,
        CaseAttachment.deleted == False,
        CaseAttachment.upload_confirmed == True
    ))
    atts = result.scalars().all()
    
    total_size = sum(a.file_size_bytes for a in atts)
    
    return {
        "attachments": [
            {
                "attachment_id": a.id,
                "original_filename": a.original_filename,
                "file_type": a.file_type,
                "file_size_bytes": a.file_size_bytes,
                "notes": a.notes,
                "created_at": a.created_at.isoformat() if a.created_at else None
            } for a in atts
        ],
        "total_size_bytes": total_size,
        "case_size_limit_bytes": AttachmentService.MAX_CASE_SIZE
    }

@router.patch("/{case_id}/attachments/{attachment_id}")
async def update_attachment(case_id: str, attachment_id: str, req: UpdateAttachmentRequest, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(CaseAttachment).filter(
        CaseAttachment.id == attachment_id,
        CaseAttachment.case_id == case_id
    ))
    att = result.scalars().first()
    if not att:
        raise HTTPException(status_code=404, detail="Not found")
    att.notes = req.notes
    await db.commit()
    return {"status": "updated"}

@router.delete("/{case_id}/attachments/{attachment_id}", status_code=204)
async def delete_attachment(case_id: str, attachment_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(CaseAttachment).filter(
        CaseAttachment.id == attachment_id,
        CaseAttachment.case_id == case_id
    ))
    att = result.scalars().first()
    if not att:
        raise HTTPException(status_code=404, detail="Not found")
    att.deleted = True
    att.deleted_at = func.now()
    await db.commit()
    return

@router.get("/{case_id}/attachments/{attachment_id}/download-url")
async def get_download_url(case_id: str, attachment_id: str, db: AsyncSession = Depends(get_db)):
    return await AttachmentService.get_download_url(db, case_id, attachment_id)
