import re
from datetime import datetime

from fastapi import APIRouter, Depends
from pydantic import BaseModel, field_validator

from app.api.schedules import Schedule
from app.core.auth import require_manager
from app.core.database import ConnectionDep
from app.services import schedules

router = APIRouter(prefix="/admin", tags=["매니저"], dependencies=[Depends(require_manager)])


class ScheduleRequest(BaseModel):
    idol_number: int
    title: str
    starts_at: str

    @field_validator("title")
    @classmethod
    def title_not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("제목은 비어 있을 수 없습니다.")
        return value

    @field_validator("starts_at")
    @classmethod
    def valid_datetime(cls, value: str) -> str:
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}", value):
            raise ValueError("시각은 YYYY-MM-DDTHH:MM 형식이어야 합니다.")
        datetime.strptime(value, "%Y-%m-%dT%H:%M")
        return value


@router.post(
    "/schedules",
    status_code=201,
    responses={
        401: {"description": "토큰이 없거나 유효하지 않음"},
        403: {"description": "매니저가 아님"},
        404: {"description": "없는 아이돌"},
        409: {"description": "같은 아이돌의 같은 시각에 일정이 있음"},
    },
)
def create_schedule(data: ScheduleRequest, connection: ConnectionDep) -> Schedule:
    return schedules.create_schedule(connection, data.idol_number, data.title, data.starts_at)
