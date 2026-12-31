"""
Live check of the Sarvam calls the app relies on, in English and Hindi. All text is made up.
Run from backend/ with SARVAM_API_KEY set (training opt-out on): python scripts/smoke_sarvam.py
"""
import asyncio
import json
import os
import re
import sys

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.config import settings
from app.services.ingestion.embedder import EMBEDDING_DIM, embedder
from app.services.llm_service import MIN_MAX_TOKENS, llm_service

TOOL = {
    "type": "function",
    "function": {
        "name": "find_authority",
        "description": "Find the authority that hears medical complaints in an Indian state",
        "parameters": {
            "type": "object",
            "properties": {"state_code": {"type": "string", "description": "Two-letter state code"}},
            "required": ["state_code"],
        },
    },
}

PROMPTS = {
    "English": {
        "plain": "In one sentence, what is a hospital discharge summary?",
        "json": 'The made-up bill was 5000 rupees. Reply only with JSON: {"amount_rupees": <number>}',
        "embed": "Can a hospital refuse to give a patient their medical records?",
        "tool": "Use the tool to find who hears medical complaints in the state with code MH.",
    },
    "Hindi": {
        "plain": "एक वाक्य में हिंदी में बताइए कि अस्पताल का डिस्चार्ज सारांश क्या होता है।",
        "json": 'काल्पनिक बिल 5000 रुपये का था। केवल JSON में उत्तर दें: {"amount_rupees": <संख्या>}',
        "embed": "क्या अस्पताल मरीज़ को उसके मेडिकल रिकॉर्ड देने से मना कर सकता है?",
        "tool": "टूल का उपयोग करके पता करें कि MH कोड वाले राज्य में चिकित्सा शिकायतें कौन सुनता है।",
    },
}


async def plain(language: str, prompt: str) -> None:
    reply = await llm_service.complete([{"role": "user", "content": prompt}])
    if language == "Hindi" and not re.search(r"[\u0900-\u097F]", reply):
        raise ValueError("reply is not in Hindi")


async def json_reply(language: str, prompt: str) -> None:
    reply = await llm_service.complete([{"role": "user", "content": prompt}], json_mode=True)
    if int(json.loads(reply)["amount_rupees"]) != 5000:
        raise ValueError("wrong amount in JSON")


async def embed(language: str, prompt: str) -> None:
    vector = await embedder.embed_query(prompt)
    if len(vector) != EMBEDDING_DIM:
        raise ValueError(f"vector has {len(vector)} numbers")


async def tool(language: str, prompt: str) -> None:
    # llm_service has no tool support yet, so call its client directly
    response = await llm_service.client.chat.completions.create(
        model=settings.SARVAM_MODEL,
        messages=[{"role": "user", "content": prompt}],
        tools=[TOOL],
        max_tokens=MIN_MAX_TOKENS,
        temperature=0.0,
        reasoning_effort="low",
    )
    calls = response.choices[0].message.tool_calls or []
    if len(calls) != 1 or calls[0].function.name != "find_authority":
        raise ValueError("expected one find_authority call")
    if not json.loads(calls[0].function.arguments).get("state_code"):
        raise ValueError("tool call has no state_code")


async def main() -> int:
    if not settings.SARVAM_API_KEY:
        print("SARVAM_API_KEY is not set; nothing was sent.")
        return 2

    checks = {"plain": plain, "json": json_reply, "embed": embed, "tool": tool}
    failed = 0
    for language, prompts in PROMPTS.items():
        for name, check in checks.items():
            try:
                await check(language, prompts[name])
                print(f"PASS  {language:<8} {name}")
            except Exception as e:
                failed += 1
                cause = e.__cause__ or e
                print(f"FAIL  {language:<8} {name}: {type(cause).__name__}: {cause}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
