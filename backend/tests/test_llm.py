import json
import sys
from types import SimpleNamespace

import pytest
from sqlalchemy import select

from app.config import settings
from app.models.db import (
    Case, ComplaintTemplate, LegalEntity, LegalRelationship, PromptVersion, QueryLog, UserProfile,
)
from app.models.schemas.query import QueryRequest
from app.services import llm_service as llm_module
from app.services.draft_service import DraftService
from app.services.ingestion import graph_builder, metadata_extractor
from app.services.llm_service import llm_service
from app.services.query_pipeline import QueryPipeline
from app.services.retrieval import crag, router
from app.services.retrieval.retrieval_service import RetrievalResult, retrieval_service
from app.services.retrieval.triple_path import ScoredChunk
from app.services.suggestion_service import SuggestionService
from app.services.template_service import TemplateService
from seeds import seed_prompts


class FakeCreate:
    """Stands in for client.chat.completions.create and records what would have been sent."""

    def __init__(self):
        self.calls = []
        self.reply = "ok"
        self.chunks = ["ok"]
        self.finish_reason = "stop"
        self.error = None

    async def __call__(self, **kwargs):
        self.calls.append(kwargs)
        if self.error:
            raise self.error
        if kwargs.get("stream"):
            return self._stream()
        choice = SimpleNamespace(
            message=SimpleNamespace(content=self.reply), finish_reason=self.finish_reason
        )
        return SimpleNamespace(choices=[choice])

    async def _stream(self):
        for content in self.chunks:
            choice = SimpleNamespace(delta=SimpleNamespace(content=content), finish_reason=None)
            yield SimpleNamespace(choices=[choice])
        choice = SimpleNamespace(delta=SimpleNamespace(content=None), finish_reason=self.finish_reason)
        yield SimpleNamespace(choices=[choice])
        yield SimpleNamespace(choices=[])  # usage chunk

    def sent(self):
        return json.dumps([call["messages"] for call in self.calls])


@pytest.fixture(autouse=True)
def fake_create(monkeypatch):
    fake = FakeCreate()
    monkeypatch.setattr(llm_service.client.chat.completions, "create", fake)
    return fake


async def _collect(stream):
    return [part async for part in stream]


USER = [{"role": "user", "content": "I am Asha Rao, 9876543210"}]


# --- the client ---------------------------------------------------------------

def test_client_points_at_sarvam():
    assert str(llm_service.client.base_url).rstrip("/") == "https://api.sarvam.ai/v2"


async def test_secrets_never_leave(fake_create):
    await llm_service.complete(USER, "Caller: asha@example.com", names=["Asha Rao"])
    sent = fake_create.sent()
    assert "Asha" not in sent and "9876543210" not in sent and "asha@example.com" not in sent
    assert [m["role"] for m in fake_create.calls[0]["messages"]] == ["system", "user"]


async def test_reply_is_restored(fake_create):
    fake_create.reply = "Call <PHONE_1>"
    assert await llm_service.complete(USER) == "Call 9876543210"


async def test_restored_json_stays_valid(fake_create):
    fake_create.reply = '{"patient": "<NAME_1>"}'
    name = 'Asha "Ash" Rao'
    out = await llm_service.complete(
        [{"role": "user", "content": f"I am {name}"}], json_mode=True, names=[name]
    )
    assert json.loads(out) == {"patient": name}


@pytest.mark.parametrize("reply", ["", None])
async def test_empty_reply_raises(fake_create, reply):
    fake_create.reply = reply
    with pytest.raises(llm_module.LLMUnavailable):
        await llm_service.complete(USER)


async def test_cut_off_reply_raises(fake_create):
    fake_create.reply, fake_create.finish_reason = "Dear Sir, I wri", "length"
    with pytest.raises(llm_module.LLMUnavailable):
        await llm_service.complete(USER)


async def test_error_raises(fake_create):
    fake_create.error = RuntimeError("boom")
    with pytest.raises(llm_module.LLMUnavailable):
        await llm_service.complete(USER)


