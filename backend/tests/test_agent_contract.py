import json

import pytest
from pydantic import TypeAdapter, ValidationError
from sqlalchemy import select, text

from app.agent.contract import AgentRequest, CaseFile, Event, FactsEvent, MessageEvent, to_line
from app.models.db import Case, Chunk

EVENT = TypeAdapter(Event)

SOURCE = (
    '{"chunk_id":"…","title":"…","section":"11-M","url":"https://…","checked_on":"2026-12-29"}'
)
# The example stream of the API contract (lead story, second turn)
EXAMPLE_STREAM = [
    '{"type":"status","stage":"understanding"}',
    '{"type":"status","stage":"searching"}',
    '{"type":"step","step":{"id":"s1","at":"2026-12-31T10:00:02+05:30","tool":"search_sources",'
    '"summary":"Searched: patient detained for unpaid bill","ok":true}}',
    '{"type":"status","stage":"checking"}',
    '{"type":"claim","claim":{"id":"c1","kind":"right","text":{"en":"…","hi":"…"},"quote":"…",'
    '"hours":null,"source":' + SOURCE + "}}",
    '{"type":"plan","steps":[{"id":"p1","when":"now","text":{"en":"Show the desk card at the billing desk",'
    '"hi":"…"},"claim_ids":["c1"],"done":false}]}',
    '{"type":"desk_card","card":{"id":"d1","title":{"en":"…","hi":"…"},"lines":[{"en":"…","hi":"…"}],'
    '"claim_ids":["c1"],"quote":"…","source":' + SOURCE + "}}",
    '{"type":"done","reason":"complete"}',
]
# The event types the example does not show
OTHER_LINES = [
    '{"type":"facts","patch":{"state_code":"MH","bill_amount":50000}}',
    '{"type":"question","id":"q1","field":"fit_to_leave","text":{"en":"…","hi":null},'
    '"options":[{"value":"yes","label":{"en":"Yes","hi":"…"}}]}',
    '{"type":"question","id":"q2","field":null,"text":{"en":"…","hi":null},"options":[]}',
    '{"type":"claims_removed","ids":["c1"]}',
    '{"type":"unconfirmed","topic":{"en":"…","hi":null},"helpline_ids":["emergency","insurance"]}',
    '{"type":"ladder","rungs":[{"id":"r1","order":1,"who":{"en":"…","hi":null},"how":{"en":"…","hi":null},'
    '"move_up_when":{"en":"…","hi":null},"phone":null,"url":null,"checked_on":null}]}',
    '{"type":"draft","draft":{"id":"w1","to":"…","subject":"…","body":"Line one\\nLine two","claim_ids":[]}}',
    '{"type":"action","action":{"id":"a1","type":"start_timer","label":{"en":"…","hi":null},'
    '"payload":{"basis":"legal","claim_id":"c1","hours":24,"ask_start":{"en":"…","hi":null},'
    '"then":{"en":"…","hi":null}}}}',
    '{"type":"message","text":{"en":"…","hi":"अस्पताल"}}',
    '{"type":"error","code":"model_unavailable"}',
]

# What the Flutter app sends: every fact is present, null when not asked
FACTS = {
    "state_code": "MH", "city": None, "hospital_name": "Sample Hospital", "hospital_type": "private",
    "fit_to_leave": "yes", "under_treatment": "unknown", "threatened": "no", "insurance": "none",
    "situation": "discharge_held", "patient_name": None, "user_name": None, "relation": "father",
    "bill_amount": 50000, "incident_at": None,
}
CLAIM = {
    "id": "c1", "kind": "right", "text": {"en": "Made up", "hi": None}, "quote": "Made-up words", "hours": None,
    "source": {"chunk_id": "x", "title": "Made-up Rules", "section": None, "url": "https://example.org/r.pdf",
               "checked_on": "2026-12-29"},
}
STEP = {"id": "p1", "when": "now", "text": {"en": "Ask", "hi": None}, "claim_ids": [], "done": False}
NOTE = {"id": "t1", "at": "2026-12-31T04:30:00.000Z", "type": "note", "text": "Made up", "staff_name": None,
        "photo_id": None, "attachment_id": None}
TURN = {"role": "user", "text": "Made up"}


def request(**overrides) -> dict:
    body = {
        "language": "en", "consent": True, "message": "They will not let my father go", "document_text": None,
        "case": {"facts": FACTS, "claims": [CLAIM], "plan": [STEP], "timeline": [NOTE]},
        "history": [TURN],
    }
    return {**body, **overrides}


