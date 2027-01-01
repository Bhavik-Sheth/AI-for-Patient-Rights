import json
import sys
import uuid
from types import SimpleNamespace

import pytest
from sqlalchemy import text

from app.models.db import Chunk
from app.services.ingestion import embedder as embedder_module
from app.services.ingestion.embedder import embedder
from app.services.ingestion.indexer import indexer
from app.services.llm_service import llm_service
from app.services.retrieval.crag import crag
from app.services.retrieval.retrieval_service import retrieval_service
from app.services.retrieval.triple_path import ScoredChunk, dense_retriever, merge_paths, sparse_retriever
from app.services.retrieval.wiki_retriever import wiki_retriever


def vector(*values):
    return [*values, *[0.0] * (768 - len(values))]


QUERY = "detained over unpaid bill"
QUERY_VECTOR = vector(1.0)
# None of these share the query's words, so only the vector search can find them
CHUNK_TEXT = "Discharge must not be withheld while payment is pending."
OTHER_TEXT = "Records are to be handed over on request."
CENTRAL_TEXT = "No person may be confined to secure a debt."


@pytest.fixture
def fake_llm(monkeypatch):
    async def complete(messages, system_prompt="", *, json_mode=False, **kwargs):
        if json_mode:  # the router
            return '{"query_type": "SIMPLE_LOOKUP", "topic_tags": ["discharge_rights"]}'
        return json.dumps([{"index": i, "score": 0.9} for i in range(20)])  # CRAG

    monkeypatch.setattr(llm_service, "complete", complete)


@pytest.fixture
def fake_models(monkeypatch, fake_llm):
    async def embed_query(text, names=()):
        return QUERY_VECTOR

    monkeypatch.setattr(embedder, "embed_query", embed_query)


async def index_section(db, state_code, *children):
    """Store an L2 section and its L3 children, given as (text, vector, tags)."""
    section_id = str(uuid.uuid4())
    meta = {"state_code": state_code}
    chunks = [{
        "chunk_id": section_id, "chunk_text": "Section summary", "chunk_level": 2,
        "embedding": children[0][1], "metadata": meta,
    }]
    for chunk_text, embedding, tags in children:
        chunks.append({
            "chunk_id": str(uuid.uuid4()), "chunk_text": chunk_text, "chunk_level": 3,
            "parent_chunk_id": section_id, "embedding": embedding,
            "metadata": {**meta, "topic_tags": tags},
        })
    await indexer.index_chunks(db, chunks, source_doc_id=None)


def found(result):
    return [c.chunk_text for c in result.chunks]


# --- search -------------------------------------------------------------------

async def test_search_finds_chunks_with_only_postgres(db, fake_models, caplog):
    await index_section(
        db, "MH",
        (CHUNK_TEXT, vector(1.0), ["discharge_rights"]),
        (OTHER_TEXT, vector(0.0, 1.0), ["medical_records"]),
    )

    result = await retrieval_service.retrieve_full(QUERY, "MH", db)

    assert CHUNK_TEXT in found(result)
    assert "Search step failed" not in caplog.text
    assert "qdrant_client" not in sys.modules


async def test_central_law_found_for_state_query(db, fake_models):
    await index_section(db, "ALL", (CENTRAL_TEXT, vector(1.0), ["discharge_rights"]))
    await index_section(db, "MH", (OTHER_TEXT, vector(0.0, 1.0), ["medical_records"]))

    result = await retrieval_service.retrieve_full(QUERY, "MH", db)

    assert CENTRAL_TEXT in found(result)


async def test_other_states_are_excluded(db, fake_models):
    await index_section(db, "KA", ("Karnataka only", vector(1.0), ["discharge_rights"]))
    await index_section(db, "MH", (CHUNK_TEXT, vector(0.6, 0.8), ["discharge_rights"]))

    result = await retrieval_service.retrieve_full(QUERY, "MH", db)

    assert found(result) == [CHUNK_TEXT]


async def test_context_is_capped(db, fake_models):
    await index_section(db, "MH", *[(f"passage {i}", vector(1.0, i / 10), []) for i in range(12)])

    result = await retrieval_service.retrieve_full(QUERY, "MH", db)

    assert len(result.chunks) == 8


async def test_dense_score_is_cosine_similarity_and_tags_filter(db):
    await index_section(
        db, "MH",
        ("near", vector(0.6, 0.8), ["discharge_rights", "emergency_care"]),
        ("far", vector(0.0, 1.0), ["medical_records"]),
    )

    dense = await dense_retriever.retrieve_dense(QUERY_VECTOR, db, "MH", top_k=10)
    assert [(c.chunk_text, round(c.score, 3)) for c in dense] == [("near", 0.6), ("far", 0.0)]

    tagged = await dense_retriever.retrieve_metadata_filtered(
        QUERY_VECTOR, db, "MH", topic_tags=["emergency_care", "patient_privacy"], top_k=10
    )
    assert [c.chunk_text for c in tagged] == ["near"]