async def test_small_max_tokens_is_raised(fake_create):
    await llm_service.complete(USER, max_tokens=200)
    call = fake_create.calls[0]
    assert call["max_tokens"] >= 2048
    assert call["model"] == "sarvam-105b"
    assert call["reasoning_effort"] == "low"
    assert "response_format" not in call


async def test_stream_restores_split_placeholder(fake_create):
    fake_create.chunks = ['{"phone": "<PHO', 'NE_1>"}']
    out = await _collect(llm_service.complete_stream(USER, "sys", names=["Asha Rao"]))
    assert "".join(out) == '{"phone": "9876543210"}'
    assert "9876543210" not in fake_create.sent() and "Asha" not in fake_create.sent()
    call = fake_create.calls[0]
    assert call["stream"] is True
    assert call["response_format"] == {"type": "json_object"}
    assert call["max_tokens"] >= 2048 and call["reasoning_effort"] == "low"


@pytest.mark.parametrize("chunks,finish_reason,error", [
    ([], "length", None),
    (['{"half'], "length", None),
    (["ok"], "stop", RuntimeError("boom")),
])
async def test_stream_failure_raises(fake_create, chunks, finish_reason, error):
    fake_create.chunks, fake_create.finish_reason, fake_create.error = chunks, finish_reason, error
    with pytest.raises(llm_module.LLMUnavailable):
        await _collect(llm_service.complete_stream(USER, "sys"))


# --- the services -------------------------------------------------------------

async def test_smoothing_is_plain_text_and_falls_back(fake_create):
    fake_create.reply = " Respected <NAME_1>. "
    assert await TemplateService.smooth("dear Asha Rao", names=["Asha Rao"]) == "Respected Asha Rao."
    assert "response_format" not in fake_create.calls[0]
    assert "Asha" not in fake_create.sent()

    fake_create.error = RuntimeError("boom")
    assert await TemplateService.smooth("dear Asha Rao") == "dear Asha Rao"


@pytest.mark.parametrize("module,name,values", [
    (router, "ROUTER_PROMPT", {"query": "q"}),
    (metadata_extractor, "METADATA_PROMPT", {"chunk_text": "t"}),
    (graph_builder, "GRAPH_EXTRACTION_PROMPT", {"chunk_text": "t"}),
    (seed_prompts, "SEED_PROMPT", {"state_code": "MH", "chunks": "[]", "wiki_entries": "[]", "query": "q"}),
])
def test_prompts_format(module, name, values):
    getattr(module, name).format(**values)


async def test_seed_prompt_is_stored(db):
    await seed_prompts.seed_base_prompt()
    row = (await db.execute(select(PromptVersion))).scalar_one()
    assert row.id and row.version_tag == "v1" and row.is_active
    assert row.content == seed_prompts.SEED_PROMPT


async def test_router_uses_sarvam(fake_create):
    fake_create.reply = '{"query_type": "MULTI_HOP", "requires_graph": true}'
    out = await router.query_router.classify("call 9876543210", "MH")
    assert out.query_type == "MULTI_HOP" and out.requires_graph
    assert "9876543210" not in fake_create.sent()
    assert fake_create.calls[0]["response_format"] == {"type": "json_object"}


async def test_metadata_uses_sarvam(fake_create):
    fake_create.reply = '{"source_law": "Act"}'
    assert await metadata_extractor.metadata_extractor.extract_metadata("t") == {"source_law": "Act"}
    fake_create.reply = " summary "
    assert await metadata_extractor.metadata_extractor.generate_l1_summary("full") == "summary"
    assert await metadata_extractor.metadata_extractor.generate_l2_summary("h", "text") == "summary"
    assert len(fake_create.calls) == 3


async def test_graph_stores_entities(db, fake_create):
    fake_create.reply = json.dumps({
        "entities": [{"type": "law", "name": "Test Act", "description": "d"}],
        "relationships": [{"from": "Test Act", "to": "Test Act", "type": "SUPERSEDES", "state_code": "ALL"}],
    })
    await graph_builder.graph_builder.extract_and_store(db, [{"summary": "text"}])
    assert (await db.execute(select(LegalEntity.name))).scalars().all() == ["Test Act"]
    assert (await db.execute(select(LegalRelationship.rel_type))).scalars().all() == ["SUPERSEDES"]


