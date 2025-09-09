from typing import Optional
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import jwt
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from .config import settings
from .database import get_db
from ..models.user import User


bearer_scheme = HTTPBearer(auto_error=False)


async def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: AsyncSession = Depends(get_db),
) -> User:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing bearer token")

    token = credentials.credentials

    try:
        # Decode without verification to read iss; for production, verify with JWKs
        unverified = jwt.get_unverified_claims(token)
        issuer = unverified.get("iss")
        if settings.supabase_url and issuer and not issuer.startswith(settings.supabase_url):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token issuer")

        email = unverified.get("email") or (unverified.get("user_metadata") or {}).get("email")
        username = (
            (unverified.get("user_metadata") or {}).get("user_name")
            or (email.split("@")[0] if email else None)
            or unverified.get("sub")
        )
        if not username:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Token missing user identity")
    except Exception:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")

    # Ensure user exists or create
    stmt = select(User).where(User.username == username)
    result = await db.execute(stmt)
    user = result.scalar_one_or_none()
    if user is None:
        user = User(username=username, email=email or f"{username}@example.com")
        db.add(user)
        await db.commit()
        await db.refresh(user)

    return user



