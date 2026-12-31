"""
Coarse retriever: ranks L2 (section summary) nodes by vector distance to shortlist candidate sections.
All subsequent fine-grained retrieval is filtered to children of these shortlisted sections.
"""
import logging
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.config import settings
from app.models.db.chunk import Chunk

logger = logging.getLogger(__name__)


class CoarseRetriever:
    async def shortlist(
        self,
        query_embedding: list[float],
        db: AsyncSession,
        state_code: str | None = None,
    ) -> set[str]:
        """
        Returns a set of L3 chunk_id strings that are children of the top-K L2 sections.
        An empty set means no filter.
        """
        sections = select(Chunk.chunk_id).where(Chunk.chunk_level == 2)
        if state_code:
            sections = sections.where(Chunk.state_code.in_([state_code, "ALL"]))
        sections = sections.order_by(
            Chunk.embedding.cosine_distance(query_embedding)
        ).limit(settings.COARSE_TOP_K)

        l2_ids = (await db.execute(sections)).scalars().all()
        if not l2_ids:
            return set()

        result = await db.execute(
            select(Chunk.chunk_id).where(
                Chunk.parent_chunk_id.in_(l2_ids),
                Chunk.chunk_level == 3,
            )
        )
        child_ids = {str(chunk_id) for chunk_id in result.scalars()}
        logger.info(f"Coarse retrieval: {len(l2_ids)} L2 nodes → {len(child_ids)} candidate L3 chunks")
        return child_ids


coarse_retriever = CoarseRetriever()
