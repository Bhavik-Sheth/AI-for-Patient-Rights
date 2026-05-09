import json
import logging
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.schemas.query import QueryRequest, QueryResponse
from app.models.db.case import QueryLog
from app.services.case_service import CaseService
from app.services.retrieval_service import retrieval_service
from app.services.prompt_service import PromptService
from app.services.llm_service import llm_service
from datetime import datetime, timezone
import uuid

logger = logging.getLogger(__name__)

class QueryPipeline:
    @staticmethod
    async def process_query_stream(
        request: QueryRequest, 
        case_id: str, 
        db: AsyncSession
    ):
        # 1. Retrieval (Stub)
        context_chunks = await retrieval_service.retrieve(request.query, request.state_code)
        
        # 2. Load Prompt
        base_prompt = await PromptService.get_active_prompt(db)
        
        # 3. Format Prompt
        system_prompt = base_prompt.format(
            state_code=request.state_code,
            chunks=json.dumps(context_chunks),
            wiki_entries="[]", # Stub for wiki
            query=request.query
        )
        
        # Add user context if provided
        messages = []
        if request.user_context:
            messages.append({
                "role": "user",
                "content": f"Context: Hospital Type: {request.user_context.hospital_type}, Incident Date: {request.user_context.incident_date}\n\nQuery: {request.query}"
            })
        else:
             messages.append({
                "role": "user",
                "content": request.query
            })

        # 4. Call LLM (Streaming)
        full_response_text = ""
        try:
            async for chunk in llm_service.complete_stream(messages, system_prompt):
                full_response_text += chunk
                yield chunk
        except Exception as e:
            logger.error(f"LLM Stream Error: {e}")
            yield json.dumps({"error": "Failed to generate response"})
            return

        # 5. Parse and Persist
        try:
            # We asked for JSON, so full_response_text should be a JSON string.
            parsed_response = json.loads(full_response_text)
            
            # Simple extraction for grievance type from the first right identified
            grievance_type = None
            if parsed_response.get("rights_identified") and len(parsed_response["rights_identified"]) > 0:
                grievance_type = parsed_response["rights_identified"][0]

            # Write QueryLog
            query_log = QueryLog(
                case_id=case_id,
                user_query=request.query,
                llm_response=full_response_text,
                retrieval_used=False # Hardcoded for Phase 1
            )
            db.add(query_log)
            
            # Add timeline event
            await CaseService.add_timeline_event(
                db, 
                case_id, 
                "query_submitted", 
                {"query_id": query_log.query_id}
            )
            
            # Update case metadata
            await CaseService.update_case_metadata(db, case_id, grievance_type)
            
            await db.commit()
            
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse LLM output as JSON: {e}\nRaw output: {full_response_text}")
            # Still try to save what we got
            query_log = QueryLog(
                case_id=case_id,
                user_query=request.query,
                llm_response=json.dumps({"raw_error_output": full_response_text}),
                retrieval_used=False
            )
            db.add(query_log)
            await db.commit()
