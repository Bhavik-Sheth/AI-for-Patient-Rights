"""
Wiki retriever: pgvector similarity search on llm_wiki_entries.
Only returns reviewed=TRUE entries with confidence >= 0.6.
"""
import logging
from dataclasses import dataclass
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, text
from app.models.db.llm_wiki_entry import LlmWikiEntry

logger = logging.getLogger(__name__)

MIN_CONFIDENCE = 0.6


@dataclass
class WikiEntry:
    entry_id: str
    title: str
    content: str
    confidence_score: float
    topic_tags: list[str]


class WikiRetriever:
    async def retrieve(
        self,
        query_embedding: list[float],
        db: AsyncSession,
        wiki_fallback_mode: bool = False,
    ) -> list[WikiEntry]:
        """
        PG pgvector similarity search. Returns top 3 (or 5 in wiki_fallback_mode).
        """
        limit = 5 if wiki_fallback_mode else 3
        try:
            embedding_str = "[" + ",".join(str(v) for v in query_embedding) + "]"
            sql = text(f"""
                SELECT id, title, content, confidence_score, topic_tags
                FROM llm_wiki_entries
                WHERE confidence_score >= :min_conf
                  AND reviewed = TRUE
                  AND embedding IS NOT NULL
                ORDER BY embedding <=> '{embedding_str}'::vector
                LIMIT :limit
            """)
            result = await db.execute(sql, {"min_conf": MIN_CONFIDENCE, "limit": limit})
            rows = result.fetchall()
            return [
                WikiEntry(
                    entry_id=str(row[0]),
                    title=row[1],
                    content=row[2] or "",
                    confidence_score=float(row[3] or 0.0),
                    topic_tags=row[4] or [],
                )
                for row in rows
            ]
        except Exception as e:
            logger.warning(f"Wiki retrieval failed: {e}")
            return []


wiki_retriever = WikiRetriever()
