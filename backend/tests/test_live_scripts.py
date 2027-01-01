"""The live-check scripts run from end to end with a fake model, so they will not fail on the day a key arrives."""
import json
from types import SimpleNamespace

import pytest

from app.agent.facts import missing_questions
from app.config import settings
from app.services.ingestion.embedder import embedder
from app.services.llm_service import llm_service
from scripts import check_agent_live, dev_scripted_agent, eval_search

CASES = check_agent_live.load_cases()
UPDATE = {"action": "update_case", "facts": {"situation": "discharge_held"}}


def reply(content=None, call=None):
    calls = [SimpleNamespace(function=SimpleNamespace(name=call[0], arguments=call[1]))] if call else None
    message = SimpleNamespace(content=content, tool_calls=calls)
    return SimpleNamespace(choices=[SimpleNamespace(message=message, finish_reason="stop")])


@pytest.fixture
def model(monkeypatch):
    """Answers every request with the same update_case, and records what was asked."""
    sent = []

    async def create(**request):
        sent.append(request)
        if "tools" in request:
            return reply(call=("update_case", json.dumps({"facts": UPDATE["facts"]})))
        return reply(json.dumps(UPDATE))

    monkeypatch.setattr(llm_service, "client", SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create))))
    return sent


def test_the_cases_are_ten_in_each_language_and_name_real_actions():
    assert [c["language"] for c in CASES["choose"]].count("en") == 10
    assert [c["language"] for c in CASES["choose"]].count("hi") == 10
    for case in CASES["choose"]:
        assert set(case["expected"]) <= set(check_agent_live.ACTIONS), case["id"]


def test_a_live_turn_is_not_stopped_by_a_missing_fact():
    for case in CASES["turns"]:
        facts = check_agent_live.request_of(case).case.facts
        assert missing_questions(facts) == [], case["id"]


@pytest.mark.parametrize("mode", check_agent_live.MODES)
async def test_each_way_of_asking_is_scored(mode, model):
    case = {"id": "x", "language": "en", "message": "They will not let us leave", "expected": ["update_case"]}

    valid, right, seconds = await check_agent_live.choose(mode, case)

    assert (valid, right) == (True, True) and seconds >= 0


async def test_a_reply_that_is_no_action_is_scored_as_invalid(monkeypatch):
    async def create(**request):
        return reply("I think you should complain")

    monkeypatch.setattr(llm_service, "client", SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create))))

    valid, right, _ = await check_agent_live.choose("json", CASES["choose"][0])

    assert (valid, right) == (False, False)


async def test_details_are_redacted_in_every_mode(model):
    case = {"id": "x", "language": "en", "message": "Call me on 9876543210", "expected": ["update_case"]}

    for mode in check_agent_live.MODES:
        await check_agent_live.choose(mode, case)

    assert len(model) == len(check_agent_live.MODES)
    assert "9876543210" not in json.dumps(model)


def test_a_passage_is_ranked_by_source_and_section():
    chunks = [SimpleNamespace(source_title="A", section_ref="1"), SimpleNamespace(source_title="B", section_ref="2")]

    assert eval_search.rank_of(chunks, "B", "2") == 2
    assert eval_search.rank_of(chunks, "A", "2") is None


async def test_whole_turns_are_printed_with_their_claims(db, monkeypatch, capsys):
    monkeypatch.setattr(dev_scripted_agent, "CALL_SECONDS", 0)
    monkeypatch.setattr(llm_service, "client", SimpleNamespace(
        chat=SimpleNamespace(completions=SimpleNamespace(create=dev_scripted_agent.chat))
    ))
    monkeypatch.setattr(embedder, "client", SimpleNamespace(
        embeddings=SimpleNamespace(create=dev_scripted_agent.embed)
    ))
    await dev_scripted_agent.add_sample(db)

    assert await check_agent_live.turns(CASES["turns"][:1]) == 0

    printed = capsys.readouterr().out
    assert "CLAIM " in printed and "https://example.org/sample-source" in printed and "done " in printed


async def test_the_search_evaluation_reports_ranks_and_misses(db, monkeypatch, capsys):
    """Nothing is loaded here, so every question is a miss."""
    monkeypatch.setattr(settings, "SARVAM_API_KEY", "fake")
    monkeypatch.setattr(llm_service, "client", SimpleNamespace(
        chat=SimpleNamespace(completions=SimpleNamespace(create=dev_scripted_agent.chat))
    ))
    monkeypatch.setattr(embedder, "client", SimpleNamespace(
        embeddings=SimpleNamespace(create=dev_scripted_agent.embed)
    ))
    await dev_scripted_agent.add_sample(db)

    assert await eval_search.main() == 1

    printed = capsys.readouterr().out
    assert "MISS  1:" in printed and "in the top 3" in printed and "PASS  11-M" in printed


async def test_the_comparison_passes_when_json_mode_is_valid_often_enough(model, monkeypatch, capsys):
    monkeypatch.setattr(check_agent_live, "LEAST_VALID", 2)

    assert await check_agent_live.compare(CASES["choose"][:2]) == 0

    assert "json   valid 2/2  right 2/2" in capsys.readouterr().out
