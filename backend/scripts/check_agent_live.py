"""
Live checks of the case agent with Sarvam (M3 Task 8). All cases are made up.
Run from backend/ with SARVAM_API_KEY set (training opt-out on):
  python scripts/check_agent_live.py            how well it picks an action, three ways of asking
  python scripts/check_agent_live.py --turns    whole turns over the loaded sources, for a person to read
--turns needs the database with the sources loaded: python scripts/load_sources.py
"""
import argparse
import asyncio
import json
import os
import statistics
import sys
import time
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.append(os.fspath(BACKEND_DIR))

from pydantic import ValidationError

from app.agent import loop
from app.agent.contract import AgentRequest
from app.agent.prompts import SYSTEM
from app.config import settings
from app.database import AsyncSessionLocal
from app.services.llm_service import LLMUnavailable, llm_service

MODES = ("json", "schema", "tools")
MODELS = (loop.UpdateCase, loop.AskUser, loop.SearchSources, loop.Finish)
ACTIONS = ("update_case", "ask_user", "search_sources", "finish")
LEAST_VALID = 18  # of the 20, for JSON mode as built
MAX_TOKENS = 4096  # as the agent asks for


def load_cases() -> dict:
    return json.loads((BACKEND_DIR / "tests" / "data" / "m3_cases.json").read_text(encoding="utf-8"))


def request_of(case: dict) -> AgentRequest:
    return AgentRequest(
        language=case["language"], consent=True, message=case["message"],
        document_text=case.get("document_text"), case={"facts": case.get("facts", {})},
    )


def _tool(model) -> dict:
    schema = model.model_json_schema()
    name = schema["properties"].pop("action")["const"]
    schema["required"] = [field for field in schema.get("required", []) if field != "action"]
    return {"type": "function", "function": {"name": name, "description": f"The {name} action", "parameters": schema}}


async def _ask(mode: str, messages: list[dict]) -> str:
    """The model's decision as JSON text."""
    if mode == "json":
        return await llm_service.complete(messages, SYSTEM, json_mode=True, max_tokens=MAX_TOKENS)
    # llm_service has no schema or tool support, so its redaction is used and its client called directly
    request, _ = llm_service._build_request(messages, SYSTEM, False, MAX_TOKENS, 0.0, ())
    if mode == "schema":
        schema = loop._DECISION.json_schema()
        request["response_format"] = {"type": "json_schema", "json_schema": {"name": "decision", "schema": schema}}
    else:
        request |= {"tools": [_tool(model) for model in MODELS], "tool_choice": "required"}
    message = (await llm_service.client.chat.completions.create(**request)).choices[0].message
    if mode == "schema":
        return message.content or ""
    call = message.tool_calls[0].function
    return json.dumps({**json.loads(call.arguments), "action": call.name})


async def choose(mode: str, case: dict) -> tuple[bool, bool, float]:
    """Whether the reply was one action, whether it was a right one, and how long it took."""
    messages = [loop._data(loop._Turn(request_of(case), None)._case())]
    start = time.monotonic()
    try:
        decision = loop._DECISION.validate_json(await _ask(mode, messages))
    except ValidationError:
        return False, False, time.monotonic() - start
    except Exception as e:
        # Type only: a provider's error body can echo the request text
        print(f"  {mode} {case['id']}: {type(e).__name__}", file=sys.stderr)
        return False, False, time.monotonic() - start
    return True, decision.action in case["expected"], time.monotonic() - start


async def compare(cases: list[dict]) -> int:
    failed = False
    for mode in MODES:
        results = []
        for case in cases:
            valid, right, seconds = await choose(mode, case)
            results.append((valid, right, seconds))
            if not right:
                print(f"  {mode} {case['id']}: {'wrong action' if valid else 'not a valid action'}")
        valid, right = (sum(r[n] for r in results) for n in (0, 1))
        median = statistics.median(r[2] for r in results)
        print(f"{mode:<6} valid {valid}/{len(cases)}  right {right}/{len(cases)}  median {median:.1f} s")
        failed = failed or (mode == "json" and valid < LEAST_VALID)
    if failed:
        print(f"JSON mode is under {LEAST_VALID} valid replies: look at this before anything else.")
    return 1 if failed else 0


async def turns(cases: list[dict]) -> int:
    """RT-1: print what each whole turn showed. Each quote has to be compared with the official page."""
    errors = 0
    for case in cases:
        print(f"\n=== {case['id']}: {case['message']}")
        start, first = time.monotonic(), None
        async with AsyncSessionLocal() as db:
            async for event in loop.run_turn(request_of(case), db):
                first = first or time.monotonic() - start
                if event.type == "claim":
                    claim = event.claim
                    print(f"CLAIM {claim.text.en}\n  quote: {claim.quote}\n  {claim.source.title}, "
                          f"{claim.source.section}\n  {claim.source.url}")
                elif event.type == "unconfirmed":
                    print(f"UNCONFIRMED {event.topic.en}")
                elif event.type == "question":
                    print(f"QUESTION {event.text.en}")
                elif event.type == "plan":
                    print("\n".join(f"STEP ({step.when}) {step.text.en}" for step in event.steps))
                elif event.type == "message":
                    print(f"MESSAGE {event.text.en}" + (f"\n  {event.text.hi}" if case["language"] == "hi" else ""))
                elif event.type == "error":
                    errors += 1
                    print(f"ERROR {event.code}")
        print(f"first line {first:.1f} s, done {time.monotonic() - start:.1f} s")
    return 1 if errors else 0


async def main() -> int:
    args_parser = argparse.ArgumentParser()
    args_parser.add_argument("--turns", action="store_true", help="run whole turns over the loaded sources")
    args = args_parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")  # a Windows console cannot print every character

    if not settings.SARVAM_API_KEY:
        print("SARVAM_API_KEY is not set; nothing was sent.")
        return 2
    cases = load_cases()
    return await (turns(cases["turns"]) if args.turns else compare(cases["choose"]))


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
