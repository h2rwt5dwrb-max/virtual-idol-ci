import sqlite3


def history(connection: sqlite3.Connection, user_id: int, idol_number: int, limit: int | None = None):
    if limit is None:
        return connection.execute(
            "SELECT message_id, role, content, photo_url, created_at FROM messages "
            "WHERE user_id = ? AND idol_number = ? ORDER BY message_id",
            (user_id, idol_number),
        ).fetchall()
    rows = connection.execute(
        "SELECT message_id, role, content, photo_url, created_at FROM messages "
        "WHERE user_id = ? AND idol_number = ? ORDER BY message_id DESC LIMIT ?",
        (user_id, idol_number, limit),
    ).fetchall()
    return list(reversed(rows))


def save_exchange(
    connection: sqlite3.Connection,
    user_id: int,
    idol_number: int,
    text: str,
    reply: str,
    photo_url: str | None,
    created_at: str,
):
    with connection:
        connection.execute(
            "INSERT INTO messages (user_id, idol_number, role, content, photo_url, created_at) VALUES (?, ?, 'user', ?, NULL, ?)",
            (user_id, idol_number, text, created_at),
        )
        cursor = connection.execute(
            "INSERT INTO messages (user_id, idol_number, role, content, photo_url, created_at) VALUES (?, ?, 'idol', ?, ?, ?)",
            (user_id, idol_number, reply, photo_url, created_at),
        )
    return cursor.lastrowid