def case_of(**lists) -> dict:
    return {"facts": {}, **lists}


@pytest.mark.parametrize("line", EXAMPLE_STREAM + OTHER_LINES)
def test_stream_line_parses_and_is_written_back_the_same(line):
    written = to_line(EVENT.validate_json(line))
    assert written.endswith(b"\n") and written.count(b"\n") == 1
    assert json.loads(written) == json.loads(line)


def test_an_event_made_by_the_server_carries_its_type():
    line = to_line(MessageEvent(text={"en": "Line one\nLine two"}))
    assert json.loads(line) == {"type": "message", "text": {"en": "Line one\nLine two", "hi": None}}


def test_a_facts_patch_carries_only_the_facts_it_changes():
    line = to_line(FactsEvent(patch={"city": "Pune"}))
    assert json.loads(line) == {"type": "facts", "patch": {"city": "Pune"}}


def test_case_file_keeps_an_unknown_top_level_field():
    sent = {
        "schema": 1, "case_id": "11111111-1111-1111-1111-111111111111", "title": "Made up",
        "created_at": "2026-12-31T04:30:00Z", "facts": FACTS, "claims": [CLAIM], "plan": [STEP],
        "desk_cards": [], "ladder": [], "drafts": [],
        "timers": [{"id": "m1", "action_id": "a1", "started_at": "2026-12-31T04:30:00Z",
                    "due_at": "2027-01-01T04:30:00Z", "text": {"en": "Made up", "hi": None}, "state": "running"}],
        "timeline": [{**NOTE, "at": "2026-12-31T04:30:00Z"}],
        "messages": [{"at": "2026-12-31T04:30:00Z", "role": "assistant", "text": "Made up"}],
        "agent_steps": [],
        "actions": [{"id": "a1", "type": "call", "label": {"en": "Call", "hi": None}, "payload": {"phone": "112"}}],
        "from_a_newer_app": {"nested": [1, None]},
    }
    saved = CaseFile.model_validate(sent).model_dump(mode="json")
    assert saved == sent
    assert CaseFile.model_validate(saved).model_dump(mode="json") == sent


def test_a_request_as_the_app_sends_it_is_accepted():
    parsed = AgentRequest.model_validate(request())
    assert parsed.case.facts.bill_amount == 50000
    assert parsed.case.claims[0].source.checked_on.isoformat() == "2026-12-29"


def test_a_request_without_consent_is_read_as_not_consented():
    # The route turns this into 403, not a 422
    assert AgentRequest.model_validate({"language": "hi"}).consent is False


def test_a_message_of_4000_characters_is_accepted():
    assert AgentRequest.model_validate(request(message="a" * 4000))


@pytest.mark.parametrize(
    "overrides",
    [
        {"message": "a" * 4001},
        {"document_text": "a" * 8001},
        {"history": [{"role": "user", "text": "a" * 4001}]},
        {"history": [TURN] * 21},
        {"case": case_of(claims=[CLAIM] * 31)},
        {"case": case_of(plan=[STEP] * 31)},
        {"case": case_of(timeline=[NOTE] * 21)},
        {"language": "mr"},
    ],
    ids=["message", "document", "history item", "history", "claims", "plan", "timeline", "language"],
)
def test_a_request_over_a_limit_is_rejected(overrides):
    with pytest.raises(ValidationError):
        AgentRequest.model_validate(request(**overrides))


@pytest.mark.parametrize("field", ["hospital_type", "fit_to_leave", "threatened", "insurance", "situation"])
def test_a_fact_outside_its_list_is_rejected(field):
    with pytest.raises(ValidationError):
        AgentRequest.model_validate(request(case=case_of(facts={field: "trust"})))


async def test_a_case_starts_without_a_case_file(db):
    db.add(Case(case_id="made-up-case"))
    await db.commit()
    db.expire_all()
    case = (await db.execute(select(Case))).scalar_one()
    assert (case.case_file, case.file_version) == (None, 0)


async def test_an_emptied_case_file_is_sql_null(db):
    db.add(Case(case_id="made-up-case", case_file=None))
    await db.commit()
    assert (await db.execute(text("SELECT case_file IS NULL FROM cases"))).scalar_one() is True


async def test_a_passage_is_not_in_force_until_it_is_marked(db):
    db.add(Chunk(chunk_level=3, chunk_text="Made up.", embedding=[1.0] * 768, embedding_model="embeddinggemma-2"))
    await db.commit()
    assert (await db.execute(select(Chunk.in_force))).scalar_one() is None
