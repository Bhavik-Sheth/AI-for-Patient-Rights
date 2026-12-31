import json
import logging
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from datetime import datetime, timezone
import uuid

from app.models.db.complaint_draft import ComplaintDraft
from app.models.db.complaint_template import ComplaintTemplate
from app.models.db.case import Case, CaseTimelineEvent
from app.models.db.user_profile import UserProfile
from app.services.template_service import TemplateService
from app.models.schemas.draft import ComplaintDraftDetail, DraftVariableSchema

logger = logging.getLogger(__name__)

class DraftService:
    @staticmethod
    def _determine_missing_variables(template: ComplaintTemplate, provided_vars: dict) -> list[dict]:
        missing = []
        for var in template.required_variables:
            key = var.get("key")
            if var.get("required", False) and not provided_vars.get(key):
                missing.append({
                    "key": key,
                    "label": var.get("label", key),
                    "type": var.get("type", "text")
                })
        return missing

    @staticmethod
    def _names(variables: dict) -> list[str]:
        """Values to redact: those of variables such as patient_name or hospital_name."""
        return [str(value) for key, value in variables.items() if key.endswith("_name") and value]

    @staticmethod
    async def create_draft(db: AsyncSession, case_id: str, template_id: str, user_id: str, variables: dict | None = None) -> ComplaintDraftDetail:
        template = await TemplateService.get_template(db, template_id)
        if not template:
            raise ValueError("Template not found")

        case_query = select(Case).filter(Case.case_id == case_id)
        case_result = await db.execute(case_query)
        case = case_result.scalars().first()
        if not case:
            raise ValueError("Case not found")

        user_query = select(UserProfile).filter(UserProfile.user_id == user_id)
        user_result = await db.execute(user_query)
        user_profile = user_result.scalars().first()

        # Merge prefilled and provided variables
        prefilled = await TemplateService.prefill_variables(template, case, user_profile)
        merged_vars = {**prefilled, **(variables or {})}

        missing_vars = DraftService._determine_missing_variables(template, merged_vars)
        
        status = "draft"
        rendered_letter = None
        
        if not missing_vars:
            raw_text = TemplateService.render(template, merged_vars)
            rendered_letter = await TemplateService.smooth(raw_text, names=DraftService._names(merged_vars))
        else:
            status = "incomplete"

        draft = ComplaintDraft(
            case_id=case_id,
            template_id=template_id,
            status=status,
            variables_used=merged_vars,
            missing_variables=missing_vars,
            rendered_letter=rendered_letter
        )
        db.add(draft)
        
        event = CaseTimelineEvent(
            case_id=case_id,
            event_type="draft_created",
            event_data=json.dumps({"template_id": template_id, "draft_id": draft.draft_id})
        )
        db.add(event)
        
        await db.commit()
        await db.refresh(draft)
        
        return DraftService._to_detail_schema(draft, template)

    @staticmethod
    async def update_draft(db: AsyncSession, draft_id: str, case_id: str, variables: dict | None = None, action: str | None = None) -> ComplaintDraftDetail:
        query = select(ComplaintDraft).filter(ComplaintDraft.draft_id == draft_id, ComplaintDraft.case_id == case_id, ComplaintDraft.deleted == False)
        result = await db.execute(query)
        draft = result.scalars().first()
        
        if not draft:
            raise ValueError("Draft not found")

        template = await TemplateService.get_template(db, draft.template_id)

        if variables:
            draft.variables_used = {**draft.variables_used, **variables}
            draft.missing_variables = DraftService._determine_missing_variables(template, draft.variables_used)
            
            if not draft.missing_variables:
                raw_text = TemplateService.render(template, draft.variables_used)
                draft.rendered_letter = await TemplateService.smooth(
                    raw_text, names=DraftService._names(draft.variables_used)
                )
                draft.status = "draft" if draft.status == "incomplete" else draft.status
            else:
                draft.status = "incomplete"
                draft.rendered_letter = None

        if action == "finalize":
            if draft.missing_variables:
                raise ValueError("Cannot finalize draft with missing required variables")
            draft.status = "finalized"
            draft.finalized_at = datetime.now(timezone.utc)
            
            event = CaseTimelineEvent(
                case_id=case_id,
                event_type="draft_finalized",
                event_data=json.dumps({"draft_id": draft.draft_id})
            )
            db.add(event)

        await db.commit()
        await db.refresh(draft)
        return DraftService._to_detail_schema(draft, template)

    @staticmethod
    async def update_status(db: AsyncSession, draft_id: str, case_id: str, status: str) -> ComplaintDraftDetail:
        query = select(ComplaintDraft).filter(ComplaintDraft.draft_id == draft_id, ComplaintDraft.case_id == case_id, ComplaintDraft.deleted == False)
        result = await db.execute(query)
        draft = result.scalars().first()
        
        if not draft:
            raise ValueError("Draft not found")
            
        if status == "sent" and draft.status == "finalized":
            draft.status = "sent"
            await db.commit()
            await db.refresh(draft)
            
        template = await TemplateService.get_template(db, draft.template_id)
        return DraftService._to_detail_schema(draft, template)

    @staticmethod
    async def get_draft(db: AsyncSession, draft_id: str, case_id: str) -> ComplaintDraftDetail | None:
        query = select(ComplaintDraft).filter(ComplaintDraft.draft_id == draft_id, ComplaintDraft.case_id == case_id, ComplaintDraft.deleted == False)
        result = await db.execute(query)
        draft = result.scalars().first()
        
        if not draft:
            return None
            
        template = await TemplateService.get_template(db, draft.template_id)
        return DraftService._to_detail_schema(draft, template)

    @staticmethod
    def _to_detail_schema(draft: ComplaintDraft, template: ComplaintTemplate | None) -> ComplaintDraftDetail:
        # Mock filing instructions based on authority_type for Phase 3
        # Real impl would join with enforcement_authorities or have it in template
        filing_inst = "Submit in person or by registered post. Keep an acknowledgement copy."
        if template and "Council" in template.authority_name:
            filing_inst = "Submit by registered post to the State Medical Council. Attach supporting documents."
        elif template and "Consumer" in template.authority_name:
            filing_inst = "File online at edaakhil.nic.in or submit by registered post to the District Consumer Forum."
            
        return ComplaintDraftDetail(
            draft_id=draft.draft_id,
            case_id=draft.case_id,
            template_id=draft.template_id,
            template_name=template.template_name if template else None,
            authority_name=template.authority_name if template else None,
            status=draft.status,
            variables_used=draft.variables_used,
            missing_variables=[DraftVariableSchema(**v) for v in draft.missing_variables],
            rendered_letter=draft.rendered_letter,
            filing_instructions=filing_inst,
            created_at=draft.created_at,
            updated_at=draft.updated_at,
            finalized_at=draft.finalized_at
        )
