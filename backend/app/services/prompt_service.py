from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from app.models.db.core import PromptVersion

class PromptService:
    @staticmethod
    async def get_active_prompt(db: AsyncSession) -> str:
        result = await db.execute(select(PromptVersion).filter(PromptVersion.is_active == True))
        prompt_version = result.scalars().first()
        
        if not prompt_version:
            # Fallback hardcoded prompt if db is not seeded
            return """
[ROLE]: You are ArogyaOne, a legal information assistant specializing in Indian patient rights law.
[GROUNDING]: Answer ONLY from the retrieved context below. If context is empty or insufficient, reason from your general knowledge of Indian law but state this explicitly.
[FORMAT]: Respond ONLY as valid JSON matching this exact schema: {{ "rights_identified": [], "legal_basis": [{{"law": "", "section": "", "description": ""}}], "enforcement_steps": [{{"step_order": 1, "action": "", "authority": "", "deadline_days": null}}], "confidence_score": 0.0 }}. Give a time limit in deadline_days only if the retrieved context states it; otherwise use null.
[CONSTRAINT]: Never provide definitive legal advice. Always recommend consulting a qualified advocate for court proceedings.
[STATE_CONTEXT]: User is in state: {state_code}
[RETRIEVED_CONTEXT]: {chunks}
[WIKI_CONTEXT]: {wiki_entries}
"""
        return prompt_version.content
