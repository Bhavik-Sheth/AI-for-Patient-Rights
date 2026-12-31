import json
import logging
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy import desc
from datetime import datetime, timezone
import uuid

from app.models.db.case import QueryLog, CaseTimelineEvent
from app.models.db.case_suggested_actions import CaseSuggestedActions
from app.models.db.user_enforcement_progress import UserEnforcementProgress
from app.services.case_service import CaseService
from app.services.llm_service import llm_service

logger = logging.getLogger(__name__)

class SuggestionService:
    @staticmethod
    async def generate_suggestions(db: AsyncSession, case_id: str) -> CaseSuggestedActions:
        # 1. Fetch last N queries
        query_result = await db.execute(
            select(QueryLog)
            .filter(QueryLog.case_id == case_id)
            .order_by(desc(QueryLog.created_at))
            .limit(5)
        )
        queries = list(reversed(query_result.scalars().all()))
        
        thread_summary = ""
        for q in queries:
            # Unescape before replaying, so that redaction can see names. An unparseable
            # reply is stored as a raw string, which must not be escaped a second time.
            reply = json.loads(q.llm_response)
            reply = reply.get("raw_error_output") or json.dumps(reply, ensure_ascii=False)
            thread_summary += f"User: {q.user_query}\nAI: {reply}\n\n"

        # 2. Fetch current enforcement step
        progress_result = await db.execute(
            select(UserEnforcementProgress)
            .filter(UserEnforcementProgress.case_id == case_id)
            .filter(UserEnforcementProgress.status.in_(["pending", "in_progress"]))
        )
        progress_rows = progress_result.scalars().all()
        # Sort by step order (we'd need join for real order, assuming first returned is active)
        active_progress = progress_rows[0] if progress_rows else None

        step_context = ""
        active_step_id = None
        if active_progress:
            # Need to get step details, normally eager loaded
            await db.refresh(active_progress, ["step"])
            active_step_id = active_progress.step_id
            step_context = f"Current Enforcement Step: {active_progress.step.action_description}"

        # 3. Build Prompt
        system_prompt = f"""
You are a patient rights legal assistant.
Based on the patient's situation and their current enforcement step, generate 3-5 concrete suggested next actions.
The first action should directly relate to completing the current enforcement step if one exists.
Respond ONLY as JSON matching this schema:
{{
  "suggested_actions": [
    {{"order": 1, "action_text": "...", "linked_step_id": "uuid_or_null", "editable": true}}
  ]
}}
If there is an active enforcement step, set linked_step_id to '{active_step_id}' for the primary action. Otherwise, use null.
"""
        messages = [{"role": "user", "content": f"Case Thread:\n{thread_summary}\n\n{step_context}"}]

        # 4. Call LLM (No streaming needed for short JSON)
        names = await CaseService.get_owner_names(db, case_id)
        try:
            parsed = json.loads(await llm_service.complete(
                messages, system_prompt, json_mode=True, names=names
            ))
            suggested_actions = parsed.get("suggested_actions", [])
        except Exception as e:
            logger.error(f"Failed to generate/parse suggestions: {e}")
            suggested_actions = [{"order": 1, "action_text": "Please provide more details to receive specific suggestions.", "linked_step_id": None, "editable": True}]

        # 5. Persist
        suggestion_db = CaseSuggestedActions(
            case_id=case_id,
            suggested_actions=suggested_actions
        )
        db.add(suggestion_db)
        
        event = CaseTimelineEvent(
            case_id=case_id,
            event_type="suggestions_generated",
            event_data=json.dumps({"suggestion_id": suggestion_db.suggestion_id})
        )
        db.add(event)
        
        await db.commit()
        await db.refresh(suggestion_db)
        
        return suggestion_db

    @staticmethod
    async def acknowledge_suggestions(db: AsyncSession, case_id: str, suggestion_id: str, edits: list) -> dict:
        result = await db.execute(
            select(CaseSuggestedActions)
            .filter(CaseSuggestedActions.suggestion_id == suggestion_id, CaseSuggestedActions.case_id == case_id)
        )
        suggestion = result.scalars().first()
        
        if not suggestion:
            return None

        # Save edits
        suggestion.patient_edits = [e.model_dump() for e in edits]
        suggestion.acknowledged = True
        suggestion.acknowledged_at = datetime.now(timezone.utc)
        
        # Advance primary step
        advanced_step_id = None
        new_status = None
        
        primary_action = next((a for a in suggestion.suggested_actions if a.get("order") == 1), None)
        if primary_action and primary_action.get("linked_step_id"):
            step_result = await db.execute(
                select(UserEnforcementProgress)
                .filter(UserEnforcementProgress.case_id == case_id, UserEnforcementProgress.step_id == primary_action["linked_step_id"])
            )
            progress = step_result.scalars().first()
            if progress and progress.status == "pending":
                progress.status = "acknowledged"
                advanced_step_id = progress.step_id
                new_status = "acknowledged"

        event = CaseTimelineEvent(
            case_id=case_id,
            event_type="case_acknowledged",
            event_data=json.dumps({"suggestion_id": suggestion_id})
        )
        db.add(event)

        await db.commit()
        await db.refresh(event)

        return {
            "acknowledged": True,
            "enforcement_step_advanced_to": advanced_step_id,
            "new_step_status": new_status,
            "timeline_event_id": event.event_id
        }
