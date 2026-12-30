import sqlite3


def get_by_username(connection: sqlite3.Connection, username: str):
    return connection.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()


def create(connection: sqlite3.Connection, username: str, password_hash: str, nickname: str):
    with connection:
        cursor = connection.execute(
            "INSERT INTO users (username, password_hash, nickname, role) VALUES (?, ?, ?, 'fan')",
            (username, password_hash, nickname),
        )
    return cursor.lastrowid


def save_token(connection: sqlite3.Connection, token_hash: str, user_id: int, expires_at: int):
    with connection:
        connection.execute("INSERT INTO tokens VALUES (?, ?, ?)", (token_hash, user_id, expires_at))


def get_by_token(connection: sqlite3.Connection, token_hash: str, now: int):
    return connection.execute(
        """SELECT users.user_id, users.username, users.nickname, users.role FROM tokens
           JOIN users ON users.user_id = tokens.user_id
           WHERE tokens.token_hash = ? AND tokens.expires_at > ?""",
        (token_hash, now),
    ).fetchone()
