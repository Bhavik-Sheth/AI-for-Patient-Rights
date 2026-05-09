"""
CRAG (Corrective RAG): batch-scores retrieved chunks using Groq Llama 8B.
ACCEPT (>0.7) → use directly
UNCERTAIN (0.4-0.7) → trigger Firecrawl web fallback
REJECT (<0.4) → discard

If total accepted < 2, sets wiki_fallback_mode = True.
"""
import json
import logging
from dataclasses import dataclass, field
import groq
from app.config import settings
from app.services.retrieval.triple_path import ScoredChunk

logger = logging.getLogger(__name__)

CRAG_BATCH_PROMPT = """For each passage below, score its relevance to the query on a scale 0.0 to 1.0.
Respond ONLY as a JSON array: [{{"index": 0, "score": 0.85}}, ...]
No preamble. Score all passages.

Query: {query}

Passages:
{passages}
"""


@dataclass
class CRAGResult:
    accepted: list[ScoredChunk] = field(default_factory=list)
    wiki_fallback_mode: bool = False
    mean_confidence: float = 0.0


class CRAG:
    def __init__(self):
        self._client = None

    @property
    def client(self):
        if self._client is None:
            self._client = groq.AsyncGroq(api_key=settings.GROQ_API_KEY or "dummy")
        return self._client

    async def score(self, query: str, candidates: list[ScoredChunk]) -> CRAGResult:
        """Score candidates and filter by ACCEPT/UNCERTAIN/REJECT thresholds."""
        if not candidates:
            return CRAGResult(wiki_fallback_mode=True)

        passages_text = "\n\n".join(
            f"[{i}] {c.chunk_text[:800]}" for i, c in enumerate(candidates)
        )
        prompt = CRAG_BATCH_PROMPT.format(query=query, passages=passages_text)

        try:
            response = await self.client.chat.completions.create(
                model=settings.GROQ_MODEL,
                messages=[{"role": "user", "content": prompt}],
                max_tokens=300,
                temperature=0.0,
            )
            raw = response.choices[0].message.content.strip()
            # Strip markdown code fences if present
            if raw.startswith("```"):
                raw = raw.split("```")[1].lstrip("json").strip()
            scores_data = json.loads(raw)
        except Exception as e:
            logger.warning(f"CRAG scoring failed ({e}), accepting all candidates")
            return CRAGResult(
                accepted=candidates,
                mean_confidence=0.5,
                wiki_fallback_mode=len(candidates) < 2,
            )

        accepted = []
        uncertain_indices = []
        scores = []

        for item in scores_data:
            idx = item.get("index", 0)
            score = float(item.get("score", 0.0))
            scores.append(score)
            if idx >= len(candidates):
                continue
            chunk = candidates[idx]
            if score >= settings.CRAG_ACCEPT_THRESHOLD:
                chunk.score = score
                accepted.append(chunk)
            elif score >= settings.CRAG_UNCERTAIN_THRESHOLD:
                uncertain_indices.append(idx)
            # REJECT: discard

        # Attempt Firecrawl fallback for UNCERTAIN chunks
        if uncertain_indices:
            web_chunks = await self._firecrawl_fallback(query)
            accepted.extend(web_chunks)

        mean_conf = sum(scores) / len(scores) if scores else 0.0
        wiki_fallback = len(accepted) < 2

        logger.info(
            f"CRAG: {len(accepted)} accepted, {len(uncertain_indices)} uncertain, "
            f"wiki_fallback={wiki_fallback}, mean_conf={mean_conf:.2f}"
        )
        return CRAGResult(
            accepted=accepted,
            wiki_fallback_mode=wiki_fallback,
            mean_confidence=mean_conf,
        )

    async def _firecrawl_fallback(self, query: str) -> list[ScoredChunk]:
        """Scrape whitelisted sources via Firecrawl for UNCERTAIN queries."""
        if not settings.FIRECRAWL_API_KEY:
            return []
        try:
            from firecrawl import FirecrawlApp
            app = FirecrawlApp(api_key=settings.FIRECRAWL_API_KEY)
            whitelist = [w.strip() for w in settings.FIRECRAWL_WHITELIST.split(",")]
            results = []
            # Search top 2 whitelisted domains
            for domain in whitelist[:2]:
                try:
                    search_result = app.search(
                        query=f"{query} site:{domain}",
                        params={"limit": 1},
                    )
                    data = search_result.get("data", [])
                    if data:
                        content = data[0].get("content", data[0].get("markdown", ""))
                        if content:
                            results.append(
                                ScoredChunk(
                                    chunk_id=f"web_{hash(content) & 0xFFFFFFFF}",
                                    chunk_text=content[:1500],
                                    score=0.6,
                                    source_law="web_fallback",
                                    document_type="web_scraped",
                                )
                            )
                except Exception as inner_e:
                    logger.debug(f"Firecrawl search on {domain} failed: {inner_e}")
            return results
        except Exception as e:
            logger.warning(f"Firecrawl fallback failed: {e}")
            return []


crag = CRAG()
