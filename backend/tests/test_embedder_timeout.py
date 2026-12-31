import asyncio

import pytest

from app.services.ingestion import embedder as embedder_module
from app.services.ingestion.embedder import embedder


def test_the_client_gives_up_after_20_seconds():
    assert embedder.client.timeout == 20


async def hang(**kwargs):
    await asyncio.sleep(3600)


async def refuse(**kwargs):
    raise RuntimeError("down")


@pytest.mark.parametrize("create", [hang, refuse], ids=["hanging call", "waiting to retry"])
async def test_a_slow_query_embedding_raises_within_its_limit(monkeypatch, create):
    monkeypatch.setattr(embedder.client.embeddings, "create", create)
    monkeypatch.setattr(embedder_module, "QUERY_TIMEOUT", 0.05, raising=False)

    with pytest.raises(embedder_module.EmbeddingError):
        # The outer limit only stops this test from hanging
        await asyncio.wait_for(embedder.embed_query("made up"), 0.5)
