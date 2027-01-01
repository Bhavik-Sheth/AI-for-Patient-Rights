import json
import logging
import time
from datetime import date
from types import SimpleNamespace

import httpx
import pytest
from sqlalchemy import func, select

from app.agent import limits
from app.agent.contract import AgentRequest, DoneEvent, StatusEvent
from app.agent.prompts import SYSTEM
from app.config import Settings
from app.database import engine
from app.main import app
from app.models.db import Base, Chunk, IngestionLog
from app.routers import agent
from app.services.ingestion.embedder import embedder
from app.services.llm_service import llm_service

URL = "/api/v1/agent"
TURN = {"language": "en", "consent": True, "message": "They will not let my father leave"}
SECRET = "Zebulon-secret-words"


class Clock:
    now = 1000.0

    def __call__(self) -> float:
        return self.now


@pytest.fixture(autouse=True)
def model(monkeypatch):
    """A model that only asks something back."""
    async def complete(messages, system_prompt="", **kwargs):
        return '{"action": "ask_user", "text": {"en": "What happened?", "hi": "क्या हुआ?"}}'

    monkeypatch.setattr(llm_service, "complete", complete)


@pytest.fixture(autouse=True)
def clock(monkeypatch) -> Clock:
    """A fresh rate limiter for every test, on a clock the test moves."""
    clock = Clock()
    monkeypatch.setattr(limits, "limiter", limits.RateLimiter(clock))
    return clock


def client_at(ip: str) -> httpx.AsyncClient:
    transport = httpx.ASGITransport(app=app, client=(ip, 1234))
    return httpx.AsyncClient(transport=transport, base_url="http://test")


def lines(response) -> list[dict]:
    assert response.text.endswith("\n")
    return [json.loads(line) for line in response.text.splitlines()]


async def test_a_turn_streams_ndjson_and_ends_with_done(client):
    r = await client.post(URL, json=TURN)

    assert r.status_code == 200
    assert r.headers["content-type"] == "application/x-ndjson"
    assert r.headers["cache-control"] == "no-store"
    events = lines(r)
    assert events[0]["type"] == "status"
    assert events[-1] == {"type": "done", "reason": "needs_answer"}


@pytest.mark.parametrize("consent", [{"consent": False}, {}])
async def test_no_consent_gets_403(client, consent):
    body = {"language": "en", "message": "help", **consent}

    r = await client.post(URL, json=body)

    assert (r.status_code, r.json()) == (403, {"detail": "consent_required"})


async def test_sign_in_is_optional_but_a_bad_token_gets_401(client, auth):
    assert (await client.post(URL, json=TURN, headers=auth("user-a"))).status_code == 200

    r = await client.post(URL, json=TURN, headers={"Authorization": "Bearer nonsense"})

    assert (r.status_code, r.json()) == (401, {"detail": "Invalid token"})


# --- rate limits


async def test_seventh_call_in_a_minute_gets_429_and_another_ip_still_works(client, clock):
    for _ in range(6):
        assert (await client.post(URL, json=TURN)).status_code == 200
    clock.now += 30

    r = await client.post(URL, json=TURN)

    assert r.status_code == 429
    assert r.json() == {"detail": {"code": "rate_limited", "retry_after_s": 30}}
    async with client_at("10.0.0.2") as other:
        assert (await other.post(URL, json=TURN)).status_code == 200
    clock.now += 30
    assert (await client.post(URL, json=TURN)).status_code == 200


async def test_total_limit_applies_across_ips():
    async def call(ip):
        async with client_at(ip) as c:
            return (await c.post(URL, json=TURN)).status_code

    assert [await call(f"10.0.0.{n}") for n in range(10)] == [200] * 10
    assert await call("10.0.0.99") == 429


async def test_daily_limit_per_ip(client, clock, monkeypatch):
    monkeypatch.setattr(limits.settings, "AGENT_PER_IP_PER_DAY", 3)
    for _ in range(3):
        assert (await client.post(URL, json=TURN)).status_code == 200
        clock.now += 61

    r = await client.post(URL, json=TURN)

    assert r.status_code == 429
    assert r.json()["detail"]["retry_after_s"] == 86400 - 3 * 61
    clock.now += 86400
    assert (await client.post(URL, json=TURN)).status_code == 200


def test_limits_default_to_the_plan():
    defaults = Settings(_env_file=None)
    assert defaults.AGENT_PER_IP_PER_MINUTE == 6
    assert defaults.AGENT_PER_IP_PER_DAY == 100
    assert defaults.AGENT_TOTAL_PER_MINUTE == 10


