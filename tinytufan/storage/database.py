"""SQLite persistence for TinyTufan settings and reminders under %APPDATA%\\TinyTufan."""

from __future__ import annotations

import os
import sqlite3
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from tinytufan.storage.secrets import protect_secret, unprotect_secret


def default_data_dir() -> Path:
    """Return %APPDATA%\\TinyTufan (or user home fallback if unset)."""
    appdata = os.environ.get("APPDATA")
    if appdata:
        return Path(appdata) / "TinyTufan"
    return Path.home() / ".tinytufan"


def default_db_path() -> Path:
    return default_data_dir() / "tinytufan.db"


@dataclass
class AppSettings:
    """User-configurable TinyTufan settings persisted in SQLite."""

    language: str = "both"             # "en", "bn", or "both"
    voice_enabled: bool = True
    voice_volume: int = 90             # 0..100
    voice_muted: bool = False
    english_voice_enabled: bool = True
    bangla_voice_enabled: bool = True
    azure_speech_key: str = ""         # Encrypted via DPAPI at rest; never bundled
    azure_speech_region: str = ""      # e.g., "southeastasia"
    focus_minutes: int = 25
    break_minutes: int = 5
    focus_quiet_mode: bool = True      # Suppress app comments during active focus
    water_interval_minutes: int = 60
    battery_low_percent: int = 20
    battery_full_percent: int = 100
    app_comment_cooldown_minutes: int = 10
    app_comments_enabled: bool = True
    start_with_windows: bool = False
    is_upset: bool = False


@dataclass(frozen=True)
class Reminder:
    """A one-time or daily reminder persisted in SQLite."""

    id: int
    text: str
    due_at: str               # ISO-8601 local timestamp
    completed: bool = False
    recurrence: str = "once"  # "once" or "daily"


_BOOL_FIELDS = {
    "voice_enabled",
    "voice_muted",
    "english_voice_enabled",
    "bangla_voice_enabled",
    "focus_quiet_mode",
    "app_comments_enabled",
    "start_with_windows",
    "is_upset",
}
_INT_FIELDS = {
    "voice_volume",
    "focus_minutes",
    "break_minutes",
    "water_interval_minutes",
    "battery_low_percent",
    "battery_full_percent",
    "app_comment_cooldown_minutes",
}


