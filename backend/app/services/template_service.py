import json
import logging
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from jinja2 import Environment, BaseLoader, TemplateSyntaxError, meta
import redis.asyncio as redis

from app.config import settings
from app.models.db.complaint_template import ComplaintTemplate
from app.models.db.case import Case
from app.models.db.user_profile import UserProfile
from app.services.llm_service import llm_service

logger = logging.getLogger(__name__)
redis_client = redis.Redis(host=settings.REDIS_HOST, port=settings.REDIS_PORT, decode_responses=True)

class TemplateService:
    @staticmethod
    async def get_template(db: AsyncSession, template_id: str) -> ComplaintTemplate | None:
        # Cache logic could be added here similar to EnforcementService
        query = select(ComplaintTemplate).filter(
            ComplaintTemplate.template_id == template_id,
            ComplaintTemplate.is_active == True
        ).order_by(ComplaintTemplate.version.desc())
        
        result = await db.execute(query)
        return result.scalars().first()

    @staticmethod
    async def prefill_variables(template: ComplaintTemplate, case: Case, user_profile: UserProfile | None) -> dict:
        prefilled = {}
        required_keys = [v.get("key") for v in template.required_variables]

        if "patient_name" in required_keys and user_profile:
            prefilled["patient_name"] = user_profile.full_name

        if "date_of_incident" in required_keys and hasattr(case, "created_at") and case.created_at:
             # In a real app we'd have incident_date, fallback to created_at for now
            prefilled["date_of_incident"] = case.created_at.strftime("%Y-%m-%d")
            
        if "patient_state" in required_keys and case.state_code:
            prefilled["patient_state"] = case.state_code
            
        if "hospital_name" in required_keys and case.hospital_type:
            prefilled["hospital_type"] = case.hospital_type

        return prefilled

    @staticmethod
    def render(template: ComplaintTemplate, variables: dict) -> str:
        env = Environment(loader=BaseLoader(), autoescape=False)
        try:
            jinja_template = env.from_string(template.template_body)
            return jinja_template.render(**variables)
        except TemplateSyntaxError as e:
            logger.error(f"Template Syntax Error in {template.template_id}: {e}")
            raise ValueError(f"Template rendering failed: {e}")

    @staticmethod
    async def smooth(rendered_text: str) -> str:
        system_prompt = "Improve the formal register and grammar of this complaint letter. Do not change facts, names, dates, or legal references. Return only the improved letter text. Do not add any preamble or conversational text."
        messages = [{"role": "user", "content": rendered_text}]
        
        full_response = ""
        try:
            async for chunk in llm_service.complete_stream(messages, system_prompt):
                full_response += chunk
            return full_response.strip()
        except Exception as e:
            logger.error(f"LLM Smoothing failed: {e}")
            # If smoothing fails, return the unsmoothed text as a fallback
            return rendered_text
