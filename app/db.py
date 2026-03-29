import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent.parent / "historial.db"

class HistoryDB:
    def __init__(self, db_path=DB_PATH):
        self.conn = sqlite3.connect(db_path)
        self._ensure_schema()

    def _ensure_schema(self):
        sql = """CREATE TABLE IF NOT EXISTS history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT NOT NULL,
            action TEXT NOT NULL,
            item_path TEXT NOT NULL,
            details TEXT
        )"""
        self.conn.execute(sql)
        self.conn.commit()

    def log(self, action, item_path, details=""):
        self.conn.execute(
            "INSERT INTO history (timestamp, action, item_path, details) VALUES (datetime('now'), ?, ?, ?)",
            (action, item_path, details),
        )
        self.conn.commit()

    def list_all(self):
        cursor = self.conn.execute("SELECT id, timestamp, action, item_path, details FROM history ORDER BY id DESC LIMIT 200")
        return cursor.fetchall()