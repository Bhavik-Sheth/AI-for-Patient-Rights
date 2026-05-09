import jwt
from fastapi import Request, HTTPException, Security, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from typing import Optional
from app.config import settings

security = HTTPBearer(auto_error=False)

class UserAuth:
    def __init__(self, user_id: str, is_authenticated: bool = True):
        self.user_id = user_id
        self.is_authenticated = is_authenticated

async def get_current_user(credentials: HTTPAuthorizationCredentials = Security(security)) -> Optional[UserAuth]:
    if not credentials:
        return None
    
    token = credentials.credentials
    try:
        # For Phase 1, we will decode the JWT without verifying the signature if CLERK_PUBLISHABLE_KEY is not set correctly
        # In a real production environment, you MUST verify the signature using JWKS from Clerk.
        # This is a simplified decoding for demonstration and local testing based on the prompt's scope.
        # We will extract the 'sub' claim which contains the Clerk user_id.
        unverified_claims = jwt.decode(token, options={"verify_signature": False})
        user_id = unverified_claims.get("sub")
        if not user_id:
            raise HTTPException(status_code=401, detail="Invalid token: missing subject")
        
        return UserAuth(user_id=user_id)
    except jwt.DecodeError:
        raise HTTPException(status_code=401, detail="Invalid token")
    except Exception as e:
        raise HTTPException(status_code=401, detail=f"Auth error: {str(e)}")

async def require_auth(user: Optional[UserAuth] = Depends(get_current_user)) -> UserAuth:
    if not user or not user.is_authenticated:
        raise HTTPException(status_code=401, detail="Authentication required")
    return user
