"""SQLite persistence for playback positions, recent files, and player settings."""

from __future__ import annotations

import sqlite3
import time
from contextlib import closing, contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator

from utils.time_format import app_data_dir, normalize_media_path


@dataclass(frozen=True)
class RecentEntry:
    """A recently opened video file with optional resume timestamp."""

    path: str
    title: str
    position_sec: float
    duration_sec: float
    last_opened: float


class NovaStorage:
    """Thread-safe SQLite store for NOVA playback history and settings."""

    def __init__(self, db_path: str | Path | None = None) -> None:
        self.db_path = Path(db_path) if db_path else app_data_dir() / "nova.db"
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        with closing(sqlite3.connect(self.db_path, timeout=5.0)) as conn:
            conn.row_factory = sqlite3.Row
            with conn:
                yield conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS playback_history (
                    norm_path TEXT PRIMARY KEY,
                    original_path TEXT NOT NULL,
                    title TEXT NOT NULL,
                    position_sec REAL NOT NULL DEFAULT 0.0,
                    duration_sec REAL NOT NULL DEFAULT 0.0,
                    last_opened REAL NOT NULL
                );
                CREATE TABLE IF NOT EXISTS settings (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                );
                """
            )

    def save_position(
        self,
        path: str | Path,
        position_sec: float,
        duration_sec: float,
    ) -> None:
        """Persist playback position for a file."""
        raw_path = str(path)
        norm = normalize_media_path(raw_path)
        title = Path(raw_path).name
        pos = max(0.0, float(position_sec or 0.0))
        dur = max(0.0, float(duration_sec or 0.0))
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO playback_history (norm_path, original_path, title, position_sec, duration_sec, last_opened)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(norm_path) DO UPDATE SET
                    original_path = excluded.original_path,
                    title = excluded.title,
                    position_sec = excluded.position_sec,
                    duration_sec = CASE WHEN excluded.duration_sec > 0 THEN excluded.duration_sec ELSE playback_history.duration_sec END,
                    last_opened = excluded.last_opened
                """,
                (norm, raw_path, title, pos, dur, time.time()),
            )

    def get_resume_position(self, path: str | Path) -> float | None:
        """Return saved position if meaningful (> 5s and < 95% complete), else None."""
        norm = normalize_media_path(path)
        with self._connect() as conn:
            row = conn.execute(
                "SELECT position_sec, duration_sec FROM playback_history WHERE norm_path = ?",
                (norm,),
            ).fetchone()
        if not row:
            return None
        pos = float(row["position_sec"])
        dur = float(row["duration_sec"])
        if pos < 5.0:
            return None
        if dur > 0 and pos >= dur * 0.95:
            return None
        return pos

    def get_recent_files(self, limit: int = 10) -> list[RecentEntry]:
        """Return most recently opened existing files."""
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT original_path, title, position_sec, duration_sec, last_opened
                FROM playback_history
                ORDER BY last_opened DESC
                LIMIT ?
                """,
                (max(1, limit * 2),),
            ).fetchall()
        entries: list[RecentEntry] = []
        for row in rows:
            p = row["original_path"]
            if Path(p).is_file():
                entries.append(
                    RecentEntry(
                        path=p,
                        title=row["title"],
                        position_sec=float(row["position_sec"]),
                        duration_sec=float(row["duration_sec"]),
                        last_opened=float(row["last_opened"]),
                    )
                )
            if len(entries) >= limit:
                break
        return entries

    def clear_recent_files(self) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM playback_history")

    def get_setting(self, key: str, default: str = "") -> str:
        with self._connect() as conn:
            row = conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
        return str(row["value"]) if row else default

    def set_setting(self, key: str, value: str) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO settings (key, value) VALUES (?, ?)
                ON CONFLICT(key) DO UPDATE SET value = excluded.value
                """,
                (key, str(value)),
            )
