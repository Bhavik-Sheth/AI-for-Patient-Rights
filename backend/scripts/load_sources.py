"""
Load the official passages listed in sources/manifest.json, reading the files from sources/files/.
Run from backend/: python scripts/load_sources.py [--check] [--only ID]
--check only cuts the passages from the files and prints them, with no database or API key.
"""
import argparse
import asyncio
import os
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.append(os.fspath(BACKEND_DIR))

from app.database import AsyncSessionLocal
from app.services.ingestion.source_loader import SourceError, extract, load_manifest, load_source


async def main() -> int:
    args_parser = argparse.ArgumentParser()
    args_parser.add_argument("--check", action="store_true", help="print the passages; store nothing")
    args_parser.add_argument("--only", metavar="ID", help="load one source")
    args = args_parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")  # a Windows console cannot print every character

    sources = load_manifest(BACKEND_DIR / "sources" / "manifest.json")
    if args.only:
        sources = [s for s in sources if s.id == args.only]
        if not sources:
            print(f"No source {args.only!r} in the manifest", file=sys.stderr)
            return 2

    files_dir = BACKEND_DIR / "sources" / "files"
    failed = 0
    for source in sources:
        try:
            if args.check:
                for passage, words in extract(source, files_dir):
                    print(f"\n{source.id} {passage.ref} (page {passage.page}, {len(words.split())} words)\n{words}")
            else:
                async with AsyncSessionLocal() as db:
                    print(f"{source.id}: {await load_source(db, source, files_dir)} chunks")
        except SourceError as e:
            failed += 1
            print(e, file=sys.stderr)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
