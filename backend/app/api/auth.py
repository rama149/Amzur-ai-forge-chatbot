from urllib.parse import urlencode

from fastapi import APIRouter, Depends, Response, status
from fastapi.responses import RedirectResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.config import settings
from app.core.security import create_access_token, decode_access_token
from app.db.session import get_db_session
from app.models.user import User
from app.schemas.auth import LoginRequest, LoginResponse, RegisterRequest, UserResponse
from app.services.auth_service import get_user_by_id, google_oauth_login, login_user, register_user

router = APIRouter(prefix="/auth", tags=["auth"])

_GOOGLE_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"


def _set_auth_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        key=settings.auth_cookie_name,
        value=token,
        path="/",
        httponly=True,
        samesite="lax",
        secure=settings.environment.lower() != "development",
        max_age=settings.jwt_expire_minutes * 60,
    )


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def register(payload: RegisterRequest, db: AsyncSession = Depends(get_db_session)) -> UserResponse:
    user = await register_user(payload=payload, db=db)
    return UserResponse(id=user.id, email=user.email, full_name=user.full_name)


@router.post("/login", response_model=LoginResponse)
async def login(payload: LoginRequest, response: Response, db: AsyncSession = Depends(get_db_session)) -> LoginResponse:
    token = await login_user(payload=payload, db=db)
    _set_auth_cookie(response=response, token=token)
    user_id = decode_access_token(token)
    user = await get_user_by_id(user_id=user_id, db=db)
    return LoginResponse(
        user=UserResponse(id=user.id, email=user.email, full_name=user.full_name),
        token=token,
    )


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(response: Response) -> None:
    response.delete_cookie(key=settings.auth_cookie_name, path="/")


@router.get("/me", response_model=UserResponse)
async def me(current_user: User = Depends(get_current_user)) -> UserResponse:
    return UserResponse(id=current_user.id, email=current_user.email, full_name=current_user.full_name)


# ── Google OAuth ──────────────────────────────────────────────────────────────

@router.get("/google")
async def google_login() -> RedirectResponse:
    if not settings.google_client_id:
        from fastapi import HTTPException
        raise HTTPException(
            status_code=501,
            detail={"error": "not_configured", "message": "Google OAuth is not configured on this server"},
        )
    params = {
        "client_id": settings.google_client_id,
        "redirect_uri": settings.google_redirect_uri,
        "response_type": "code",
        "scope": "openid email profile",
        "access_type": "offline",
        "prompt": "select_account",
    }
    return RedirectResponse(url=f"{_GOOGLE_AUTH_URL}?{urlencode(params)}")


@router.get("/google/callback")
async def google_callback(code: str, db: AsyncSession = Depends(get_db_session)) -> RedirectResponse:
    user = await google_oauth_login(
        code=code,
        client_id=settings.google_client_id or "",
        client_secret=settings.google_client_secret or "",
        redirect_uri=settings.google_redirect_uri,
        db=db,
    )
    token = create_access_token(str(user.id))
    redirect = RedirectResponse(url=settings.frontend_origin)
    _set_auth_cookie(response=redirect, token=token)
    return redirect
