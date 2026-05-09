"""
NIM Reranker: calls nvidia/rerank-qa-mistral-4b to rerank retrieval candidates.
Falls back to score-based ordering if NIM is unavailable.
"""
import logging
import httpx
from app.config import settings
from app.services.retrieval.triple_path import ScoredChunk

logger = logging.getLogger(__name__)

NIM_RERANK_URL = "https://integrate.api.nvidia.com/v1/ranking"


class Reranker:
    async def rerank(self, query: str, candidates: list[ScoredChunk]) -> list[ScoredChunk]:
        """
        Rerank candidates using NIM reranker. Returns top RERANK_TOP_N.
        Falls back to score-based sort if NIM fails.
        """
        if not candidates:
            return []

        top_n = min(settings.RERANK_TOP_N, len(candidates))

        try:
            passages = [{"text": c.chunk_text} for c in candidates]
            payload = {
                "model": settings.NVIDIA_NIM_RERANKER_MODEL,
                "query": {"text": query},
                "passages": passages,
                "truncate": "END",
            }
            headers = {
                "Authorization": f"Bearer {settings.NVIDIA_NIM_API_KEY}",
                "Content-Type": "application/json",
            }
            async with httpx.AsyncClient(timeout=15.0) as client:
                response = await client.post(NIM_RERANK_URL, json=payload, headers=headers)
                response.raise_for_status()
                data = response.json()

            # NIM reranker returns {"rankings": [{"index": int, "logit": float}, ...]}
            rankings = data.get("rankings", [])
            ranked = []
            for rank in sorted(rankings, key=lambda r: r.get("logit", 0), reverse=True)[:top_n]:
                idx = rank.get("index", 0)
                if idx < len(candidates):
                    c = candidates[idx]
                    c.score = rank.get("logit", c.score)
                    ranked.append(c)
            return ranked

        except Exception as e:
            logger.warning(f"NIM reranker failed ({e}), using score-based fallback")
            return sorted(candidates, key=lambda c: c.score, reverse=True)[:top_n]


reranker = Reranker()