async def test_full_text_matches_any_word_and_ranks_more_shared_words_higher(db):
    one_word = "The bill must be itemised."
    three_words = "A patient detained over a bill may complain."
    await index_section(db, "MH", (one_word, vector(1.0), []), (three_words, vector(1.0), []),
                        (OTHER_TEXT, vector(1.0), []))

    sparse = await sparse_retriever.retrieve("Can they keep my father detained over the unpaid bill?", db, "MH")

    assert [c.chunk_text for c in sparse] == [three_words, one_word]


@pytest.mark.parametrize("query", ["is it the", "?!... --", "", "' & | !"])
async def test_a_question_with_no_words_to_search_finds_nothing(db, query):
    await index_section(db, "MH", ("It is the bill.", vector(1.0), []))

    assert await sparse_retriever.retrieve(query, db, "MH") == []


LIMITED = {  # passage: (state, who it applies to)
    "any hospital": ("MH", None),
    "private and charitable": ("MH", ["private", "charitable"]),
    "government": ("ALL", ["government"]),
    "Karnataka": ("KA", None),
}


@pytest.mark.parametrize(
    "hospital_type,expected",
    [
        ("government", ["any hospital", "government"]),
        ("Private", ["any hospital", "private and charitable"]),
        ("charitable", ["any hospital", "private and charitable"]),
        ("unknown", ["any hospital", "government", "private and charitable"]),
        (None, ["any hospital", "government", "private and charitable"]),
    ],
)
async def test_every_path_keeps_to_the_state_and_kind_of_hospital(db, hospital_type, expected):
    db.add_all([
        Chunk(chunk_level=3, chunk_text=f"detained: {name}", state_code=state, applies_to=applies_to,
              topic_tags=["discharge_rights"], embedding=QUERY_VECTOR, embedding_model="embeddinggemma-2")
        for name, (state, applies_to) in LIMITED.items()
    ])
    await db.commit()

    paths = [
        await sparse_retriever.retrieve("detained", db, "MH", hospital_type=hospital_type),
        await dense_retriever.retrieve_dense(QUERY_VECTOR, db, "MH", top_k=10, hospital_type=hospital_type),
        await dense_retriever.retrieve_metadata_filtered(
            QUERY_VECTOR, db, "MH", topic_tags=["discharge_rights"], top_k=10, hospital_type=hospital_type
        ),
    ]

    for path in paths:
        assert sorted(c.chunk_text.removeprefix("detained: ") for c in path) == expected


async def test_search_keeps_to_the_kind_of_hospital(db, fake_models):
    db.add(Chunk(chunk_level=3, chunk_text="detained: private", state_code="MH", applies_to=["private"],
                 topic_tags=["discharge_rights"], embedding=QUERY_VECTOR, embedding_model="embeddinggemma-2"))
    await db.commit()

    government = await retrieval_service.retrieve_full(QUERY, "MH", db, hospital_type="government")
    private = await retrieval_service.retrieve_full(QUERY, "MH", db, hospital_type="private")

    assert (found(government), found(private)) == ([], ["detained: private"])


async def test_without_topic_tags_there_is_no_tag_path(db):
    # It would repeat the vector path and count every passage twice
    await index_section(db, "MH", (CHUNK_TEXT, vector(1.0), ["discharge_rights"]))

    assert await dense_retriever.retrieve_metadata_filtered(QUERY_VECTOR, db, "MH", topic_tags=[], top_k=10) == []


def test_second_in_two_paths_beats_first_in_one():
    def path(*ids):
        # Raw scores from different searches are not comparable, so only the order counts
        return [ScoredChunk(chunk_id=i, chunk_text=i, score=9.0 if i == "alone" else 0.1) for i in ids]

    merged = merge_paths(path("alone", "both"), path("other", "both"))

    assert [c.chunk_id for c in merged][0] == "both"
    assert merged[0].score == pytest.approx(2 / 62)


async def test_the_relevance_check_reads_a_whole_passage(monkeypatch):
    prompts = []

    async def complete(messages, system_prompt="", **kwargs):
        prompts.append(messages[0]["content"])
        return '[{"index": 0, "score": 0.9}]'

    monkeypatch.setattr(llm_service, "complete", complete)
    long_passage = "law " * 400 + "the decisive words"

    await crag.score("q", [ScoredChunk(chunk_id="c", chunk_text=long_passage, score=1.0)])

    assert "the decisive words" in prompts[0]


async def test_failed_path_does_not_stop_the_others(db, fake_models, monkeypatch):
    async def broken(query_embedding, db, *args, **kwargs):
        await db.execute(text("SELECT * FROM no_such_table"))

    await index_section(db, "MH", (CHUNK_TEXT, vector(1.0), ["discharge_rights"]))
    monkeypatch.setattr(dense_retriever, "retrieve_dense", broken)

    result = await retrieval_service.retrieve_full(QUERY, "MH", db)

    assert CHUNK_TEXT in found(result)  # from the tag-filtered path
    assert (await db.execute(text("SELECT 1"))).scalar_one() == 1


