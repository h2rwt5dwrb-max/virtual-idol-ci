import json
import sqlite3
from pathlib import Path

from app.core.security import hash_password


def initialize(database_path: Path, data_dir: Path) -> None:
    with sqlite3.connect(database_path) as connection:
        has_idols = connection.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'idols'").fetchone()
        if not has_idols:
            with (data_dir / "idols.json").open(encoding="utf-8") as file:
                idols = json.load(file)
            with (data_dir / "schedules.json").open(encoding="utf-8") as file:
                schedules = json.load(file)
            connection.execute("""CREATE TABLE idols (
                idol_number INTEGER PRIMARY KEY, name TEXT NOT NULL, image TEXT NOT NULL,
                age INTEGER NOT NULL, personality TEXT NOT NULL, speaking_style TEXT NOT NULL,
                world TEXT NOT NULL, look TEXT NOT NULL, likes TEXT NOT NULL, catchphrase TEXT NOT NULL
            )""")
            connection.execute("""CREATE TABLE schedules (
                schedule_number INTEGER PRIMARY KEY, idol_number INTEGER NOT NULL,
                title TEXT NOT NULL, kind TEXT NOT NULL, starts_at TEXT NOT NULL,
                FOREIGN KEY (idol_number) REFERENCES idols (idol_number)
            )""")
            for idol in idols:
                connection.execute(
                    "INSERT INTO idols VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        idol["idol_number"],
                        idol["name"],
                        idol["image"],
                        idol["age"],
                        idol["personality"],
                        idol["speaking_style"],
                        idol["world"],
                        idol["look"],
                        json.dumps(idol["likes"], ensure_ascii=False),
                        idol["catchphrase"],
                    ),
                )
            for schedule in schedules:
                connection.execute(
                    "INSERT INTO schedules VALUES (?, ?, ?, ?, ?)",
                    (
                        schedule["schedule_number"],
                        schedule["idol_number"],
                        schedule["title"],
                        schedule["kind"],
                        schedule["starts_at"],
                    ),
                )

        connection.execute("""CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY, username TEXT NOT NULL UNIQUE, password_hash TEXT NOT NULL,
            nickname TEXT NOT NULL, role TEXT NOT NULL
        )""")
        connection.execute("""CREATE TABLE IF NOT EXISTS tokens (
            token_hash TEXT PRIMARY KEY, user_id INTEGER NOT NULL, expires_at INTEGER NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users (user_id)
        )""")
        connection.execute("""CREATE TABLE IF NOT EXISTS memories (
            memory_id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL, idol_number INTEGER NOT NULL,
            content TEXT NOT NULL, created_at TEXT NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users (user_id),
            FOREIGN KEY (idol_number) REFERENCES idols (idol_number)
        )""")
        connection.execute("""CREATE TABLE IF NOT EXISTS messages (
            message_id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL, idol_number INTEGER NOT NULL,
            role TEXT NOT NULL, content TEXT NOT NULL, photo_url TEXT, created_at TEXT NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users (user_id),
            FOREIGN KEY (idol_number) REFERENCES idols (idol_number)
        )""")
        connection.execute("""CREATE TABLE IF NOT EXISTS photo_requests (
            request_id TEXT PRIMARY KEY, user_id INTEGER NOT NULL, day TEXT NOT NULL,
            status TEXT NOT NULL, created_at INTEGER NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users (user_id)
        )""")
        connection.execute("CREATE UNIQUE INDEX IF NOT EXISTS schedule_slot ON schedules (idol_number, starts_at)")
        if not connection.execute("SELECT 1 FROM users WHERE username = ?", ("manager",)).fetchone():
            connection.execute(
                "INSERT INTO users (username, password_hash, nickname, role) VALUES (?, ?, ?, ?)",
                ("manager", hash_password("manager1234"), "매니저", "manager"),
            )
