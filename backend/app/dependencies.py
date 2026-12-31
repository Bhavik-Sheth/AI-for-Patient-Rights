import asyncio
from functools import lru_cache
import jwt
from fastapi import Request, HTTPException, Security, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Any, Optional
from app.config import settings
from app.database import get_db
from app.models.db.user_profile import UserProfile

security = HTTPBearer(auto_error=False)

class UserAuth:
    def __init__(self, user_id: str, is_authenticated: bool = True):
        self.user_id = user_id
        self.is_authenticated = is_authenticated

# One client per URL, so fetched keys stay cached between requests
@lru_cache
def _jwks_client(url: str) -> jwt.PyJWKClient:
    return jwt.PyJWKClient(url)

def signing_key(token: str) -> Any:
    url = f"{settings.SUPABASE_URL}/auth/v1/.well-known/jwks.json"
    return _jwks_client(url).get_signing_key_from_jwt(token).key

async def _verified_claims(token: str) -> dict:
    # Fetching the keys is a blocking HTTP call
    key = await asyncio.to_thread(signing_key, token)
    claims = jwt.decode(
        token,
        key,
        algorithms=["ES256", "RS256"],
        audience="authenticated",
        issuer=f"{settings.SUPABASE_URL}/auth/v1",
        options={"require": ["exp", "sub", "aud", "iss"]},
    )
    if not claims["sub"] or claims.get("role") != "authenticated" or claims.get("is_anonymous"):
        raise jwt.InvalidTokenError("Not a signed-in user")
    return claims

async def get_current_user(credentials: HTTPAuthorizationCredentials = Security(security)) -> Optional[UserAuth]:
    if not credentials:
        return None
    
    if not settings.SUPABASE_URL:
        raise HTTPException(status_code=401, detail="Invalid token")

    try:
        claims = await _verified_claims(credentials.credentials)
    except Exception:
        # Fail closed, and never repeat the exception to the caller
        raise HTTPException(status_code=401, detail="Invalid token")

    return UserAuth(user_id=claims["sub"])

async def require_auth(
    user: Optional[UserAuth] = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> UserAuth:
    if not user or not user.is_authenticated:
        raise HTTPException(status_code=401, detail="Authentication required")
    # Other tables reference the profile, so it must exist before the first write
    await db.execute(insert(UserProfile).values(user_id=user.user_id).on_conflict_do_nothing())
    await db.commit()
    return user
