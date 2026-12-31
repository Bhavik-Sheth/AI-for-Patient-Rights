"""
Indexer: writes chunk text, metadata and vectors to PostgreSQL (pgvector).
Idempotent: ON CONFLICT DO UPDATE.
"""
import uuid
from datetime import datetime, timezone
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.dialects.postgresql import insert as pg_insert
from app.config import settings
from app.models.db.chunk import Chunk


def _as_date(value: str | None) -> datetime | None:
    """A "YYYY-MM-DD" from the chat model; anything else is left empty."""
    try:
        return datetime.fromisoformat(value).replace(tzinfo=timezone.utc)
    except (TypeError, ValueError):
        return None


class Indexer:
    async def index_chunks(
        self,
        db: AsyncSession,
        chunks_with_meta: list[dict],
        source_doc_id: str | None,
    ) -> list[str]:
        """
        Index a list of chunks.

        Each item in chunks_with_meta must have:
          - chunk_id (str UUID)
          - chunk_text (str)
          - chunk_level (int)
          - parent_chunk_id (str UUID | None)
          - embedding (list[float])
          - metadata (dict from metadata_extractor)
          - heading (str, optional)

        Returns list of indexed chunk_ids.
        """
        pg_rows = []

        for c in chunks_with_meta:
            chunk_uuid = uuid.UUID(c["chunk_id"])
            meta = c.get("metadata", {})

            pg_rows.append({
                "chunk_id": chunk_uuid,
                "source_doc_id": uuid.UUID(source_doc_id) if source_doc_id else None,
                "chunk_level": c["chunk_level"],
                "parent_chunk_id": uuid.UUID(c["parent_chunk_id"]) if c.get("parent_chunk_id") else None,
                "chunk_text": c["chunk_text"],
                "heading": c.get("heading") or None,
                "source_law": meta.get("source_law"),
                "section_ref": meta.get("section_ref"),
                "state_code": meta.get("state_code"),
                "topic_tags": meta.get("topic_tags") or [],
                "authority": meta.get("authority"),
                "enforcement_level": meta.get("enforcement_level"),
                "document_type": meta.get("document_type"),
                "effective_date": _as_date(meta.get("effective_date")),
                "embedding_model": settings.SARVAM_EMBEDDING_MODEL,
                "embedding": c["embedding"],
            })

        if pg_rows:
            stmt = pg_insert(Chunk.__table__).values(pg_rows)
            stmt = stmt.on_conflict_do_update(
                index_elements=["chunk_id"],
                set_={
                    "chunk_text": stmt.excluded.chunk_text,
                    "embedding_model": stmt.excluded.embedding_model,
                    "embedding": stmt.excluded.embedding,
                },
            )
            await db.execute(stmt)
            await db.commit()

        return [c["chunk_id"] for c in chunks_with_meta]


indexer = Indexer()
