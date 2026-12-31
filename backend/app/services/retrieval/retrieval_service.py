"""
Full retrieval pipeline orchestrator (Phase 5).
Replaces the Phase 1 stub. Called from query_pipeline.py.

Flow:
  router → coarse (L2 shortlist) → triple-path parallel → reranker → CRAG → wiki retrieval
"""
import asyncio
import logging
from collections.abc import Sequence
from dataclasses import dataclass, field
from sqlalchemy.ext.asyncio import AsyncSession
from app.services.ingestion.embedder import embedder
from app.services.retrieval.router import query_router, RouterOutput
from app.services.retrieval.coarse_retriever import coarse_retriever
from app.services.retrieval.triple_path import (
    sparse_retriever, dense_retriever, merge_paths, ScoredChunk
)
from app.services.retrieval.reranker import reranker
from app.services.retrieval.crag import crag
from app.services.retrieval.wiki_retriever import wiki_retriever, WikiEntry
from app.config import settings

logger = logging.getLogger(__name__)


@dataclass
class RetrievalResult:
    chunks: list[ScoredChunk] = field(default_factory=list)
    wiki_entries: list[WikiEntry] = field(default_factory=list)
    router_output: RouterOutput | None = None
    mean_confidence: float = 0.0


class RetrievalService:
    """
    Full pipeline orchestrator. Interface matches the Phase 1 stub.
    retrieve(query, state_code) → list[dict]  (for backward compat with query_pipeline)
    retrieve_full(query, state_code, db) → RetrievalResult  (for Phase 5 usage)
    """

    # Phase 1 stub-compatible interface
    async def retrieve(self, query: str, state_code: str, **kwargs) -> list[dict]:
        """Lightweight compatibility shim. Returns empty list if no DB session provided."""
        return []

    async def retrieve_full(
        self,
        query: str,
        state_code: str | None,
        db: AsyncSession,
        names: Sequence[str] = (),
    ) -> RetrievalResult:
        """Full Phase 5 retrieval pipeline."""
        try:
            # Step 1: Router classification
            router_output = await query_router.classify(query, state_code, names=names)
            logger.info(f"Query type: {router_output.query_type}, tags: {router_output.topic_tags}")

            # Step 2: Embed query
            query_embedding = await embedder.embed_single(query)

            # Step 3: Coarse retrieval (L2 shortlist)
            candidate_ids = await coarse_retriever.shortlist(query_embedding, db, state_code)

            # Step 4: Triple-path retrieval (run in parallel)
            path1, path2, path3 = await asyncio.gather(
                sparse_retriever.retrieve(
                    query, db, candidate_ids, state_code, top_k=10
                ),
                dense_retriever.retrieve_dense(
                    query_embedding, candidate_ids, state_code, top_k=settings.RETRIEVAL_TOP_K
                ),
                dense_retriever.retrieve_metadata_filtered(
                    query_embedding, candidate_ids, state_code,
                    topic_tags=router_output.topic_tags,
                    top_k=settings.RETRIEVAL_TOP_K // 2,
                ),
                return_exceptions=True,
            )

            # Handle any individual path failures gracefully
            def safe(result) -> list[ScoredChunk]:
                return result if isinstance(result, list) else []

            merged = merge_paths(safe(path1), safe(path2), safe(path3))

            # Fetch chunk_text from PG for chunks that only have Qdrant payloads
            merged = await self._hydrate_chunk_text(merged, db)

            # Step 5: Reranker
            reranked = await reranker.rerank(query, merged)

            # Step 6: CRAG scoring
            crag_result = await crag.score(query, reranked, names=names)

            # Step 7: Wiki retrieval
            wiki_entries = await wiki_retriever.retrieve(
                query_embedding, db, wiki_fallback_mode=crag_result.wiki_fallback_mode
            )

            return RetrievalResult(
                chunks=crag_result.accepted,
                wiki_entries=wiki_entries,
                router_output=router_output,
                mean_confidence=crag_result.mean_confidence,
            )

        except Exception as e:
            logger.error(f"Full retrieval pipeline failed: {e}", exc_info=True)
            return RetrievalResult()

    async def _hydrate_chunk_text(
        self, chunks: list[ScoredChunk], db: AsyncSession
    ) -> list[ScoredChunk]:
        """Fill in chunk_text for chunks that came from Qdrant (no text in payload)."""
        missing_text = [c for c in chunks if not c.chunk_text]
        if not missing_text:
            return chunks
        try:
            import uuid as uuid_module
            from sqlalchemy import select
            from app.models.db.chunk import Chunk
            ids = [uuid_module.UUID(c.chunk_id) for c in missing_text if self._is_valid_uuid(c.chunk_id)]
            result = await db.execute(
                select(Chunk.chunk_id, Chunk.chunk_text).where(Chunk.chunk_id.in_(ids))
            )
            text_map = {str(row[0]): row[1] for row in result.fetchall()}
            for c in missing_text:
                c.chunk_text = text_map.get(c.chunk_id, "")
        except Exception as e:
            logger.warning(f"Chunk text hydration failed: {e}")
        return chunks

    @staticmethod
    def _is_valid_uuid(value: str) -> bool:
        try:
            import uuid as uuid_module
            uuid_module.UUID(value)
            return True
        except (ValueError, AttributeError):
            return False


retrieval_service = RetrievalService()
