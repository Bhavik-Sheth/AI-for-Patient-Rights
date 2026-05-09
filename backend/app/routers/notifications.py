from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy import desc
from app.models.db.core import UserNotification
from app.models.schemas.notification import NotificationResponse
from app.database import get_db
from app.dependencies import require_auth, UserAuth
from typing import List, Optional

router = APIRouter()

@router.get("", response_model=List[NotificationResponse])
async def get_notifications(
    unread: Optional[bool] = Query(None),
    user: UserAuth = Depends(require_auth), 
    db: AsyncSession = Depends(get_db)
):
    query = select(UserNotification).filter(UserNotification.user_id == user.user_id)
    if unread is not None:
        query = query.filter(UserNotification.is_read == (not unread))
        
    query = query.order_by(desc(UserNotification.created_at))
    result = await db.execute(query)
    notifications = result.scalars().all()
    
    # Convert created_at datetime to string
    return [
        NotificationResponse(
            id=n.id,
            title=n.title,
            message=n.message,
            is_read=n.is_read,
            created_at=n.created_at.isoformat() if n.created_at else ""
        ) for n in notifications
    ]
