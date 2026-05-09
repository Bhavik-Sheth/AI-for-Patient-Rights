"""
Wiki service: writes new wiki entries from novel AI synthesis.
Anti-corruption rules: min 2 source chunks, confidence gate, reviewed=FALSE by default.
"""
import uuid
import logging
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.dialects.postgresql import insert as pg_insert
from app.models.db.llm_wiki_entry import LlmWikiEntry
from app.services.ingestion.embedder import embedder

logger = logging.getLogger(__name__)

MIN_SOURCE_CHUNKS = 2
MIN_CONFIDENCE_TO_WRITE = 0.5


class WikiService:
    async def maybe_write(
        self,
        db: AsyncSession,
        title: str,
        content: str,
        source_chunk_ids: list[str],
        confidence: float,
        topic_tags: list[str] | None = None,
    ) -> str | None:
        """
        Write a wiki entry if conditions are met.
        Returns the entry ID if written, None otherwise.
        """
        if len(source_chunk_ids) < MIN_SOURCE_CHUNKS:
            logger.debug("Wiki write skipped: fewer than 2 source chunks")
            return None
        if confidence < MIN_CONFIDENCE_TO_WRITE:
            logger.debug(f"Wiki write skipped: confidence {confidence:.2f} below threshold")
            return None

        try:
            # Embed the content
            embedding = await embedder.embed_single(content)

            entry_id = str(uuid.uuid4())
            stmt = pg_insert(LlmWikiEntry.__table__).values(
                id=entry_id,
                title=title,
                content=content,
                topic_tags=topic_tags or [],
                source_chunk_ids=source_chunk_ids,
                confidence_score=confidence,
                reviewed=False,  # Always requires human review before serving
                review_notes=None,
                embedding=embedding,
                version="1",
            ).on_conflict_do_nothing()
            await db.execute(stmt)
            await db.commit()
            logger.info(f"Wiki entry created: {entry_id} (reviewed=False, conf={confidence:.2f})")
            return entry_id
        except Exception as e:
            logger.error(f"Wiki write failed: {e}")
            return None


wiki_service = WikiService()
