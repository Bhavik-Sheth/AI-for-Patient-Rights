"""The claim check. Every source and passage here is made up."""
import json
import uuid
from datetime import date

import pytest
from sqlalchemy import delete

from app.agent.contract import Facts, LText
from app.agent.verify import ProposedClaim, check, still_valid
from app.models.db import Chunk, IngestionLog
from app.services.llm_service import LLMUnavailable, llm_service

QUOTE = "A patient shall not be held back for unpaid made-up dues."
DEADLINE_QUOTE = "A written complaint shall be answered within 24 hours."
PASSAGE = f"Made-up clause. {QUOTE} {DEADLINE_QUOTE}"
MH_PRIVATE = Facts(state_code="MH", hospital_type="private")


class FakeModel:
    """Approves everything unless a test says otherwise."""

    def __init__(self):
        self.calls = []
        self.claim_verdicts = {}  # claim id -> fields to change
        self.text_verdicts = {}  # text key -> fields to change
        self.reply = None  # sent as is
        self.error = None

    async def __call__(self, messages, system_prompt="", **kwargs):
        self.calls.append({"messages": messages, "system_prompt": system_prompt, **kwargs})
        if self.error:
            raise self.error
        if self.reply is not None:
            return self.reply
        sent = self.sent()
        return json.dumps({
            "claims": [
                {"id": c["id"], "en": True, "hi": True, "hours": True, **self.claim_verdicts.get(c["id"], {})}
                for c in sent["claims"]
            ],
            "texts": [
                {"id": t["id"], "uncovered": False, "relies_on": [], **self.text_verdicts.get(t["id"], {})}
                for t in sent["texts"]
            ],
        })

    def sent(self):
        return json.loads(self.calls[-1]["messages"][-1]["content"])


@pytest.fixture(autouse=True)
def model(monkeypatch):
    fake = FakeModel()
    monkeypatch.setattr(llm_service, "complete", fake)
    return fake


async def store(db, text=PASSAGE, *, heading="Rule 1: made-up heading", log=None, **fields) -> str:
    """Store one made-up passage and return its chunk ID."""
    log = IngestionLog(**{
        "title": "Made-up Rules", "source_url": "https://example.org/rules.pdf",
        "retrieved_on": date(2026, 12, 29), **(log or {}),
    })
    db.add(log)
    await db.flush()
    chunk = Chunk(**{
        "chunk_id": uuid.uuid4(), "source_doc_id": log.job_id, "chunk_level": 3,
        "chunk_text": f"[{heading}] {text}", "heading": heading, "section_ref": "1", "page": 3,
        "state_code": "MH", "applies_to": ["private", "charitable"], "document_type": "regulation",
        "in_force": True, "embedding": [1.0] * 768, "embedding_model": "made-up", **fields,
    })
    db.add(chunk)
    await db.commit()
    return str(chunk.chunk_id)


def proposed(chunk_id, quote=QUOTE, *, kind="right", hours=None, en="They cannot keep you for the bill.", hi="बिल के लिए रोक नहीं सकते।"):
    return ProposedClaim(kind=kind, text=LText(en=en, hi=hi), chunk_id=chunk_id, quote=quote, hours=hours)


async def run(db, claims, texts=None, facts=MH_PRIVATE, names=()):
    return await check(db, claims, texts or {}, facts, names)


def assert_rejected(result, claim):
    assert result.claims == []
    assert result.rejected == [claim]


# --- a claim that passes -------------------------------------------------------

async def test_a_supported_claim_passes_with_its_source_from_the_database(db, model):
    chunk_id = await store(db)
    claim = proposed(chunk_id)

    result = await run(db, [claim], names=["Asha Rao"])

    [passed] = result.claims
    assert result.rejected == []
    assert (passed.kind, passed.text, passed.quote, passed.hours) == ("right", claim.text, QUOTE, None)
    assert passed.source.model_dump(mode="json") == {
        "chunk_id": chunk_id, "title": "Made-up Rules", "section": "1",
        "url": "https://example.org/rules.pdf#page=3", "checked_on": "2026-12-29",
    }
    uuid.UUID(passed.id)
    [call] = model.calls
    assert call["names"] == ["Asha Rao"]
    assert call["json_mode"] is True
    assert QUOTE not in call["system_prompt"]  # source text goes in as data only


async def test_the_quote_shown_is_the_sources_own_words(db):
    chunk_id = await store(db, "The “made-up”  clinic\nshall keep the patient’s file safe.")

    result = await run(db, [proposed(chunk_id, 'The "made-up" clinic shall keep the patient\'s file')])

    assert result.claims[0].quote == "The “made-up”  clinic\nshall keep the patient’s file"


async def test_the_same_claim_keeps_its_id_in_a_later_turn(db):
    chunk_id = await store(db)

    first = await run(db, [proposed(chunk_id)])
    again = await run(db, [proposed(chunk_id, en="You cannot be held over the bill.")])

    assert first.claims[0].id == again.claims[0].id


