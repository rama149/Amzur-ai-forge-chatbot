import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.db.session import get_db_session
from app.models.user import User
from app.schemas.chat import ChatMessageResponse, ChatRequest, ChatResponse
from app.services.chat_service import generate_chat_reply, get_chat_history

router = APIRouter(prefix="/chat", tags=["chat"])


@router.post("", response_model=ChatResponse)
async def chat(
    payload: ChatRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> ChatResponse:
    reply, thread_title = await generate_chat_reply(
        message=payload.message,
        user_id=current_user.id,
        user_email=current_user.email,
        thread_id=payload.thread_id,
        db=db,
    )
    return ChatResponse(reply=reply, thread_title=thread_title)


@router.get("/history", response_model=list[ChatMessageResponse])
async def history(
    thread_id: uuid.UUID | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> list[ChatMessageResponse]:
    items = await get_chat_history(user_id=current_user.id, thread_id=thread_id, db=db)
    return [
        ChatMessageResponse(id=item.id, role=item.role, content=item.content, created_at=item.created_at)
        for item in items
    ]
