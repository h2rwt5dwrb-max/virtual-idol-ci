import secrets
import sqlite3
import time

from fastapi import HTTPException

from app.core.security import hash_password, token_hash, verify_password
from app.db import users


def signup(connection: sqlite3.Connection, username: str, password: str, nickname: str):
    try:
        user_id = users.create(connection, username, hash_password(password), nickname)
    except sqlite3.IntegrityError:
        raise HTTPException(status_code=409, detail="이미 사용 중인 아이디입니다.")
    return {"user_id": user_id, "username": username, "nickname": nickname, "role": "fan"}


def login(connection: sqlite3.Connection, username: str, password: str):
    user = users.get_by_username(connection, username)
    if user is None or not verify_password(password, user["password_hash"]):
        raise HTTPException(status_code=401, detail="아이디 또는 비밀번호가 틀렸습니다.")
    token = secrets.token_urlsafe(32)
    users.save_token(connection, token_hash(token), user["user_id"], int(time.time()) + 30 * 60)
    return {"access_token": token, "token_type": "bearer"}


def current_user(connection: sqlite3.Connection, token: str):
    user = users.get_by_token(connection, token_hash(token), int(time.time()))
    if user is None:
        raise HTTPException(status_code=401, detail="유효하지 않거나 만료된 토큰입니다.")
    return dict(user)
