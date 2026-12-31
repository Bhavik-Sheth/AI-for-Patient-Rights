import asyncio
import threading
import time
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

class _JWKSClient(jwt.PyJWKClient):
    """PyJWKClient that unauthenticated callers cannot make fetch over and over.

    PyJWKClient refetches for every unknown kid, forgets its keys when a fetch
    fails, and waits 30 s for a reply.
    """

    LIFESPAN = 300  # seconds before the keys are refreshed, so withdrawn keys stop working
    COOLDOWN = 30  # minimum seconds between fetch attempts, successful or not

    def __init__(self, url: str):
        super().__init__(url, cache_jwk_set=False, timeout=5)
        self._lock = threading.Lock()
        self._keys = []
        self._fetched_at = self._attempted_at = float("-inf")

    def get_signing_key(self, kid: str) -> jwt.PyJWK:
        key = self.match_kid(self._keys, kid)
        now = time.monotonic()
        # A known key needs no lock when it is fresh, or when a refresh was just attempted
        if key and (now - self._fetched_at < self.LIFESPAN or now - self._attempted_at < self.COOLDOWN):
            return key

        # Requests arriving together wait here and share one fetch
        with self._lock:
            now = time.monotonic()
            wanted = now - self._fetched_at >= self.LIFESPAN or not self.match_kid(self._keys, kid)
            if wanted and now - self._attempted_at >= self.COOLDOWN:
                self._attempted_at = now
                try:
                    self._keys = self.get_signing_keys(refresh=True)
                    self._fetched_at = now
                except Exception:
                    pass  # keep the previous keys
            key = self.match_kid(self._keys, kid)

        if not key:
            raise jwt.PyJWKClientError("No signing key matches the token")
        return key

# One client per URL, so fetched keys stay cached between requests
@lru_cache
def _jwks_client(url: str) -> _JWKSClient:
    return _JWKSClient(url)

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

def is_admin(user: Optional[UserAuth]) -> bool:
    return user is not None and user.user_id in [i.strip() for i in settings.ADMIN_USER_IDS.split(",")]

async def require_admin(user: UserAuth = Depends(require_auth)) -> UserAuth:
    if not is_admin(user):
        raise HTTPException(status_code=403, detail="Admin access required")
    return user
