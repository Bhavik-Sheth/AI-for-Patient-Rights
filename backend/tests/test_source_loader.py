import hashlib
import json
from datetime import date, datetime, timezone

import pymupdf
import pytest
from sqlalchemy import select

from app.models.db import Chunk, IngestionLog
from app.services.ingestion import embedder as embedder_module
from app.services.ingestion.embedder import embedder
from app.services.ingestion.source_loader import SourceError, extract, load_manifest, load_source
from app.services.llm_service import llm_service

# Two pages; the first passage runs on to the second, and its lines break mid-sentence
PAGES = [
    "Preamble of the made-up rules.\n11. Discharge. No patient shall be\ndetained   for non-payment",
    "ofbills of any kind.\n12. Records. Copies are given within 72 hours.\nEnd of the rules.",
]
DISCHARGE = "11. Discharge. No patient shall be detained for non-payment of bills of any kind."
RECORDS = "12. Records. Copies are given within 72 hours."

HTML = """<!DOCTYPE html><html><head><style>p { color: red }</style></head><body>
<script>var note = "Records may be had";</script>
<h2>Records</h2><p>Records may be <b>h</b>ad<br>on request &amp; on
payment.</p><ul><li>One</li><li>Two</li></ul></body></html>"""


def passage(**changes):
    return {
        "ref": "11", "heading": "Rule 11: discharge", "page": 1, "tags": ["discharge_rights"],
        "start": "11. Discharge.", "end": "of any kind.", **changes,
    }


def records_passage():
    return passage(ref="12", heading="Rule 12: records", page=2, start="12. Records.",
                   end="within 72 hours.", tags=["medical_records"])


def make_pdf(files_dir, pages=PAGES, name="rules.pdf"):
    doc = pymupdf.open()
    for written in pages:
        doc.new_page().insert_text((40, 60), written, fontsize=9)
    doc.save(files_dir / name)
    return name


def entry(files_dir, file, **changes):
    return {
        "id": "made-up-rules", "file": file,
        "sha256": hashlib.sha256((files_dir / file).read_bytes()).hexdigest(),
        "title": "Made-up Rules", "publisher": "Made-up Department",
        "url": "https://example.org/rules.pdf", "retrieved_on": "2026-12-31",
        "effective_date": "2021-01-14", "state_code": "MH", "applies_to": ["private", "charitable"],
        "document_type": "regulation", "in_force": True, "ocr_fixes": {"ofbills": "of bills"},
        "passages": [passage(), records_passage()],
        **changes,
    }


def manifest(files_dir, *entries):
    path = files_dir / "manifest.json"
    path.write_text(json.dumps(list(entries)), encoding="utf-8")
    return load_manifest(path)


def source(files_dir, **changes):
    return manifest(files_dir, entry(files_dir, make_pdf(files_dir), **changes))[0]


@pytest.fixture
def embedded(monkeypatch):
    """Fake the embeddings service, and fail any call to a chat model."""
    texts_sent = []

    async def embed_documents(texts, **kwargs):
        texts_sent.extend(texts)
        return [[1.0] * 768 for _ in texts]

    async def chat(*args, **kwargs):
        raise AssertionError("a chat model was called")

    monkeypatch.setattr(embedder, "embed_documents", embed_documents)
    monkeypatch.setattr(llm_service, "complete", chat)
    monkeypatch.setattr(llm_service, "complete_stream", chat)
    return texts_sent


async def stored(db):
    db.expire_all()
    return (await db.execute(select(Chunk).order_by(Chunk.section_ref))).scalars().all()


async def logs(db):
    return (await db.execute(select(IngestionLog))).scalars().all()


# --- extraction ---------------------------------------------------------------

def test_a_passage_is_the_source_text_from_start_to_end_across_pages(tmp_path):
    found = extract(source(tmp_path), tmp_path)

    assert [(p.ref, words) for p, words in found] == [("11", DISCHARGE), ("12", RECORDS)]


def test_html_text_is_read_without_tags_and_scripts(tmp_path):
    (tmp_path / "page.html").write_text(HTML, encoding="utf-8")
    wanted = passage(page=None, start="Records Records may", end="One Two")
    [made] = manifest(tmp_path, entry(tmp_path, "page.html", passages=[wanted], ocr_fixes={}))

    [(_, words)] = extract(made, tmp_path)

    assert words == "Records Records may be had on request & on payment. One Two"


@pytest.mark.parametrize(
    "changes,message",
    [
        ({"start": "99. Missing."}, "start not found"),
        ({"start": "of"}, "start found more than once"),
        ({"end": "no such words."}, "end not found"),
        ({"page": 2}, "start is not on page 2"),
    ],
    ids=["missing start", "start twice", "missing end", "wrong page"],
)
def test_a_passage_that_cannot_be_cut_exactly_is_an_error(tmp_path, changes, message):
    bad = source(tmp_path, passages=[passage(**changes)])

    with pytest.raises(SourceError, match=f"made-up-rules 11: {message}"):
        extract(bad, tmp_path)


