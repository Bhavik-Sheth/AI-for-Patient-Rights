from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy import func
from fastapi import HTTPException
from app.models.db.case_attachment import CaseAttachment
from app.models.db.case import CaseTimelineEvent
from app.services.storage_service import storage_service
from app.config import settings
import uuid

class AttachmentService:
    MAX_FILE_SIZE = 10 * 1024 * 1024
    MAX_CASE_SIZE = 50 * 1024 * 1024
    ALLOWED_TYPES = [
        "application/pdf",
        "image/jpeg",
        "image/png",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    ]

    @staticmethod
    async def create_upload_url(db: AsyncSession, case_id: str, original_filename: str, file_type: str, file_size_bytes: int):
        if file_type not in AttachmentService.ALLOWED_TYPES:
            raise HTTPException(status_code=422, detail="Invalid file type")
        if file_size_bytes > AttachmentService.MAX_FILE_SIZE:
            raise HTTPException(status_code=413, detail="File exceeds 10MB limit")
        
        result = await db.execute(select(func.sum(CaseAttachment.file_size_bytes)).filter(
            CaseAttachment.case_id == case_id,
            CaseAttachment.deleted == False
        ))
        current_size = result.scalar() or 0

        if current_size + file_size_bytes > AttachmentService.MAX_CASE_SIZE:
            raise HTTPException(status_code=413, detail="Case exceeds 50MB total limit")

        attachment_id = str(uuid.uuid4())
        storage_key = f"cases/{case_id}/attachments/{attachment_id}/{original_filename}"

        db_att = CaseAttachment(
            id=attachment_id,
            case_id=case_id,
            original_filename=original_filename,
            file_type=file_type,
            file_size_bytes=file_size_bytes,
            storage_key=storage_key
        )
        db.add(db_att)
        await db.commit()

        url = await storage_service.generate_presigned_put(
            settings.MINIO_ATTACHMENTS_BUCKET,
            storage_key,
            300
        )

        return {
            "attachment_id": attachment_id,
            "upload_url": url,
            "storage_key": storage_key,
            "expires_in": 300
        }

    @staticmethod
    async def confirm_upload(db: AsyncSession, case_id: str, attachment_id: str, file_size_bytes: int):
        result = await db.execute(select(CaseAttachment).filter(
            CaseAttachment.id == attachment_id,
            CaseAttachment.case_id == case_id
        ))
        att = result.scalars().first()

        if not att:
            raise HTTPException(status_code=404, detail="Attachment not found")

        exists = await storage_service.object_exists(settings.MINIO_ATTACHMENTS_BUCKET, att.storage_key)
        if not exists:
            raise HTTPException(status_code=400, detail="File not found in MinIO")

        att.upload_confirmed = True
        att.confirmed_at = func.now()

        event = CaseTimelineEvent(
            case_id=case_id,
            event_type="attachment_added",
            event_data='{"attachment_id": "' + attachment_id + '"}'
        )
        db.add(event)
        await db.commit()
        await db.refresh(att)

        return att

    @staticmethod
    async def get_download_url(db: AsyncSession, case_id: str, attachment_id: str):
        result = await db.execute(select(CaseAttachment).filter(
            CaseAttachment.id == attachment_id,
            CaseAttachment.case_id == case_id,
            CaseAttachment.deleted == False,
            CaseAttachment.upload_confirmed == True
        ))
        att = result.scalars().first()

        if not att:
            raise HTTPException(status_code=404, detail="Attachment not found")

        url = await storage_service.generate_presigned_get(
            settings.MINIO_ATTACHMENTS_BUCKET,
            att.storage_key,
            3600
        )
        return {
            "download_url": url,
            "expires_in": 3600,
            "original_filename": att.original_filename
        }