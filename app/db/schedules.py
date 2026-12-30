import sqlite3


def list_schedules(connection: sqlite3.Connection, idol_number: int | None, month: str | None):
    return connection.execute(
        """SELECT schedule_number AS schedule_id, idol_number, title, starts_at
           FROM schedules
           WHERE (? IS NULL OR idol_number = ?) AND (? IS NULL OR substr(starts_at, 1, 7) = ?)
           ORDER BY starts_at, schedule_number""",
        (idol_number, idol_number, month, month),
    ).fetchall()


def create(connection: sqlite3.Connection, idol_number: int, title: str, starts_at: str):
    with connection:
        cursor = connection.execute(
            "INSERT INTO schedules (idol_number, title, kind, starts_at) VALUES (?, ?, ?, ?)",
            (idol_number, title, title, starts_at),
        )
    return cursor.lastrowid


def upcoming(connection: sqlite3.Connection, idol_number: int, now: str):
    return connection.execute(
        "SELECT title, kind, starts_at FROM schedules WHERE idol_number = ? AND starts_at || ':00' >= ? ORDER BY starts_at",
        (idol_number, now),
    ).fetchall()
