from typing import Annotated

from fastapi import APIRouter, Query
from pydantic import BaseModel

from app.core.database import ConnectionDep
from app.services import schedules

router = APIRouter(prefix="/schedules", tags=["일정"])


class Schedule(BaseModel):
    schedule_id: int
    idol_number: int
    title: str
    starts_at: str


@router.get("")
def read_schedules(
    connection: ConnectionDep,
    idol_number: int | None = None,
    month: Annotated[str | None, Query(pattern=r"^\d{4}-(0[1-9]|1[0-2])$")] = None,
) -> list[Schedule]:
    return schedules.list_schedules(connection, idol_number, month)
