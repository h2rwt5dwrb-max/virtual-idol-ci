import json
import logging
import secrets
import sqlite3
import time
from contextlib import closing
from datetime import datetime
from zoneinfo import ZoneInfo

from langchain.tools import ToolRuntime, tool

from app.agents.context import ChatContext
from app.agents.photos import PhotoGenerationError, generate_photo
from app.db import memories, photos, schedules

logger = logging.getLogger(__name__)
KOREA = ZoneInfo("Asia/Seoul")


def connect(context: ChatContext):
    connection = sqlite3.connect(context.database_path, timeout=10, check_same_thread=False)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


@tool
def find_schedules(runtime: ToolRuntime[ChatContext]) -> str:
    """아이돌의 다음 일정이나 가장 가까운 라이브를 질문받으면 답하기 전에 먼저 호출합니다."""
    runtime.stream_writer({"kind": "status", "message": "일정을 찾고 있어요."})
    logger.info("도구 호출: 일정 찾기")
    context = runtime.context
    with closing(connect(context)) as connection:
        rows = schedules.upcoming(connection, context.idol_number, datetime.now(KOREA).strftime("%Y-%m-%dT%H:%M:%S"))
    return json.dumps([dict(row) for row in rows], ensure_ascii=False)


@tool
def remember_fan(content: str, runtime: ToolRuntime[ChatContext]) -> str:
    """팬이 근황이나 취향을 말하면 기억해 달라는 말이 없어도 답하기 전에 먼저 기록합니다. 개인정보는 기록하지 않습니다."""
    runtime.stream_writer({"kind": "status", "message": "말해 준 내용을 기억하고 있어요."})
    logger.info("도구 호출: 기억하기")
    context = runtime.context
    if not content.strip():
        return "빈 메모는 저장하지 않았습니다."
    with closing(connect(context)) as connection:
        memories.create(
            connection,
            context.user_id,
            context.idol_number,
            content.strip(),
            datetime.now(KOREA).isoformat(timespec="seconds"),
        )
    return "팬과 아이돌을 구분해 메모했습니다."


@tool
def send_photo(scene: str, runtime: ToolRuntime[ChatContext]) -> str:
    """팬이 아이돌의 사진을 부탁할 때 호출합니다. scene에는 요청한 장면만 적습니다."""
    runtime.stream_writer({"kind": "status", "message": "사진을 준비하고 있어요. 조금 오래 걸릴 수 있어요."})
    logger.info("도구 호출: 사진 보내기")
    context = runtime.context
    with context.photo_lock:
        if context.photo_url:
            return "이번 요청에서 사진을 이미 만들었습니다."
        if context.photo_error:
            return "사진 생성에 실패했습니다."
        if context.photo_limit_reached:
            return "오늘 보낼 수 있는 사진 세 장을 모두 보냈습니다."
        now = datetime.now(KOREA)
        request_id = secrets.token_urlsafe(24)
        with closing(connect(context)) as connection:
            if not photos.reserve(connection, request_id, context.user_id, now.date().isoformat(), int(time.time())):
                context.photo_limit_reached = True
                return "오늘 보낼 수 있는 사진 세 장을 모두 보냈습니다."
        try:
            image_name = context.profile["image_url"].removeprefix("/profiles/")
            profile_dir = (context.project_dir / "data/profiles").resolve()
            image_path = (profile_dir / image_name).resolve()
            if image_path.parent != profile_dir:
                raise PhotoGenerationError("프로필 사진 경로가 잘못되었습니다.")
            url = generate_photo(context.project_dir, image_path, scene)
            with closing(connect(context)) as connection:
                photos.complete(connection, request_id)
            context.photo_url = url
            return "사진을 만들었습니다. 사진 주소는 서버가 별도 항목으로 전달합니다."
        except PhotoGenerationError as exc:
            logger.warning("사진 보내기 도구 실패 reason=%s", exc.reason)
            with closing(connect(context)) as connection:
                photos.release(connection, request_id)
            context.photo_error = True
            return "사진 생성에 실패했습니다."
        except Exception as exc:
            logger.error("사진 보내기 도구 실패 reason=unexpected_error error_type=%s", type(exc).__name__)
            with closing(connect(context)) as connection:
                photos.release(connection, request_id)
            context.photo_error = True
            return "사진 생성에 실패했습니다."