def test_a_changed_file_is_an_error(tmp_path):
    changed = source(tmp_path, sha256="0" * 64)

    with pytest.raises(SourceError, match="made-up-rules: SHA-256"):
        extract(changed, tmp_path)


def test_a_missing_file_is_an_error(tmp_path):
    made = source(tmp_path)
    (tmp_path / "rules.pdf").unlink()

    with pytest.raises(SourceError, match="made-up-rules: no file"):
        extract(made, tmp_path)


@pytest.mark.parametrize("url", [None, ""], ids=["absent", "empty"])
def test_a_source_without_a_link_is_an_error(tmp_path, url):
    bad = entry(tmp_path, make_pdf(tmp_path), url=url)
    if url is None:
        del bad["url"]

    with pytest.raises(SourceError, match="made-up-rules.*url"):
        manifest(tmp_path, bad)


# --- loading ------------------------------------------------------------------

async def test_stored_rows_carry_the_source_details(db, tmp_path, embedded):
    made = source(tmp_path)

    assert await load_source(db, made, tmp_path) == 2

    first, second = await stored(db)
    assert first.chunk_text == f"[Rule 11: discharge] {DISCHARGE}"
    assert first.quote == DISCHARGE
    assert embedded == [first.chunk_text, second.chunk_text]
    assert (first.chunk_level, first.parent_chunk_id) == (3, None)
    assert (first.section_ref, first.heading, first.page) == ("11", "Rule 11: discharge", 1)
    assert (first.state_code, first.applies_to) == ("MH", ["private", "charitable"])
    assert (first.topic_tags, second.topic_tags) == (["discharge_rights"], ["medical_records"])
    assert (first.source_law, first.document_type) == ("Made-up Rules", "regulation")
    assert first.effective_date == datetime(2021, 1, 14, tzinfo=timezone.utc)
    assert first.embedding_model == "embeddinggemma-2"
    assert first.in_force is True and second.in_force is True  # or no claim could cite them
    [log] = await logs(db)
    assert first.source_doc_id == log.job_id
    assert (log.title, log.publisher, log.source_url, log.retrieved_on) == (
        "Made-up Rules", "Made-up Department", "https://example.org/rules.pdf", date(2026, 12, 31),
    )
    assert (log.status, log.chunks_created, log.file_hash) == ("complete", 2, made.sha256)


async def test_a_source_not_in_force_is_stored_as_such(db, tmp_path, embedded):
    await load_source(db, source(tmp_path, in_force=False), tmp_path)

    assert [c.in_force for c in await stored(db)] == [False, False]


def test_the_manifest_has_to_say_whether_a_source_is_in_force(tmp_path):
    silent = entry(tmp_path, make_pdf(tmp_path))
    del silent["in_force"]

    with pytest.raises(SourceError, match="made-up-rules.*in_force"):
        manifest(tmp_path, silent)


async def test_loading_twice_leaves_one_copy(db, tmp_path, embedded):
    made = source(tmp_path)

    await load_source(db, made, tmp_path)
    await load_source(db, made, tmp_path)

    assert [c.section_ref for c in await stored(db)] == ["11", "12"]
    assert len(await logs(db)) == 1


async def test_a_failed_embedding_keeps_the_old_copy(db, tmp_path, embedded, monkeypatch):
    made = source(tmp_path)
    await load_source(db, made, tmp_path)
    before = [c.chunk_id for c in await stored(db)]

    async def down(texts, **kwargs):
        raise embedder_module.EmbeddingError("down")

    monkeypatch.setattr(embedder, "embed_documents", down)
    with pytest.raises(embedder_module.EmbeddingError):
        await load_source(db, made, tmp_path)

    assert [c.chunk_id for c in await stored(db)] == before
    assert len(await logs(db)) == 1


async def test_a_long_passage_is_split_into_windows(db, tmp_path, embedded):
    words = " ".join(f"word{i}" for i in range(500))
    (tmp_path / "long.html").write_text(f"<p>Begin {words} finish.</p>", encoding="utf-8")
    long = passage(page=None, start="Begin", end="finish.")
    [made] = manifest(tmp_path, entry(tmp_path, "long.html", passages=[long], ocr_fixes={}))

    assert await load_source(db, made, tmp_path) == 2

    quotes = sorted((c.quote for c in await stored(db)), key=lambda q: not q.startswith("Begin"))
    assert len(quotes[0].split()) == 400 and quotes[1].endswith("word499 finish.")
