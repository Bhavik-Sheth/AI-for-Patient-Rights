"""
Embedder: calls Sarvam's EmbeddingGemma 2 via the OpenAI-compatible API.
Batches 32 texts per call. Retries with exponential backoff, then raises.
"""
import asyncio
import logging
from collections.abc import Sequence
from openai import AsyncOpenAI
from app.config import settings
from app.services.redaction import redact, request_names

logger = logging.getLogger(__name__)

EMBEDDING_DIM = 768
BATCH_SIZE = 32
ATTEMPTS = 3
REQUEST_TIMEOUT = 20  # seconds for one request
QUERY_TIMEOUT = 8  # seconds for a search query, retries included; search then uses full text only

# EmbeddingGemma expects a task prefix on every input
QUERY_PREFIX = "task: search result | query: "
DOCUMENT_PREFIX = "title: none | text: "


class EmbeddingError(Exception):
    """The embeddings service gave no usable vectors."""


class Embedder:
    def __init__(self):
        self.client = AsyncOpenAI(
            base_url=settings.SARVAM_BASE_URL,
            api_key=settings.SARVAM_API_KEY or "dummy_key_to_bypass_init",
            timeout=30,
            max_retries=0,  # retried below
            timeout=REQUEST_TIMEOUT,
        )

    async def embed_query(self, text: str, names: Sequence[str] = ()) -> list[float]:
        """Embed a search query, with personal details and the given names redacted."""
        (text,), _ = redact([text], [*names, *request_names.get()])
        try:
            return (await asyncio.wait_for(self._embed_with_retry([QUERY_PREFIX + text]), QUERY_TIMEOUT))[0]
        except asyncio.TimeoutError:
            raise EmbeddingError(f"Embedding call took over {QUERY_TIMEOUT}s") from None

    async def embed_documents(self, texts: list[str], *, masked: bool = False) -> list[list[float]]:
        """Embed texts to be searched, redacting personal details unless the caller has masked them."""
        if not masked:
            texts, _ = redact(texts)
        inputs = [DOCUMENT_PREFIX + text for text in texts]
        embeddings: list[list[float]] = []
        for i in range(0, len(inputs), BATCH_SIZE):
            embeddings.extend(await self._embed_with_retry(inputs[i: i + BATCH_SIZE]))
        return embeddings

    async def _embed_with_retry(self, texts: list[str]) -> list[list[float]]:
        for attempt in range(ATTEMPTS):
            try:
                response = await self.client.embeddings.create(
                    model=settings.SARVAM_EMBEDDING_MODEL,
                    input=texts,
                )
                break
            except Exception as e:
                # Type and status only: a provider's error body can echo the request text
                error = f"{type(e).__name__} (status {getattr(e, 'status_code', None)})"
                if attempt == ATTEMPTS - 1:
                    logger.error(f"Embedding failed after {ATTEMPTS} attempts: {error}")
                    # from None: a logged traceback would print the provider's error too
                    raise EmbeddingError("Embedding call failed") from None
                wait = 2 ** attempt
                logger.warning(f"Embedding attempt {attempt + 1} failed: {error}, retrying in {wait}s")
                await asyncio.sleep(wait)

        vectors = [item.embedding for item in sorted(response.data, key=lambda x: x.index)]
        if len(vectors) != len(texts) or any(len(v) != EMBEDDING_DIM for v in vectors):
            raise EmbeddingError(f"Expected {len(texts)} vectors of {EMBEDDING_DIM} numbers")
        return vectors


embedder = Embedder()
