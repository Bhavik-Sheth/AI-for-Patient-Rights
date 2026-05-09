import asyncio
import logging
from sqlalchemy.ext.asyncio import AsyncSession
from app.database import AsyncSessionLocal, engine
from app.models.db.core import PromptVersion

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

async def seed_base_prompt():
    prompt_content = """[ROLE]: You are NyayaSwasth, a legal information assistant specializing in Indian patient rights law.
[GROUNDING]: Answer ONLY from the retrieved context below. If context is empty or insufficient, reason from your general knowledge of Indian law but state this explicitly.
[FORMAT]: Respond ONLY as valid JSON matching this exact schema: { "rights_identified": [], "legal_basis": [{"law": "", "section": "", "description": ""}], "enforcement_steps": [{"step_order": 1, "action": "", "authority": "", "deadline_days": 7}], "confidence_score": 0.0 }
[CONSTRAINT]: Never provide definitive legal advice. Always recommend consulting a qualified advocate for court proceedings.
[STATE_CONTEXT]: User is in state: {state_code}
[RETRIEVED_CONTEXT]: {chunks}
[WIKI_CONTEXT]: {wiki_entries}
[QUERY]: {query}
"""
    async with AsyncSessionLocal() as session:
        try:
            # Check if active prompt exists
            from sqlalchemy.future import select
            result = await session.execute(select(PromptVersion).filter(PromptVersion.is_active == True))
            existing = result.scalars().first()
            if existing:
                logger.info("Active prompt version already exists.")
                return

            new_prompt = PromptVersion(
                content=prompt_content,
                is_active=True
            )
            session.add(new_prompt)
            await session.commit()
            logger.info("Base prompt successfully seeded.")
        except Exception as e:
            await session.rollback()
            logger.error(f"Error seeding prompt: {e}")

if __name__ == "__main__":
    asyncio.run(seed_base_prompt())
