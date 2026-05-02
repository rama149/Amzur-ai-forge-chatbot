from fastapi import Cookie, Depends, Header, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.security import decode_access_token
from app.db.session import get_db_session
from app.models.user import User
from app.services.auth_service import get_user_by_id


async def get_current_user(
    token: str | None = Cookie(default=None, alias=settings.auth_cookie_name),
    authorization: str | None = Header(default=None),
    db: AsyncSession = Depends(get_db_session),
) -> User:
    # Try to get token from Authorization header first (Bearer token)
    if isinstance(authorization, str) and authorization:
        parts = authorization.split()
        if len(parts) == 2 and parts[0].lower() == "bearer":
            token = parts[1]

    if not token:
        raise HTTPException(
            status_code=401,
            detail={"error": "unauthorized", "message": "Authentication required"},
        )

    user_id = decode_access_token(token)
    return await get_user_by_id(user_id=user_id, db=db)
