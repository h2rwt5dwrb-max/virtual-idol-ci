from fastapi import APIRouter
from pydantic import BaseModel

from app.core.auth import CurrentUser
from app.core.database import ConnectionDep
from app.services import memories

router = APIRouter(prefix="/memories", tags=["메모"])


class Memory(BaseModel):
    memory_id: int
    idol_number: int
    content: str
    created_at: str


class DeletedMemory(BaseModel):
    memory_id: int
    deleted: bool


@router.get("", responses={401: {"description": "토큰이 없거나 유효하지 않음"}})
def read_memories(connection: ConnectionDep, user: CurrentUser) -> list[Memory]:
    return memories.list_memories(connection, user["user_id"])


@router.delete(
    "/{memory_id}",
    responses={
        401: {"description": "토큰이 없거나 유효하지 않음"},
        404: {"description": "없는 메모 또는 다른 팬의 메모"},
    },
)
def delete_memory(memory_id: int, connection: ConnectionDep, user: CurrentUser) -> DeletedMemory:
    return memories.delete_memory(connection, user["user_id"], memory_id)
