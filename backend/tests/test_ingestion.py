from types import SimpleNamespace

import pytest
from sqlalchemy import select, text

from app.models.db import Chunk, IngestionLog
from app.services.ingestion import embedder as embedder_module
from app.services.ingestion import orchestrator
from app.services.ingestion.embedder import embedder
from app.services.llm_service import llm_service
from app.services.ingestion.parser import ParsedDocument, ParsedSection


@pytest.fixture
def document(tmp_path, monkeypatch):
    """A made-up one-section document, with the parser and the chat model faked."""
    section = ParsedSection(heading="Discharge", text="A patient may leave before the bill is settled.")

    def parse(file_path, mime_type):
        return ParsedDocument(sections=[section])

    async def complete(messages, system_prompt="", *, json_mode=False, **kwargs):
        if json_mode:  # chunk metadata and the legal graph
            return '{"source_law": "Test Act", "state_code": "MH", "topic_tags": ["discharge_rights"]}'
        return "A summary."

    monkeypatch.setattr(orchestrator.parser, "parse", parse)
    monkeypatch.setattr(llm_service, "complete", complete)
    path = tmp_path / "law.pdf"
    path.write_bytes(b"made-up file")
    return str(path)


def embed_returning(monkeypatch, size):
    async def embed_documents(texts):
        return [[1.0] * size for _ in texts]

    monkeypatch.setattr(embedder, "embed_documents", embed_documents)


def embed_failing(monkeypatch):
    async def embed_documents(texts):
        raise embedder_module.EmbeddingError("down")

    monkeypatch.setattr(embedder, "embed_documents", embed_documents)


async def ingest(db, path):
    return await orchestrator.ingestion_orchestrator.ingest(db, path, "law.pdf", "application/pdf")


async def statuses(db):
    return (await db.execute(select(IngestionLog.status).order_by(IngestionLog.started_at))).scalars().all()


async def chunks(db):
    return (await db.execute(select(Chunk).order_by(Chunk.chunk_level))).scalars().all()


async def test_failed_ingestion_can_be_retried(db, document, monkeypatch):
    embed_failing(monkeypatch)
    await ingest(db, document)
    assert await statuses(db) == ["failed"]
    assert await chunks(db) == []

    embed_returning(monkeypatch, 768)
    await ingest(db, document)
    assert await statuses(db) == ["failed", "complete"]
    stored = await chunks(db)
    assert [c.chunk_level for c in stored] == [1, 2, 3]
    assert all(len(c.embedding) == 768 and c.embedding_model == "embeddinggemma-2" for c in stored)


async def test_retry_after_several_failures(db, document, monkeypatch):
    embed_failing(monkeypatch)
    await ingest(db, document)
    await ingest(db, document)

    embed_returning(monkeypatch, 768)
    await ingest(db, document)

    assert await statuses(db) == ["failed", "failed", "complete"]


async def test_database_error_marks_the_job_failed(db, document, monkeypatch):
    async def broken_insert(db, *args, **kwargs):
        await db.execute(text("SELECT * FROM no_such_table"))  # aborts the transaction

    embed_returning(monkeypatch, 768)
    monkeypatch.setattr(orchestrator.indexer, "index_chunks", broken_insert)

    await ingest(db, document)

    assert await statuses(db) == ["failed"]
    assert await chunks(db) == []


async def test_completed_file_is_skipped(db, document, monkeypatch):
    embed_returning(monkeypatch, 768)
    await ingest(db, document)

    await ingest(db, document)

    assert await statuses(db) == ["complete"]
    assert len(await chunks(db)) == 3


async def test_file_completed_twice_is_still_skipped(db, document, monkeypatch):
    # Two uploads at once can both finish
    file_hash = orchestrator.ingestion_orchestrator._sha256(document)
    db.add_all([IngestionLog(status="complete", file_hash=file_hash) for _ in range(2)])
    await db.commit()
    embed_returning(monkeypatch, 768)

    await ingest(db, document)

    assert await statuses(db) == ["complete", "complete"]


async def test_failure_after_indexing_leaves_no_chunks(db, document, tmp_path, monkeypatch):
    embed_returning(monkeypatch, 768)
    other = tmp_path / "other.pdf"
    other.write_bytes(b"another made-up file")
    await ingest(db, str(other))

    async def broken_graph(db, chunks):
        await db.execute(text("SELECT * FROM no_such_table"))

    with monkeypatch.context() as broken:
        broken.setattr(orchestrator.graph_builder, "extract_and_store", broken_graph)
        await ingest(db, document)
    assert await statuses(db) == ["complete", "failed"]
    assert len(await chunks(db)) == 3  # the other document's

    await ingest(db, document)
    assert await statuses(db) == ["complete", "failed", "complete"]
    assert len(await chunks(db)) == 6


async def test_personal_details_are_redacted_before_embedding(db, document, monkeypatch):
    # No full stop after the title: the chunker would split "Dr." from the name
    written = "Dr Asha Rao told the family to call 9876543210."
    section = ParsedSection(heading="Discharge", text=written)
    monkeypatch.setattr(orchestrator.parser, "parse", lambda *a: ParsedDocument(sections=[section]))
    sent = []

    async def create(*, model, input):
        sent.extend(input)
        data = [SimpleNamespace(index=i, embedding=[1.0] * 768) for i in range(len(input))]
        return SimpleNamespace(data=data)

    monkeypatch.setattr(embedder.client.embeddings, "create", create)

    await ingest(db, document)

    assert sent[-1] == "title: none | text: [Discharge] Dr <NAME_1> told the family to call <PHONE_1>."
    assert (await chunks(db))[-1].chunk_text == f"[Discharge] {written}"


async def test_embedding_error_never_logs_the_document(db, document, monkeypatch, caplog):
    async def create(*, model, input):
        raise RuntimeError(f"provider rejected: {input}")

    async def no_wait(seconds):
        pass

    monkeypatch.setattr(embedder.client.embeddings, "create", create)
    monkeypatch.setattr(embedder_module.asyncio, "sleep", no_wait)

    await ingest(db, document)

    assert await statuses(db) == ["failed"]
    assert "Ingestion failed" in caplog.text
    assert "provider rejected" not in caplog.text
