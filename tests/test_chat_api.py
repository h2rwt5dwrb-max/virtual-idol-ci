import json
import shutil
import sqlite3
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage

from app.agents import agent as agent_module
from app.agents import tools as tools_module
from app.api.chat import get_agent
from app.core import database
from app.main import app
from app.services import auth as auth_service
from app.services import chat as chat_service

FIXED_NOW = datetime(2026, 12, 30, 12, 0, tzinfo=ZoneInfo("Asia/Seoul"))
FIXED_EPOCH = int(FIXED_NOW.timestamp())
PHOTO_URL = "/photos/test-only.png"
FAN_PASSWORD = "test-password"


class FrozenDateTime(datetime):
    @classmethod
    def now(cls, tz=None):
        if tz is None:
            return FIXED_NOW.replace(tzinfo=None)
        return FIXED_NOW.astimezone(tz)


class CountingAgent:
    def __init__(self):
        self.invoke_calls = 0
        self.astream_calls = 0

    def invoke(self, state, *, context):
        self.invoke_calls += 1
        return {"messages": [AIMessage(content="안녕! 오늘도 반가워!")]}

    async def astream(self, state, *, context, stream_mode, version):
        self.astream_calls += 1
        content = state["messages"][-1].content
        if "사진" in content:
            context.photo_url = PHOTO_URL
            yield {
                "type": "custom",
                "data": {"kind": "status", "message": "사진을 준비하고 있어요."},
            }
            chunks = ("사진을 ", "준비했어요!")
        else:
            chunks = ("안녕! ", "오늘도 반가워!")

        for chunk in chunks:
            yield {
                "type": "messages",
                "data": (AIMessage(content=chunk), {"langgraph_node": "model"}),
            }


@pytest.fixture
def test_context(tmp_path, monkeypatch):
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    source_data = Path(__file__).resolve().parents[1] / "data"
    shutil.copyfile(source_data / "idols.json", data_dir / "idols.json")
    shutil.copyfile(source_data / "schedules.json", data_dir / "schedules.json")

    monkeypatch.setattr(database, "DATABASE_PATH", tmp_path / "idol.db")
    monkeypatch.setattr(database, "PROJECT_DIR", tmp_path)
    monkeypatch.setattr(agent_module, "get_settings", lambda: pytest.fail("실제 모델 설정을 읽으면 안 됩니다."))
    monkeypatch.setattr(chat_service, "datetime", FrozenDateTime)
    monkeypatch.setattr(tools_module, "datetime", FrozenDateTime)
    monkeypatch.setattr(auth_service.time, "time", lambda: FIXED_EPOCH)
    monkeypatch.setattr(tools_module.time, "time", lambda: FIXED_EPOCH)

    fake_agent = CountingAgent()
    app.dependency_overrides[get_agent] = lambda: fake_agent
    monkeypatch.setattr("app.main.PROJECT_DIR", tmp_path)
    try:
        with TestClient(app) as client:
            yield client, fake_agent, tmp_path / "idol.db", tmp_path / "photos"
    finally:
        app.dependency_overrides.clear()


def create_fan(client: TestClient, username: str) -> str:
    signup = client.post(
        "/auth/signup",
        json={"username": username, "password": FAN_PASSWORD, "nickname": username},
    )
    assert signup.status_code == 201
    login = client.post("/auth/login", json={"username": username, "password": FAN_PASSWORD})
    assert login.status_code == 200
    return login.json()["access_token"]


def chat_path(api_kind: str, idol_number: int = 1) -> str:
    suffix = "/stream" if api_kind == "stream" else ""
    return f"/idols/{idol_number}/messages{suffix}"


def parse_sse(response_text: str) -> list[tuple[str, dict]]:
    events = []
    event_name = None
    data_lines = []
    for line in response_text.splitlines() + [""]:
        if line.startswith("event: "):
            event_name = line.removeprefix("event: ")
        elif line.startswith("data: "):
            data_lines.append(line.removeprefix("data: "))
        elif not line and event_name is not None:
            events.append((event_name, json.loads("\n".join(data_lines))))
            event_name = None
            data_lines = []
    return events


