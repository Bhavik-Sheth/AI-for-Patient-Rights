import asyncio
import logging
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from fastapi import HTTPException
from app.models.db.case import Case, CaseTimelineEvent
from app.models.db.pdf_export import PdfExport
from app.models.db.pdf_template import PdfTemplate
from app.models.db.case_attachment import CaseAttachment
from app.models.db.complaint_draft import ComplaintDraft
from app.services.storage_service import storage_service
from app.config import settings
import uuid
import datetime
import json
import base64
from jinja2 import Template

try:
    import weasyprint
except Exception:
    weasyprint = None

logger = logging.getLogger(__name__)


def data_only_fetcher(url: str):
    """Let the PDF renderer read inline data: URLs only, never local files or the network."""
    if not url.startswith("data:"):
        raise ValueError("PDF export only loads data: URLs")
    return weasyprint.URLFetcher().fetch(url)


class PdfService:
    @staticmethod
    async def export_case(db: AsyncSession, case_id: str, include_flags: dict):
        result = await db.execute(select(Case).filter(Case.case_id == case_id))
        case = result.scalars().first()
        if not case:
            raise HTTPException(status_code=404, detail="Case not found")
        if not weasyprint:
            raise HTTPException(status_code=503, detail="PDF export is not available")

        template_result = await db.execute(select(PdfTemplate).filter(PdfTemplate.is_active == True).order_by(PdfTemplate.created_at.desc()))
        template_row = template_result.scalars().first()
        template_str = template_row.content if template_row else "<html><body><h1>Case Report: {{ case.name }}</h1></body></html>"
        
        jinja_template = Template(template_str, autoescape=True)
        
        # Load relations explicitly because they are lazy by default in async
        from app.models.db.case import QueryLog
        queries_result = await db.execute(select(QueryLog).filter(QueryLog.case_id == case_id))
        queries = queries_result.scalars().all() if include_flags.get("query_thread", True) else []
        
        timeline_result = await db.execute(select(CaseTimelineEvent).filter(CaseTimelineEvent.case_id == case_id))
        timeline = timeline_result.scalars().all() if include_flags.get("enforcement_timeline", True) else []
        
        drafts = []
        draft_ids = include_flags.get("complaint_drafts", [])
        if draft_ids:
            drafts_result = await db.execute(select(ComplaintDraft).filter(
                ComplaintDraft.draft_id.in_(draft_ids),
                ComplaintDraft.case_id == case_id,
                ComplaintDraft.deleted == False
            ))
            drafts = drafts_result.scalars().all()

        attachments_data = []
        total_image_size = 0
        if include_flags.get("attachments", True):
            att_result = await db.execute(select(CaseAttachment).filter(
                CaseAttachment.case_id == case_id,
                CaseAttachment.upload_confirmed == True,
                CaseAttachment.deleted == False
            ))
            attachments = att_result.scalars().all()
            
            for att in attachments:
                if att.file_type in ["image/jpeg", "image/png"]:
                    total_image_size += att.file_size_bytes

            for att in attachments:
                att_data = {
                    "filename": att.original_filename,
                    "type": att.file_type,
                    "size": att.file_size_bytes,
                    "notes": att.notes,
                    "inline_base64": None
                }
                if att.file_type in ["image/jpeg", "image/png"] and total_image_size <= 5 * 1024 * 1024:
                    try:
                        bytes_data = await storage_service.get_object_bytes(settings.MINIO_ATTACHMENTS_BUCKET, att.storage_key)
                        b64 = base64.b64encode(bytes_data).decode('utf-8')
                        att_data["inline_base64"] = f"data:{att.file_type};base64,{b64}"
                    except Exception as e:
                        # The message can hold the storage key, which ends in the uploaded filename
                        logger.warning(f"Could not read attachment {att.id}: {type(e).__name__}")
                attachments_data.append(att_data)

        # Render HTML
        html_content = jinja_template.render(
            case=case,
            queries=queries,
            timeline=timeline,
            drafts=drafts,
            attachments=attachments_data,
            include_flags=include_flags,
            now=datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
        )

        # WeasyPrint to PDF
        def _render_pdf(html_str):
            return weasyprint.HTML(string=html_str, url_fetcher=data_only_fetcher).write_pdf()

        pdf_bytes = await asyncio.to_thread(_render_pdf, html_content)
        
        export_id = str(uuid.uuid4())
        safe_name = "".join([c if c.isalnum() else "_" for c in case.name])
        filename = f"ArogyaOne_Case_{safe_name}_{datetime.datetime.now().strftime('%Y%m%d')}.pdf"
        storage_key = f"cases/{case_id}/exports/{export_id}.pdf"
        
        await storage_service.put_object(settings.MINIO_EXPORTS_BUCKET, storage_key, pdf_bytes, "application/pdf")
        
        expires_in = 3600
        download_url = await storage_service.generate_presigned_get(settings.MINIO_EXPORTS_BUCKET, storage_key, expires_in)
        
        pdf_export = PdfExport(
            export_id=export_id,
            case_id=case_id,
            storage_key=storage_key,
            filename=filename,
            download_url=download_url,
            expires_at=datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(seconds=expires_in),
            include_flags=include_flags,
            file_size_bytes=len(pdf_bytes)
        )
        db.add(pdf_export)
        
        event = CaseTimelineEvent(
            case_id=case_id,
            event_type="pdf_exported",
            event_data=json.dumps({"export_id": export_id})
        )
        db.add(event)
        
        await db.commit()
        await db.refresh(pdf_export)
        
        return {
            "export_id": export_id,
            "download_url": download_url,
            "expires_at": pdf_export.expires_at.isoformat(),
            "filename": filename
        }