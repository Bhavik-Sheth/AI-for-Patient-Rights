"""
Triple-path retriever implementing:
  Path 1 — PG tsvector BM25 sparse search
  Path 2 — Qdrant dense vector search
  Path 3 — Qdrant metadata-filtered dense search
Results are merged and deduplicated by chunk_id.
"""
import asyncio
import logging
import uuid
from dataclasses import dataclass, field
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, text
from qdrant_client import AsyncQdrantClient
from qdrant_client.models import Filter, FieldCondition, MatchValue, MatchAny
from app.config import settings
from app.models.db.chunk import Chunk

logger = logging.getLogger(__name__)


@dataclass
class ScoredChunk:
    chunk_id: str
    chunk_text: str
    score: float
    source_law: str | None = None
    section_ref: str | None = None
    state_code: str | None = None
    topic_tags: list[str] = field(default_factory=list)
    authority: str | None = None
    document_type: str | None = None


class SparseRetriever:
    async def retrieve(
        self,
        query: str,
        db: AsyncSession,
        candidate_ids: set[str],
        state_code: str | None,
        top_k: int = 10,
    ) -> list[ScoredChunk]:
        try:
            # Build WHERE clause
            state_filter = ""
            params: dict = {"query": query, "top_k": top_k}
            if state_code:
                state_filter = "AND (state_code = :state OR state_code = 'ALL')"
                params["state"] = state_code

            candidate_filter = ""
            if candidate_ids:
                candidate_uuids = [uuid.UUID(cid) for cid in candidate_ids]
                params["candidates"] = candidate_uuids
                candidate_filter = "AND chunk_id = ANY(:candidates)"

            sql = text(f"""
                SELECT chunk_id, chunk_text, 
                       ts_rank_cd(chunk_text_ts, plainto_tsquery('english', :query)) AS score,
                       source_law, section_ref, state_code, topic_tags, authority, document_type
                FROM chunks
                WHERE chunk_text_ts @@ plainto_tsquery('english', :query)
                  AND chunk_level = 3
                  {state_filter}
                  {candidate_filter}
                ORDER BY score DESC
                LIMIT :top_k
            """)
            result = await db.execute(sql, params)
            rows = result.fetchall()
            return [
                ScoredChunk(
                    chunk_id=str(row[0]),
                    chunk_text=row[1],
                    score=float(row[2]),
                    source_law=row[3],
                    section_ref=row[4],
                    state_code=row[5],
                    topic_tags=row[6] or [],
                    authority=row[7],
                    document_type=row[8],
                )
                for row in rows
            ]
        except Exception as e:
            logger.warning(f"Sparse retrieval failed: {e}")
            return []


class DenseRetriever:
    def __init__(self):
        self._qdrant: AsyncQdrantClient | None = None

    @property
    def qdrant(self) -> AsyncQdrantClient:
        if self._qdrant is None:
            self._qdrant = AsyncQdrantClient(host=settings.QDRANT_HOST, port=settings.QDRANT_PORT)
        return self._qdrant

    async def _qdrant_search(
        self,
        query_embedding: list[float],
        filter_: Filter | None,
        top_k: int,
    ) -> list[ScoredChunk]:
        try:
            results = await self.qdrant.search(
                collection_name=settings.QDRANT_COLLECTION,
                query_vector=query_embedding,
                query_filter=filter_,
                limit=top_k,
                with_payload=True,
            )
            return [
                ScoredChunk(
                    chunk_id=r.payload.get("chunk_id", ""),
                    chunk_text="",  # fetched from PG if needed
                    score=r.score,
                    source_law=r.payload.get("source_law"),
                    section_ref=r.payload.get("section_ref"),
                    state_code=r.payload.get("state_code"),
                    topic_tags=r.payload.get("topic_tags") or [],
                    authority=r.payload.get("authority"),
                    document_type=r.payload.get("document_type"),
                )
                for r in results
                if r.payload.get("chunk_id")
            ]
        except Exception as e:
            logger.warning(f"Dense Qdrant search failed: {e}")
            return []

    async def retrieve_dense(
        self,
        query_embedding: list[float],
        candidate_ids: set[str],
        state_code: str | None,
        top_k: int,
    ) -> list[ScoredChunk]:
        must = [FieldCondition(key="chunk_level", match=MatchValue(value=3))]
        if state_code:
            must.append(FieldCondition(key="state_code", match=MatchAny(any=[state_code, "ALL"])))
        if candidate_ids:
            must.append(FieldCondition(key="chunk_id", match=MatchAny(any=list(candidate_ids))))
        return await self._qdrant_search(query_embedding, Filter(must=must), top_k)

    async def retrieve_metadata_filtered(
        self,
        query_embedding: list[float],
        candidate_ids: set[str],
        state_code: str | None,
        topic_tags: list[str],
        top_k: int,
    ) -> list[ScoredChunk]:
        must = [FieldCondition(key="chunk_level", match=MatchValue(value=3))]
        if topic_tags:
            must.append(FieldCondition(key="topic_tags", match=MatchAny(any=topic_tags)))
        if state_code:
            must.append(FieldCondition(key="state_code", match=MatchAny(any=[state_code, "ALL"])))
        if candidate_ids:
            must.append(FieldCondition(key="chunk_id", match=MatchAny(any=list(candidate_ids))))
        return await self._qdrant_search(query_embedding, Filter(must=must), top_k)


def merge_paths(*path_results: list[ScoredChunk]) -> list[ScoredChunk]:
    """Union by chunk_id, score = max across paths. Chunks in multiple paths ranked higher."""
    merged: dict[str, ScoredChunk] = {}
    path_counts: dict[str, int] = {}
    for path in path_results:
        for chunk in path:
            if chunk.chunk_id in merged:
                merged[chunk.chunk_id].score = max(merged[chunk.chunk_id].score, chunk.score)
                path_counts[chunk.chunk_id] += 1
            else:
                merged[chunk.chunk_id] = chunk
                path_counts[chunk.chunk_id] = 1

    # Boost score for chunks appearing in multiple paths
    for cid, count in path_counts.items():
        if count > 1:
            merged[cid].score *= (1 + 0.1 * (count - 1))

    return sorted(merged.values(), key=lambda c: c.score, reverse=True)


sparse_retriever = SparseRetriever()
dense_retriever = DenseRetriever()
