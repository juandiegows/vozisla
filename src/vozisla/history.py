"""Historial de transcripciones en SQLite."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime
from pathlib import Path

_SCHEMA = """
CREATE TABLE IF NOT EXISTS items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created TEXT NOT NULL,
    source TEXT NOT NULL,          -- mic | file
    title TEXT NOT NULL DEFAULT '',
    text TEXT NOT NULL,
    language TEXT NOT NULL DEFAULT '',
    duration REAL NOT NULL DEFAULT 0,
    audio_path TEXT NOT NULL DEFAULT '',
    segments TEXT NOT NULL DEFAULT '[]'
);
CREATE INDEX IF NOT EXISTS ix_items_created ON items(created);
"""


class History:
    def __init__(self, path: Path | str) -> None:
        if str(path) != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self._db = sqlite3.connect(str(path))
        self._db.row_factory = sqlite3.Row
        self._db.executescript(_SCHEMA)

    def add(self, item: dict) -> int:
        cur = self._db.execute(
            "INSERT INTO items (created, source, title, text, language, duration, audio_path, segments)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (item.get("created") or datetime.now().isoformat(timespec="seconds"), item.get("source", "mic"),
             item.get("title", ""), item["text"], item.get("language", ""), float(item.get("duration") or 0),
             item.get("audio_path", ""), json.dumps(item.get("segments") or [], ensure_ascii=False)))
        self._db.commit()
        return int(cur.lastrowid)

    def list(self, query: str = "", limit: int = 500) -> list[dict]:
        sql = "SELECT * FROM items"
        args: list = []
        if query.strip():
            sql += " WHERE text LIKE ? OR title LIKE ?"
            like = f"%{query.strip()}%"
            args += [like, like]
        sql += " ORDER BY id DESC LIMIT ?"
        args.append(limit)
        return [self._row(r) for r in self._db.execute(sql, args)]

    def get(self, item_id: int) -> dict | None:
        row = self._db.execute("SELECT * FROM items WHERE id = ?", (item_id,)).fetchone()
        return self._row(row) if row else None

    def update_text(self, item_id: int, text: str) -> None:
        self._db.execute("UPDATE items SET text = ? WHERE id = ?", (text, item_id))
        self._db.commit()

    def delete(self, item_id: int) -> None:
        self._db.execute("DELETE FROM items WHERE id = ?", (item_id,))
        self._db.commit()

    def close(self) -> None:
        self._db.close()

    @staticmethod
    def _row(row: sqlite3.Row) -> dict:
        item = dict(row)
        item["segments"] = json.loads(item["segments"] or "[]")
        return item
