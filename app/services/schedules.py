import sqlite3

from fastapi import HTTPException

from app.db import idols as idol_db
from app.db import schedules as schedule_db


def list_schedules(connection: sqlite3.Connection, idol_number: int | None, month: str | None):
    return [dict(row) for row in schedule_db.list_schedules(connection, idol_number, month)]


def create_schedule(connection: sqlite3.Connection, idol_number: int, title: str, starts_at: str):
    if idol_db.get_idol(connection, idol_number) is None:
        raise HTTPException(status_code=404, detail="아이돌을 찾을 수 없습니다.")
    try:
        schedule_id = schedule_db.create(connection, idol_number, title, starts_at)
    except sqlite3.IntegrityError:
        raise HTTPException(status_code=409, detail="같은 시각에 이미 일정이 있습니다.")
    return {"schedule_id": schedule_id, "idol_number": idol_number, "title": title, "starts_at": starts_at}
