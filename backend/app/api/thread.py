import uuid

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.db.session import get_db_session
from app.models.user import User
from app.schemas.thread import ThreadCreate, ThreadResponse, ThreadUpdate
from app.services.thread_service import (
    create_thread,
    delete_thread,
    get_all_threads,
    update_thread_title,
)

router = APIRouter(prefix="/threads", tags=["threads"])


@router.get("", response_model=list[ThreadResponse])
async def list_threads(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> list[ThreadResponse]:
    threads = await get_all_threads(user_id=current_user.id, db=db)
    return [ThreadResponse(id=t.id, title=t.title, created_at=t.created_at, updated_at=t.updated_at) for t in threads]


@router.post("", response_model=ThreadResponse, status_code=status.HTTP_201_CREATED)
async def create_new_thread(
    payload: ThreadCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> ThreadResponse:
    thread = await create_thread(user_id=current_user.id, title=payload.title, db=db)
    return ThreadResponse(id=thread.id, title=thread.title, created_at=thread.created_at, updated_at=thread.updated_at)


@router.patch("/{thread_id}", response_model=ThreadResponse)
async def rename_thread(
    thread_id: uuid.UUID,
    payload: ThreadUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> ThreadResponse:
    thread = await update_thread_title(thread_id=thread_id, user_id=current_user.id, title=payload.title, db=db)
    return ThreadResponse(id=thread.id, title=thread.title, created_at=thread.created_at, updated_at=thread.updated_at)


@router.delete("/{thread_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_thread(
    thread_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> None:
    await delete_thread(thread_id=thread_id, user_id=current_user.id, db=db)