async def test_two_statements_from_one_quote_get_two_ids(db):
    chunk_id = await store(db)

    result = await run(db, [proposed(chunk_id), proposed(chunk_id, en="You may leave."), proposed(chunk_id)])

    assert len(result.claims) == 2
    assert len({c.id for c in result.claims}) == 2


async def test_a_rule_for_every_state_and_hospital_fits_an_unknown_case(db):
    chunk_id = await store(db, state_code="ALL", applies_to=None)

    result = await run(db, [proposed(chunk_id)], facts=Facts())

    assert len(result.claims) == 1


# --- 1: stored, in-force source ------------------------------------------------

@pytest.mark.parametrize(
    "fields",
    [
        {"in_force": False},
        {"in_force": None},
        {"document_type": "case_law"},
        {"document_type": "web_scraped"},
        {"chunk_level": 2},  # a summary is not the source's words
        {"log": {"source_url": None}},
        {"log": {"title": None}},
        {"log": {"retrieved_on": None}},
    ],
    ids=["not in force", "force unknown", "case law", "web page", "summary", "no link", "no title", "no date"],
)
async def test_a_source_that_cannot_be_cited_is_rejected(db, model, fields):
    claim = proposed(await store(db, **fields))

    assert_rejected(await run(db, [claim]), claim)
    assert model.calls == []


@pytest.mark.parametrize("chunk_id", [str(uuid.uuid4()), "web_123", "1", ""])
async def test_a_chunk_that_is_not_stored_is_rejected(db, chunk_id):
    await store(db)
    claim = proposed(chunk_id)

    assert_rejected(await run(db, [claim]), claim)


# --- 2: fits the case ----------------------------------------------------------

@pytest.mark.parametrize(
    "facts",
    [
        Facts(state_code="KA", hospital_type="private"),
        Facts(state_code=None, hospital_type="private"),
        Facts(state_code="MH", hospital_type="government"),
        Facts(state_code="MH", hospital_type="unknown"),
        Facts(state_code="MH", hospital_type=None),
    ],
    ids=["another state", "state not known", "government hospital", "unknown type", "type not asked"],
)
async def test_a_rule_that_does_not_fit_the_case_is_rejected(db, facts):
    claim = proposed(await store(db))

    assert_rejected(await run(db, [claim], facts=facts), claim)


async def test_a_passage_with_no_state_fits_no_case(db):
    claim = proposed(await store(db, state_code=None))

    assert_rejected(await run(db, [claim], facts=Facts(hospital_type="private")), claim)


# --- 3: a real quote -----------------------------------------------------------

@pytest.mark.parametrize(
    "quote",
    [
        "A patient shall not be held back for any made-up dues.",  # altered
        "shall not be held",  # under 20 characters
        "made-up heading] Made-up clause.",
        "Rule 1: made-up heading",  # our label, not the source's words
        "atient shall not be held back for unpaid made-up dues.",  # starts inside a word
        "A written complaint shall be answered within 2",  # ends inside a number
    ],
    ids=["altered", "too short", "into the heading", "heading", "mid-word start", "mid-number end"],
)
async def test_a_quote_the_source_does_not_have_is_rejected(db, quote):
    claim = proposed(await store(db), quote)

    assert_rejected(await run(db, [claim]), claim)


# --- 4: the model says the quote supports it -----------------------------------

async def test_a_planted_unsupported_claim_is_rejected(db, model):
    chunk_id = await store(db)
    good = proposed(chunk_id)
    planted = proposed(chunk_id, en="The bill is cancelled.")
    model.claim_verdicts[1] = {"en": False}

    result = await run(db, [good, planted])

    assert [c.text for c in result.claims] == [good.text]
    assert result.rejected == [planted]


async def test_unsupported_hindi_is_dropped_and_the_claim_kept(db, model):
    claim = proposed(await store(db))
    model.claim_verdicts[0] = {"hi": False}

    result = await run(db, [claim])

    assert result.claims[0].text == LText(en=claim.text.en, hi=None)


async def test_hours_the_quote_does_not_set_reject_the_claim(db, model):
    claim = proposed(await store(db), DEADLINE_QUOTE, kind="deadline", hours=48, en="Answer due in 48 hours.")
    model.claim_verdicts[0] = {"hours": False}

    assert_rejected(await run(db, [claim]), claim)
    [sent] = model.sent()["claims"]
    assert (sent["hours"], sent["quote"]) == (48, DEADLINE_QUOTE)


async def test_a_supported_deadline_keeps_its_hours(db):
    claim = proposed(await store(db), DEADLINE_QUOTE, kind="deadline", hours=24, en="Answer due in 24 hours.")

    result = await run(db, [claim])

    assert result.claims[0].hours == 24


async def test_only_a_deadline_carries_hours(db):
    result = await run(db, [proposed(await store(db), hours=24)])

    assert result.claims[0].hours is None


