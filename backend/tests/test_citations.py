import json
from datetime import date, datetime, timezone

import pytest
from sqlalchemy import select

from app.models.db import Case, Chunk, IngestionLog, QueryLog, UserProfile
from app.models.schemas.query import QueryRequest
from app.services.llm_service import llm_service
from app.services.query_pipeline import QueryPipeline
from app.services.retrieval.retrieval_service import RetrievalResult, retrieval_service
from app.services.retrieval.triple_path import ScoredChunk, dense_retriever, sparse_retriever

VECTOR = [1.0] + [0.0] * 767
EFFECTIVE = datetime(2021, 1, 14, tzinfo=timezone.utc)
PATHS = {
    "full text": lambda db: sparse_retriever.retrieve("detained patient", db, "MH"),
    "vector": lambda db: dense_retriever.retrieve_dense(VECTOR, db, "MH", top_k=10),
    "tagged vector": lambda db: dense_retriever.retrieve_metadata_filtered(
        VECTOR, db, "MH", topic_tags=["discharge_rights"], top_k=10
    ),
}


@pytest.mark.parametrize("search", PATHS.values(), ids=PATHS)
async def test_quote_and_link_come_back_from_every_path(db, search):
    log = IngestionLog(
        status="complete", title="Made-up Rules", publisher="Made-up Department",
        source_url="https://example.org/rules.pdf", retrieved_on=date(2026, 12, 31),
    )
    db.add(log)
    await db.flush()
    db.add(Chunk(
        source_doc_id=log.job_id, chunk_level=3, heading="Rule 11", page=12, state_code="MH",
        chunk_text="[Rule 11] No patient shall be detained.", topic_tags=["discharge_rights"],
        effective_date=EFFECTIVE, embedding=VECTOR, embedding_model="embeddinggemma-2",
    ))
    await db.commit()

    [found] = await search(db)

    assert found.quote == "No patient shall be detained."
    assert found.url == "https://example.org/rules.pdf#page=12"
    assert (found.source_title, found.publisher, found.page) == ("Made-up Rules", "Made-up Department", 12)
    assert (found.effective_date, found.retrieved_on) == (EFFECTIVE, date(2026, 12, 31))


async def test_an_upload_is_cited_by_link_without_a_quote(db):
    # Its text is what the parser made of the file, not the source's exact words
    log = IngestionLog(status="complete", source_url="https://example.org/upload.pdf")
    db.add(log)
    await db.flush()
    db.add(Chunk(
        source_doc_id=log.job_id, chunk_level=3, chunk_text="**Discharge** of a detained patient", state_code="MH",
        embedding=VECTOR, embedding_model="embeddinggemma-2",
    ))
    await db.commit()

    [found] = await sparse_retriever.retrieve("detained patient", db, "MH")

    assert (found.quote, found.url) == (None, "https://example.org/upload.pdf")


async def test_only_passages_with_a_link_are_cited(db, monkeypatch):
    db.add(UserProfile(user_id="u1", full_name="Asha Rao"))
    await db.flush()
    db.add(Case(case_id="c1", user_id="u1", state_code="MH"))
    await db.commit()
    linked = ScoredChunk(
        chunk_id="linked", chunk_text="[Rule 11] A patient may leave.", score=0.9, source_law="Made-up Rules",
        section_ref="11", quote="A patient may leave.", url="https://example.org/rules.pdf#page=12",
        source_title="Made-up Rules", page=12,
    )
    unlinked = ScoredChunk(chunk_id="unlinked", chunk_text="law", score=0.9, source_law="Some Act")
    asked = {}

    async def retrieve(**kwargs):
        asked.update(kwargs)
        return RetrievalResult(chunks=[linked, unlinked])

    async def stream(messages, system_prompt="", **kwargs):
        yield '{"rights_identified": []}'

    monkeypatch.setattr(retrieval_service, "retrieve_full", retrieve)
    monkeypatch.setattr(llm_service, "complete_stream", stream)
    request = QueryRequest(query="Can I leave?", state_code="MH", user_context={"hospital_type": "government"})

    output = [part async for part in QueryPipeline.process_query_stream(request, "c1", db)]

    cited = [{
        "chunk_id": "linked", "source_law": "Made-up Rules", "section_ref": "11",
        "quote": "A patient may leave.", "url": "https://example.org/rules.pdf#page=12",
        "title": "Made-up Rules", "page": 12,
    }]
    assert json.loads(output[-1])["sources_cited"] == cited
    assert json.loads((await db.execute(select(QueryLog.llm_response))).scalar_one())["sources_cited"] == cited
    assert asked["hospital_type"] == "government"
