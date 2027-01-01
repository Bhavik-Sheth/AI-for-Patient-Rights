"""
Source loader: cuts the passages listed in the manifest word for word from the saved official
files and stores each beside its link. No chat model reads the text.
"""
import hashlib
import json
import uuid
from bisect import bisect_right
from datetime import date, datetime, time, timezone
from html.parser import HTMLParser
from pathlib import Path

import pymupdf
from pydantic import BaseModel, Field, ValidationError
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models.db.chunk import Chunk
from app.models.db.ingestion_log import IngestionLog
from app.services.ingestion.chunker import HierarchicalChunker
from app.services.ingestion.embedder import embedder

# A tag that starts a new line on the page, so the words on either side of it are separate
_BLOCKS = {
    "address", "article", "aside", "blockquote", "br", "caption", "dd", "div", "dl", "dt", "footer",
    "h1", "h2", "h3", "h4", "h5", "h6", "header", "hr", "li", "main", "nav", "ol", "p", "pre",
    "section", "table", "tbody", "td", "tfoot", "th", "thead", "tr", "ul",
}


class SourceError(Exception):
    """A manifest entry or its file cannot be loaded exactly as listed."""


class Passage(BaseModel):
    ref: str
    heading: str
    page: int | None = None
    start: str = Field(min_length=1)
    end: str = Field(min_length=1)
    tags: list[str]


class Source(BaseModel):
    id: str
    file: str
    sha256: str
    title: str
    publisher: str
    url: str = Field(min_length=1)
    retrieved_on: date
    effective_date: date | None = None
    state_code: str
    applies_to: list[str] | None = None  # None means every kind of hospital
    document_type: str
    in_force: bool  # required: only a source marked true here can back a claim
    ocr_fixes: dict[str, str] = {}
    passages: list[Passage]


class _HTMLText(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts: list[str] = []
        self.hidden = False

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self.hidden = True
        elif tag in _BLOCKS:
            self.parts.append(" ")

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self.hidden = False
        elif tag in _BLOCKS:
            self.parts.append(" ")

    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(data)


def load_manifest(path: str | Path) -> list[Source]:
    sources = []
    for item in json.loads(Path(path).read_text(encoding="utf-8")):
        try:
            sources.append(Source.model_validate(item))
        except ValidationError as e:
            problems = "; ".join(f"{'.'.join(map(str, x['loc']))}: {x['msg']}" for x in e.errors())
            raise SourceError(f"{item.get('id')}: {problems}") from None
    return sources


def _pages(path: Path) -> list[str]:
    """The text of each page of a PDF, or of a web page as one page."""
    if path.suffix.lower() == ".pdf":
        with pymupdf.open(path) as document:
            return [page.get_text() for page in document]
    parser = _HTMLText()
    parser.feed(path.read_text(encoding="utf-8"))
    parser.close()
    return ["".join(parser.parts)]


def _spaced(text: str) -> str:
    return " ".join(text.split())


def extract(source: Source, files_dir: str | Path) -> list[tuple[Passage, str]]:
    """Cut each listed passage from the source's file. Only spacing and `ocr_fixes` differ from it."""
    path = Path(files_dir) / source.file
    if not path.is_file():
        raise SourceError(f"{source.id}: no file at {path}")
    if hashlib.sha256(path.read_bytes()).hexdigest() != source.sha256:
        raise SourceError(f"{source.id}: SHA-256 of {source.file} differs from the manifest")

    text, page_starts = "", []
    for page in _pages(path):
        page_starts.append(len(text))
        page = _spaced(page)
        for wrong, right in source.ocr_fixes.items():
            page = page.replace(wrong, right)
        if page:
            text += page + " "

    found = []
    for passage in source.passages:
        where = f"{source.id} {passage.ref}"
        start, end = _spaced(passage.start), _spaced(passage.end)
        at = text.find(start)
        if at < 0:
            raise SourceError(f"{where}: start not found")
        if text.find(start, at + 1) >= 0:
            raise SourceError(f"{where}: start found more than once")
        # The page goes into the link shown to the user
        if passage.page and bisect_right(page_starts, at) != passage.page:
            raise SourceError(f"{where}: start is not on page {passage.page}")
        stop = text.find(end, max(at, at + len(start) - len(end)))
        if stop < 0:
            raise SourceError(f"{where}: end not found")
        found.append((passage, text[at:stop + len(end)]))
    return found


async def load_source(db: AsyncSession, source: Source, files_dir: str | Path) -> int:
    """Store the source's passages in place of what was stored for its link. Returns the number of chunks."""
    window = HierarchicalChunker()._sliding_window
    rows = [
        (passage, f"[{passage.heading}] {part}")
        for passage, words in extract(source, files_dir)
        for part in window(words)
    ]
    # Embed first: if it fails, the old copy stays
    vectors = await embedder.embed_documents([chunk_text for _, chunk_text in rows])

    old = select(IngestionLog.job_id).where(IngestionLog.source_url == source.url)
    await db.execute(delete(Chunk).where(Chunk.source_doc_id.in_(old)))
    await db.execute(delete(IngestionLog).where(IngestionLog.source_url == source.url))
    job_id = uuid.uuid4()
    db.add(IngestionLog(
        job_id=job_id, filename=source.file, status="complete", chunks_created=len(rows),
        completed_at=datetime.now(timezone.utc), file_hash=source.sha256, title=source.title,
        publisher=source.publisher, source_url=source.url, retrieved_on=source.retrieved_on,
    ))
    await db.flush()  # the chunks refer to it
    effective_date = source.effective_date and datetime.combine(source.effective_date, time(), timezone.utc)
    db.add_all([
        Chunk(
            source_doc_id=job_id, chunk_level=3, chunk_text=chunk_text, heading=passage.heading,
            page=passage.page, applies_to=source.applies_to, source_law=source.title,
            section_ref=passage.ref, state_code=source.state_code, topic_tags=passage.tags,
            document_type=source.document_type, effective_date=effective_date,
            in_force=source.in_force,
            embedding=vector, embedding_model=settings.SARVAM_EMBEDDING_MODEL,
        )
        for (passage, chunk_text), vector in zip(rows, vectors)
    ])
    await db.commit()
    return len(rows)
