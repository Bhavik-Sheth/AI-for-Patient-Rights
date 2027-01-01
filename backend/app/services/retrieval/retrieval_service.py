"""
Full retrieval pipeline orchestrator (Phase 5).
Replaces the Phase 1 stub. Called from query_pipeline.py.

Flow:
  router → triple-path → CRAG → wiki retrieval
"""
import logging
from collections.abc import Sequence
from dataclasses import dataclass, field
from sqlalchemy.ext.asyncio import AsyncSession
from app.services.ingestion.embedder import EmbeddingError, embedder
from app.services.retrieval.router import query_router, RouterOutput
from app.services.retrieval.triple_path import (
    sparse_retriever, dense_retriever, merge_paths, ScoredChunk
)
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
        hospital_type: str | None = None,
        allow_web: bool = True,
        citable_only: bool = False,
    ) -> RetrievalResult:
        """Full Phase 5 retrieval pipeline.

        Without allow_web, only stored passages are returned; with citable_only, only those a claim may cite.
        """
        try:
            # Step 1: Router classification
            router_output = await query_router.classify(query, state_code, names=names)

            # Step 2: Embed query. Without a vector only the full-text path can run
            try:
                query_embedding = await embedder.embed_query(query, names=names)
            except EmbeddingError as e:
                logger.warning(f"No query embedding, searching by full text only: {e}")
                query_embedding = None

            # Step 3: Triple-path retrieval, one after another: a session runs one query at a time
            path1 = await self._in_savepoint(db, sparse_retriever.retrieve(
                query, db, state_code, top_k=10, hospital_type=hospital_type,
                citable_only=citable_only,
            ))
            path2 = path3 = None
            if query_embedding:
                path2 = await self._in_savepoint(db, dense_retriever.retrieve_dense(
                    query_embedding, db, state_code, top_k=settings.RETRIEVAL_TOP_K,
                    hospital_type=hospital_type, citable_only=citable_only,
                ))
                path3 = await self._in_savepoint(db, dense_retriever.retrieve_metadata_filtered(
                    query_embedding, db, state_code,
                    topic_tags=router_output.topic_tags,
                    top_k=settings.RETRIEVAL_TOP_K // 2,
                    hospital_type=hospital_type, citable_only=citable_only,
                ))

            merged = merge_paths(path1 or [], path2 or [], path3 or [])

            # Step 4: Keep the best
            top = merged[:settings.CONTEXT_TOP_N]

            # Step 5: CRAG scoring
            crag_result = await crag.score(query, top, names=names, allow_web=allow_web)

            # Step 6: Wiki retrieval
            wiki_entries = []
            if query_embedding:
                wiki_entries = await self._in_savepoint(db, wiki_retriever.retrieve(
                    query_embedding, db, wiki_fallback_mode=crag_result.wiki_fallback_mode
                )) or []

            return RetrievalResult(
                chunks=crag_result.accepted,
                wiki_entries=wiki_entries,
                router_output=router_output,
                mean_confidence=crag_result.mean_confidence,
            )

        except Exception as e:
            # Type only: the message can repeat a model's reply
            logger.error(f"Full retrieval pipeline failed: {type(e).__name__}")
            return RetrievalResult()

    @staticmethod
    async def _in_savepoint(db: AsyncSession, step):
        """Run a search step. One that fails is undone, so the steps after it still work."""
        try:
            async with db.begin_nested():
                return await step
        except Exception as e:
            # Type only: a database error message includes the query's text
            logger.warning(f"Search step failed: {type(e).__name__}")
            return None


retrieval_service = RetrievalService()
