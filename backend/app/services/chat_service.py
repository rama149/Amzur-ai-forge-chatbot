import asyncio
import uuid

from fastapi import HTTPException
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from openai import OpenAIError
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.llm import build_chat_llm
from app.core.config import settings
from app.models.chat_message import ChatMessage


prompt = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            "You are a helpful chatbot. Keep answers concise and actionable.",
        ),
        ("human", "{human_input}"),
    ]
)


def _invoke_chain(message: str, user_email: str) -> str:
    llm = build_chat_llm().bind(
        user=user_email,
        extra_body={
            "metadata": {
                "application": settings.app_name,
                "environment": settings.environment,
            }
        },
    )
    chain = prompt | llm | StrOutputParser()
    return chain.invoke(
        {"human_input": message},
        config={"metadata": {"user_email": user_email}},
    )


async def generate_chat_reply(
    message: str,
    user_id: uuid.UUID,
    user_email: str,
    thread_id: uuid.UUID | None,
    db: AsyncSession,
) -> tuple[str, str | None]:
    """Returns (reply, updated_thread_title_or_None)."""
    # Detect first message in thread for auto-rename
    is_first = False
    if thread_id:
        count = await db.scalar(
            select(func.count()).select_from(ChatMessage).where(ChatMessage.thread_id == thread_id)
        )
        is_first = count == 0

    db.add(ChatMessage(user_id=user_id, thread_id=thread_id, role="user", content=message))

    try:
        reply = await asyncio.to_thread(_invoke_chain, message, user_email)
        db.add(ChatMessage(user_id=user_id, thread_id=thread_id, role="assistant", content=reply))
        await db.commit()
    except OpenAIError as exc:
        await db.rollback()
        raise HTTPException(
            status_code=502,
            detail={"error": "llm_error", "message": str(exc)},
        ) from exc
    except Exception as exc:
        await db.rollback()
        raise HTTPException(
            status_code=500,
            detail={"error": "unexpected", "message": str(exc)},
        ) from exc

    # Auto-rename thread on first message
    new_title: str | None = None
    if thread_id and is_first:
        from app.services.thread_service import auto_rename_thread  # avoid circular import
        new_title = await auto_rename_thread(
            thread_id=thread_id, first_message=message, user_email=user_email, db=db
        )

    return reply, new_title


async def get_chat_history(
    user_id: uuid.UUID, thread_id: uuid.UUID | None, db: AsyncSession
) -> list[ChatMessage]:
    q = select(ChatMessage).where(ChatMessage.user_id == user_id)
    if thread_id:
        q = q.where(ChatMessage.thread_id == thread_id)
    result = await db.scalars(q.order_by(ChatMessage.created_at.asc()))
    return list(result)
