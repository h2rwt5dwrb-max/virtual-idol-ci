import sqlite3
from pathlib import Path
from typing import Annotated

from fastapi import Depends

from app.db.bootstrap import initialize

PROJECT_DIR = Path(__file__).resolve().parents[2]
DATABASE_PATH = PROJECT_DIR / "idol.db"


def initialize_database() -> None:
    initialize(DATABASE_PATH, PROJECT_DIR / "data")


def get_connection():
    connection = sqlite3.connect(DATABASE_PATH, check_same_thread=False)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    try:
        yield connection
    finally:
        connection.close()


ConnectionDep = Annotated[sqlite3.Connection, Depends(get_connection)]
