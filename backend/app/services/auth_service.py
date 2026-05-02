import uuid

import httpx
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import create_access_token, hash_password, verify_password
from app.models.user import User
from app.schemas.auth import LoginRequest, RegisterRequest

GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
GOOGLE_USERINFO_URL = "https://www.googleapis.com/oauth2/v3/userinfo"


def _ensure_employee_email(email: str) -> None:
    if not email.lower().endswith("@amzur.com"):
        raise HTTPException(
            status_code=403,
            detail={"error": "forbidden", "message": "Only Amzur employee accounts are allowed"},
        )


async def register_user(payload: RegisterRequest, db: AsyncSession) -> User:
    _ensure_employee_email(payload.email)

    existing = await db.scalar(select(User).where(User.email == payload.email.lower()))
    if existing:
        raise HTTPException(
            status_code=409,
            detail={"error": "conflict", "message": "Employee account already exists"},
        )

    user = User(
        email=payload.email.lower(),
        full_name=payload.full_name,
        hashed_password=hash_password(payload.password),
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return user


async def login_user(payload: LoginRequest, db: AsyncSession) -> str:
    _ensure_employee_email(payload.email)

    user = await db.scalar(select(User).where(User.email == payload.email.lower()))
    if not user or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(
            status_code=401,
            detail={"error": "invalid_credentials", "message": "Invalid email or password"},
        )

    return create_access_token(str(user.id))


async def get_user_by_id(user_id: str, db: AsyncSession) -> User:
    try:
        parsed_id = uuid.UUID(user_id)
    except ValueError as exc:
        raise HTTPException(
            status_code=401,
            detail={"error": "invalid_token", "message": "Invalid authentication token"},
        ) from exc

    user = await db.get(User, parsed_id)
    if not user:
        raise HTTPException(
            status_code=401,
            detail={"error": "invalid_token", "message": "User not found"},
        )
    return user


async def google_oauth_login(code: str, client_id: str, client_secret: str, redirect_uri: str, db: AsyncSession) -> User:
    async with httpx.AsyncClient() as client:
        token_resp = await client.post(
            GOOGLE_TOKEN_URL,
            data={
                "code": code,
                "client_id": client_id,
                "client_secret": client_secret,
                "redirect_uri": redirect_uri,
                "grant_type": "authorization_code",
            },
        )
        if token_resp.status_code != 200:
            raise HTTPException(
                status_code=400,
                detail={"error": "oauth_error", "message": "Failed to exchange Google code"},
            )
        token_data = token_resp.json()
        access_token = token_data.get("access_token")

        userinfo_resp = await client.get(
            GOOGLE_USERINFO_URL,
            headers={"Authorization": f"Bearer {access_token}"},
        )
        if userinfo_resp.status_code != 200:
            raise HTTPException(
                status_code=400,
                detail={"error": "oauth_error", "message": "Failed to fetch Google user info"},
            )
        info = userinfo_resp.json()

    email: str = info.get("email", "").lower()
    google_id: str = info.get("sub", "")
    full_name: str = info.get("name", email)

    if not email.endswith("@amzur.com"):
        raise HTTPException(
            status_code=403,
            detail={"error": "forbidden", "message": "Only Amzur employee Google accounts are allowed"},
        )

    # Link or create user
    user = await db.scalar(select(User).where(User.email == email))
    if user:
        if not user.google_id:
            user.google_id = google_id
            await db.commit()
    else:
        user = User(email=email, full_name=full_name, google_id=google_id, hashed_password=None)
        db.add(user)
        await db.commit()
        await db.refresh(user)

    return user