class Storage:
    """Lightweight SQLite store for settings and reminders."""

    def __init__(self, db_path: Path | str | None = None) -> None:
        self.db_path = Path(db_path) if db_path is not None else default_db_path()
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.recovered_from_corruption = False
        self._conn = self._open_and_init()

    def _open_and_init(self) -> sqlite3.Connection:
        try:
            conn = sqlite3.connect(str(self.db_path))
            conn.row_factory = sqlite3.Row
            self._init_schema(conn)
            return conn
        except sqlite3.DatabaseError:
            try:
                conn.close()  # type: ignore[possibly-undefined]
            except Exception:
                pass
            backup = self.db_path.with_suffix(self.db_path.suffix + ".corrupt")
            try:
                if backup.exists():
                    backup.unlink()
                self.db_path.rename(backup)
            except OSError:
                try:
                    self.db_path.unlink()
                except OSError:
                    pass
            self.recovered_from_corruption = True
            conn = sqlite3.connect(str(self.db_path))
            conn.row_factory = sqlite3.Row
            self._init_schema(conn)
            return conn

    def close(self) -> None:
        self._conn.close()

    def _init_schema(self, conn: sqlite3.Connection) -> None:
        with conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS settings (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS reminders (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    text TEXT NOT NULL,
                    due_at TEXT NOT NULL,
                    completed INTEGER NOT NULL DEFAULT 0,
                    recurrence TEXT NOT NULL DEFAULT 'once'
                )
                """
            )
            # Safe migration for existing Phase 1-5 databases without recurrence column.
            cols = {
                row["name"]
                for row in conn.execute("PRAGMA table_info(reminders)").fetchall()
            }
            if "recurrence" not in cols:
                conn.execute(
                    "ALTER TABLE reminders ADD COLUMN recurrence TEXT NOT NULL DEFAULT 'once'"
                )

    def load_settings(self) -> AppSettings:
        """Load settings merged over defaults."""
        rows = self._conn.execute("SELECT key, value FROM settings").fetchall()
        data: dict[str, Any] = asdict(AppSettings())
        for row in rows:
            key = row["key"]
            raw = row["value"]
            if key not in data:
                continue
            if key in _BOOL_FIELDS:
                data[key] = raw.lower() in ("1", "true", "yes")
            elif key in _INT_FIELDS:
                try:
                    data[key] = int(raw)
                except ValueError:
                    pass
            elif key == "azure_speech_key":
                data[key] = unprotect_secret(raw)
            else:
                data[key] = raw
        return AppSettings(**data)

    def save_settings(self, settings: AppSettings) -> None:
        """Persist all settings atomically, encrypting secrets with Windows DPAPI."""
        payload = asdict(settings)
        payload["azure_speech_key"] = protect_secret(settings.azure_speech_key)
        with self._conn:
            self._conn.executemany(
                """
                INSERT INTO settings (key, value) VALUES (?, ?)
                ON CONFLICT(key) DO UPDATE SET value = excluded.value
                """,
                [(k, "1" if isinstance(v, bool) and v else "0" if isinstance(v, bool) else str(v))
                 for k, v in payload.items()],
            )

    def add_reminder(
        self,
        text: str,
        due_at: datetime | str,
        recurrence: str = "once",
    ) -> Reminder:
        """Create and persist a one-time or daily reminder."""
        clean_text = text.strip()
        if not clean_text:
            raise ValueError("Reminder text cannot be empty.")
        rec = recurrence.strip().lower()
        if rec not in ("once", "daily"):
            rec = "once"
        due_str = due_at.isoformat(timespec="seconds") if isinstance(due_at, datetime) else str(due_at)
        with self._conn:
            cur = self._conn.execute(
                "INSERT INTO reminders (text, due_at, completed, recurrence) VALUES (?, ?, 0, ?)",
                (clean_text, due_str, rec),
            )
            rid = int(cur.lastrowid)
        return Reminder(id=rid, text=clean_text, due_at=due_str, completed=False, recurrence=rec)

    def list_reminders(self, include_completed: bool = False) -> list[Reminder]:
        """Return reminders ordered by due time."""
        if include_completed:
            rows = self._conn.execute(
                "SELECT id, text, due_at, completed, recurrence FROM reminders ORDER BY due_at ASC, id ASC"
            ).fetchall()
        else:
            rows = self._conn.execute(
                "SELECT id, text, due_at, completed, recurrence FROM reminders WHERE completed = 0 ORDER BY due_at ASC, id ASC"
            ).fetchall()
        return [
            Reminder(
                id=int(r["id"]),
                text=str(r["text"]),
                due_at=str(r["due_at"]),
                completed=bool(r["completed"]),
                recurrence=str(r["recurrence"] or "once"),
            )
            for r in rows
        ]

    def list_missed_reminders(self, now: datetime | None = None) -> list[Reminder]:
        """Return active reminders whose due_at is already in the past."""
        cutoff = now or datetime.now()
        missed: list[Reminder] = []
        for r in self.list_reminders(include_completed=False):
            try:
                due = datetime.fromisoformat(r.due_at)
            except ValueError:
                continue
            if due <= cutoff:
                missed.append(r)
        return missed

    def advance_daily_reminder(self, reminder_id: int, now: datetime | None = None) -> None:
        """Advance a daily reminder to the next future day at the same time."""
        ref = now or datetime.now()
        row = self._conn.execute(
            "SELECT due_at FROM reminders WHERE id = ?", (reminder_id,)
        ).fetchone()
        if row is None:
            return
        try:
            due = datetime.fromisoformat(str(row["due_at"]))
        except ValueError:
            return
        while due <= ref:
            due += timedelta(days=1)
        with self._conn:
            self._conn.execute(
                "UPDATE reminders SET due_at = ? WHERE id = ?",
                (due.isoformat(timespec="seconds"), reminder_id),
            )

    def mark_reminder_completed(self, reminder_id: int) -> None:
        with self._conn:
            self._conn.execute(
                "UPDATE reminders SET completed = 1 WHERE id = ?",
                (reminder_id,),
            )

    def delete_reminder(self, reminder_id: int) -> None:
        with self._conn:
            self._conn.execute("DELETE FROM reminders WHERE id = ?", (reminder_id,))
