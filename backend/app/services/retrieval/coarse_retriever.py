"""
Coarse retriever: queries L2 (section summary) nodes in Qdrant to shortlist candidate section IDs.
All subsequent fine-grained retrieval is filtered to children of these shortlisted sections.
"""
import logging
import uuid
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, text
from qdrant_client import AsyncQdrantClient
from qdrant_client.models import Filter, FieldCondition, MatchValue
from app.config import settings
from app.models.db.chunk import Chunk

logger = logging.getLogger(__name__)


class CoarseRetriever:
    def __init__(self):
        self._qdrant: AsyncQdrantClient | None = None

    @property
    def qdrant(self) -> AsyncQdrantClient:
        if self._qdrant is None:
            self._qdrant = AsyncQdrantClient(
                host=settings.QDRANT_HOST,
                port=settings.QDRANT_PORT,
            )
        return self._qdrant

    async def shortlist(
        self,
        query_embedding: list[float],
        db: AsyncSession,
        state_code: str | None = None,
    ) -> set[str]:
        """
        Returns a set of L3 chunk_id strings that are children of the top-K L2 sections.
        Falls back to empty set (no filter) if Qdrant unavailable or returns 0 results.
        """
        try:
            filter_conditions = [
                FieldCondition(key="chunk_level", match=MatchValue(value=2))
            ]
            if state_code:
                filter_conditions.append(
                    FieldCondition(key="state_code", match=MatchValue(value=state_code))
                )

            results = await self.qdrant.search(
                collection_name=settings.QDRANT_COLLECTION,
                query_vector=query_embedding,
                query_filter=Filter(must=filter_conditions),
                limit=settings.COARSE_TOP_K,
                with_payload=True,
            )

            if not results:
                return set()

            # Collect L2 chunk_ids from results
            l2_ids = [r.payload.get("chunk_id") for r in results if r.payload.get("chunk_id")]
            if not l2_ids:
                return set()

            # Fetch all L3 children of these L2 nodes from PG
            l2_uuids = [uuid.UUID(cid) for cid in l2_ids if cid]
            result = await db.execute(
                select(Chunk.chunk_id).where(
                    Chunk.parent_chunk_id.in_(l2_uuids),
                    Chunk.chunk_level == 3,
                )
            )
            child_ids = {str(row[0]) for row in result.fetchall()}
            logger.info(f"Coarse retrieval: {len(l2_ids)} L2 nodes → {len(child_ids)} candidate L3 chunks")
            return child_ids

        except Exception as e:
            logger.warning(f"Coarse retrieval failed (no filter applied): {e}")
            return set()


coarse_retriever = CoarseRetriever()
