from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import APIRouter, Depends
from fastapi.sse import EventSourceResponse, ServerSentEvent
from pydantic import BaseModel, field_validator

from app.agents.agent import get_agent
from app.core.auth import CurrentUser
from app.core.database import ConnectionDep
from app.services import chat

router = APIRouter(prefix="/idols/{idol_number}/messages", tags=["대화"])
AgentDep = Annotated[object, Depends(get_agent, scope="lifespan")]


class MessageRequest(BaseModel):
    content: str

    @field_validator("content")
    @classmethod
    def not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("메시지는 비어 있을 수 없습니다.")
        return value


class ChatReply(BaseModel):
    message_id: int
    reply: str
    photo_url: str | None
    created_at: str


class Message(BaseModel):
    message_id: int
    role: str
    content: str
    photo_url: str | None
    created_at: str


def get_stream_setup(
    idol_number: int, data: MessageRequest, connection: ConnectionDep, user: CurrentUser, agent: AgentDep
) -> dict:
    prepared = chat.prepare_stream(connection, user["user_id"], idol_number, data.content)
    return {
        "connection": connection,
        "user_id": user["user_id"],
        "idol_number": idol_number,
        "prepared": prepared,
        "agent": agent,
    }


StreamSetupDep = Annotated[dict, Depends(get_stream_setup)]


@router.post(
    "",
    responses={
        401: {"description": "토큰이 없거나 유효하지 않음"},
        404: {"description": "없는 아이돌"},
        502: {"description": "사진 생성 실패"},
    },
)
def send_message(
    idol_number: int, data: MessageRequest, connection: ConnectionDep, user: CurrentUser, agent: AgentDep
) -> ChatReply:
    return chat.send_message(connection, user["user_id"], idol_number, data.content, agent)


@router.post(
    "/stream",
    response_class=EventSourceResponse,
    responses={
        401: {"description": "토큰이 없거나 유효하지 않음"},
        404: {"description": "없는 아이돌"},
        422: {"description": "아이돌 번호나 메시지 형식이 올바르지 않음"},
    },
)
async def stream_message(setup: StreamSetupDep) -> AsyncIterator[ServerSentEvent]:
    async for item in chat.stream_message(
        setup["connection"],
        setup["user_id"],
        setup["idol_number"],
        setup["prepared"],
        setup["agent"],
    ):
        yield ServerSentEvent(event=item["event"], data=item["data"])


@router.get(
    "",
    responses={
        401: {"description": "토큰이 없거나 유효하지 않음"},
        404: {"description": "없는 아이돌"},
    },
)
def read_history(idol_number: int, connection: ConnectionDep, user: CurrentUser) -> list[Message]:
    return chat.history(connection, user["user_id"], idol_number)
