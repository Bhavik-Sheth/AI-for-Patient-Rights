"""
Triple-path retriever implementing:
  Path 1 — PG tsvector BM25 sparse search
  Path 2 — pgvector dense search
  Path 3 — pgvector metadata-filtered dense search
Results are merged and deduplicated by chunk_id.
Errors are raised: the caller runs each path in a savepoint and skips a failed one.
"""
import uuid
from dataclasses import dataclass, field
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, text
from app.models.db.chunk import Chunk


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


class DenseRetriever:
    async def _search(
        self,
        query_embedding: list[float],
        db: AsyncSession,
        candidate_ids: set[str],
        state_code: str | None,
        top_k: int,
        *filters,
    ) -> list[ScoredChunk]:
        distance = Chunk.embedding.cosine_distance(query_embedding)
        stmt = select(Chunk, (1 - distance).label("score")).where(Chunk.chunk_level == 3, *filters)
        if state_code:
            stmt = stmt.where(Chunk.state_code.in_([state_code, "ALL"]))
        if candidate_ids:
            stmt = stmt.where(Chunk.chunk_id.in_([uuid.UUID(cid) for cid in candidate_ids]))

        result = await db.execute(stmt.order_by(distance).limit(top_k))
        return [
            ScoredChunk(
                chunk_id=str(chunk.chunk_id),
                chunk_text=chunk.chunk_text,
                score=float(score),
                source_law=chunk.source_law,
                section_ref=chunk.section_ref,
                state_code=chunk.state_code,
                topic_tags=chunk.topic_tags or [],
                authority=chunk.authority,
                document_type=chunk.document_type,
            )
            for chunk, score in result
        ]

    async def retrieve_dense(
        self,
        query_embedding: list[float],
        db: AsyncSession,
        candidate_ids: set[str],
        state_code: str | None,
        top_k: int,
    ) -> list[ScoredChunk]:
        return await self._search(query_embedding, db, candidate_ids, state_code, top_k)

    async def retrieve_metadata_filtered(
        self,
        query_embedding: list[float],
        db: AsyncSession,
        candidate_ids: set[str],
        state_code: str | None,
        topic_tags: list[str],
        top_k: int,
    ) -> list[ScoredChunk]:
        filters = [Chunk.topic_tags.overlap(topic_tags)] if topic_tags else []
        return await self._search(query_embedding, db, candidate_ids, state_code, top_k, *filters)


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
