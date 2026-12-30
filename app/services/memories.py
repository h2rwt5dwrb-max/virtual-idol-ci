import sqlite3

from fastapi import HTTPException

from app.db import memories


def list_memories(connection: sqlite3.Connection, user_id: int):
    return [dict(row) for row in memories.list_for_user(connection, user_id)]


def delete_memory(connection: sqlite3.Connection, user_id: int, memory_id: int):
    if not memories.delete_for_user(connection, user_id, memory_id):
        raise HTTPException(status_code=404, detail="메모를 찾을 수 없습니다.")
    return {"memory_id": memory_id, "deleted": True}
