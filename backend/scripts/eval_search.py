"""
Run the search questions through the full pipeline over the loaded sources (M2 Task 7, step 2).
Run from backend/ after scripts/load_sources.py, with SARVAM_API_KEY set: python scripts/eval_search.py
Passes when every expected passage is in the top 3 and the three misleading cases hold.
"""
import asyncio
import json
import os
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.append(os.fspath(BACKEND_DIR))

from app.config import settings
from app.database import AsyncSessionLocal
from app.services.ingestion.source_loader import load_manifest
from app.services.retrieval.retrieval_service import retrieval_service

TOP = 3


def rank_of(chunks: list, title: str, ref: str) -> int | None:
    """The place of the expected passage, 1 being first; None if it is not in the top 3."""
    for rank, chunk in enumerate(chunks[:TOP], 1):
        if (chunk.source_title, chunk.section_ref) == (title, ref):
            return rank
    return None


async def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")  # a Windows console cannot print every character
    if not settings.SARVAM_API_KEY:
        print("SARVAM_API_KEY is not set; nothing was sent.")
        return 2
    titles = {s.id: s.title for s in load_manifest(BACKEND_DIR / "sources" / "manifest.json")}
    questions = json.loads((BACKEND_DIR / "tests" / "eval" / "questions.json").read_text(encoding="utf-8"))

    async def search(db, question, state_code, hospital_type):
        return (await retrieval_service.retrieve_full(
            question, state_code, db, hospital_type=hospital_type, allow_web=False, citable_only=True
        )).chunks

    missed = []
    async with AsyncSessionLocal() as db:
        for q in questions:
            chunks = await search(db, q["question"], q["state_code"], q["hospital_type"])
            rank = rank_of(chunks, titles[q["source"]], q["ref"])
            if rank is None:
                missed.append(q["id"])
                print(f"MISS  {q['id']}: {q['question']}")
                continue
            chunk = chunks[rank - 1]
            print(f"#{rank}    {q['id']}: {q['question']}\n      {chunk.quote}\n      {chunk.source_url}")

        # Misleading cases: the Maharashtra private-hospital rule on detention must not be offered
        wrongly_offered = 0
        for state_code, hospital_type in (("MH", "government"), ("KA", "private")):
            chunks = await search(db, questions[0]["question"], state_code, hospital_type)
            offered = any(c.section_ref == "11-M" for c in chunks)
            wrongly_offered += offered
            print(f"{'FAIL' if offered else 'PASS'}  11-M for a {hospital_type} hospital in {state_code}")
        chunks = await search(db, "Must they give me an itemised bill?", "MH", "private")
        claimed = any("itemised" in c.chunk_text.lower() or "itemized" in c.chunk_text.lower() for c in chunks)
        wrongly_offered += claimed
        print(f"{'FAIL' if claimed else 'PASS'}  no passage claims a right to an itemised bill")

    print(f"\n{len(questions) - len(missed)} of {len(questions)} in the top {TOP}, missed {missed}")
    return 1 if missed or wrongly_offered else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
