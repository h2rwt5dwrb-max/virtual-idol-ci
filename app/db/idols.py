import sqlite3


def list_idols(connection: sqlite3.Connection):
    return connection.execute("SELECT * FROM idols ORDER BY idol_number").fetchall()


def get_idol(connection: sqlite3.Connection, idol_number: int):
    return connection.execute("SELECT * FROM idols WHERE idol_number = ?", (idol_number,)).fetchone()
