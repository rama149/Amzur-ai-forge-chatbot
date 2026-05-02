from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parents[2]
ENV_FILE = BASE_DIR / ".env"


class Settings(BaseSettings):
    app_name: str = "amzur-ai-chat"
    environment: str = "development"
    secret_key: str = "change-me"
    jwt_expire_minutes: int = 480
    auth_cookie_name: str = "amzur_access_token"
    litellm_proxy_url: str = "https://litellm.amzur.com"
    litellm_api_key: str = ""
    llm_model: str = "gemini/gemini-2.5-flash"
    database_url: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/amzur_ai_chat"
    frontend_origin: str = "http://localhost:5175"
    # Google OAuth — optional; app boots without these set
    google_client_id: str | None = None
    google_client_secret: str | None = None
    google_redirect_uri: str = "http://localhost:8000/api/auth/google/callback"

    model_config = SettingsConfigDict(env_file=ENV_FILE, env_file_encoding="utf-8", extra="ignore")


settings = Settings()
