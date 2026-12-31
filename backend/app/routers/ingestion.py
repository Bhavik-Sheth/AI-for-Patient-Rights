"""
Ingestion router:
  POST /api/v1/ingest          — upload and ingest a document
  GET  /api/v1/ingest/jobs     — list ingestion jobs
  POST /api/v1/ingest/firecrawl — ingest from a whitelisted URL
"""
import asyncio
import os
import tempfile
import logging
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form
from pydantic import BaseModel, StringConstraints
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.database import get_db
from app.dependencies import require_admin, UserAuth
from app.models.db.ingestion_log import IngestionLog
from app.services.ingestion.orchestrator import ingestion_orchestrator
from app.config import settings
from typing import Annotated, Optional

logger = logging.getLogger(__name__)
router = APIRouter()

ALLOWED_MIMES = {
    "application/pdf",
    "text/html",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}

# Search matches the code exactly, so "mh " would hide the document
StateCode = Annotated[str, StringConstraints(strip_whitespace=True, to_upper=True, min_length=1)]


class FirecrawlIngestRequest(BaseModel):
    url: str
    state_code: StateCode
    document_type: Optional[str] = "statute"


@router.post("/ingest")
async def ingest_document(
    state_code: Annotated[StateCode, Form()],
    file: UploadFile = File(...),
    source_url: str = Form(..., min_length=1),  # the link cited to the user
    source_law: Optional[str] = Form(None),
    document_type: Optional[str] = Form("statute"),
    db: AsyncSession = Depends(get_db),
    user: UserAuth = Depends(require_admin),
):
    """Upload a PDF/HTML/DOCX document for ingestion into the RAG pipeline."""
    if file.content_type not in ALLOWED_MIMES and not file.filename.endswith((".pdf", ".html", ".docx")):
        raise HTTPException(status_code=422, detail=f"Unsupported file type: {file.content_type}")

    # Write to temp file
    suffix = os.path.splitext(file.filename)[1] if file.filename else ".pdf"
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        content = await file.read()
        tmp.write(content)
        tmp_path = tmp.name

    metadata_overrides = {
        "source_law": source_law,
        "state_code": state_code,
        "document_type": document_type,
    }

    # Run ingestion in the background (asyncio.create_task — Celery in Phase 6)
    job_id = await ingestion_orchestrator.ingest(
        db=db,
        file_path=tmp_path,
        filename=file.filename or "document",
        mime_type=file.content_type or "application/pdf",
        metadata_overrides=metadata_overrides,
        source_url=source_url,
    )

    # Clean up temp file after ingestion (fire-and-forget cleanup)
    asyncio.create_task(_cleanup(tmp_path))

    return {"job_id": job_id, "status": "queued", "filename": file.filename}


@router.get("/ingest/jobs")
async def list_ingest_jobs(
    db: AsyncSession = Depends(get_db),
    user: UserAuth = Depends(require_admin),
):
    """List all ingestion jobs with their status."""
    result = await db.execute(
        select(IngestionLog).order_by(IngestionLog.started_at.desc()).limit(50)
    )
    jobs = result.scalars().all()
    return {
        "jobs": [
            {
                "job_id": str(j.job_id),
                "filename": j.filename,
                "status": j.status,
                "chunks_created": j.chunks_created,
                "started_at": j.started_at.isoformat() if j.started_at else None,
                "completed_at": j.completed_at.isoformat() if j.completed_at else None,
            }
            for j in jobs
        ]
    }


@router.post("/ingest/firecrawl")
async def ingest_from_firecrawl(
    request: FirecrawlIngestRequest,
    db: AsyncSession = Depends(get_db),
    user: UserAuth = Depends(require_admin),
):
    """Ingest a document from a whitelisted URL via Firecrawl."""
    whitelist = [w.strip() for w in settings.FIRECRAWL_WHITELIST.split(",")]
    if not any(domain in request.url for domain in whitelist):
        raise HTTPException(status_code=400, detail="URL not in whitelisted domains")

    if not settings.FIRECRAWL_API_KEY:
        raise HTTPException(status_code=503, detail="Firecrawl API key not configured")

    try:
        from firecrawl import FirecrawlApp
        app = FirecrawlApp(api_key=settings.FIRECRAWL_API_KEY)
        result = app.scrape_url(request.url, params={"formats": ["markdown"]})
        content = result.get("markdown") or result.get("content", "")
        if not content:
            raise HTTPException(status_code=422, detail="No content extracted from URL")

        # Write to temp HTML file
        with tempfile.NamedTemporaryFile(delete=False, suffix=".html", mode="w", encoding="utf-8") as tmp:
            tmp.write(content)
            tmp_path = tmp.name

        job_id = await ingestion_orchestrator.ingest(
            db=db,
            file_path=tmp_path,
            filename=request.url,
            mime_type="text/html",
            metadata_overrides={"document_type": request.document_type, "state_code": request.state_code},
            source_url=request.url,
        )
        asyncio.create_task(_cleanup(tmp_path))
        return {"job_id": job_id, "status": "queued", "url": request.url}

    except Exception as e:
        logger.error(f"Firecrawl ingest failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


async def _cleanup(path: str):
    try:
        os.unlink(path)
    except Exception:
        pass
