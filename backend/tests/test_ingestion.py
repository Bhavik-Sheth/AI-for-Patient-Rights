import sys
from datetime import datetime, timezone
from types import SimpleNamespace

import pytest
from sqlalchemy import select, text

from app.config import settings
from app.models.db import Chunk, IngestionLog
from app.services.ingestion import embedder as embedder_module
from app.services.ingestion import orchestrator
from app.services.ingestion.chunker import HierarchicalChunker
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
    async def embed_documents(texts, **kwargs):
        return [[1.0] * size for _ in texts]

    monkeypatch.setattr(embedder, "embed_documents", embed_documents)


def embed_failing(monkeypatch):
    async def embed_documents(texts, **kwargs):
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

    assert sent[-1] == "title: none | text: [Discharge] Dr <NAME_1> <NAME_1> told the family to call <PHONE_1>."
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


# --- chunks that start partway into a title, label or number -------------------

# Words that mark a value, the value and what follows it, and the whole value
CASES = {
    "title": ("Dr", "Asha Rao saw the patient", "Asha Rao"),
    "title with a full stop": ("Mrs.", "Sunita Patil saw the patient", "Sunita Patil"),
    "label": ("policy no", "HX4417829 was refused", "HX4417829"),
    "phone": ("call 98765", "43210 was not answered", "98765 43210"),
    "Devanagari phone": ("call ९८७६५", "४३२१० was not answered", "९८७६५ ४३२१०"),
}
PREFIX = "title: none | text: "


def long_section(before, rest):
    """Longer than one window, with the second window starting at the first word of `rest`."""
    words = ["law"] * (310 - len(before.split())) + before.split() + rest.split()
    words += ["law"] * (359 - len(words)) + ["law."]  # the first window ends here, at word 360
    words += ["Law"] + ["law"] * 99
    return " ".join(words)


def ingesting(monkeypatch, sections, summary):
    """Fake the parser, the summaries and the embeddings client; return what gets embedded."""
    sent = []

    async def complete(messages, system_prompt="", *, json_mode=False, **kwargs):
        return "{}" if json_mode else summary

    async def create(*, model, input):
        sent.extend(input)
        data = [SimpleNamespace(index=i, embedding=[1.0] * 768) for i in range(len(input))]
        return SimpleNamespace(data=data)

    monkeypatch.setattr(orchestrator.parser, "parse", lambda *a: ParsedDocument(sections=sections))
    monkeypatch.setattr(llm_service, "complete", complete)
    monkeypatch.setattr(embedder.client.embeddings, "create", create)
    return sent


def test_the_last_window_takes_all_the_rest():
    window = HierarchicalChunker()._sliding_window

    assert window("A patient may leave. The bill can wait.") == ["A patient may leave. The bill can wait."]
    text = long_section("Dr", "Asha Rao saw the patient")
    first, second = window(text)
    assert second.startswith("Asha Rao") and text.endswith(second)


@pytest.mark.parametrize("long", [False, True], ids=["short", "long"])
@pytest.mark.parametrize("before,rest,value", CASES.values(), ids=CASES)
async def test_no_chunk_sends_a_value_found_on_its_section(db, document, monkeypatch, before, rest, value, long):
    written = long_section(before, rest) if long else f"{before} {rest}. The family left."
    windows = HierarchicalChunker()._sliding_window(written)
    if long:
        assert windows[1].startswith(rest)  # cut off from the words that mark the value
    sent = ingesting(monkeypatch, [ParsedSection(heading="Discharge", text=written)], "A summary.")

    await ingest(db, document)

    assert [word for word in value.split() if any(word in text for text in sent)] == []
    # Masked copies are cut into the same windows as the stored text
    assert [len(t.removeprefix(PREFIX).split()) for t in sent[2:]] == [len(f"[x] {w}".split()) for w in windows]
    stored = [c.chunk_text for c in await chunks(db) if c.chunk_level == 3]
    assert sorted(stored) == sorted(f"[Discharge] {w}" for w in windows)


# --- only the words of a detected occurrence are masked ------------------------

# A section as parsed, and the passage that should be embedded for it
KEPT_WORDS = {
    "non-breaking spaces": (
        "Seen by Dr.\xa0Asha\xa0Rao today.",
        "Seen by Dr. <NAME_1> <NAME_1> today.",
    ),
    "the next line": (
        "Signed by Dr. Rao\nThe Hospital shall keep records. The hospital may charge.",
        "Signed by Dr. <NAME_1> The Hospital shall keep records. The hospital may charge.",
    ),
    "years on separate lines": (
        "Amended in\n2010\n2012\n2018\nunder the Act 2010.",
        "Amended in 2010 2012 2018 under the Act 2010.",
    ),
    "a Marathi word after a name": (
        "श्री पाटील यांनी अर्ज दिला. अधिकारी यांनी तो पाहिला.",
        "श्री <NAME_1> <NAME_1> अर्ज दिला. अधिकारी यांनी तो पाहिला.",
    ),
    "a title that is also a word": (
        "Read with the Master Circular. Each circular binds insurers.",
        "Read with the Master <NAME_1>. Each circular binds insurers.",
    ),
    "a designation": (
        "Issued by Dr. Rao\nJoint Director\nThe Joint Director may inspect.",
        "Issued by Dr. <NAME_1> Joint Director The Joint Director may inspect.",
    ),
}


@pytest.mark.parametrize("written,embedded", KEPT_WORDS.values(), ids=KEPT_WORDS)
async def test_words_outside_a_detected_occurrence_are_kept(db, document, monkeypatch, written, embedded):
    summary = "The hospital circular says the Joint Director keeps the Act 2010, यांनी."
    sent = ingesting(monkeypatch, [ParsedSection(heading="Discharge", text=written)], summary)

    await ingest(db, document)

    assert sent == [PREFIX + summary, PREFIX + summary, f"{PREFIX}[Discharge] {embedded}"]


