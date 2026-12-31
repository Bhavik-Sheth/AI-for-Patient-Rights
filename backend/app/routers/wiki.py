"""
Wiki router:
  GET   /api/v1/wiki/entries           — list wiki entries (reviewed=TRUE for patients)
  GET   /api/v1/wiki/entries/{id}      — get single entry
  PATCH /api/v1/wiki/entries/{id}      — review/approve an entry (admin)
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update
from app.database import get_db
from app.dependencies import get_current_user, is_admin, require_admin, UserAuth
from app.models.db.llm_wiki_entry import LlmWikiEntry
from typing import Optional

router = APIRouter()


class WikiReviewRequest(BaseModel):
    reviewed: bool
    review_notes: Optional[str] = None


@router.get("/wiki/entries")
async def list_wiki_entries(
    topic_tag: Optional[str] = Query(None),
    reviewed: Optional[bool] = Query(True),
    limit: int = Query(20, le=100),
    offset: int = Query(0),
    db: AsyncSession = Depends(get_db),
    user: Optional[UserAuth] = Depends(get_current_user),
):
    """List wiki entries. Defaults to reviewed=True for patient-facing view."""
    if reviewed is not True and not is_admin(user):
        raise HTTPException(status_code=403 if user else 401, detail="Admin access required")
    query = select(LlmWikiEntry)
    if reviewed is not None:
        query = query.where(LlmWikiEntry.reviewed == reviewed)
    if topic_tag:
        query = query.where(LlmWikiEntry.topic_tags.any(topic_tag))
    query = query.order_by(LlmWikiEntry.created_at.desc()).offset(offset).limit(limit)

    result = await db.execute(query)
    entries = result.scalars().all()

    return {
        "entries": [
            {
                "entry_id": str(e.id),
                "title": e.title,
                "content": e.content,
                "topic_tags": e.topic_tags or [],
                "confidence_score": e.confidence_score,
                "reviewed": e.reviewed,
                "created_at": e.created_at.isoformat() if e.created_at else None,
            }
            for e in entries
        ]
    }


@router.get("/wiki/entries/{entry_id}")
async def get_wiki_entry(
    entry_id: str,
    db: AsyncSession = Depends(get_db),
    user: Optional[UserAuth] = Depends(get_current_user),
):
    result = await db.execute(
        select(LlmWikiEntry).where(LlmWikiEntry.id == entry_id)
    )
    entry = result.scalar_one_or_none()
    # An unreviewed entry looks missing, so its existence is not revealed
    if not entry or not (entry.reviewed or is_admin(user)):
        raise HTTPException(status_code=404, detail="Wiki entry not found")

    return {
        "entry_id": str(entry.id),
        "title": entry.title,
        "content": entry.content,
        "topic_tags": entry.topic_tags or [],
        "source_chunk_ids": entry.source_chunk_ids or [],
        "confidence_score": entry.confidence_score,
        "reviewed": entry.reviewed,
        "review_notes": entry.review_notes,
        "version": entry.version,
        "created_at": entry.created_at.isoformat() if entry.created_at else None,
    }


@router.patch("/wiki/entries/{entry_id}")
async def review_wiki_entry(
    entry_id: str,
    body: WikiReviewRequest,
    db: AsyncSession = Depends(get_db),
    user: UserAuth = Depends(require_admin),
):
    """Mark a wiki entry as reviewed (admin action)."""
    result = await db.execute(
        select(LlmWikiEntry).where(LlmWikiEntry.id == entry_id)
    )
    entry = result.scalar_one_or_none()
    if not entry:
        raise HTTPException(status_code=404, detail="Wiki entry not found")

    await db.execute(
        update(LlmWikiEntry)
        .where(LlmWikiEntry.id == entry_id)
        .values(reviewed=body.reviewed, review_notes=body.review_notes)
    )
    await db.commit()
    return {"entry_id": entry_id, "reviewed": body.reviewed}
