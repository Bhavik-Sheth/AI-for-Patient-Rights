"""The backend that plays the lead story without a key (scripts/dev_scripted_agent.py)."""
import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from app.agent import limits
from app.services.ingestion.embedder import embedder
from app.services.llm_service import llm_service

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "dev_scripted_agent.py"
ANSWERS = {
    "state_code": "MH", "hospital_name": "Sample Hospital", "hospital_type": "private", "fit_to_leave": "yes",
    "insurance": "none",
}


@pytest.fixture
async def scripted(monkeypatch, db):
    spec = importlib.util.spec_from_file_location("dev_scripted_agent", SCRIPT)
    script = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(script)
    monkeypatch.setattr(script, "CALL_SECONDS", 0)
    monkeypatch.setattr(llm_service, "client", llm_service.client)  # both are put back after the test
    monkeypatch.setattr(embedder, "client", embedder.client)
    monkeypatch.setattr(limits, "limiter", limits.RateLimiter())
    script.install()
    await script.add_sample(db)
    return script


@pytest.mark.parametrize("language,message", [
    ("en", "They won't let my father go until we pay"), ("hi", "बिल के लिए मेरे पिता को रोक रखा है"),
])
async def test_the_lead_story(client, scripted, language, message):
    async def turn(message, **case):
        body = {"language": language, "consent": True, "message": message, "case": case}
        response = await client.post("/api/v1/agent", json=body)
        return [json.loads(line) for line in response.text.splitlines()]

    asked = await turn(message, facts={})
    assert [e["field"] for e in asked if e["type"] == "question"] == list(ANSWERS)
    facts = {"situation": "discharge_held", **ANSWERS}

    answered = await turn(None, facts=facts)
    kinds = [e["type"] for e in answered if e["type"] not in ("status", "step")]
    assert kinds == ["claim", "claim", "plan", "message", "desk_card", "ladder", "draft", "action", "done"]
    assert answered[-1]["reason"] == "complete"
    claims = [e["claim"] for e in answered if e["type"] == "claim"]
    assert all("SAMPLE TEXT" in c["quote"] and "not a real document" in c["source"]["title"] for c in claims)

    plan = next(e["steps"] for e in answered if e["type"] == "plan")
    later = await turn("The guard threatened us", facts=facts, claims=claims, plan=plan)
    assert next(e["patch"] for e in later if e["type"] == "facts") == {"threatened": "yes"}
    assert "112" in next(e["steps"] for e in later if e["type"] == "plan")[0]["text"]["en"]
    assert next(e["rungs"] for e in later if e["type"] == "ladder")[0]["phone"] == "112"


async def test_another_situation_confirms_nothing(client, scripted):
    facts = {**ANSWERS, "situation": "records_refused"}

    r = await client.post("/api/v1/agent", json={"language": "en", "consent": True, "case": {"facts": facts}})

    kinds = [json.loads(line)["type"] for line in r.text.splitlines()]
    assert "claim" not in kinds and "unconfirmed" in kinds


def test_it_refuses_any_other_database():
    code = (
        "import asyncio, runpy; script = runpy.run_path(r'" + str(SCRIPT) + "'); asyncio.run(script['make_database']())"
    )
    environment = {**os.environ, "POSTGRES_DB": "somebodys_data", "POSTGRES_PORT": "1"}  # nothing listens there

    result = subprocess.run([sys.executable, "-c", code], env=environment, capture_output=True, text=True)

    assert result.returncode != 0
    assert "Refusing to run" in result.stderr and "somebodys_data" in result.stderr
