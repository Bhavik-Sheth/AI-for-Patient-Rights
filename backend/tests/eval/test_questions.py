"""The official passages and the questions they must answer, by full text alone: no key, no model.

Needs the files: python scripts/fetch_sources.py. A source whose file is missing or differs is left out,
with its questions.
"""
import json
from pathlib import Path

import pytest

from app.config import settings

from app.services.ingestion.embedder import EmbeddingError, embedder
from app.services.ingestion.source_loader import SourceError, extract, load_manifest, load_source
from app.services.llm_service import LLMUnavailable, llm_service
from app.services.retrieval.retrieval_service import retrieval_service
from scripts import eval_search

BACKEND_DIR = Path(__file__).resolve().parents[2]
FILES = BACKEND_DIR / "sources" / "files"
SOURCES = {s.id: s for s in load_manifest(BACKEND_DIR / "sources" / "manifest.json")}
QUESTIONS = json.loads((Path(__file__).parent / "questions.json").read_text(encoding="utf-8"))
SHOWN = 8


def _cut(source) -> dict[str, str]:
    try:
        return {passage.ref: words for passage, words in extract(source, FILES)}
    except SourceError:
        return {}


PASSAGES = {source_id: cut for source_id, source in SOURCES.items() if (cut := _cut(source))}
ASKED = [q for q in QUESTIONS if q["source"] in PASSAGES]

pytestmark = pytest.mark.skipif(not PASSAGES, reason="no files: run scripts/fetch_sources.py")


@pytest.fixture
async def loaded(db, monkeypatch):
    async def vectors(texts, **kwargs):
        return [[1.0] * 768 for _ in texts]

    async def no_vector(text, names=()):
        raise EmbeddingError("none in tests")

    async def no_model(*args, **kwargs):
        raise LLMUnavailable("none in tests")  # every passage found is then kept

    monkeypatch.setattr(embedder, "embed_documents", vectors)
    monkeypatch.setattr(embedder, "embed_query", no_vector)
    monkeypatch.setattr(llm_service, "complete", no_model)
    for source_id in PASSAGES:
        await load_source(db, SOURCES[source_id], FILES)
    return db


async def found(db, question, state_code="MH", hospital_type=None, **kwargs):
    return (await retrieval_service.retrieve_full(question, state_code, db, hospital_type=hospital_type, **kwargs)).chunks


def test_the_expected_passages_hold_their_words():
    for q in ASKED:
        assert q["must_contain"] in PASSAGES[q["source"]][q["ref"]], q["id"]


async def test_full_text_finds_three_in_four(loaded, capsys):
    missed = []
    for q in ASKED:
        chunks = await found(loaded, q["question"], q["state_code"], q["hospital_type"])
        title = SOURCES[q["source"]].title
        if not any((c.source_title, c.section_ref) == (title, q["ref"]) for c in chunks[:SHOWN]):
            missed.append(q["id"])
    with capsys.disabled():
        print(f"\n{len(ASKED) - len(missed)} of {len(ASKED)} in the top {SHOWN}, missed {missed}; "
              f"{len(QUESTIONS) - len(ASKED)} not asked, their source is not here")
    assert len(missed) <= len(ASKED) / 4


@pytest.mark.skipif("mh-rules-2021" not in PASSAGES, reason="the rules are not here")
@pytest.mark.parametrize("state_code,hospital_type,expected", [
    ("MH", "private", True), ("MH", "government", False), ("KA", "private", False), ("MH", "unknown", False),
])
async def test_the_detention_rule_is_offered_to_the_agent_only_where_it_applies(
    loaded, state_code, hospital_type, expected
):
    chunks = await found(
        loaded, QUESTIONS[0]["question"], state_code, hospital_type, allow_web=False, citable_only=True
    )

    assert ("11-M" in [c.section_ref for c in chunks]) is expected


async def test_no_passage_claims_a_right_to_an_itemised_bill(loaded):
    chunks = await found(loaded, "Must they give me an itemised bill?", "MH", "private")

    assert not any("itemised" in c.chunk_text.lower() or "itemized" in c.chunk_text.lower() for c in chunks)


async def test_the_evaluation_script_prints_each_hit_with_its_link(loaded, monkeypatch, capsys):
    monkeypatch.setattr(settings, "SARVAM_API_KEY", "fake")

    await eval_search.main()

    printed = capsys.readouterr().out
    assert "#1    " in printed and SOURCES[ASKED[0]["source"]].url in printed
