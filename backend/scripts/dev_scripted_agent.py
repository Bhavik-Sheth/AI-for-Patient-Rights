"""
Run the real backend with a scripted model, to try the app without a Sarvam key.
Run from backend/: python scripts/dev_scripted_agent.py [--port 8000]

Only the calls that would leave for Sarvam are replaced. The agent loop, redaction, search, claim check
and database are the real ones. The script knows one story: a patient held over an unpaid bill.
It makes a new database, arogyaone_test_scripted, each time it starts, and touches no other.
It needs PostgreSQL but not MinIO, so photos of a case cannot be uploaded to it.
"""
import argparse
import asyncio
import json
import os
import subprocess
import sys
from datetime import date
from pathlib import Path
from types import SimpleNamespace

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.append(os.fspath(BACKEND_DIR))

DATABASE = "arogyaone_test_scripted"
if __name__ == "__main__":
    os.environ["POSTGRES_DB"] = DATABASE  # before app is imported: the engine is built then

from app.agent.prompts import SYSTEM
from app.models.db import Chunk, IngestionLog
from app.services.ingestion.embedder import EMBEDDING_DIM, embedder
from app.services.llm_service import llm_service

CALL_SECONDS = 0.7  # about as long as it takes to see one line arrive after another

RIGHT = "a patient shall not be detained in a hospital for non-payment of dues."
DEADLINE = "a written complaint shall be answered within twenty-four hours."
SAMPLE = f"SAMPLE TEXT, not the official wording: {RIGHT} SAMPLE TEXT, not the official wording: {DEADLINE}"

CLAIMS = [
    {
        "id": "n1", "kind": "right", "quote": f"SAMPLE TEXT, not the official wording: {RIGHT}", "hours": None,
        "text": {
            "en": "The hospital cannot keep a patient back because the bill is unpaid.",
            "hi": "बिल बाकी होने के कारण अस्पताल मरीज़ को रोक कर नहीं रख सकता।",
        },
    },
    {
        "id": "n2", "kind": "deadline", "quote": f"SAMPLE TEXT, not the official wording: {DEADLINE}", "hours": 24,
        "text": {
            "en": "The hospital should answer a written complaint within 24 hours.",
            "hi": "अस्पताल को लिखित शिकायत का जवाब 24 घंटे के अंदर देना चाहिए।",
        },
    },
]
STEPS = [
    {"when": "now", "text": {"en": "Show the desk card at the billing desk", "hi": "बिलिंग काउंटर पर डेस्क कार्ड दिखाएँ"}},
    {"when": "today", "text": {
        "en": "Give a written complaint to the hospital and keep a copy", "hi": "अस्पताल को लिखित शिकायत दें और उसकी कॉपी रखें",
    }},
    {"when": "this_week", "text": {
        "en": "If there is no answer, go to the next person on the list", "hi": "जवाब न मिले तो सूची के अगले व्यक्ति के पास जाएँ",
    }},
]
SAFETY = {"when": "now", "text": {
    "en": "If anyone is in danger, call 112", "hi": "अगर किसी को ख़तरा हो, तो 112 पर फ़ोन करें",
}}
ANSWER = {
    "en": "Scripted answer: start with the desk card. The complaint letter is ready for you to check.",
    "hi": "नमूना जवाब: पहले डेस्क कार्ड दिखाएँ। शिकायत का पत्र तैयार है, उसे देख लें।",
}
FOLLOW_UP = {
    "en": "Scripted answer: I updated the plan. Write down who you spoke to and when.",
    "hi": "नमूना जवाब: मैंने योजना बदल दी है। आपने किससे और कब बात की, यह लिख लें।",
}
NOT_IN_SCRIPT = {
    "en": "Scripted answer: this trial version only knows the story of a patient held over an unpaid bill.",
    "hi": "नमूना जवाब: यह आज़माइशी रूप केवल बिल बाकी होने पर रोके गए मरीज़ की कहानी जानता है।",
}
TOPIC = {"en": "Your question", "hi": "आपका सवाल"}

_THREATS = ("threat", "force", "guard", "धमकी", "ज़बरदस्ती", "जबरदस्ती", "गार्ड")


