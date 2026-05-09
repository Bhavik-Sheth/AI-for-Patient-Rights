"""
NIM Embedder: calls nvidia/nv-embedqa-e5-v5 via OpenAI-compatible API.
Batches 32 texts per call. Handles rate limiting with exponential backoff.
"""
import asyncio
import logging
from openai import AsyncOpenAI
from app.config import settings

logger = logging.getLogger(__name__)

BATCH_SIZE = 32


class Embedder:
    def __init__(self):
        self._client = None

    @property
    def client(self) -> AsyncOpenAI:
        if self._client is None:
            self._client = AsyncOpenAI(
                base_url=settings.NIM_BASE_URL,
                api_key=settings.NVIDIA_NIM_API_KEY or "dummy",
            )
        return self._client

    async def embed_batch(self, texts: list[str]) -> list[list[float]]:
        """Embed a batch of texts. Returns list of 1024-dim vectors."""
        all_embeddings: list[list[float]] = []
        for i in range(0, len(texts), BATCH_SIZE):
            batch = texts[i: i + BATCH_SIZE]
            embeddings = await self._embed_with_retry(batch)
            all_embeddings.extend(embeddings)
        return all_embeddings

    async def embed_single(self, text: str) -> list[float]:
        """Convenience method to embed a single string."""
        results = await self.embed_batch([text])
        return results[0]

    async def _embed_with_retry(self, texts: list[str], attempts: int = 3) -> list[list[float]]:
        for attempt in range(attempts):
            try:
                response = await self.client.embeddings.create(
                    model=settings.NVIDIA_NIM_EMBEDDING_MODEL,
                    input=texts,
                )
                return [item.embedding for item in sorted(response.data, key=lambda x: x.index)]
            except Exception as e:
                if attempt == attempts - 1:
                    logger.error(f"Embedding failed after {attempts} attempts: {e}")
                    # Return zero vectors as fallback so ingestion doesn't crash
                    return [[0.0] * 1024 for _ in texts]
                wait = 2 ** attempt
                logger.warning(f"Embedding attempt {attempt + 1} failed ({e}), retrying in {wait}s")
                await asyncio.sleep(wait)
        return [[0.0] * 1024 for _ in texts]


embedder = Embedder()
