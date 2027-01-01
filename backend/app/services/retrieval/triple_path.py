"""
Triple-path retriever implementing:
  Path 1 — PG full-text search, matching any word of the question
  Path 2 — pgvector dense search
  Path 3 — pgvector metadata-filtered dense search
Results are merged by rank and deduplicated by chunk_id.
Errors are raised: the caller runs each path in a savepoint and skips a failed one.
"""
from dataclasses import dataclass, field
from datetime import date, datetime
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import Text, cast, func, literal_column, or_, select
from sqlalchemy.dialects.postgresql import TSQUERY
from app.models.db.chunk import Chunk, citation_url
from app.models.db.ingestion_log import IngestionLog

# The kinds a passage can be limited to; any other answer leaves every passage in
HOSPITAL_TYPES = {"private", "charitable", "government"}
NOT_CITABLE = ("case_law", "web_scraped")  # document types no claim may rest on
RRF_K = 60  # reciprocal rank fusion's usual constant


@dataclass
class ScoredChunk:
    chunk_id: str
    chunk_text: str
    score: float
    source_law: str | None = None
    section_ref: str | None = None
    state_code: str | None = None
    topic_tags: list[str] = field(default_factory=list)
    authority: str | None = None
    document_type: str | None = None
    # What is shown to the user as the citation
    quote: str | None = None
    url: str | None = None
    source_title: str | None = None
    publisher: str | None = None
    page: int | None = None
    effective_date: datetime | None = None
    retrieved_on: date | None = None
    # Whether a claim may cite it, and for which kinds of hospital (None: all)
    in_force: bool | None = None
    applies_to: list[str] | None = None


async def _search(
    db: AsyncSession,
    score,
    order_by,
    state_code: str | None,
    hospital_type: str | None,
    top_k: int,
    *filters,
    citable_only: bool = False,
) -> list[ScoredChunk]:
    """The best passages for this state and kind of hospital.

    With citable_only, just those a claim may cite: in force, and never a rule limited to some kinds of
    hospital when this one's kind is not known.
    """
    stmt = (
        select(Chunk, IngestionLog, score.label("score"))
        .outerjoin(IngestionLog, Chunk.source_doc_id == IngestionLog.job_id)
        .where(Chunk.chunk_level == 3, *filters)
    )
    if state_code:
        stmt = stmt.where(Chunk.state_code.in_([state_code, "ALL"]))
    kind = (hospital_type or "").lower()
    if kind in HOSPITAL_TYPES:
        stmt = stmt.where(or_(Chunk.applies_to.is_(None), Chunk.applies_to.any(kind)))
    if citable_only:
        stmt = stmt.where(
            Chunk.in_force.is_(True),
            or_(Chunk.document_type.is_(None), Chunk.document_type.not_in(NOT_CITABLE)),
        )
        if kind not in HOSPITAL_TYPES:
            stmt = stmt.where(Chunk.applies_to.is_(None))

    result = await db.execute(stmt.order_by(order_by).limit(top_k))
    return [
        ScoredChunk(
            chunk_id=str(chunk.chunk_id),
            chunk_text=chunk.chunk_text,
            score=float(score),
            source_law=chunk.source_law,
            section_ref=chunk.section_ref,
            state_code=chunk.state_code,
            topic_tags=chunk.topic_tags or [],
            authority=chunk.authority,
            document_type=chunk.document_type,
            # Only a manifest source, which has a title, is cut word for word; an upload's text is the parser's
            quote=chunk.quote if source and source.title else None,
            url=citation_url(source.source_url, chunk.page) if source else None,
            source_title=source.title if source else None,
            publisher=source.publisher if source else None,
            page=chunk.page,
            effective_date=chunk.effective_date,
            retrieved_on=source.retrieved_on if source else None,
            in_force=chunk.in_force,
            applies_to=chunk.applies_to,
        )
        for chunk, source, score in result
    ]


class SparseRetriever:
    async def retrieve(
        self,
        query: str,
        db: AsyncSession,
        state_code: str | None,
        top_k: int = 10,
        hospital_type: str | None = None,
        citable_only: bool = False,
    ) -> list[ScoredChunk]:
        # A question rarely has all its words in one passage, so "and" becomes "or"
        words = func.plainto_tsquery(literal_column("'english'"), query)
        any_word = cast(func.replace(cast(words, Text), "&", "|"), TSQUERY)
        score = func.ts_rank_cd(Chunk.chunk_text_ts, any_word)
        return await _search(
            db, score, score.desc(), state_code, hospital_type, top_k,
            Chunk.chunk_text_ts.bool_op("@@")(any_word), citable_only=citable_only,
        )


class DenseRetriever:
    async def _by_distance(
        self,
        query_embedding: list[float],
        db: AsyncSession,
        state_code: str | None,
        hospital_type: str | None,
        top_k: int,
        *filters,
        citable_only: bool = False,
    ) -> list[ScoredChunk]:
        distance = Chunk.embedding.cosine_distance(query_embedding)
        return await _search(
            db, 1 - distance, distance, state_code, hospital_type, top_k, *filters, citable_only=citable_only
        )

    async def retrieve_dense(
        self,
        query_embedding: list[float],
        db: AsyncSession,
        state_code: str | None,
        top_k: int,
        hospital_type: str | None = None,
        citable_only: bool = False,
    ) -> list[ScoredChunk]:
        return await self._by_distance(query_embedding, db, state_code, hospital_type, top_k, citable_only=citable_only)

    async def retrieve_metadata_filtered(
        self,
        query_embedding: list[float],
        db: AsyncSession,
        state_code: str | None,
        topic_tags: list[str],
        top_k: int,
        hospital_type: str | None = None,
        citable_only: bool = False,
    ) -> list[ScoredChunk]:
        if not topic_tags:
            return []  # it would repeat the vector path and count every passage twice
        tagged = Chunk.topic_tags.overlap(topic_tags)
        return await self._by_distance(
            query_embedding, db, state_code, hospital_type, top_k, tagged, citable_only=citable_only
        )


def merge_paths(*path_results: list[ScoredChunk]) -> list[ScoredChunk]:
    """
    Union by chunk_id, ordered by reciprocal rank: the paths' own scores are on different scales.
    """
    merged: dict[str, ScoredChunk] = {}
    scores: dict[str, float] = {}
    for path in path_results:
        for rank, chunk in enumerate(path, start=1):
            merged.setdefault(chunk.chunk_id, chunk)
            scores[chunk.chunk_id] = scores.get(chunk.chunk_id, 0.0) + 1 / (RRF_K + rank)

    for chunk_id, chunk in merged.items():
        chunk.score = scores[chunk_id]
    return sorted(merged.values(), key=lambda c: c.score, reverse=True)


sparse_retriever = SparseRetriever()
dense_retriever = DenseRetriever()