def test_limiter_forgets_old_calls_and_does_not_keep_refused_ones(clock):
    limiter = limits.RateLimiter(clock)
    for n in range(50):
        limiter.retry_after(f"10.0.{n}.1")
    assert len(limiter.calls) == 10  # the other 40 were over the total limit

    clock.now += 86400
    limiter.retry_after("10.0.0.2")

    assert len(limiter.calls) == 1


# --- size limits and validation


async def test_oversized_body_gets_413_before_it_is_parsed(client):
    r = await client.post(URL, content=b"{not json" * 30_000, headers={"Content-Type": "application/json"})

    assert (r.status_code, r.json()) == (413, {"detail": "too_large"})


async def test_oversized_body_without_a_length_gets_413(client):
    async def chunks():
        for _ in range(300):
            yield b"x" * 1024

    r = await client.post(URL, content=chunks(), headers={"Content-Type": "application/json"})

    assert "content-length" not in r.request.headers
    assert (r.status_code, r.json()) == (413, {"detail": "too_large"})


async def test_body_of_exactly_the_limit_is_read(client):
    body = json.dumps(TURN).encode()

    r = await client.post(URL, content=body.ljust(256 * 1024), headers={"Content-Type": "application/json"})

    assert r.status_code == 200


async def test_413_can_be_read_by_the_web_app(client):
    r = await client.post(URL, content=b"x" * 300_000, headers={"Origin": "http://localhost:5555"})

    assert r.status_code == 413
    assert r.headers["access-control-allow-origin"] == "http://localhost:5555"


async def test_other_routes_have_no_body_limit(client):
    r = await client.post("/api/v1/cases", content=b"x" * 2_000_000)

    assert r.status_code != 413


def event(**fields) -> dict:
    return {"id": "t1", "at": "2026-12-31T10:00:00Z", "type": "note", **fields}


@pytest.mark.parametrize("change", [
    {"message": SECRET + "a" * 4000},
    {"document_text": SECRET + "a" * 8000},
    {"history": [{"role": "user", "text": SECRET + "a" * 4000}]},
    {"history": [{"role": "user", "text": SECRET}] * 21},
    {"case": {"timeline": [event(text=SECRET)] * 21}},
    {"case": {"facts": {"patient_name": SECRET + "a" * 200}}},
    {"case": {"facts": {"user_name": SECRET + "a" * 200}}},
    {"case": {"timeline": [event(staff_name=SECRET + "a" * 200)]}},
    {"case": {"facts": {"hospital_type": SECRET}}},
    {"language": SECRET},
])
async def test_422_leaves_out_what_was_submitted(client, change):
    r = await client.post(URL, json={**TURN, **change})

    assert r.status_code == 422
    assert SECRET not in r.text
    for error in r.json()["detail"]:
        assert set(error) == {"type", "loc", "msg"}


async def test_longest_allowed_message_and_history_are_accepted(client):
    body = {**TURN, "message": "a" * 4000, "history": [{"role": "assistant", "text": "a" * 4000}] * 20}

    assert (await client.post(URL, json=body)).status_code == 200


async def test_body_that_is_not_json_is_not_echoed(client):
    r = await client.post(URL, content=SECRET.encode(), headers={"Content-Type": "text/plain"})

    assert r.status_code == 422
    assert SECRET not in r.text


# --- errors, storage, CORS


async def test_failure_in_the_turn_ends_the_stream_cleanly_and_is_not_logged(client, monkeypatch, caplog):
    async def broken(request, db):
        yield StatusEvent(stage="understanding")
        raise ValueError(SECRET)

    monkeypatch.setattr("app.routers.agent.run_turn", broken)
    caplog.set_level(logging.DEBUG)

    r = await client.post(URL, json=TURN)

    assert r.status_code == 200
    assert lines(r)[1:] == [{"type": "error", "code": "internal"}, {"type": "done", "reason": "error"}]
    assert "ValueError" in caplog.text
    assert SECRET not in caplog.text


@pytest.mark.parametrize("ending", ["complete", "failure"])
async def test_the_turn_has_a_database_session_that_is_closed_after_it(client, monkeypatch, ending):
    before = engine.pool.checkedout()
    during = []

    async def turn(request, db):
        await db.scalar(select(1))
        during.append(engine.pool.checkedout())
        if ending == "failure":
            raise ValueError
        yield DoneEvent(reason="complete")

    monkeypatch.setattr("app.routers.agent.run_turn", turn)

    assert (await client.post(URL, json=TURN)).status_code == 200

    assert during == [before + 1]
    assert engine.pool.checkedout() == before


