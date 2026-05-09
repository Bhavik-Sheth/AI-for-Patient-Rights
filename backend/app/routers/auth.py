from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from app.models.db.user_profile import UserProfile
from app.models.schemas.user import UserProfileResponse, UserProfileUpdate
from app.database import get_db
from app.dependencies import require_auth, UserAuth

router = APIRouter()

@router.get("/me", response_model=UserProfileResponse)
async def get_me(user: UserAuth = Depends(require_auth), db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(UserProfile).filter(UserProfile.user_id == user.user_id))
    profile = result.scalars().first()
    
    if not profile:
        # Auto-create profile on first access
        profile = UserProfile(user_id=user.user_id)
        db.add(profile)
        await db.commit()
        await db.refresh(profile)
    
    return profile

@router.patch("/me", response_model=UserProfileResponse)
async def update_me(update_data: UserProfileUpdate, user: UserAuth = Depends(require_auth), db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(UserProfile).filter(UserProfile.user_id == user.user_id))
    profile = result.scalars().first()
    
    if not profile:
        raise HTTPException(status_code=404, detail="User profile not found")
    
    update_dict = update_data.model_dump(exclude_unset=True)
    for key, value in update_dict.items():
        setattr(profile, key, value)
        
    await db.commit()
    await db.refresh(profile)
    
    return profile