async def test_a_phrase_taken_for_a_name_is_masked_only_there(db, document, monkeypatch):
    summary = "The Hospital must follow the circular on health insurance."
    sections = [
        ParsedSection(heading="MASTER CIRCULAR ON HEALTH INSURANCE BUSINESS", text="The circular on health insurance."),
        ParsedSection(heading="Records", text="Signed by the Dr.\nThe Hospital shall keep records. The Hospital may charge."),
    ]
    sent = ingesting(monkeypatch, sections, summary)

    await ingest(db, document)

    assert sent == [PREFIX + summary] * 3 + [
        f"{PREFIX}[MASTER <NAME_1> <NAME_1> <NAME_1> <NAME_1> BUSINESS] The circular on health insurance.",
        f"{PREFIX}[Records] Signed by the Dr. <NAME_1> <NAME_1> shall keep records. The Hospital may charge.",
    ]


# --- upload details -----------------------------------------------------------

@pytest.fixture
def admin(monkeypatch, auth):
    monkeypatch.setattr(settings, "ADMIN_USER_IDS", "admin-1")
    return auth("admin-1")


def guessing_wrong(monkeypatch):
    """The chat model names another state and law than the person uploading did."""
    async def complete(messages, system_prompt="", *, json_mode=False, **kwargs):
        if json_mode:
            return ('{"source_law": "Guessed Act", "state_code": "KA", "section_ref": "7", '
                    '"effective_date": "2019-03-01"}')
        return "A summary."

    monkeypatch.setattr(llm_service, "complete", complete)


FORM = {"state_code": "MH", "source_law": "Real Act", "source_url": "https://example.org/real.pdf"}
PDF = {"file": ("law.pdf", b"made-up file", "application/pdf")}


async def test_upload_details_beat_the_models_guess_on_every_level(client, admin, db, document, monkeypatch):
    guessing_wrong(monkeypatch)
    embed_returning(monkeypatch, 768)

    r = await client.post("/api/v1/ingest", data=FORM, files=PDF, headers=admin)

    assert r.status_code == 200
    stored = await chunks(db)
    assert [c.chunk_level for c in stored] == [1, 2, 3]
    assert [(c.state_code, c.source_law) for c in stored] == [("MH", "Real Act")] * 3
    log = (await db.execute(select(IngestionLog))).scalar_one()
    assert log.source_url == "https://example.org/real.pdf"
    leaf = stored[-1]
    assert leaf.section_ref == "7"  # what the form does not give is kept
    assert leaf.effective_date == datetime(2019, 3, 1, tzinfo=timezone.utc)
    assert (leaf.heading, leaf.quote) == ("Discharge", "A patient may leave before the bill is settled.")


async def test_an_unreadable_date_from_the_model_is_left_empty(db, document, monkeypatch):
    async def complete(messages, system_prompt="", *, json_mode=False, **kwargs):
        return '{"effective_date": "not known"}' if json_mode else "A summary."

    monkeypatch.setattr(llm_service, "complete", complete)
    embed_returning(monkeypatch, 768)

    await ingest(db, document)

    assert await statuses(db) == ["complete"]
    assert [c.effective_date for c in await chunks(db)] == [None] * 3


async def test_the_state_code_is_tidied(client, admin, db, document, monkeypatch):
    guessing_wrong(monkeypatch)
    embed_returning(monkeypatch, 768)

    r = await client.post("/api/v1/ingest", data={**FORM, "state_code": " mh "}, files=PDF, headers=admin)

    assert r.status_code == 200
    assert [c.state_code for c in await chunks(db)] == ["MH"] * 3


async def test_a_blank_state_code_is_refused(client, admin, db):
    r = await client.post("/api/v1/ingest", data={**FORM, "state_code": "  "}, files=PDF, headers=admin)
    assert r.status_code == 422
    body = {"url": "https://nmc.org.in/made-up", "state_code": "  "}
    r = await client.post("/api/v1/ingest/firecrawl", json=body, headers=admin)
    assert r.status_code == 422
    assert await statuses(db) == []


@pytest.mark.parametrize("missing", ["state_code", "source_url"])
async def test_upload_needs_a_state_and_a_link(client, admin, db, missing):
    form = {name: value for name, value in FORM.items() if name != missing}

    for data in (form, {**form, missing: ""}):
        r = await client.post("/api/v1/ingest", data=data, files=PDF, headers=admin)
        assert r.status_code == 422
    assert await statuses(db) == []


async def test_web_ingestion_needs_a_state_and_stores_its_link(client, admin, db, document, monkeypatch):
    class FakeFirecrawl:
        def __init__(self, api_key):
            pass

        def scrape_url(self, url, params):
            return {"markdown": "Made-up page"}

    monkeypatch.setitem(sys.modules, "firecrawl", SimpleNamespace(FirecrawlApp=FakeFirecrawl))
    monkeypatch.setattr(settings, "FIRECRAWL_API_KEY", "test-key")
    guessing_wrong(monkeypatch)
    embed_returning(monkeypatch, 768)
    url = "https://nmc.org.in/made-up"

    r = await client.post("/api/v1/ingest/firecrawl", json={"url": url}, headers=admin)
    assert r.status_code == 422
    r = await client.post("/api/v1/ingest/firecrawl", json={"url": url, "state_code": "mh "}, headers=admin)

    assert r.status_code == 200
    assert [c.state_code for c in await chunks(db)] == ["MH"] * 3
    log = (await db.execute(select(IngestionLog))).scalar_one()
    assert log.source_url == url