async def test_crag_uses_sarvam_and_redacts_web_search(monkeypatch, fake_create):
    searched = []

    class FakeFirecrawl:
        def __init__(self, api_key):
            pass

        def search(self, query, params):
            searched.append(query)
            return {"data": []}

    monkeypatch.setitem(sys.modules, "firecrawl", SimpleNamespace(FirecrawlApp=FakeFirecrawl))
    monkeypatch.setattr(settings, "FIRECRAWL_API_KEY", "test-key")
    fake_create.reply = '[{"index": 0, "score": 0.5}]'  # uncertain -> web search

    chunk = ScoredChunk(chunk_id="c", chunk_text="law", score=1.0, source_law="a", document_type="statute")
    result = await crag.crag.score("my number is 9876543210", [chunk])

    assert result.mean_confidence == 0.5
    assert "9876543210" not in fake_create.sent()
    assert searched and all("9876543210" not in q and "<PHONE_1>" in q for q in searched)


async def _case_for_asha(db):
    db.add(UserProfile(user_id="u1", full_name="Asha Rao"))
    await db.flush()
    db.add(Case(case_id="c1", user_id="u1", state_code="MH"))
    await db.commit()


async def _run_query(db, monkeypatch):
    async def no_retrieval(**kwargs):
        return RetrievalResult()

    monkeypatch.setattr(retrieval_service, "retrieve_full", no_retrieval)
    request = QueryRequest(query="Asha Rao was refused records", state_code="MH")
    return "".join(await _collect(QueryPipeline.process_query_stream(request, "c1", db)))


async def test_query_redacts_owner_name(db, monkeypatch, fake_create):
    await _case_for_asha(db)
    fake_create.chunks = ['{"rights_identified": [], "who": "<NAME_1>"}']
    out = await _run_query(db, monkeypatch)
    assert "Asha" not in fake_create.sent()
    assert "Asha Rao" in out
    assert "Asha Rao" in (await db.execute(select(QueryLog.llm_response))).scalar_one()


async def test_query_failure_gives_no_detail(db, monkeypatch, fake_create):
    await _case_for_asha(db)
    fake_create.error = RuntimeError("secret upstream detail")
    out = await _run_query(db, monkeypatch)
    assert json.loads(out) == {"error": "LLM services unavailable"}


async def test_draft_redacts_name_variables(db, fake_create):
    await _case_for_asha(db)
    db.add(ComplaintTemplate(
        template_id="t1", template_name="T", authority_name="Council", grievance_type="g",
        required_variables=[{"key": "patient_name"}, {"key": "hospital_name"}],
        template_body="{{ patient_name }} was treated at {{ hospital_name }}",
    ))
    await db.commit()
    fake_create.reply = "<NAME_1> received treatment at <NAME_2>."

    draft = await DraftService.create_draft(db, "c1", "t1", "u1", {"hospital_name": "Sunrise Care"})
    assert draft.rendered_letter == "Asha Rao received treatment at Sunrise Care."

    await DraftService.update_draft(db, draft.draft_id, "c1", {"hospital_name": "Lotus Clinic"})
    sent = fake_create.sent()
    assert "Asha" not in sent and "Sunrise" not in sent and "Lotus" not in sent


async def test_suggestions_redact_owner_name(db, fake_create):
    await _case_for_asha(db)
    db.add(QueryLog(case_id="c1", user_query="Asha Rao was refused records", llm_response="{}"))
    await db.commit()
    action = {"order": 1, "action_text": "Write as <NAME_1>", "linked_step_id": None, "editable": True}
    fake_create.reply = json.dumps({"suggested_actions": [action]})

    suggestion = await SuggestionService.generate_suggestions(db, "c1")

    assert "Asha" not in fake_create.sent()
    assert suggestion.suggested_actions[0]["action_text"] == "Write as Asha Rao"
    assert fake_create.calls[0]["response_format"] == {"type": "json_object"}
