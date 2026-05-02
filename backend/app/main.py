from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app.api.auth import router as auth_router
from app.api.chat import router as chat_router
from app.api.thread import router as thread_router
from app.core.config import settings
from app.db.base import Base
from app.db.session import engine
from app.models import ChatMessage, ChatThread, User

app = FastAPI(title=settings.app_name)

# For development: accept any localhost origin
if settings.environment.lower() == "development":
    allow_origins = [
        "http://localhost",
        "http://localhost:3000",
        "http://localhost:5173",
        "http://localhost:5174",
        "http://localhost:5175",
        "http://127.0.0.1",
        "http://127.0.0.1:3000",
        "http://127.0.0.1:5173",
        "http://127.0.0.1:5174",
    ]
else:
    allow_origins = [settings.frontend_origin]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allow_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router, prefix="/api")
app.include_router(thread_router, prefix="/api")
app.include_router(chat_router, prefix="/api")


@app.on_event("startup")
async def startup_event() -> None:
    async with engine.begin() as conn:
        # Create new tables (chat_threads must exist before FK on chat_messages)
        await conn.run_sync(Base.metadata.create_all)
        # Apply incremental column additions for pre-existing tables
        await conn.execute(
            text("ALTER TABLE users ADD COLUMN IF NOT EXISTS google_id VARCHAR(255) UNIQUE")
        )
        await conn.execute(
            text("ALTER TABLE users ALTER COLUMN hashed_password DROP NOT NULL")
        )
        await conn.execute(
            text(
                "ALTER TABLE chat_messages ADD COLUMN IF NOT EXISTS thread_id UUID "
                "REFERENCES chat_threads(id) ON DELETE CASCADE"
            )
        )


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}
