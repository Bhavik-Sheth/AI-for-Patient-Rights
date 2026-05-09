"""
Legal graph builder: extracts entities and relationships from L2 section chunks
using Groq Llama 8B. Writes to legal_entities and legal_relationships PG tables.
"""
import json
import logging
import uuid
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.dialects.postgresql import insert as pg_insert
import groq
from app.config import settings
from app.models.db.legal_entity import LegalEntity
from app.models.db.legal_relationship import LegalRelationship

logger = logging.getLogger(__name__)

GRAPH_EXTRACTION_PROMPT = """From this Indian legal text, extract entities and relationships.
Respond ONLY as valid JSON. No preamble.

{
  "entities": [
    {"type": "law|right|authority|enforcement_body", "name": "exact name", "description": "one sentence"}
  ],
  "relationships": [
    {"from": "entity name", "to": "entity name",
     "type": "GRANTS_RIGHT|ENFORCED_BY|SUPERSEDES|APPLIES_IN_STATE|REFERENCES_CASE",
     "state_code": "MH|ALL|null"}
  ]
}

Text: {chunk_text}
"""


class GraphBuilder:
    def __init__(self):
        self._client = None

    @property
    def client(self):
        if self._client is None:
            self._client = groq.AsyncGroq(api_key=settings.GROQ_API_KEY or "dummy")
        return self._client

    async def extract_and_store(self, db: AsyncSession, l2_chunks: list[dict]) -> None:
        """
        Extract entities and relationships from L2 section chunks and persist them.
        Run per-document after chunking.
        """
        for chunk in l2_chunks:
            text = chunk.get("summary") or chunk.get("chunk_text", "")
            if not text:
                continue
            try:
                extracted = await self._extract(text)
                await self._store(db, extracted)
            except Exception as e:
                logger.warning(f"Graph extraction failed for chunk: {e}")

    async def _extract(self, chunk_text: str) -> dict:
        prompt = GRAPH_EXTRACTION_PROMPT.format(chunk_text=chunk_text[:3000])
        try:
            response = await self.client.chat.completions.create(
                model=settings.GROQ_MODEL,
                messages=[{"role": "user", "content": prompt}],
                response_format={"type": "json_object"},
                max_tokens=600,
                temperature=0.0,
            )
            return json.loads(response.choices[0].message.content)
        except Exception as e:
            logger.warning(f"Graph LLM call failed: {e}")
            return {"entities": [], "relationships": []}

    async def _store(self, db: AsyncSession, extracted: dict) -> None:
        entities = extracted.get("entities", [])
        relationships = extracted.get("relationships", [])

        # Build name → UUID map for entity lookup
        name_to_id: dict[str, uuid.UUID] = {}

        for ent in entities:
            if not ent.get("name"):
                continue
            entity_id = uuid.uuid4()
            stmt = pg_insert(LegalEntity.__table__).values(
                entity_id=entity_id,
                entity_type=ent.get("type", "law"),
                name=ent["name"],
                description=ent.get("description"),
                state_code=None,
                metadata_json={},
            ).on_conflict_do_nothing(index_elements=["name"])
            await db.execute(stmt)
            # Fetch the actual ID in case it already existed
            from sqlalchemy import select
            result = await db.execute(
                select(LegalEntity.entity_id).where(LegalEntity.name == ent["name"])
            )
            row = result.scalar_one_or_none()
            if row:
                name_to_id[ent["name"]] = row

        for rel in relationships:
            from_name = rel.get("from")
            to_name = rel.get("to")
            rel_type = rel.get("type")
            if not from_name or not to_name or not rel_type:
                continue
            from_id = name_to_id.get(from_name)
            to_id = name_to_id.get(to_name)
            if not from_id or not to_id:
                continue
            stmt = pg_insert(LegalRelationship.__table__).values(
                rel_id=uuid.uuid4(),
                from_entity=from_id,
                to_entity=to_id,
                rel_type=rel_type,
                state_code=rel.get("state_code"),
                metadata_json={},
            ).on_conflict_do_nothing()
            await db.execute(stmt)

        await db.commit()


graph_builder = GraphBuilder()
