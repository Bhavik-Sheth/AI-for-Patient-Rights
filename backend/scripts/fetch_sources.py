"""
Download the official files listed in sources/manifest.json into sources/files/, which git ignores.
Run from backend/: python scripts/fetch_sources.py [--only ID]
Needs no database or key. Then: python scripts/load_sources.py --check

A file is kept only if its SHA-256 is the manifest's, as the loader demands. One that differs is saved beside
its place as <name>.changed, for a person to compare: the publisher may have changed the text, so do not just
copy the new hash into the manifest. A file already in place is not downloaded again.
"""
import argparse
import asyncio
import hashlib
import os
import sys
from pathlib import Path

import httpx

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.append(os.fspath(BACKEND_DIR))

from app.services.ingestion.source_loader import Source, SourceError, load_manifest

LARGEST = 50 * 1024 * 1024  # bytes
ATTEMPTS = 3
TIMEOUT = httpx.Timeout(60, connect=20)
# Some of these sites refuse a client that does not say it accepts pages
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; fetch_sources)", "Accept": "text/html,application/pdf,*/*"}


def _sha256(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


async def _download(client: httpx.AsyncClient, source: Source) -> bytes:
    for attempt in range(ATTEMPTS):
        try:
            content = bytearray()
            async with client.stream("GET", source.url) as response:
                response.raise_for_status()
                async for part in response.aiter_bytes():
                    content += part
                    if len(content) > LARGEST:
                        raise SourceError(f"{source.id}: over {LARGEST // 1024 // 1024} MB")
            return bytes(content)
        except httpx.HTTPStatusError as e:
            if e.response.status_code < 500 or attempt == ATTEMPTS - 1:
                raise SourceError(f"{source.id}: the site answered {e.response.status_code}") from None
        except httpx.HTTPError as e:
            if attempt == ATTEMPTS - 1:
                raise SourceError(f"{source.id}: {type(e).__name__} from {source.url}") from None
        await asyncio.sleep(2 ** attempt)
    raise AssertionError("unreachable")


async def fetch(client: httpx.AsyncClient, source: Source, files_dir: Path) -> str:
    """Put the source's file in place. Returns what was done; raises SourceError if it could not be."""
    path = (files_dir / source.file).resolve()
    if not path.is_relative_to(files_dir.resolve()):
        raise SourceError(f"{source.id}: {source.file} is outside {files_dir}")
    if path.is_file() and _sha256(path.read_bytes()) == source.sha256:
        return "already here"

    content = await _download(client, source)
    path.parent.mkdir(parents=True, exist_ok=True)
    if _sha256(content) != source.sha256:
        changed = path.with_name(path.name + ".changed")
        changed.write_bytes(content)
        raise SourceError(f"{source.id}: not the file the manifest describes (SHA-256 differs), saved as {changed}")
    partial = path.with_name(path.name + ".part")
    partial.write_bytes(content)
    partial.replace(path)  # never half a file under the real name
    return f"{len(content) / 1e6:.2f} MB"


async def main() -> int:
    args_parser = argparse.ArgumentParser()
    args_parser.add_argument("--only", metavar="ID", help="fetch one source")
    args = args_parser.parse_args()

    sources = load_manifest(BACKEND_DIR / "sources" / "manifest.json")
    if args.only:
        sources = [s for s in sources if s.id == args.only]
        if not sources:
            print(f"No source {args.only!r} in the manifest", file=sys.stderr)
            return 2

    files_dir = BACKEND_DIR / "sources" / "files"
    async with httpx.AsyncClient(follow_redirects=True, timeout=TIMEOUT, headers=HEADERS) as client:
        results = await asyncio.gather(*(fetch(client, s, files_dir) for s in sources), return_exceptions=True)
    failed = 0
    for source, result in zip(sources, results):
        if isinstance(result, SourceError):
            failed += 1
            print(result, file=sys.stderr)
        elif isinstance(result, BaseException):
            raise result
        else:
            print(f"{source.id}: {result}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
