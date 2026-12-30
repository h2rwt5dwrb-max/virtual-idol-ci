"""FastAPI 요청 함수. 화면은 이 모듈을 통해서만 서버와 통신합니다."""

import json
import os
from typing import Any

import httpx

API_URL = os.environ.get("IDOL_API_URL", "http://127.0.0.1:8000").rstrip("/")
DEFAULT_TIMEOUT = 15.0
CHAT_TIMEOUT = 180.0


class ApiError(Exception):
    def __init__(self, status_code: int, detail: str):
        self.status_code = status_code
        self.detail = detail
        super().__init__(detail)


def request(
    method: str,
    path: str,
    *,
    token: str | None = None,
    params: dict[str, Any] | None = None,
    body: dict[str, Any] | None = None,
    timeout: float = DEFAULT_TIMEOUT,
) -> Any:
    headers = {"Authorization": f"Bearer {token}"} if token else None
    try:
        response = httpx.request(
            method,
            f"{API_URL}{path}",
            headers=headers,
            params=params,
            json=body,
            timeout=timeout,
        )
    except httpx.RequestError as exc:
        raise ApiError(0, "API 서버에 연결할 수 없습니다. 서버가 실행 중인지 확인해 주세요.") from exc

    if not response.is_success:
        try:
            detail = response.json().get("detail", "요청을 처리하지 못했습니다.")
        except (ValueError, AttributeError):
            detail = "요청을 처리하지 못했습니다."
        if isinstance(detail, list):
            detail = "입력 내용을 확인해 주세요."
        raise ApiError(response.status_code, str(detail))
    if response.status_code == 204 or not response.content:
        return None
    return response.json()


def signup(username: str, password: str, nickname: str) -> dict:
    return request(
        "POST",
        "/auth/signup",
        body={
            "username": username,
            "password": password,
            "nickname": nickname,
        },
    )


def login(username: str, password: str) -> dict:
    return request("POST", "/auth/login", body={"username": username, "password": password})


def me(token: str) -> dict:
    return request("GET", "/auth/me", token=token)


def idols() -> list[dict]:
    return request("GET", "/idols")


def idol(idol_number: int) -> dict:
    return request("GET", f"/idols/{idol_number}")


def schedules(*, idol_number: int | None = None) -> list[dict]:
    params = {"idol_number": idol_number} if idol_number is not None else None
    return request("GET", "/schedules", params=params)


def send_message(token: str, idol_number: int, content: str) -> dict:
    return request(
        "POST",
        f"/idols/{idol_number}/messages",
        token=token,
        body={"content": content},
        timeout=CHAT_TIMEOUT,
    )


def stream_message(token: str, idol_number: int, content: str):
    """POST 대화 요청의 SSE 이벤트를 하나씩 읽어 반환합니다."""
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "text/event-stream",
    }
    event_name = None
    data_lines = []
    done_received = False

    try:
        with httpx.stream(
            "POST",
            f"{API_URL}/idols/{idol_number}/messages/stream",
            headers=headers,
            json={"content": content},
            timeout=CHAT_TIMEOUT,
        ) as response:
            if not response.is_success:
                response.read()
                try:
                    detail = response.json().get("detail", "요청을 처리하지 못했습니다.")
                except (ValueError, AttributeError):
                    detail = "요청을 처리하지 못했습니다."
                if isinstance(detail, list):
                    detail = "입력 내용을 확인해 주세요."
                raise ApiError(response.status_code, str(detail))

            for line in response.iter_lines():
                if not line:
                    if event_name and data_lines:
                        try:
                            data = json.loads("\n".join(data_lines))
                        except ValueError as exc:
                            raise ApiError(0, "실시간 응답 형식을 읽지 못했습니다.") from exc
                        yield {"event": event_name, "data": data}
                        done_received = done_received or event_name == "done"
                    event_name = None
                    data_lines = []
                elif line.startswith("event:"):
                    event_name = line[6:].strip()
                elif line.startswith("data:"):
                    data_lines.append(line[5:].lstrip())

            if event_name and data_lines:
                try:
                    data = json.loads("\n".join(data_lines))
                except ValueError as exc:
                    raise ApiError(0, "실시간 응답 형식을 읽지 못했습니다.") from exc
                yield {"event": event_name, "data": data}
                done_received = done_received or event_name == "done"
    except httpx.RequestError as exc:
        raise ApiError(0, "API 서버 연결이 끊겼어요. 다시 시도해 주세요.") from exc

    if not done_received:
        raise ApiError(0, "실시간 응답이 끝나기 전에 연결이 끊겼어요. 지난 대화에서 저장 여부를 확인해 주세요.")


def history(token: str, idol_number: int) -> list[dict]:
    return request("GET", f"/idols/{idol_number}/messages", token=token)


def memories(token: str) -> list[dict]:
    return request("GET", "/memories", token=token)


def delete_memory(token: str, memory_id: int) -> dict:
    return request("DELETE", f"/memories/{memory_id}", token=token)


def create_schedule(token: str, idol_number: int, title: str, starts_at: str) -> dict:
    return request(
        "POST",
        "/admin/schedules",
        token=token,
        body={
            "idol_number": idol_number,
            "title": title,
            "starts_at": starts_at,
        },
    )


def asset_url(path: str | None) -> str | None:
    if not path:
        return None
    return path if path.startswith(("http://", "https://")) else f"{API_URL}/{path.lstrip('/')}"