async def test_failed_wiki_search_is_undone_and_logs_no_embedding(db, fake_models, caplog):
    await index_section(db, "MH", (CHUNK_TEXT, vector(1.0), ["discharge_rights"]))
    # Never committed, so it is rolled back when the session closes
    await db.execute(text("ALTER TABLE llm_wiki_entries RENAME TO wiki_gone"))

    result = await retrieval_service.retrieve_full(QUERY, "MH", db)

    assert CHUNK_TEXT in found(result) and result.wiki_entries == []
    assert "Search step failed: ProgrammingError" in caplog.text
    assert "llm_wiki_entries" not in caplog.text and "[1.0," not in caplog.text
    assert (await db.execute(text("SELECT 1"))).scalar_one() == 1


# --- embeddings ---------------------------------------------------------------

@pytest.fixture
def fake_embeddings(monkeypatch):
    """Stands in for client.embeddings.create and records what would have been sent."""
    calls = []

    async def create(*, model, input):
        calls.append({"model": model, "input": input})
        # Out of order, as the index field allows
        data = [SimpleNamespace(index=i, embedding=vector(float(i))) for i in range(len(input))]
        return SimpleNamespace(data=data[::-1])

    monkeypatch.setattr(embedder.client.embeddings, "create", create)
    return calls


@pytest.fixture
def no_wait(monkeypatch):
    async def sleep(seconds):
        pass

    monkeypatch.setattr(embedder_module.asyncio, "sleep", sleep)


async def test_prefixes_and_redaction(fake_embeddings):
    await embedder.embed_query("I am Asha Rao, call 9876543210", names=["Asha Rao"])
    await embedder.embed_documents(["first law", "second law"])

    query, documents = fake_embeddings
    assert query["input"] == ["task: search result | query: I am <NAME_1>, call <PHONE_1>"]
    assert documents["input"] == ["title: none | text: first law", "title: none | text: second law"]
    assert query["model"] == documents["model"] == "embeddinggemma-2"


async def test_documents_are_sent_in_batches_and_keep_their_order(fake_embeddings):
    vectors = await embedder.embed_documents([str(i) for i in range(70)])

    assert [len(call["input"]) for call in fake_embeddings] == [32, 32, 6]
    assert [v[0] for v in vectors] == [float(i) for i in [*range(32), *range(32), *range(6)]]


async def test_embedding_failure_raises(monkeypatch, no_wait, caplog):
    calls = []

    async def create(**kwargs):
        calls.append(kwargs)
        raise RuntimeError("provider echoed the request text")

    monkeypatch.setattr(embedder.client.embeddings, "create", create)

    with pytest.raises(embedder_module.EmbeddingError):
        await embedder.embed_documents(["x"])
    assert len(calls) == 3
    assert "echoed" not in caplog.text


async def test_wrong_vector_size_raises(monkeypatch):
    async def create(**kwargs):
        return SimpleNamespace(data=[SimpleNamespace(index=0, embedding=[0.0] * 1024)])

    monkeypatch.setattr(embedder.client.embeddings, "create", create)

    with pytest.raises(embedder_module.EmbeddingError):
        await embedder.embed_documents(["x"])


def test_client_makes_one_request_per_attempt():
    # The SDK's own retries would multiply the three attempts
    assert embedder.client.max_retries == 0
    assert embedder.client.timeout == 20
    assert str(embedder.client.base_url) == "https://api.sarvam.ai/v2/"


# --- when embedding fails -----------------------------------------------------

@pytest.fixture
def echoing_outage(monkeypatch, no_wait):
    """The provider refuses, and its error repeats what was sent."""
    async def create(*, model, input):
        raise RuntimeError(f"provider rejected: {input}")

    monkeypatch.setattr(embedder.client.embeddings, "create", create)


async def test_embedding_error_never_logs_the_query(db, fake_llm, echoing_outage, caplog):
    await retrieval_service.retrieve_full("locked in ward seven", "MH", db)

    assert "Embedding failed" in caplog.text
    assert "provider rejected" not in caplog.text
    assert "query: locked in ward seven" not in caplog.text


async def test_embedding_outage_still_runs_full_text_search(db, fake_llm, echoing_outage, monkeypatch):
    matching = "A patient detained over an unpaid bill may complain."
    await index_section(db, "MH", (matching, vector(1.0), []), (CHUNK_TEXT, vector(1.0), []))
    needing_a_vector = []

    async def record(*args, **kwargs):
        needing_a_vector.append(args)
        return []

    monkeypatch.setattr(dense_retriever, "retrieve_dense", record)
    monkeypatch.setattr(dense_retriever, "retrieve_metadata_filtered", record)
    monkeypatch.setattr(wiki_retriever, "retrieve", record)

    result = await retrieval_service.retrieve_full(QUERY, "MH", db)

    assert found(result) == [matching]
    assert result.mean_confidence == pytest.approx(0.9)  # still scored
    assert needing_a_vector == []
