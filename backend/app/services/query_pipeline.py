import json
import logging
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.schemas.query import QueryRequest, QueryResponse
from app.models.db.case import QueryLog
from app.services.case_service import CaseService
from app.services.retrieval.retrieval_service import retrieval_service
from app.services.prompt_service import PromptService
from app.services.llm_service import LLMUnavailable, llm_service
from app.services.wiki_service import wiki_service
from datetime import datetime, timezone
import uuid

logger = logging.getLogger(__name__)


class QueryPipeline:
    @staticmethod
    async def process_query_stream(
        request: QueryRequest,
        case_id: str,
        db: AsyncSession,
    ):
        # The owner's name is redacted from everything sent out, retrieval included
        names = await CaseService.get_owner_names(db, case_id)

        # 1. Full Phase 5 retrieval pipeline
        retrieval_result = await retrieval_service.retrieve_full(
            query=request.query,
            state_code=request.state_code,
            db=db,
            names=names,
        )

        chunks = retrieval_result.chunks
        wiki_entries = retrieval_result.wiki_entries
        mean_confidence = retrieval_result.mean_confidence

        # 2. Load Prompt
        base_prompt = await PromptService.get_active_prompt(db)

        # 3. Format retrieved context
        context_chunks = [
            {
                "chunk_id": c.chunk_id,
                "text": c.chunk_text,
                "source_law": c.source_law,
                "section_ref": c.section_ref,
                "score": round(c.score, 3),
            }
            for c in chunks
        ]
        wiki_context = [
            {"entry_id": w.entry_id, "title": w.title, "content": w.content[:600]}
            for w in wiki_entries
        ]

        system_prompt = base_prompt.format(
            state_code=request.state_code or "India",
            chunks=json.dumps(context_chunks, ensure_ascii=False),
            wiki_entries=json.dumps(wiki_context, ensure_ascii=False),
            query=request.query,
        )

        # 4. Build messages
        messages = []
        if request.user_context:
            messages.append({
                "role": "user",
                "content": (
                    f"Context: Hospital Type: {request.user_context.hospital_type}, "
                    f"Incident Date: {request.user_context.incident_date}\n\nQuery: {request.query}"
                ),
            })
        else:
            messages.append({"role": "user", "content": request.query})

        # 5. Stream LLM response
        full_response_text = ""
        try:
            async for chunk in llm_service.complete_stream(messages, system_prompt, names=names):
                full_response_text += chunk
                yield chunk
        except LLMUnavailable:
            yield json.dumps({"error": "LLM services unavailable"})
            return
        except Exception as e:
            logger.error(f"LLM Stream Error: {e}")
            yield json.dumps({"error": "Failed to generate response"})
            return

        # 6. Parse and persist
        try:
            parsed_response = json.loads(full_response_text)

            # Extract grievance_type from rights_identified
            grievance_type = None
            rights = parsed_response.get("rights_identified", [])
            if rights:
                grievance_type = rights[0]

            # Build sources_cited from real chunks
            sources_cited = [
                {
                    "chunk_id": c.chunk_id,
                    "source_law": c.source_law,
                    "section_ref": c.section_ref,
                }
                for c in chunks
                if c.source_law
            ]

            wiki_entry_ids = [w.entry_id for w in wiki_entries]

            # Yield a final metadata chunk for the frontend
            metadata_chunk = {
                "__metadata__": True,
                "sources_cited": sources_cited,
                "confidence_score": round(mean_confidence, 3),
                "wiki_entries_used": wiki_entry_ids,
                "grievance_type": grievance_type
            }
            yield f"\n\n{json.dumps(metadata_chunk)}"

            # Persist QueryLog with real retrieval data
            query_log = QueryLog(
                case_id=case_id,
                user_query=request.query,
                llm_response=json.dumps({
                    **parsed_response,
                    "sources_cited": sources_cited,
                    "confidence_score": round(mean_confidence, 3),
                    "wiki_entries_used": wiki_entry_ids,
                }),
                retrieval_used=len(chunks) > 0,
            )
            db.add(query_log)

            await CaseService.add_timeline_event(
                db, case_id, "query_submitted",
                {"query_id": str(query_log.query_id) if hasattr(query_log, "query_id") else None}
            )
            await CaseService.update_case_metadata(db, case_id, grievance_type)
            await db.commit()

            # 7. Wiki write check — if synthesis contains novel content
            if chunks and mean_confidence >= 0.5:
                synthesis = parsed_response.get("legal_basis", [])
                if synthesis:
                    synthesis_text = json.dumps(synthesis, ensure_ascii=False)
                    await wiki_service.maybe_write(
                        db=db,
                        title=f"Query synthesis: {request.query[:80]}",
                        content=synthesis_text,
                        source_chunk_ids=[c.chunk_id for c in chunks[:5]],
                        confidence=mean_confidence,
                        topic_tags=retrieval_result.router_output.topic_tags if retrieval_result.router_output else [],
                    )

        except json.JSONDecodeError as e:
            # Never log the reply itself: it holds the restored personal details
            logger.error(
                f"Failed to parse LLM output at position {e.pos}, reply length {len(full_response_text)}"
            )
            query_log = QueryLog(
                case_id=case_id,
                user_query=request.query,
                llm_response=json.dumps({"raw_error_output": full_response_text}),
                retrieval_used=False,
            )
            db.add(query_log)
            await db.commit()
