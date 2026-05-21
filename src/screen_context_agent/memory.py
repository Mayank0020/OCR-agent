from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .context import ScreenContext


@dataclass(frozen=True)
class MemoryRecord:
    id: int
    timestamp: str
    app_name: str
    window_title: str
    visible_text: str
    entities: list[str]
    screenshot_path: str
    score: float = 0.0


class MemoryStore:
    def __init__(self, database_path: Path) -> None:
        self.database_path = database_path
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.database_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS screen_memory (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    app_name TEXT NOT NULL,
                    window_title TEXT NOT NULL,
                    visible_text TEXT NOT NULL,
                    entities_json TEXT NOT NULL,
                    screenshot_path TEXT NOT NULL,
                    image_hash TEXT NOT NULL,
                    ocr_provider TEXT NOT NULL,
                    embedding_json TEXT
                )
                """
            )
            conn.execute(
                """
                CREATE VIRTUAL TABLE IF NOT EXISTS screen_memory_fts
                USING fts5(visible_text, app_name, window_title, entities, content='')
                """
            )

    def recent_hashes(self, limit: int) -> list[str]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT image_hash FROM screen_memory ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [row["image_hash"] for row in rows]

    def add(self, context: ScreenContext, embedding: list[float] | None = None) -> int:
        entities_json = json.dumps(context.entities)
        embedding_json = json.dumps(embedding) if embedding is not None else None
        with self._connect() as conn:
            cursor = conn.execute(
                """
                INSERT INTO screen_memory (
                    timestamp, app_name, window_title, visible_text, entities_json,
                    screenshot_path, image_hash, ocr_provider, embedding_json
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    context.timestamp.isoformat(),
                    context.app_name,
                    context.window_title,
                    context.visible_text,
                    entities_json,
                    str(context.screenshot_path),
                    context.image_hash,
                    context.ocr_provider,
                    embedding_json,
                ),
            )
            memory_id = int(cursor.lastrowid)
            conn.execute(
                """
                INSERT INTO screen_memory_fts(rowid, visible_text, app_name, window_title, entities)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    memory_id,
                    context.visible_text,
                    context.app_name,
                    context.window_title,
                    " ".join(context.entities),
                ),
            )
        return memory_id

    def get(self, memory_id: int) -> MemoryRecord | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM screen_memory WHERE id = ?",
                (memory_id,),
            ).fetchone()
        if row is None:
            return None
        return self._row_to_record(row)

    def search_text(self, query: str, limit: int = 8) -> list[MemoryRecord]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT m.*, bm25(screen_memory_fts) AS rank
                FROM screen_memory_fts
                JOIN screen_memory m ON m.id = screen_memory_fts.rowid
                WHERE screen_memory_fts MATCH ?
                ORDER BY rank
                LIMIT ?
                """,
                (query, limit),
            ).fetchall()
        return [self._row_to_record(row, score=-float(row["rank"])) for row in rows]

    def search_semantic(self, query_embedding: list[float], limit: int = 8) -> list[MemoryRecord]:
        from .embeddings import cosine_similarity

        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM screen_memory WHERE embedding_json IS NOT NULL ORDER BY id DESC LIMIT 500"
            ).fetchall()
        scored: list[MemoryRecord] = []
        for row in rows:
            embedding = json.loads(row["embedding_json"])
            scored.append(self._row_to_record(row, score=cosine_similarity(query_embedding, embedding)))
        return sorted(scored, key=lambda record: record.score, reverse=True)[:limit]

    def recent(self, minutes: int = 30, limit: int = 50) -> list[MemoryRecord]:
        since = datetime.now(timezone.utc) - timedelta(minutes=minutes)
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM screen_memory
                WHERE timestamp >= ?
                ORDER BY timestamp DESC
                LIMIT ?
                """,
                (since.isoformat(), limit),
            ).fetchall()
        return [self._row_to_record(row) for row in rows]

    def _row_to_record(self, row: sqlite3.Row, score: float = 0.0) -> MemoryRecord:
        return MemoryRecord(
            id=int(row["id"]),
            timestamp=row["timestamp"],
            app_name=row["app_name"],
            window_title=row["window_title"],
            visible_text=row["visible_text"],
            entities=json.loads(row["entities_json"]),
            screenshot_path=row["screenshot_path"],
            score=score,
        )
