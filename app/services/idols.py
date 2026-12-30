import json
import sqlite3

from fastapi import HTTPException

from app.db import idols as idol_db


def list_idols(connection: sqlite3.Connection):
    return [
        {"idol_number": row["idol_number"], "name": row["name"], "image_url": f"/profiles/{row['image']}"}
        for row in idol_db.list_idols(connection)
    ]


def get_idol(connection: sqlite3.Connection, idol_number: int):
    row = idol_db.get_idol(connection, idol_number)
    if row is None:
        raise HTTPException(status_code=400, detail="아이돌을 찾을 수 없습니다.")
    idol = dict(row)
    idol["image_url"] = f"/profiles/{idol.pop('image')}"
    idol["likes"] = json.loads(idol["likes"])
    return idol
