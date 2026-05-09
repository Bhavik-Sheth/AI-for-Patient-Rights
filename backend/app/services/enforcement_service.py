import json
import logging
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy.orm import selectinload
from sqlalchemy import null
from datetime import datetime, timezone, timedelta
import redis.asyncio as redis

from app.config import settings
from app.models.db.enforcement_pathway import EnforcementPathway
from app.models.db.enforcement_step import EnforcementStep
from app.models.db.enforcement_authority import EnforcementAuthority
from app.models.db.user_enforcement_progress import UserEnforcementProgress
from app.models.db.case import Case, CaseTimelineEvent
from app.models.schemas.enforcement import (
    EnforcementPathwayResponse, EnforcementStepSchema, AuthoritySchema,
    LegalBasisSchema, ContactInfoSchema
)

logger = logging.getLogger(__name__)

# Initialize Redis client
redis_client = redis.Redis(host=settings.REDIS_HOST, port=settings.REDIS_PORT, decode_responses=True)

class EnforcementService:
    @staticmethod
    async def resolve_pathway(db: AsyncSession, grievance_type: str, state_code: str) -> EnforcementPathway | None:
        cache_key = f"pathway:{grievance_type}:{state_code}"
        
        # 1. Try Redis cache
        try:
            cached_data = await redis_client.get(cache_key)
            if cached_data:
                logger.info(f"Pathway cache hit for {cache_key}")
                # Note: For full hydration we'd parse JSON back to objects,
                # but to ensure we have attached SQLAlchemy instances, we just use the cache 
                # as a quick check. For simplicity in Phase 2, we will query DB and cache the serialized response later.
                # Actually, the spec says "Check Redis... Cache miss -> query DB".
                # For DB objects, it's safer to query DB if we need SQLAlchemy models. Let's stick to DB query for now,
                # or just query DB and serialize.
        except Exception as e:
            logger.warning(f"Redis cache error: {e}")

        # 2. Query DB: State-specific first
        query = select(EnforcementPathway).options(
            selectinload(EnforcementPathway.steps).selectinload(EnforcementStep.authority)
        ).filter(
            EnforcementPathway.grievance_type == grievance_type,
            EnforcementPathway.state_code == state_code
        )
        result = await db.execute(query)
        pathway = result.scalars().first()

        # 3. Fallback to National
        if not pathway:
            query = select(EnforcementPathway).options(
                selectinload(EnforcementPathway.steps).selectinload(EnforcementStep.authority)
            ).filter(
                EnforcementPathway.grievance_type == grievance_type,
                EnforcementPathway.state_code == null()
            )
            result = await db.execute(query)
            pathway = result.scalars().first()

        return pathway

    @staticmethod
    async def initialize_progress(db: AsyncSession, case_id: str, pathway: EnforcementPathway):
        progress_rows = []
        for i, step in enumerate(pathway.steps):
            is_first = (i == 0)
            progress = UserEnforcementProgress(
                case_id=case_id,
                step_id=step.step_id,
                status="pending",
                step_activated_at=datetime.now(timezone.utc) if is_first else None
            )
            db.add(progress)
            progress_rows.append(progress)
        
        await db.commit()
        for p in progress_rows:
            await db.refresh(p)
        return progress_rows

    @staticmethod
    def compute_deadline_fields(step: EnforcementStep, progress: UserEnforcementProgress) -> dict:
        if not progress.step_activated_at:
            return {
                "deadline_date": None,
                "days_remaining": None,
                "is_overdue": False
            }
        
        deadline = progress.step_activated_at + timedelta(days=step.deadline_days)
        now = datetime.now(timezone.utc)
        days_remaining = (deadline - now).days
        is_overdue = days_remaining < 0

        # If already done, freeze the fields
        if progress.status in ["done", "skipped"]:
            is_overdue = False

        return {
            "deadline_date": deadline.strftime("%Y-%m-%d"),
            "days_remaining": days_remaining,
            "is_overdue": is_overdue
        }

    @staticmethod
    async def get_case_enforcement(db: AsyncSession, case_id: str) -> EnforcementPathwayResponse | None:
        # Get all progress rows for this case
        result = await db.execute(
            select(UserEnforcementProgress)
            .options(selectinload(UserEnforcementProgress.step).selectinload(EnforcementStep.authority))
            .filter(UserEnforcementProgress.case_id == case_id)
        )
        progress_rows = result.scalars().all()

        if not progress_rows:
            return None

        # Determine pathway from the first step
        first_step = progress_rows[0].step
        pathway_result = await db.execute(
            select(EnforcementPathway).filter(EnforcementPathway.pathway_id == first_step.pathway_id)
        )
        pathway = pathway_result.scalars().first()

        if not pathway:
            return None

        # Sort progress rows by step_order
        progress_rows.sort(key=lambda p: p.step.step_order)

        steps_schema = []
        current_step_order = None
        estimated_days = sum([p.step.deadline_days for p in progress_rows])

        for progress in progress_rows:
            step = progress.step
            authority = step.authority
            deadlines = EnforcementService.compute_deadline_fields(step, progress)

            if progress.status in ["pending", "in_progress", "acknowledged"] and current_step_order is None:
                current_step_order = step.step_order

            steps_schema.append(EnforcementStepSchema(
                step_id=step.step_id,
                step_order=step.step_order,
                action_description=step.action_description,
                authority=AuthoritySchema(
                    authority_name=authority.authority_name,
                    authority_type=authority.authority_type,
                    contact_info=ContactInfoSchema(**authority.contact_info) if authority.contact_info else None,
                    jurisdiction_desc=authority.jurisdiction_desc
                ),
                deadline_days=step.deadline_days,
                deadline_date=deadlines["deadline_date"],
                days_remaining=deadlines["days_remaining"],
                is_overdue=deadlines["is_overdue"],
                status=progress.status,
                template_id=step.template_id,
                legal_basis=LegalBasisSchema(**step.legal_basis) if step.legal_basis else None,
                progress_id=progress.progress_id,
                notes=progress.notes
            ))

        return EnforcementPathwayResponse(
            pathway_id=pathway.pathway_id,
            pathway_name=pathway.pathway_name,
            grievance_type=pathway.grievance_type,
            estimated_resolution_days=estimated_days,
            current_step_order=current_step_order,
            steps=steps_schema
        )

    @staticmethod
    async def advance_step(db: AsyncSession, case_id: str, completed_step_id: str, status: str, notes: str | None = None) -> tuple:
        # Load progress row
        result = await db.execute(
            select(UserEnforcementProgress)
            .options(selectinload(UserEnforcementProgress.step))
            .filter(UserEnforcementProgress.case_id == case_id, UserEnforcementProgress.step_id == completed_step_id)
        )
        progress = result.scalars().first()
        if not progress:
            return None, None

        progress.status = status
        if notes:
            progress.notes = notes
        
        if status in ["done", "skipped"]:
            progress.completed_at = datetime.now(timezone.utc)

        await db.commit()
        await db.refresh(progress)

        next_progress = None
        # If done, activate next step
        if status == "done":
            all_progress_result = await db.execute(
                select(UserEnforcementProgress)
                .options(selectinload(UserEnforcementProgress.step))
                .filter(UserEnforcementProgress.case_id == case_id)
            )
            all_progress = all_progress_result.scalars().all()
            all_progress.sort(key=lambda p: p.step.step_order)

            for p in all_progress:
                if p.step.step_order > progress.step.step_order and p.status == "pending":
                    p.step_activated_at = datetime.now(timezone.utc)
                    next_progress = p
                    break
            
            if next_progress:
                await db.commit()
                await db.refresh(next_progress)

        return progress, next_progress