@pytest.mark.parametrize("api_kind", ["json", "stream"])
def test_chat_without_login_is_rejected_before_model_call(test_context, api_kind):
    client, fake_agent, _, _ = test_context

    response = client.post(chat_path(api_kind), json={"content": "안녕!"})

    assert response.status_code == 401
    assert fake_agent.invoke_calls + fake_agent.astream_calls == 0


@pytest.mark.parametrize("api_kind", ["json", "stream"])
def test_missing_idol_is_rejected_before_model_call(test_context, api_kind):
    client, fake_agent, _, _ = test_context
    token = create_fan(client, "missing-idol-fan")

    response = client.post(
        chat_path(api_kind, idol_number=999),
        json={"content": "안녕!"},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 404
    assert fake_agent.invoke_calls + fake_agent.astream_calls == 0


@pytest.mark.parametrize("api_kind", ["json", "stream"])
@pytest.mark.parametrize("content", ["", "   "])
def test_blank_message_is_rejected_before_model_call(test_context, api_kind, content):
    client, fake_agent, _, _ = test_context
    token = create_fan(client, "blank-message-fan")

    response = client.post(
        chat_path(api_kind),
        json={"content": content},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 422
    assert fake_agent.invoke_calls + fake_agent.astream_calls == 0


def test_greeting_stream_events_follow_api_spec(test_context):
    client, fake_agent, _, _ = test_context
    token = create_fan(client, "greeting-fan")

    response = client.post(
        chat_path("stream"),
        json={"content": "안녕!"},
        headers={"Authorization": f"Bearer {token}"},
    )
    events = parse_sse(response.text)

    assert response.status_code == 200
    assert [name for name, _ in events] == ["token", "token", "done"]
    assert events[-1][1] == {"photo_url": None}
    assert fake_agent.astream_calls == 1


def test_photo_stream_events_follow_api_spec_without_generating_photo(test_context):
    client, fake_agent, _, photos_dir = test_context
    token = create_fan(client, "photo-fan")

    response = client.post(
        chat_path("stream"),
        json={"content": "사진 부탁해"},
        headers={"Authorization": f"Bearer {token}"},
    )
    events = parse_sse(response.text)

    assert response.status_code == 200
    assert [name for name, _ in events] == ["status", "token", "token", "done"]
    assert events[0][1] == {"message": "사진을 준비하고 있어요."}
    assert events[1][1] == {"text": "사진을 "}
    assert events[2][1] == {"text": "준비했어요!"}
    assert events[3][1] == {"photo_url": PHOTO_URL}
    assert fake_agent.astream_calls == 1
    assert list(photos_dir.iterdir()) == []


@pytest.mark.parametrize("api_kind", ["json", "stream"])
def test_completed_chat_is_saved_and_only_visible_to_requesting_fan(test_context, api_kind):
    client, fake_agent, _, _ = test_context
    fan_token = create_fan(client, f"owner-{api_kind}")
    other_fan_token = create_fan(client, f"other-{api_kind}")
    headers = {"Authorization": f"Bearer {fan_token}"}

    response = client.post(
        chat_path(api_kind),
        json={"content": "안녕!"},
        headers=headers,
    )

    assert response.status_code == 200
    history = client.get(chat_path("json"), headers=headers)
    other_history = client.get(
        chat_path("json"),
        headers={"Authorization": f"Bearer {other_fan_token}"},
    )
    assert history.status_code == 200
    assert [(row["role"], row["content"]) for row in history.json()] == [
        ("user", "안녕!"),
        ("idol", "안녕! 오늘도 반가워!"),
    ]
    assert other_history.status_code == 200
    assert other_history.json() == []
    assert fake_agent.invoke_calls + fake_agent.astream_calls == 1


def test_fan_cannot_register_official_schedule(test_context):
    client, _, db_path, _ = test_context
    token = create_fan(client, "schedule-fan")
    headers = {"Authorization": f"Bearer {token}"}
    with sqlite3.connect(db_path) as connection:
        before_count = connection.execute("SELECT COUNT(*) FROM schedules").fetchone()[0]

    response = client.post(
        "/admin/schedules",
        json={"idol_number": 1, "title": "팬이 만든 일정", "starts_at": "2027-02-01T12:00"},
        headers=headers,
    )

    with sqlite3.connect(db_path) as connection:
        after_count = connection.execute("SELECT COUNT(*) FROM schedules").fetchone()[0]
    assert response.status_code == 403
    assert after_count == before_count
