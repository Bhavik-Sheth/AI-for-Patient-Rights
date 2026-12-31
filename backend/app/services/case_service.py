from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from app.models.db.case import Case, CaseTimelineEvent
from app.models.db.user_profile import UserProfile
from app.models.schemas.case import CaseCreateRequest
import json
import logging

logger = logging.getLogger(__name__)

class CaseService:
    @staticmethod
    async def get_or_create_case(
        db: AsyncSession, 
        user_id: Optional[str], 
        state_code: str, 
        case_id: Optional[str] = None,
        session_id: Optional[str] = None
    ) -> Case:
        if case_id:
            query = select(Case).filter(Case.case_id == case_id)
            if user_id:
                query = query.filter(Case.user_id == user_id)
            elif session_id:
                query = query.filter(Case.session_id == session_id)
                
            result = await db.execute(query)
            case = result.scalars().first()
            if case:
                return case
            logger.warning(f"Case {case_id} not found or unauthorized. Creating new case.")
            
        # Create new case
        new_case = Case(
            user_id=user_id,
            name="New Case",
            state_code=state_code,
            session_id=session_id
        )
        db.add(new_case)
        await db.commit()
        await db.refresh(new_case)
        
        await CaseService.add_timeline_event(
            db, 
            new_case.case_id, 
            "case_created", 
            {"name": new_case.name}
        )
        
        return new_case
        
    @staticmethod
    async def get_owner_names(db: AsyncSession, case_id: str) -> list[str]:
        """The case owner's full name, to be redacted from text sent to the LLM."""
        result = await db.execute(
            select(UserProfile.full_name)
            .join(Case, Case.user_id == UserProfile.user_id)
            .filter(Case.case_id == case_id)
        )
        return [name for name in result.scalars() if name]

    @staticmethod
    async def add_timeline_event(db: AsyncSession, case_id: str, event_type: str, event_data: dict):
        event = CaseTimelineEvent(
            case_id=case_id,
            event_type=event_type,
            event_data=json.dumps(event_data)
        )
        db.add(event)
        await db.commit()
        
    @staticmethod
    async def update_case_metadata(db: AsyncSession, case_id: str, grievance_type: Optional[str] = None):
        result = await db.execute(select(Case).filter(Case.case_id == case_id))
        case = result.scalars().first()
        if case and grievance_type and not case.grievance_type:
            case.grievance_type = grievance_type
            if case.name == "New Case":
                 # Simple name update based on grievance type if still default
                 case.name = f"{grievance_type} Case"
            await db.commit()
