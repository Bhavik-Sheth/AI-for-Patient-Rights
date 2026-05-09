"""
Dual-write indexer: writes chunk metadata to PostgreSQL and vectors to Qdrant.
Idempotent: ON CONFLICT DO UPDATE for PG, upsert for Qdrant.
"""
import uuid
import logging
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.dialects.postgresql import insert as pg_insert
from qdrant_client import AsyncQdrantClient
from qdrant_client.models import PointStruct, VectorParams, Distance
from app.config import settings
from app.models.db.chunk import Chunk

logger = logging.getLogger(__name__)

VECTOR_DIM = 1024


class Indexer:
    def __init__(self):
        self._qdrant: AsyncQdrantClient | None = None

    @property
    def qdrant(self) -> AsyncQdrantClient:
        if self._qdrant is None:
            self._qdrant = AsyncQdrantClient(
                host=settings.QDRANT_HOST,
                port=settings.QDRANT_PORT,
            )
        return self._qdrant

    async def ensure_collection(self):
        """Create Qdrant collection if it doesn't exist."""
        try:
            collections = await self.qdrant.get_collections()
            existing = [c.name for c in collections.collections]
            if settings.QDRANT_COLLECTION not in existing:
                await self.qdrant.create_collection(
                    collection_name=settings.QDRANT_COLLECTION,
                    vectors_config=VectorParams(size=VECTOR_DIM, distance=Distance.COSINE),
                )
                logger.info(f"Created Qdrant collection: {settings.QDRANT_COLLECTION}")
        except Exception as e:
            logger.warning(f"Could not ensure Qdrant collection: {e}")

    async def index_chunks(
        self,
        db: AsyncSession,
        chunks_with_meta: list[dict],
        source_doc_id: str | None,
    ) -> list[str]:
        """
        Index a list of chunks into both PG and Qdrant.
        
        Each item in chunks_with_meta must have:
          - chunk_id (str UUID)
          - chunk_text (str)
          - chunk_level (int)
          - parent_chunk_id (str UUID | None)
          - embedding (list[float])
          - metadata (dict from metadata_extractor)
          - qdrant_point_id (str UUID) — same as chunk_id

        Returns list of indexed chunk_ids.
        """
        pg_rows = []
        qdrant_points = []

        for c in chunks_with_meta:
            chunk_uuid = uuid.UUID(c["chunk_id"])
            qdrant_uuid = uuid.UUID(c.get("qdrant_point_id", c["chunk_id"]))
            meta = c.get("metadata", {})

            pg_rows.append({
                "chunk_id": chunk_uuid,
                "source_doc_id": uuid.UUID(source_doc_id) if source_doc_id else None,
                "chunk_level": c["chunk_level"],
                "parent_chunk_id": uuid.UUID(c["parent_chunk_id"]) if c.get("parent_chunk_id") else None,
                "chunk_text": c["chunk_text"],
                "source_law": meta.get("source_law"),
                "section_ref": meta.get("section_ref"),
                "state_code": meta.get("state_code"),
                "topic_tags": meta.get("topic_tags") or [],
                "authority": meta.get("authority"),
                "enforcement_level": meta.get("enforcement_level"),
                "document_type": meta.get("document_type"),
                "embedding_model": settings.NVIDIA_NIM_EMBEDDING_MODEL,
                "qdrant_point_id": qdrant_uuid,
            })

            payload = {
                "chunk_id": str(chunk_uuid),
                "chunk_level": c["chunk_level"],
                "parent_chunk_id": c.get("parent_chunk_id"),
                "source_law": meta.get("source_law"),
                "section_ref": meta.get("section_ref"),
                "state_code": meta.get("state_code"),
                "topic_tags": meta.get("topic_tags") or [],
                "authority": meta.get("authority"),
                "enforcement_level": meta.get("enforcement_level"),
                "document_type": meta.get("document_type"),
            }
            qdrant_points.append(
                PointStruct(id=str(qdrant_uuid), vector=c["embedding"], payload=payload)
            )

        # PG upsert
        if pg_rows:
            stmt = pg_insert(Chunk.__table__).values(pg_rows)
            stmt = stmt.on_conflict_do_update(
                index_elements=["chunk_id"],
                set_={
                    "chunk_text": stmt.excluded.chunk_text,
                    "embedding_model": stmt.excluded.embedding_model,
                },
            )
            await db.execute(stmt)
            await db.commit()

        # Qdrant upsert
        if qdrant_points:
            try:
                await self.qdrant.upsert(
                    collection_name=settings.QDRANT_COLLECTION,
                    points=qdrant_points,
                )
            except Exception as e:
                logger.error(f"Qdrant upsert failed: {e}")

        return [c["chunk_id"] for c in chunks_with_meta]


indexer = Indexer()
