import sqlite3
from collections.abc import AsyncIterator
from datetime import datetime
from zoneinfo import ZoneInfo

from fastapi import HTTPException
from langchain_core.messages import AIMessage, HumanMessage

from app.agents.context import ChatContext
from app.core import database
from app.db import memories, messages, photos
from app.services.idols import get_idol

KOREA = ZoneInfo("Asia/Seoul")
PHOTO_TERMS = ("사진", "이미지", "그림", "포토", "셀카", "화보", "photo")
PHOTO_ACTIONS = ("보내", "그려", "만들", "찍어", "생성", "부탁", "보여")
PHOTO_LIMIT_REPLY = "오늘 보낼 수 있는 사진 세 장을 모두 사용했어요. 내일 다시 요청해 주세요."
PHOTO_NOT_SENT_REPLY = "이번 요청에서는 사진을 보내지 못했어요. 사진이 첨부되지 않았습니다."


def prepare_stream(connection: sqlite3.Connection, user_id: int, idol_number: int, content: str):
    """SSE 응답을 열기 전에 아이돌과 팬별 대화 문맥을 준비합니다."""
    profile = get_idol(connection, idol_number)
    current = datetime.now(KOREA)
    today = current.date().isoformat()

    if is_photo_request(content) and photos.count_for_day(connection, user_id, today, int(current.timestamp())) >= 3:
        reply = PHOTO_LIMIT_REPLY
        created_at = current.isoformat(timespec="seconds")
        message_id = messages.save_exchange(connection, user_id, idol_number, content, reply, None, created_at)
        return {"reply": reply, "message_id": message_id, "photo_url": None}

    previous = messages.history(connection, user_id, idol_number, limit=10)
    memory_rows = memories.list_for_idol(connection, user_id, idol_number)
    now = current.isoformat(timespec="seconds")
    context = ChatContext(
        user_id=user_id,
        idol_number=idol_number,
        database_path=database.DATABASE_PATH,
        project_dir=database.PROJECT_DIR,
        profile=profile,
        memories=[row["content"] for row in memory_rows],
        now=now,
    )
    conversation = [
        HumanMessage(content=row["content"]) if row["role"] == "user" else AIMessage(content=row["content"])
        for row in previous
    ]
    conversation.append(HumanMessage(content=content))
    return {"context": context, "conversation": conversation, "content": content}


def _text_from_content(content) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "".join(
            item.get("text", "") for item in content if isinstance(item, dict) and item.get("type") == "text"
        )
    return ""


async def stream_message(
    connection: sqlite3.Connection, user_id: int, idol_number: int, prepared: dict, agent
) -> AsyncIterator[dict]:
    """LangGraph 스트림에서 상태와 답 글만 골라 SSE 서비스 이벤트로 반환합니다."""
    if "reply" in prepared:
        yield {"event": "token", "data": {"text": prepared["reply"]}}
        yield {"event": "done", "data": {"photo_url": None}}
        return

    context = prepared["context"]
    text_parts = []
    async for part in agent.astream(
        {"messages": prepared["conversation"]},
        context=context,
        stream_mode=["messages", "custom"],
        version="v2",
    ):
        if part["type"] == "custom":
            data = part["data"]
            if data.get("kind") == "status":
                yield {"event": "status", "data": {"message": data["message"]}}
        elif part["type"] == "messages":
            message, metadata = part["data"]
            if metadata.get("langgraph_node") != "model":
                continue
            text = _text_from_content(message.content)
            if text and not (context.photo_error or context.photo_limit_reached):
                text_parts.append(text)
                yield {"event": "token", "data": {"text": text}}

    if context.photo_limit_reached:
        reply = PHOTO_LIMIT_REPLY
        yield {"event": "token", "data": {"text": reply}}
    elif context.photo_error:
        reply = PHOTO_NOT_SENT_REPLY
        yield {"event": "token", "data": {"text": reply}}
    else:
        reply = "".join(text_parts)

    created_at = datetime.now(KOREA).isoformat(timespec="seconds")
    messages.save_exchange(
        connection,
        user_id,
        idol_number,
        prepared["content"],
        reply,
        context.photo_url,
        created_at,
    )
    yield {"event": "done", "data": {"photo_url": context.photo_url}}


def is_photo_request(content: str) -> bool:
    text = content.casefold()
    return any(term in text for term in PHOTO_TERMS) and any(action in text for action in PHOTO_ACTIONS)


def claims_photo_sent(reply: str) -> bool:
    text = reply.casefold()
    has_photo = any(term in text for term in PHOTO_TERMS)
    has_success_claim = any(verb in text for verb in ("보냈", "만들었", "완성했", "준비했", "그렸"))
    return has_photo and has_success_claim


def is_photo_refusal(reply: str) -> bool:
    text = reply.casefold()
    return any(
        phrase in text
        for phrase in (
            "수 없",
            "못 해",
            "못하",
            "하지 않을",
            "않겠",
            "만들지 않",
            "보내지 않",
            "거절",
            "허용되지",
        )
    )


def history(connection: sqlite3.Connection, user_id: int, idol_number: int):
    get_idol(connection, idol_number)
    return [dict(row) for row in messages.history(connection, user_id, idol_number)]


def send_message(connection: sqlite3.Connection, user_id: int, idol_number: int, content: str, agent):
    profile = get_idol(connection, idol_number)
    photo_request = is_photo_request(content)
    previous = messages.history(connection, user_id, idol_number, limit=10)
    memory_rows = memories.list_for_idol(connection, user_id, idol_number)
    current = datetime.now(KOREA)
    now = current.isoformat(timespec="seconds")
    today = current.date().isoformat()

    if photo_request and photos.count_for_day(connection, user_id, today, int(current.timestamp())) >= 3:
        reply = PHOTO_LIMIT_REPLY
        created_at = datetime.now(KOREA).isoformat(timespec="seconds")
        message_id = messages.save_exchange(connection, user_id, idol_number, content, reply, None, created_at)
        return {"message_id": message_id, "reply": reply, "photo_url": None, "created_at": created_at}

    context = ChatContext(
        user_id=user_id,
        idol_number=idol_number,
        database_path=database.DATABASE_PATH,
        project_dir=database.PROJECT_DIR,
        profile=profile,
        memories=[row["content"] for row in memory_rows],
        now=now,
    )
    conversation = [
        HumanMessage(content=row["content"]) if row["role"] == "user" else AIMessage(content=row["content"])
        for row in previous
    ]
    conversation.append(HumanMessage(content=content))
    result = agent.invoke({"messages": conversation}, context=context)
    if context.photo_error:
        raise HTTPException(status_code=502, detail="사진 생성에 실패했습니다.")
    reply = result["messages"][-1].text
    if context.photo_limit_reached:
        reply = PHOTO_LIMIT_REPLY
    elif context.photo_url is None and (photo_request or claims_photo_sent(reply)) and not is_photo_refusal(reply):
        reply = PHOTO_NOT_SENT_REPLY
    created_at = datetime.now(KOREA).isoformat(timespec="seconds")
    message_id = messages.save_exchange(connection, user_id, idol_number, content, reply, context.photo_url, created_at)
    return {"message_id": message_id, "reply": reply, "photo_url": context.photo_url, "created_at": created_at}
