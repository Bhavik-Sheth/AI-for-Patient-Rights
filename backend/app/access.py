from fastapi import Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

from app.database import get_db
from app.dependencies import require_auth, UserAuth
from app.models.db.case import Case


async def owned_case(db: AsyncSession, case_id: str, user_id: str) -> Case:
    result = await db.execute(select(Case).filter(Case.case_id == case_id, Case.user_id == user_id))
    case = result.scalars().first()
    if not case:
        # The same answer for a missing case and someone else's, so IDs cannot be probed
        raise HTTPException(status_code=404, detail="Case not found")
    return case


async def case_owner(
    case_id: str,
    user: UserAuth = Depends(require_auth),
    db: AsyncSession = Depends(get_db),
) -> Case:
    """Dependency for every route with {case_id}."""
    return await owned_case(db, case_id, user.user_id)
