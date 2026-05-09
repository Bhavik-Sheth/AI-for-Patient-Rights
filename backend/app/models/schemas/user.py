from pydantic import BaseModel, EmailStr
from typing import Optional

class UserProfileResponse(BaseModel):
    user_id: str
    full_name: Optional[str] = None
    age: Optional[int] = None
    email: Optional[EmailStr] = None
    state_code: Optional[str] = None
    language_preference: str
    onboarding_completed: bool

class UserProfileUpdate(BaseModel):
    full_name: Optional[str] = None
    age: Optional[int] = None
    email: Optional[EmailStr] = None
    state_code: Optional[str] = None
    language_preference: Optional[str] = None
    onboarding_completed: Optional[bool] = None
