import asyncio
import uuid
from datetime import datetime, timezone

from fastapi import HTTPException
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.llm import build_chat_llm
from app.core.config import settings
from app.models.chat_thread import ChatThread


_title_prompt = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            "Generate a concise 3-5 word title for a chat thread based on the user's first message. "
            "Respond with ONLY the title — no quotes, no punctuation, no explanation.",
        ),
        ("human", "{message}"),
    ]
)


def _invoke_title_chain(message: str, user_email: str) -> str:
    llm = build_chat_llm().bind(
        user=user_email,
        extra_body={
            "metadata": {
                "application": settings.app_name,
                "environment": settings.environment,
            }
        },
    )
    chain = _title_prompt | llm | StrOutputParser()
    return chain.invoke(
        {"message": message[:200]},
        config={"metadata": {"user_email": user_email}},
    )


async def get_all_threads(user_id: uuid.UUID, db: AsyncSession) -> list[ChatThread]:
    result = await db.execute(
        select(ChatThread)
        .where(ChatThread.user_id == user_id)
        .order_by(ChatThread.updated_at.desc())
    )
    return list(result.scalars().all())


async def create_thread(user_id: uuid.UUID, title: str, db: AsyncSession) -> ChatThread:
    thread = ChatThread(user_id=user_id, title=title or "New Thread")
    db.add(thread)
    await db.commit()
    await db.refresh(thread)
    return thread


async def update_thread_title(
    thread_id: uuid.UUID, user_id: uuid.UUID, title: str, db: AsyncSession
) -> ChatThread:
    thread = await db.get(ChatThread, thread_id)
    if not thread or thread.user_id != user_id:
        raise HTTPException(
            status_code=404,
            detail={"error": "not_found", "message": "Thread not found"},
        )
    thread.title = title
    thread.updated_at = datetime.now(timezone.utc)
    await db.commit()
    await db.refresh(thread)
    return thread


async def delete_thread(thread_id: uuid.UUID, user_id: uuid.UUID, db: AsyncSession) -> None:
    thread = await db.get(ChatThread, thread_id)
    if not thread or thread.user_id != user_id:
        raise HTTPException(
            status_code=404,
            detail={"error": "not_found", "message": "Thread not found"},
        )
    await db.delete(thread)
    await db.commit()


async def auto_rename_thread(
    thread_id: uuid.UUID, first_message: str, user_email: str, db: AsyncSession
) -> str:
    try:
        title = await asyncio.to_thread(_invoke_title_chain, first_message, user_email)
        title = title.strip()[:100] or "New Thread"
    except Exception:
        title = first_message[:50].strip() or "New Thread"

    thread = await db.get(ChatThread, thread_id)
    if thread:
        thread.title = title
        thread.updated_at = datetime.now(timezone.utc)
        await db.commit()
    return title