@pytest.mark.parametrize("hours", [0, -24])
async def test_a_time_limit_of_no_time_is_rejected(db, hours):
    claim = proposed(await store(db), DEADLINE_QUOTE, kind="deadline", hours=hours)

    assert_rejected(await run(db, [claim]), claim)


async def test_a_model_that_is_down_confirms_nothing(db, model):
    claim = proposed(await store(db))
    model.error = LLMUnavailable("down")

    result = await run(db, [claim], {"p1": LText(en="Keep a copy.")})

    assert_rejected(result, claim)
    assert result.ok_texts == set()


@pytest.mark.parametrize(
    "reply",
    [
        "not json",
        "[]",
        "{}",
        '{"claims": [], "texts": [{"id": "p1", "uncovered": false, "relies_on": []}]}',
        '{"claims": [{"id": 0, "en": true}], "texts": []}',
        '{"claims": [{"id": 0, "en": "true"}], "texts": [{"id": "p1", "uncovered": false, "relies_on": []}]}',
        '{"claims": [{"id": 0, "en": true}, {"id": 0, "en": false}],'
        ' "texts": [{"id": "p1", "uncovered": false, "relies_on": []}]}',
        '{"claims": [{"id": 0, "en": true}], "texts": [{"id": "p1", "uncovered": false}]}',
    ],
    ids=["not json", "a list", "empty", "claim missing", "text missing", "a string for yes", "two verdicts",
         "field missing"],
)
async def test_a_bad_or_incomplete_reply_confirms_nothing(db, model, reply):
    claim = proposed(await store(db))
    model.reply = reply

    result = await run(db, [claim], {"p1": LText(en="Keep a copy.")})

    assert_rejected(result, claim)
    assert result.ok_texts == set()


async def test_null_for_a_verdict_that_does_not_apply_is_accepted(db, model):
    claim = proposed(await store(db))
    model.reply = (
        '{"claims": [{"id": 0, "en": true, "hi": null, "hours": null}],'
        ' "texts": [{"id": "p1", "uncovered": false, "relies_on": null}]}'
    )

    result = await run(db, [claim], {"p1": LText(en="Keep a copy.")})

    assert [c.text for c in result.claims] == [LText(en=claim.text.en, hi=None)]
    assert result.ok_texts == {"p1"}


async def test_null_hours_does_not_confirm_a_time_limit(db, model):
    claim = proposed(await store(db), DEADLINE_QUOTE, kind="deadline", hours=24, en="Answer due in 24 hours.")
    model.claim_verdicts[0] = {"hours": None}

    assert_rejected(await run(db, [claim]), claim)


# --- other texts ---------------------------------------------------------------

async def test_a_plan_step_stating_an_uncited_right_is_not_ok(db, model):
    model.text_verdicts["p2"] = {"uncovered": True}
    texts = {"p1": LText(en="Keep a copy."), "p2": LText(en="You may refuse to pay.", hi="आप मना कर सकते हैं।")}

    result = await run(db, [], texts)

    assert result.ok_texts == {"p1"}
    assert model.sent()["texts"][1] == {"id": "p2", "en": "You may refuse to pay.", "hi": "आप मना कर सकते हैं।"}


async def test_a_text_leaning_on_a_rejected_claim_is_not_ok(db, model):
    chunk_id = await store(db)
    model.claim_verdicts[1] = {"en": False}
    model.text_verdicts = {"p1": {"relies_on": [0]}, "p2": {"relies_on": [1]}}
    texts = {"p1": LText(en="Show the card."), "p2": LText(en="Say the bill is cancelled.")}

    result = await run(db, [proposed(chunk_id), proposed(chunk_id, en="The bill is cancelled.")], texts)

    assert result.ok_texts == {"p1"}


async def test_nothing_to_check_makes_no_model_call(db, model):
    result = await run(db, [])

    assert (result.claims, result.rejected, result.ok_texts) == ([], [], set())
    assert model.calls == []


# --- claims the app sends back -------------------------------------------------

async def test_still_valid_keeps_a_claim_and_reads_its_source_again(db, model):
    [claim] = (await run(db, [proposed(await store(db))])).claims
    model.calls.clear()
    sent_back = claim.model_copy(update={"source": claim.source.model_copy(update={"url": "https://example.org/x"})})

    assert await still_valid(db, [sent_back], MH_PRIVATE) == [claim]
    assert model.calls == []


async def test_still_valid_drops_a_claim_whose_chunk_was_deleted(db):
    [claim] = (await run(db, [proposed(await store(db))])).claims
    await db.execute(delete(Chunk))
    await db.commit()

    assert await still_valid(db, [claim], MH_PRIVATE) == []


async def test_still_valid_drops_a_claim_that_no_longer_fits_or_quotes(db):
    [claim] = (await run(db, [proposed(await store(db))])).claims

    assert await still_valid(db, [claim], Facts(state_code="MH", hospital_type="government")) == []
    altered = claim.model_copy(update={"quote": "A patient need never pay any made-up dues."})
    assert await still_valid(db, [altered], MH_PRIVATE) == []