async def test_the_session_is_open_between_lines_and_closed_when_the_reader_leaves(monkeypatch):
    before = engine.pool.checkedout()
    ended = []

    async def turn(request, db):
        try:
            for _ in range(5):
                assert await db.scalar(select(1)) == 1
                yield StatusEvent(stage="searching")
        finally:
            ended.append(engine.pool.checkedout())

    monkeypatch.setattr("app.routers.agent.run_turn", turn)
    stream = agent._lines(AgentRequest(**TURN))

    for _ in range(3):
        assert json.loads(await anext(stream))["stage"] == "searching"
        assert engine.pool.checkedout() == before + 1
    await stream.aclose()

    assert ended == [before + 1]  # the turn ended first, with its session still open
    assert engine.pool.checkedout() == before


async def test_guest_turn_stores_nothing(client, db):
    assert (await client.post(URL, json=TURN)).status_code == 200

    for table in Base.metadata.sorted_tables:
        assert await db.scalar(select(func.count()).select_from(table)) == 0, table.name


@pytest.mark.parametrize("origin", ["http://localhost:5555", "http://127.0.0.1:5555"])
async def test_the_app_origin_gets_a_cors_header(client, origin):
    r = await client.post(URL, json=TURN, headers={"Origin": origin})

    assert r.headers["access-control-allow-origin"] == origin


# --- what reaches the model


@pytest.fixture
def sent(monkeypatch) -> list:
    """Everything that would leave for the chat or embedding model."""
    sent = []
    monkeypatch.delattr(llm_service, "complete")  # the real method again

    async def chat(**kwargs):
        sent.append(kwargs["messages"])
        choice = SimpleNamespace(message=SimpleNamespace(content="ok"), finish_reason="stop")
        return SimpleNamespace(choices=[choice])

    async def embed(**kwargs):
        sent.append(kwargs["input"])
        return SimpleNamespace(data=[SimpleNamespace(index=0, embedding=[0.0] * 768)])

    monkeypatch.setattr(llm_service.client.chat.completions, "create", chat)
    monkeypatch.setattr(embedder.client.embeddings, "create", embed)
    return sent


async def test_names_on_file_never_reach_a_model(client, monkeypatch, sent):
    """Holds even if the turn's own code passes no names."""
    text = "Ramesh Gaikwad is held; Sunil (9876543210) asked sister Kavita Jadhav"

    async def careless(request, db):
        await llm_service.complete([{"role": "user", "content": text}], system_prompt=text)
        await embedder.embed_query(text)
        yield DoneEvent(reason="complete")

    monkeypatch.setattr("app.routers.agent.run_turn", careless)
    case = {
        "facts": {"patient_name": "Ramesh Gaikwad", "user_name": "Sunil"},
        "timeline": [event(staff_name="Kavita Jadhav")],
    }

    r = await client.post(URL, json={**TURN, "case": case})

    assert lines(r) == [{"type": "done", "reason": "complete"}]
    assert len(sent) == 2
    for private in ("Ramesh", "Gaikwad", "Sunil", "9876543210", "Kavita", "Jadhav"):
        assert private not in str(sent)


async def test_one_turn_does_not_redact_with_another_turns_names(client, monkeypatch, sent):
    async def turn(request, db):
        await llm_service.complete([{"role": "user", "content": "Is Sunil there?"}])
        yield DoneEvent(reason="complete")

    monkeypatch.setattr("app.routers.agent.run_turn", turn)

    await client.post(URL, json={**TURN, "case": {"facts": {"user_name": "Sunil"}}})
    await client.post(URL, json=TURN)

    assert "Sunil" not in str(sent[0])
    assert "Sunil" in str(sent[1])


PRIVATE = {
    "on file": ["Ramesh Gaikwad", "Ramesh", "Gaikwad", "Sunil", "Kavita", "Jadhav"],
    "typed": [
        "Vandana", "Kulkarni", "Mahesh", "9876543210", "ABCDE1234F", "12/03/1961", "IP/2026/4471", "Made-up Lane",
        "someone@example.org", "1234 5678 9012", "020-25551234",
    ],
}
MESSAGE = (
    "My mother Vandana Kulkarni is held over the bill, call 9876543210. Ramesh is here too. "
    "Address: 14 Made-up Lane, Pune"
)
DOCUMENT = (
    "Patient Name: Vandana Kulkarni\nDOB: 12/03/1961\nAdmission no: IP/2026/4471\nPAN ABCDE1234F\n"
    "Aadhaar 1234 5678 9012\nDr. Mahesh, 020-25551234, someone@example.org"
)


