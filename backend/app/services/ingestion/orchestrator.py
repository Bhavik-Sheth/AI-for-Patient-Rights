"""
Ingestion orchestrator: ties together parser → chunker → metadata extractor → embedder → indexer → graph builder.
Called by the /ingest router. Updates ingestion_log status throughout.
"""
import uuid
import hashlib
import logging
import asyncio
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import delete, select, update
from app.models.db.chunk import Chunk
from app.models.db.ingestion_log import IngestionLog
from app.services.ingestion.parser import DocumentParser
from app.services.ingestion.chunker import HierarchicalChunker, ends_sentence
from app.services.ingestion.metadata_extractor import metadata_extractor
from app.services.ingestion.embedder import embedder
from app.services.ingestion.indexer import indexer
from app.services.ingestion.graph_builder import graph_builder
from app.services.redaction import redact

logger = logging.getLogger(__name__)

parser = DocumentParser()
chunker = HierarchicalChunker()


class IngestionOrchestrator:
    async def ingest(
        self,
        db: AsyncSession,
        file_path: str,
        filename: str,
        mime_type: str,
        metadata_overrides: dict | None = None,
        source_url: str | None = None,
    ) -> str:
        """
        Full ingestion pipeline. Returns job_id.
        Updates ingestion_log status as it progresses.
        """
        job_id = str(uuid.uuid4())
        # What the person uploading states beats the chat model's guess
        stated = {key: value for key, value in (metadata_overrides or {}).items() if value}

        # Compute file hash for idempotency
        file_hash = self._sha256(file_path)

        # Check if already ingested (hash match). A failed job may be retried
        existing = await db.execute(
            select(IngestionLog.job_id).where(
                IngestionLog.file_hash == file_hash, IngestionLog.status == "complete"
            )
        )
        if existing.first():
            logger.info(f"File {filename} already ingested (hash match), skipping")
            return job_id

        # Create log entry
        log = IngestionLog(
            job_id=uuid.UUID(job_id),
            filename=filename,
            status="running",
            file_hash=file_hash,
            source_url=source_url,
        )
        db.add(log)
        await db.commit()

        try:
            # Step 1: Parse document
            logger.info(f"[{job_id}] Parsing {filename}")
            parsed = parser.parse(file_path, mime_type)
            sections = [{"heading": s.heading, "text": s.text} for s in parsed.sections]

            # Step 2: Generate L1 document summary
            full_text = "\n\n".join(s["text"] for s in sections)
            l1_summary = await metadata_extractor.generate_l1_summary(full_text)

            # Step 3: Generate L2 section summaries (parallel, max 5 at a time)
            l2_summaries = await self._generate_l2_parallel(sections)

            # Step 4: Build hierarchical chunks
            hierarchical = chunker.chunk_document(sections, l1_summary, l2_summaries)

            # Step 5: Extract metadata for L3 chunks (parallel)
            l3_with_meta = await self._extract_metadata_parallel(hierarchical.l3_chunks)
            for l3 in l3_with_meta:
                l3["metadata"] = {**l3["metadata"], **stated}

            # Step 6: Embed all chunks. Passages are cut from masked copies of the sections: a window
            # can start partway into a value, or just past the title or label that marks it
            passages = chunker.chunk_document(self._mask_sections(sections), l1_summary, l2_summaries).l3_chunks
            summaries = [hierarchical.l1_summary] + [c["summary"] for c in hierarchical.l2_chunks]
            embeddings = await embedder.embed_documents(summaries)
            # Redacting these again would join values across what were separate lines
            embeddings += await embedder.embed_documents([p["text"] for p in passages], masked=True)

            # Step 7: Build chunk records
            chunks_to_index = []
            l1_chunk_id = str(uuid.uuid4())
            chunks_to_index.append({
                "chunk_id": l1_chunk_id,
                "chunk_text": hierarchical.l1_summary,
                "chunk_level": 1,
                "parent_chunk_id": None,
                "embedding": embeddings[0],
                "metadata": {
                    **(metadata_extractor.merge_metadata([c["metadata"] for c in l3_with_meta])
                       if l3_with_meta else {}),
                    **stated,
                },
            })

            l2_chunk_ids = []
            for i, (l2, emb) in enumerate(zip(hierarchical.l2_chunks, embeddings[1: 1 + len(hierarchical.l2_chunks)])):
                cid = str(uuid.uuid4())
                l2_chunk_ids.append(cid)
                # Merge metadata from L3 children of this section
                child_metas = [
                    c["metadata"] for c in l3_with_meta if c.get("l2_index") == l2["section_index"]
                ]
                chunks_to_index.append({
                    "chunk_id": cid,
                    "chunk_text": l2["summary"],
                    "chunk_level": 2,
                    "parent_chunk_id": l1_chunk_id,
                    "embedding": emb,
                    "metadata": {
                        **(metadata_extractor.merge_metadata(child_metas) if child_metas else {}),
                        **stated,
                    },
                })

            l3_start = 1 + len(hierarchical.l2_chunks)
            for i, (l3, emb) in enumerate(zip(l3_with_meta, embeddings[l3_start:])):
                cid = str(uuid.uuid4())
                l2_idx = l3.get("l2_index", 0)
                parent = l2_chunk_ids[l2_idx] if l2_idx < len(l2_chunk_ids) else l1_chunk_id
                chunks_to_index.append({
                    "chunk_id": cid,
                    "chunk_text": l3["text"],
                    "heading": l3["heading"],
                    "chunk_level": 3,
                    "parent_chunk_id": parent,
                    "embedding": emb,
                    "metadata": l3["metadata"],
                })

            # Step 8: Index
            await indexer.index_chunks(db, chunks_to_index, source_doc_id=job_id)

            # Step 9: Build legal graph from L2 chunks
            l2_for_graph = [
                {"summary": c["chunk_text"]} for c in chunks_to_index if c["chunk_level"] == 2
            ]
            await graph_builder.extract_and_store(db, l2_for_graph)

            # Update log as complete
            total_chunks = len(chunks_to_index)
            await db.execute(
                update(IngestionLog)
                .where(IngestionLog.job_id == uuid.UUID(job_id))
                .values(status="complete", chunks_created=total_chunks)
            )
            await db.commit()
            logger.info(f"[{job_id}] Ingestion complete: {total_chunks} chunks")

        except Exception as e:
            logger.error(f"[{job_id}] Ingestion failed: {e}", exc_info=True)
            await db.rollback()  # a failed statement leaves the session unusable
            # The indexer has committed by now if a later step failed; a retry would add them again
            await db.execute(delete(Chunk).where(Chunk.source_doc_id == uuid.UUID(job_id)))
            await db.execute(
                update(IngestionLog)
                .where(IngestionLog.job_id == uuid.UUID(job_id))
                .values(status="failed")
            )
            await db.commit()

        return job_id

    async def _generate_l2_parallel(self, sections: list[dict]) -> list[str]:
        sem = asyncio.Semaphore(5)
        async def bounded(section):
            async with sem:
                return await metadata_extractor.generate_l2_summary(
                    section.get("heading"), section.get("text", "")
                )
        return await asyncio.gather(*[bounded(s) for s in sections])

    async def _extract_metadata_parallel(self, l3_chunks: list[dict]) -> list[dict]:
        sem = asyncio.Semaphore(5)
        async def bounded(chunk):
            async with sem:
                meta = await metadata_extractor.extract_metadata(chunk["text"])
                return {**chunk, "metadata": meta}
        return await asyncio.gather(*[bounded(c) for c in l3_chunks])

    @staticmethod
    def _mask_sections(sections: list[dict]) -> list[dict]:
        """
        Copies of the sections with each word of a personal detail replaced by a placeholder,
        so they chunk into the same windows.
        """
        def mask(text: str) -> str:
            (masked,), mapping = redact([text])
            for placeholder, value in mapping.items():
                masked = masked.replace(placeholder, " ".join([placeholder] * len(value.split())))
            # A sentence must end at the same words in both copies, or the chunker cuts them apart
            words = []
            for written, word in zip(text.split(), masked.split()):
                if ends_sentence(written) != ends_sentence(word):
                    word = word + "." if ends_sentence(written) else word.rstrip(".!?")
                words.append(word)
            return " ".join(words)

        return [{"heading": mask(s["heading"] or ""), "text": mask(s["text"])} for s in sections]

    @staticmethod
    def _sha256(file_path: str) -> str:
        h = hashlib.sha256()
        with open(file_path, "rb") as f:
            for block in iter(lambda: f.read(65536), b""):
                h.update(block)
        return h.hexdigest()


ingestion_orchestrator = IngestionOrchestrator()