def decide(told: list[dict]) -> dict:
    """The next action, from the data in the user messages of this turn."""
    case, facts = told[0], {}
    claims, passages = [], None
    for data in told:
        facts = data.get("facts", facts)
        claims = data.get("confirmed_claims", claims)
        passages = data.get("passages", passages)
    message = (case.get("message") or "").lower()

    found = {}
    if "situation" not in facts:
        found["situation"] = "discharge_held"
    if "threatened" not in facts and any(word in message for word in _THREATS):
        found["threatened"] = "yes"
    if found:
        return {"action": "update_case", "facts": found}
    if facts["situation"] != "discharge_held":
        if passages is None:
            return {"action": "search_sources", "query": "sample"}
        return {"action": "finish", "unconfirmed": [TOPIC], "message": NOT_IN_SCRIPT}

    steps = [*([SAFETY] if facts.get("threatened") == "yes" else []), *STEPS]
    if claims:  # a later turn
        return {"action": "finish", "steps": steps, "message": FOLLOW_UP}
    if passages is None:
        return {"action": "search_sources", "query": "patient detained for non-payment of dues, written complaint"}
    if not passages:
        return {"action": "finish", "unconfirmed": [TOPIC], "message": NOT_IN_SCRIPT}
    return {
        "action": "finish", "steps": steps, "message": ANSWER,
        "claims": [{**claim, "passage": passages[0]["passage"]} for claim in CLAIMS],
    }


def check(sent: dict) -> dict:
    """Confirms the script's own statements and nothing else."""
    statements = {claim["text"]["en"]: claim for claim in CLAIMS}
    known = {text["en"] for text in (*(s["text"] for s in (*STEPS, SAFETY)), ANSWER, FOLLOW_UP, NOT_IN_SCRIPT, TOPIC)}
    return {
        "claims": [
            {"id": c["id"], "en": c["en"] in statements, "hi": bool(c["hi"]), "hours": bool(c["hours"])}
            for c in sent["claims"]
        ],
        "texts": [{"id": t["id"], "uncovered": t["en"] not in known, "relies_on": []} for t in sent["texts"]],
    }


async def chat(*, messages: list[dict], **_):
    """In place of Sarvam's chat completions."""
    await asyncio.sleep(CALL_SECONDS)
    last = messages[-1]["content"]
    if messages[0]["content"] == SYSTEM:
        reply = decide([json.loads(m["content"]) for m in messages if m["role"] == "user"])
    elif messages[0]["role"] == "system":
        reply = check(json.loads(last))
    elif "score its relevance" in last:
        reply = [{"index": n, "score": 0.9} for n in range(20)]
    else:
        reply = {"query_type": "SIMPLE_LOOKUP"}
    content = json.dumps(reply, ensure_ascii=False)
    return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=content), finish_reason="stop")])


async def embed(*, input: list[str], **_):
    """In place of Sarvam's embeddings: the same vector for everything."""
    return SimpleNamespace(data=[SimpleNamespace(index=n, embedding=[1.0] * EMBEDDING_DIM) for n in range(len(input))])


def install() -> None:
    llm_service.client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=chat)))
    embedder.client = SimpleNamespace(embeddings=SimpleNamespace(create=embed))


async def add_sample(db) -> None:
    log = IngestionLog(
        title="Sample source (not a real document)", publisher="Nobody", source_url="https://example.org/sample-source",
        retrieved_on=date(2026, 12, 31), status="complete",
    )
    db.add(log)
    await db.flush()
    db.add(Chunk(
        source_doc_id=log.job_id, chunk_level=3, chunk_text=f"[Sample section] {SAMPLE}", heading="Sample section",
        section_ref="Sample section", state_code="ALL", document_type="regulation", in_force=True,
        embedding=[1.0] * EMBEDDING_DIM, embedding_model="scripted",
    ))
    await db.commit()


async def make_database() -> None:
    """A new database with the current schema and the sample source."""
    import asyncpg

    from app.config import settings
    from app.database import AsyncSessionLocal, engine

    if engine.url.database != DATABASE:
        raise SystemExit(f"Refusing to run: the database must be {DATABASE}, not {engine.url.database}")
    connection = await asyncpg.connect(
        user=settings.POSTGRES_USER, password=settings.POSTGRES_PASSWORD, host=settings.POSTGRES_HOST,
        port=settings.POSTGRES_PORT, database="postgres",
    )
    try:
        await connection.execute(f"DROP DATABASE IF EXISTS {DATABASE} WITH (FORCE)")
        await connection.execute(f"CREATE DATABASE {DATABASE} TEMPLATE template0")
    finally:
        await connection.close()
    subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], cwd=BACKEND_DIR, check=True)
    async with AsyncSessionLocal() as db:
        await add_sample(db)
    await engine.dispose()  # its connections belong to this event loop, not the server's


if __name__ == "__main__":
    args_parser = argparse.ArgumentParser()
    args_parser.add_argument("--port", type=int, default=8000)
    args = args_parser.parse_args()

    asyncio.run(make_database())
    install()

    import uvicorn

    from app.main import app

    print("ANSWERS ARE SCRIPTED. The source is a sample, not a real rule. Nothing is sent to a model.", flush=True)
    uvicorn.run(app, host="127.0.0.1", port=args.port, lifespan="off")  # the startup only makes MinIO buckets