async def test_no_call_of_a_whole_turn_sends_private_details(client, db, monkeypatch, sent):
    """Every kind of call: two decisions, a broken one, router, embedding, relevance and the claim check."""
    log = IngestionLog(title="Made-up Rules", source_url="https://example.org/r", retrieved_on=date(2026, 12, 29))
    db.add(log)
    await db.flush()
    quote = "A patient shall not be held back for unpaid made-up dues."
    db.add(Chunk(
        source_doc_id=log.job_id, chunk_level=3, chunk_text=f"[1] {quote}", heading="1", section_ref="1",
        state_code="MH", document_type="regulation", in_force=True, embedding=[1.0] * 768, embedding_model="made-up",
    ))
    await db.commit()
    both = {"en": "Ask Ramesh to show the card", "hi": "रमेश से कार्ड दिखाने को कहें"}
    decisions = [
        "not json about Ramesh Gaikwad",
        json.dumps({"action": "search_sources", "query": "Ramesh Gaikwad held for unpaid dues"}),
        json.dumps({
            "action": "finish", "message": both, "steps": [{"when": "now", "text": both}],
            "claims": [{"id": "n1", "kind": "right", "text": both, "passage": 1, "quote": quote}],
        }),
    ]
    kinds = []

    async def chat(**kwargs):
        sent.append(kwargs["messages"])
        system, last = kwargs["messages"][0], kwargs["messages"][-1]["content"]
        if system["content"] == SYSTEM:
            kinds.append("decision")
            content = decisions.pop(0)
        elif system["role"] == "system":
            kinds.append("check")
            content = "{}"
        elif "score its relevance" in last:
            kinds.append("relevance")
            content = '[{"index": 0, "score": 0.9}]'
        else:
            kinds.append("router")
            content = "{}"
        choice = SimpleNamespace(message=SimpleNamespace(content=content), finish_reason="stop")
        return SimpleNamespace(choices=[choice])

    monkeypatch.setattr(llm_service.client.chat.completions, "create", chat)
    case = {
        "facts": {
            "patient_name": "Ramesh Gaikwad", "user_name": "Sunil", "situation": "discharge_held", "state_code": "MH",
            "hospital_name": "Sample Hospital", "hospital_type": "private", "fit_to_leave": "yes", "insurance": "none",
        },
        "timeline": [event(type="staff_reply", staff_name="Kavita Jadhav", text="Kavita said no to Sunil")],
    }
    body = {
        **TURN, "message": MESSAGE, "document_text": DOCUMENT, "case": case,
        "history": [{"role": "user", "text": "I am Sunil, my father is Ramesh"}],
    }

    events = lines(await client.post(URL, json=body))

    assert events[-1] == {"type": "done", "reason": "complete"}
    assert kinds == ["decision", "decision", "router", "relevance", "decision", "check"]
    assert len(sent) == len(kinds) + 1  # and the embedding
    everything = json.dumps(sent, ensure_ascii=False)
    assert [p for group in PRIVATE.values() for p in group if p.lower() in everything.lower()] == []


async def test_a_request_full_of_crafted_names_is_answered_quickly(client, monkeypatch, sent):
    async def chat(**kwargs):
        choice = SimpleNamespace(message=SimpleNamespace(content="not json"), finish_reason="stop")
        return SimpleNamespace(choices=[choice])

    monkeypatch.setattr(llm_service.client.chat.completions, "create", chat)
    name = "a " * 99
    body = {
        **TURN, "message": "a " * 2000, "document_text": "a " * 4000,
        "history": [{"role": "user", "text": "a " * 2000}] * 20,
        "case": {
            "facts": {"patient_name": name + "b", "user_name": name + "c", "state_code": "MH", "hospital_type": "private"},
            "timeline": [event(staff_name=name + chr(100 + n), text="a " * 1000) for n in range(20)],
        },
    }

    start = time.perf_counter()
    response = await client.post(URL, json=body)

    assert lines(response)[-1]["type"] == "done"
    assert time.perf_counter() - start < 3
