"""SQLite persistence for Tufan settings, reminders, todos, and focus statistics."""

from __future__ import annotations

import logging
import os
import sqlite3
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from tufan.storage.secrets import is_secret_unprotected, protect_secret, unprotect_secret
from tufan.voice.base import is_valid_azure_region

WEEKDAY_NAMES: tuple[str, ...] = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
_WEEKDAY_TO_IDX = {name: i for i, name in enumerate(WEEKDAY_NAMES)}


def default_data_dir() -> Path:
    """Return %APPDATA%\\Tufan (or user home fallback if unset)."""
    appdata = os.environ.get("APPDATA")
    if appdata:
        return Path(appdata) / "Tufan"
    return Path.home() / ".tufan"


def default_db_path() -> Path:
    return default_data_dir() / "tufan.db"


def parse_ignored_apps(raw: str) -> set[str]:
    """Parse comma/newline-separated process names into normalized lowercase set."""
    items: set[str] = set()
    for part in raw.replace("\n", ",").split(","):
        clean = part.strip().lower()
        if clean:
            items.add(clean)
    return items


def parse_weekly_days(raw: str) -> set[int]:
    """Parse 'mon,wed,fri' into weekday indices (0=Mon..6=Sun)."""
    days: set[int] = set()
    for part in raw.lower().split(","):
        name = part.strip()[:3]
        if name in _WEEKDAY_TO_IDX:
            days.add(_WEEKDAY_TO_IDX[name])
    return days


@dataclass
class AppSettings:
    """User-configurable Tufan settings persisted in SQLite."""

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
    focus_phase_saved: str = ""        # "", "focus", or "break" (persisted active session)
    focus_end_iso: str = ""            # ISO-8601 end timestamp of active session
    last_x: int = -1                   # Saved pet X coordinate (-1 = default corner)
    last_y: int = -1                   # Saved pet Y coordinate (-1 = default corner)
    dark_mode: bool = False
    voice_rate: int = -1               # -5..+5 SAPI / percent offset for Azure
    voice_pitch: int = 0               # -5..+5 semitone-like offset for Azure
    first_run_done: bool = False
    water_interval_minutes: int = 60
    water_enabled: bool = True
    eye_break_minutes: int = 20
    eye_break_enabled: bool = True
    posture_break_minutes: int = 45
    posture_break_enabled: bool = True
    battery_low_percent: int = 20
    battery_full_percent: int = 100
    app_comment_cooldown_minutes: int = 10
    app_comments_enabled: bool = True
    ignored_apps: str = ""             # Comma-separated process names only
    todo_nudges_enabled: bool = True
    todo_nudge_minutes: int = 45
    pet_scale: int = 100               # 60..180 percent
    click_through: bool = False
    window_walking_enabled: bool = False
    skin: str = "deshi_rooster"        # Bangladeshi Deshi rooster (sole character)
    festivals_enabled: bool = True
    eid_date: str = ""                 # Optional YYYY-MM-DD (lunar date varies by region)
    edge_climb_enabled: bool = False
    second_pet_enabled: bool = False
    update_check_enabled: bool = False
    update_github_token: str = ""      # Optional read-only PAT (DPAPI-encrypted)
    update_manifest_url: str = ""      # Optional public version.json URL
    ai_chat_enabled: bool = False      # Opt-in only (off by default)
    gemini_api_key: str = ""           # Encrypted via DPAPI at rest; never bundled
    gemini_model: str = "gemini-helium"
    dnd_enabled: bool = False          # Manual Do Not Disturb switch
    dnd_schedule_enabled: bool = False # Scheduled quiet hours
    dnd_start_hhmm: str = "22:00"
    dnd_end_hhmm: str = "07:00"
    daily_summary_enabled: bool = True
    daily_summary_time: str = "20:00"
    last_summary_date: str = ""
    hotkey_enabled: bool = True
    hotkey_combo: str = "Ctrl+Alt+T"
    bubble_font_size: int = 10         # 8..18 pt
    reduced_motion: bool = False       # Calms animations for comfort
    start_with_windows: bool = False
    is_upset: bool = False
    study_last_pdf_path: str = ""      # Last PDF opened in dedicated Study Mode
    study_reader_exe: str = ""         # Optional custom PDF reader exe for Study Mode
    study_default_minutes: int = 0     # 0 = count up, 1..240 = countdown target
    study_silence_health_breaks: bool = False  # Silence water/eye/posture/stare alerts in Study Mode
    reels_counter_enabled: bool = True
    reels_daily_limit: int = 20        # 0 = no limit nudge
    reels_hotkey_enabled: bool = False # Optional RegisterHotKey (+1 Reel)
    reels_hotkey_combo: str = "Ctrl+Alt+R"
    reels_limit_alerted_date: str = "" # YYYY-MM-DD when limit nudge already fired
    reels_paused: bool = False         # Pause automatic Chrome PC Reels counting
    reels_last_heartbeat_iso: str = "" # Updated by Chrome native messaging host
    eye_tracking_enabled: bool = False # Opt-in screen-stare alert (camera or Windows idle fallback)
    eye_stare_seconds: int = 1200      # 15..10800 continuous seconds (default 20 min; 20 s look-away resets)
    startup_briefing_mode: str = "off" # "off", "once", or "always" (Cortana-inspired briefing)
    startup_briefing_toast: bool = True


@dataclass(frozen=True)
class Reminder:
    """A one-time, daily, or weekly reminder persisted in SQLite."""

    id: int
    text: str
    due_at: str               # ISO-8601 local timestamp
    completed: bool = False
    recurrence: str = "once"  # "once", "daily", or "weekly"
    weekly_days: str = ""     # Comma-separated weekday names e.g. "mon,wed,fri"


@dataclass(frozen=True)
class TodoItem:
    """A task stored in the local to-do list."""

    id: int
    text: str
    completed: bool = False
    created_at: str = ""


@dataclass(frozen=True)
class FocusSession:
    """A completed focus session stored for daily and weekly statistics."""

    id: int
    started_at: str
    ended_at: str
    minutes: int


@dataclass(frozen=True)
class Deadline:
    """An exam or project deadline with milestone countdown nudges (7, 3, 1, 0 days)."""

    id: int
    title: str
    due_date: str            # ISO-8601 date YYYY-MM-DD
    nudged_days: str = ""    # Comma-separated already-nudged milestones
    completed: bool = False


_BOOL_FIELDS = {
    "voice_enabled",
    "voice_muted",
    "english_voice_enabled",
    "bangla_voice_enabled",
    "focus_quiet_mode",
    "water_enabled",
    "eye_break_enabled",
    "posture_break_enabled",
    "app_comments_enabled",
    "todo_nudges_enabled",
    "click_through",
    "window_walking_enabled",
    "festivals_enabled",
    "edge_climb_enabled",
    "second_pet_enabled",
    "update_check_enabled",
    "ai_chat_enabled",
    "dnd_enabled",
    "dnd_schedule_enabled",
    "daily_summary_enabled",
    "hotkey_enabled",
    "reduced_motion",
    "dark_mode",
    "first_run_done",
    "start_with_windows",
    "is_upset",
    "study_silence_health_breaks",
    "reels_counter_enabled",
    "reels_hotkey_enabled",
    "reels_paused",
    "eye_tracking_enabled",
    "startup_briefing_toast",
}
_INT_FIELDS = {
    "voice_volume",
    "voice_rate",
    "voice_pitch",
    "focus_minutes",
    "break_minutes",
    "water_interval_minutes",
    "eye_break_minutes",
    "posture_break_minutes",
    "battery_low_percent",
    "battery_full_percent",
    "app_comment_cooldown_minutes",
    "todo_nudge_minutes",
    "pet_scale",
    "bubble_font_size",
    "last_x",
    "last_y",
    "study_default_minutes",
    "reels_daily_limit",
    "eye_stare_seconds",
}


_SECRET_FIELDS = ("azure_speech_key", "update_github_token", "gemini_api_key")


class Storage:
    """Lightweight SQLite store with safe migrations and corruption recovery."""

    def __init__(self, db_path: Path | str | None = None) -> None:
        self.db_path = Path(db_path) if db_path is not None else default_db_path()
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.recovered_from_corruption = False
        self.repaired_settings: list[str] = []
        self.unprotected_secrets: list[str] = []
        self._conn = self._open_and_init()

    def _open_and_init(self) -> sqlite3.Connection:
        conn: sqlite3.Connection | None = None
        try:
            conn = sqlite3.connect(str(self.db_path), timeout=5.0)
            conn.row_factory = sqlite3.Row
            self._init_schema(conn)
            return conn
        except sqlite3.DatabaseError:
            if conn is not None:
                try:
                    conn.close()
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
                    recurrence TEXT NOT NULL DEFAULT 'once',
                    weekly_days TEXT NOT NULL DEFAULT ''
                )
                """
            )
            cols = {
                row["name"]
                for row in conn.execute("PRAGMA table_info(reminders)").fetchall()
            }
            if "recurrence" not in cols:
                conn.execute(
                    "ALTER TABLE reminders ADD COLUMN recurrence TEXT NOT NULL DEFAULT 'once'"
                )
            if "weekly_days" not in cols:
                conn.execute(
                    "ALTER TABLE reminders ADD COLUMN weekly_days TEXT NOT NULL DEFAULT ''"
                )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS todos (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    text TEXT NOT NULL,
                    completed INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL,
                    completed_at TEXT NOT NULL DEFAULT ''
                )
                """
            )
            todo_cols = {
                row["name"]
                for row in conn.execute("PRAGMA table_info(todos)").fetchall()
            }
            if "completed_at" not in todo_cols:
                conn.execute(
                    "ALTER TABLE todos ADD COLUMN completed_at TEXT NOT NULL DEFAULT ''"
                )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS focus_sessions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    started_at TEXT NOT NULL,
                    ended_at TEXT NOT NULL,
                    minutes INTEGER NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS deadlines (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    due_date TEXT NOT NULL,
                    nudged_days TEXT NOT NULL DEFAULT '',
                    completed INTEGER NOT NULL DEFAULT 0
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS reels_daily (
                    day TEXT PRIMARY KEY,
                    count INTEGER NOT NULL DEFAULT 0,
                    updated_at TEXT NOT NULL,
                    pc_count INTEGER NOT NULL DEFAULT 0,
                    phone_count INTEGER NOT NULL DEFAULT 0
                )
                """
            )
            reel_cols = {
                row["name"]
                for row in conn.execute("PRAGMA table_info(reels_daily)").fetchall()
            }
            if "pc_count" not in reel_cols:
                conn.execute(
                    "ALTER TABLE reels_daily ADD COLUMN pc_count INTEGER NOT NULL DEFAULT 0"
                )
            if "phone_count" not in reel_cols:
                conn.execute(
                    "ALTER TABLE reels_daily ADD COLUMN phone_count INTEGER NOT NULL DEFAULT 0"
                )
            # Backfill legacy total-only rows into phone_count (manual source) once.
            conn.execute(
                "UPDATE reels_daily SET phone_count = count WHERE pc_count = 0 AND phone_count = 0 AND count > 0"
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS reels_seen_ids (
                    day TEXT NOT NULL,
                    reel_id TEXT NOT NULL,
                    PRIMARY KEY (day, reel_id)
                )
                """
            )

    def load_settings(self) -> AppSettings:
        logger = logging.getLogger("tufan.storage")
        defaults: dict[str, Any] = asdict(AppSettings())
        data: dict[str, Any] = dict(defaults)
        repaired: list[str] = []
        unprotected: list[str] = []
        rows = self._conn.execute("SELECT key, value FROM settings").fetchall()
        for row in rows:
            key = row["key"]
            raw = str(row["value"])
            if key not in data:
                continue
            if key in _BOOL_FIELDS:
                if raw.lower() in ("1", "true", "yes", "0", "false", "no"):
                    data[key] = raw.lower() in ("1", "true", "yes")
                else:
                    repaired.append(key)
                    logger.warning("Repaired invalid boolean setting '%s' (value=%r)", key, raw)
            elif key in _INT_FIELDS:
                try:
                    data[key] = int(raw)
                except ValueError:
                    repaired.append(key)
                    logger.warning("Repaired invalid integer setting '%s' (value=%r)", key, raw)
            elif key in _SECRET_FIELDS:
                if is_secret_unprotected(raw):
                    unprotected.append(key)
                data[key] = unprotect_secret(raw)
            else:
                data[key] = raw

        # Sanity-check bounded fields so damaged values never break the app or lose user data.
        bounds = {
            "voice_volume": (0, 100),
            "voice_rate": (-5, 5),
            "voice_pitch": (-5, 5),
            "focus_minutes": (1, 180),
            "break_minutes": (1, 60),
            "water_interval_minutes": (5, 240),
            "eye_break_minutes": (5, 180),
            "posture_break_minutes": (5, 240),
            "battery_low_percent": (5, 50),
            "battery_full_percent": (80, 100),
            "app_comment_cooldown_minutes": (1, 120),
            "todo_nudge_minutes": (5, 240),
            "pet_scale": (60, 180),
            "bubble_font_size": (8, 18),
            "study_default_minutes": (0, 240),
            "reels_daily_limit": (0, 500),
            "eye_stare_seconds": (15, 10800),
        }
        for key, (lo, hi) in bounds.items():
            val = data[key]
            if not (lo <= val <= hi):
                data[key] = defaults[key]
                repaired.append(key)
                logger.warning("Reset out-of-range setting '%s' (%r) to default %r", key, val, defaults[key])

        if data["language"] not in ("en", "bn", "both"):
            data["language"] = defaults["language"]
            repaired.append("language")
            logger.warning("Reset invalid language setting to %r", defaults["language"])

        if data["skin"] != "deshi_rooster":
            data["skin"] = "deshi_rooster"

        if data["startup_briefing_mode"] not in ("off", "once", "always"):
            data["startup_briefing_mode"] = defaults["startup_briefing_mode"]
            repaired.append("startup_briefing_mode")
            logger.warning("Reset invalid startup_briefing_mode to %r", defaults["startup_briefing_mode"])

        reg = str(data.get("azure_speech_region", "")).strip().lower()
        if not is_valid_azure_region(reg):
            data["azure_speech_region"] = ""
            repaired.append("azure_speech_region")
            logger.warning("Cleared unknown or invalid azure_speech_region setting.")
        else:
            data["azure_speech_region"] = reg

        self.repaired_settings = sorted(set(repaired))
        self.unprotected_secrets = sorted(set(unprotected))
        return AppSettings(**data)

    def has_unprotected_secrets(self) -> bool:
        """Return True if any non-empty stored secret lacks DPAPI encryption."""
        return bool(self.unprotected_secrets)

    def reset_settings_keep_data(self, keep_first_run_done: bool = True) -> AppSettings:
        """Reset preferences to defaults while preserving reminders, tasks, deadlines, and focus history."""
        defaults = AppSettings(first_run_done=keep_first_run_done)
        self.save_settings(defaults)
        self.repaired_settings = []
        return defaults

    def save_settings(self, settings: AppSettings) -> None:
        payload = asdict(settings)
        unprotected: list[str] = []
        for field in _SECRET_FIELDS:
            protected = protect_secret(str(getattr(settings, field, "")))
            payload[field] = protected
            if is_secret_unprotected(protected):
                unprotected.append(field)
        self.unprotected_secrets = sorted(set(unprotected))
        with self._conn:
            self._conn.executemany(
                """
                INSERT INTO settings (key, value) VALUES (?, ?)
                ON CONFLICT(key) DO UPDATE SET value = excluded.value
                """,
                [
                    (k, "1" if isinstance(v, bool) and v else "0" if isinstance(v, bool) else str(v))
                    for k, v in payload.items()
                ],
            )

    # --- Reminders ---

    def add_reminder(
        self,
        text: str,
        due_at: datetime | str,
        recurrence: str = "once",
        weekly_days: str = "",
    ) -> Reminder:
        clean_text = text.strip()
        if not clean_text:
            raise ValueError("Reminder text cannot be empty.")
        rec = recurrence.strip().lower()
        if rec not in ("once", "daily", "weekly"):
            rec = "once"
        norm_days = ",".join(
            WEEKDAY_NAMES[idx] for idx in sorted(parse_weekly_days(weekly_days))
        ) if rec == "weekly" else ""
        due_str = due_at.isoformat(timespec="seconds") if isinstance(due_at, datetime) else str(due_at)
        with self._conn:
            cur = self._conn.execute(
                "INSERT INTO reminders (text, due_at, completed, recurrence, weekly_days) VALUES (?, ?, 0, ?, ?)",
                (clean_text, due_str, rec, norm_days),
            )
            rid = int(cur.lastrowid)
        return Reminder(
            id=rid, text=clean_text, due_at=due_str, completed=False,
            recurrence=rec, weekly_days=norm_days,
        )

    def list_reminders(self, include_completed: bool = False) -> list[Reminder]:
        if include_completed:
            rows = self._conn.execute(
                "SELECT id, text, due_at, completed, recurrence, weekly_days FROM reminders ORDER BY due_at ASC, id ASC"
            ).fetchall()
        else:
            rows = self._conn.execute(
                "SELECT id, text, due_at, completed, recurrence, weekly_days FROM reminders WHERE completed = 0 ORDER BY due_at ASC, id ASC"
            ).fetchall()
        return [
            Reminder(
                id=int(r["id"]),
                text=str(r["text"]),
                due_at=str(r["due_at"]),
                completed=bool(r["completed"]),
                recurrence=str(r["recurrence"] or "once"),
                weekly_days=str(r["weekly_days"] or ""),
            )
            for r in rows
        ]

    def list_missed_reminders(self, now: datetime | None = None) -> list[Reminder]:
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

    def snooze_reminder(
        self, reminder_id: int, minutes: int, now: datetime | None = None
    ) -> None:
        """Push a reminder forward by 5, 10, or 30 minutes (or any positive int)."""
        ref = now or datetime.now()
        target = ref + timedelta(minutes=max(1, int(minutes)))
        with self._conn:
            self._conn.execute(
                "UPDATE reminders SET due_at = ?, completed = 0 WHERE id = ?",
                (target.isoformat(timespec="seconds"), reminder_id),
            )

    def advance_daily_reminder(self, reminder_id: int, now: datetime | None = None) -> None:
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

    def advance_weekly_reminder(self, reminder_id: int, now: datetime | None = None) -> None:
        """Advance a weekly reminder to the next matching chosen weekday in the future."""
        ref = now or datetime.now()
        row = self._conn.execute(
            "SELECT due_at, weekly_days FROM reminders WHERE id = ?", (reminder_id,)
        ).fetchone()
        if row is None:
            return
        try:
            due = datetime.fromisoformat(str(row["due_at"]))
        except ValueError:
            return
        days = parse_weekly_days(str(row["weekly_days"] or ""))
        if not days:
            days = {due.weekday()}
        candidate = ref.replace(
            hour=due.hour, minute=due.minute, second=due.second, microsecond=0
        )
        if candidate <= ref:
            candidate += timedelta(days=1)
        for _ in range(8):
            if candidate.weekday() in days and candidate > ref:
                break
            candidate += timedelta(days=1)
        with self._conn:
            self._conn.execute(
                "UPDATE reminders SET due_at = ? WHERE id = ?",
                (candidate.isoformat(timespec="seconds"), reminder_id),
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

    # --- To-Do List ---

    def add_todo(self, text: str, created_at: datetime | None = None) -> TodoItem:
        clean = text.strip()
        if not clean:
            raise ValueError("Task text cannot be empty.")
        ts = (created_at or datetime.now()).isoformat(timespec="seconds")
        with self._conn:
            cur = self._conn.execute(
                "INSERT INTO todos (text, completed, created_at) VALUES (?, 0, ?)",
                (clean, ts),
            )
            tid = int(cur.lastrowid)
        return TodoItem(id=tid, text=clean, completed=False, created_at=ts)

    def list_todos(self, include_completed: bool = True) -> list[TodoItem]:
        if include_completed:
            rows = self._conn.execute(
                "SELECT id, text, completed, created_at FROM todos ORDER BY completed ASC, id ASC"
            ).fetchall()
        else:
            rows = self._conn.execute(
                "SELECT id, text, completed, created_at FROM todos WHERE completed = 0 ORDER BY id ASC"
            ).fetchall()
        return [
            TodoItem(
                id=int(r["id"]),
                text=str(r["text"]),
                completed=bool(r["completed"]),
                created_at=str(r["created_at"]),
            )
            for r in rows
        ]

    def set_todo_completed(self, todo_id: int, completed: bool, when: datetime | None = None) -> None:
        ts = (when or datetime.now()).isoformat(timespec="seconds") if completed else ""
        with self._conn:
            self._conn.execute(
                "UPDATE todos SET completed = ?, completed_at = ? WHERE id = ?",
                (1 if completed else 0, ts, todo_id),
            )

    def count_todos_completed_on(self, day_iso: str) -> int:
        row = self._conn.execute(
            "SELECT COUNT(*) AS cnt FROM todos WHERE completed = 1 AND completed_at LIKE ?",
            (f"{day_iso[:10]}%",),
        ).fetchone()
        return int(row["cnt"]) if row is not None else 0

    def delete_todo(self, todo_id: int) -> None:
        with self._conn:
            self._conn.execute("DELETE FROM todos WHERE id = ?", (todo_id,))

    # --- Focus Statistics ---

    def record_focus_session(
        self,
        minutes: int,
        ended_at: datetime | None = None,
        started_at: datetime | None = None,
    ) -> FocusSession:
        mins = max(1, int(minutes))
        end_dt = ended_at or datetime.now()
        start_dt = started_at or (end_dt - timedelta(minutes=mins))
        s_str = start_dt.isoformat(timespec="seconds")
        e_str = end_dt.isoformat(timespec="seconds")
        with self._conn:
            cur = self._conn.execute(
                "INSERT INTO focus_sessions (started_at, ended_at, minutes) VALUES (?, ?, ?)",
                (s_str, e_str, mins),
            )
            sid = int(cur.lastrowid)
        return FocusSession(id=sid, started_at=s_str, ended_at=e_str, minutes=mins)

    def list_focus_sessions(self) -> list[FocusSession]:
        rows = self._conn.execute(
            "SELECT id, started_at, ended_at, minutes FROM focus_sessions ORDER BY ended_at ASC"
        ).fetchall()
        return [
            FocusSession(
                id=int(r["id"]),
                started_at=str(r["started_at"]),
                ended_at=str(r["ended_at"]),
                minutes=int(r["minutes"]),
            )
            for r in rows
        ]

    def focus_minutes_by_day(self, days: int = 7, today: datetime | None = None) -> list[tuple[str, int]]:
        """Return [(YYYY-MM-DD, total_minutes), ...] for the last ``days`` days ending today."""
        end_date = (today or datetime.now()).date()
        totals = {(end_date - timedelta(days=i)).isoformat(): 0 for i in range(days - 1, -1, -1)}
        for session in self.list_focus_sessions():
            day_key = session.ended_at[:10]
            if day_key in totals:
                totals[day_key] += session.minutes
        return list(totals.items())

    # --- Deadlines / Exam Countdown ---

    def add_deadline(self, title: str, due_date: str) -> Deadline:
        clean_title = title.strip()
        if not clean_title:
            raise ValueError("Deadline title cannot be empty.")
        clean_date = due_date.strip()[:10]
        with self._conn:
            cur = self._conn.execute(
                "INSERT INTO deadlines (title, due_date, nudged_days, completed) VALUES (?, ?, '', 0)",
                (clean_title, clean_date),
            )
            did = int(cur.lastrowid)
        return Deadline(id=did, title=clean_title, due_date=clean_date, nudged_days="", completed=False)

    def list_deadlines(self, include_completed: bool = True) -> list[Deadline]:
        if include_completed:
            rows = self._conn.execute(
                "SELECT id, title, due_date, nudged_days, completed FROM deadlines ORDER BY completed ASC, due_date ASC, id ASC"
            ).fetchall()
        else:
            rows = self._conn.execute(
                "SELECT id, title, due_date, nudged_days, completed FROM deadlines WHERE completed = 0 ORDER BY due_date ASC, id ASC"
            ).fetchall()
        return [
            Deadline(
                id=int(r["id"]),
                title=str(r["title"]),
                due_date=str(r["due_date"]),
                nudged_days=str(r["nudged_days"]),
                completed=bool(r["completed"]),
            )
            for r in rows
        ]

    def set_deadline_completed(self, deadline_id: int, completed: bool) -> None:
        with self._conn:
            self._conn.execute(
                "UPDATE deadlines SET completed = ? WHERE id = ?",
                (1 if completed else 0, deadline_id),
            )

    def mark_deadline_nudged(self, deadline_id: int, milestone_days: int) -> None:
        row = self._conn.execute(
            "SELECT nudged_days FROM deadlines WHERE id = ?", (deadline_id,)
        ).fetchone()
        if row is None:
            return
        existing = {p.strip() for p in str(row["nudged_days"]).split(",") if p.strip()}
        existing.add(str(int(milestone_days)))
        updated = ",".join(sorted(existing, key=lambda s: int(s) if s.isdigit() else 999))
        with self._conn:
            self._conn.execute(
                "UPDATE deadlines SET nudged_days = ? WHERE id = ?",
                (updated, deadline_id),
            )

    def delete_deadline(self, deadline_id: int) -> None:
        with self._conn:
            self._conn.execute("DELETE FROM deadlines WHERE id = ?", (deadline_id,))

    # --- Daily Instagram Reels Counter ---

    def _norm_day_iso(self, day: datetime | str | None = None) -> str:
        if day is None:
            return datetime.now().date().isoformat()
        if isinstance(day, datetime):
            return day.date().isoformat()
        return str(day).strip()[:10]

    def get_reels_breakdown(self, day: datetime | str | None = None) -> tuple[int, int, int]:
        """Return (total, pc_count, phone_count) for the requested calendar day."""
        day_iso = self._norm_day_iso(day)
        row = self._conn.execute(
            "SELECT count, pc_count, phone_count FROM reels_daily WHERE day = ?",
            (day_iso,),
        ).fetchone()
        if row is None:
            return 0, 0, 0
        pc = max(0, int(row["pc_count"]))
        phone = max(0, int(row["phone_count"]))
        total = max(pc + phone, max(0, int(row["count"])))
        return total, pc, phone

    def get_reels_count(self, day: datetime | str | None = None) -> int:
        return self.get_reels_breakdown(day)[0]

    def adjust_reels_count(
        self,
        delta: int = 1,
        now: datetime | None = None,
        source: str = "phone",
    ) -> int:
        dt = now or datetime.now()
        day_iso = dt.date().isoformat()
        stamp = dt.isoformat(timespec="seconds")
        _, pc, phone = self.get_reels_breakdown(day_iso)
        if source == "pc":
            pc = max(0, pc + int(delta))
        else:
            phone = max(0, phone + int(delta))
        total = pc + phone
        with self._conn:
            self._conn.execute(
                """
                INSERT INTO reels_daily (day, count, updated_at, pc_count, phone_count)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(day) DO UPDATE SET
                    count = excluded.count,
                    updated_at = excluded.updated_at,
                    pc_count = excluded.pc_count,
                    phone_count = excluded.phone_count
                """,
                (day_iso, total, stamp, pc, phone),
            )
        return total

    def record_pc_reel(self, reel_id: str, now: datetime | None = None) -> tuple[bool, int]:
        """Record a unique PC Chrome Reel ID for today; returns (was_new, new_total)."""
        clean_id = str(reel_id).strip()
        if not clean_id:
            return False, self.get_reels_count(now)
        dt = now or datetime.now()
        day_iso = dt.date().isoformat()
        stamp = dt.isoformat(timespec="seconds")
        with self._conn:
            cur = self._conn.execute(
                "INSERT OR IGNORE INTO reels_seen_ids (day, reel_id) VALUES (?, ?)",
                (day_iso, clean_id),
            )
            if cur.rowcount == 0:
                return False, self.get_reels_count(day_iso)
            _, pc, phone = self.get_reels_breakdown(day_iso)
            pc += 1
            total = pc + phone
            self._conn.execute(
                """
                INSERT INTO reels_daily (day, count, updated_at, pc_count, phone_count)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(day) DO UPDATE SET
                    count = excluded.count,
                    updated_at = excluded.updated_at,
                    pc_count = excluded.pc_count,
                    phone_count = excluded.phone_count
                """,
                (day_iso, total, stamp, pc, phone),
            )
        return True, total

    def record_reels_heartbeat(self, now: datetime | None = None) -> None:
        stamp = (now or datetime.now()).isoformat(timespec="seconds")
        with self._conn:
            self._conn.execute(
                """
                INSERT INTO settings (key, value) VALUES ('reels_last_heartbeat_iso', ?)
                ON CONFLICT(key) DO UPDATE SET value = excluded.value
                """,
                (stamp,),
            )

    def get_reels_heartbeat_iso(self) -> str:
        row = self._conn.execute(
            "SELECT value FROM settings WHERE key = 'reels_last_heartbeat_iso'"
        ).fetchone()
        return str(row["value"]).strip() if row is not None else ""

    def is_reels_extension_connected(
        self,
        now: datetime | None = None,
        stale_seconds: float = 90.0,
    ) -> bool:
        raw = self.get_reels_heartbeat_iso()
        if not raw:
            return False
        try:
            last = datetime.fromisoformat(raw)
        except ValueError:
            return False
        ref = now or datetime.now()
        return abs((ref - last).total_seconds()) <= stale_seconds

    def reset_reels_count(self, day: datetime | str | None = None, now: datetime | None = None) -> None:
        dt = now or datetime.now()
        day_iso = self._norm_day_iso(day if day is not None else dt)
        stamp = dt.isoformat(timespec="seconds")
        with self._conn:
            self._conn.execute(
                """
                INSERT INTO reels_daily (day, count, updated_at, pc_count, phone_count)
                VALUES (?, 0, ?, 0, 0)
                ON CONFLICT(day) DO UPDATE SET
                    count = 0,
                    updated_at = excluded.updated_at,
                    pc_count = 0,
                    phone_count = 0
                """,
                (day_iso, stamp),
            )
            self._conn.execute("DELETE FROM reels_seen_ids WHERE day = ?", (day_iso,))

    def list_reels_daily_breakdown(
        self,
        days: int = 7,
        today: datetime | None = None,
    ) -> list[tuple[str, int, int, int]]:
        """Return [(YYYY-MM-DD, total, pc_count, phone_count), ...] ending today."""
        end_date = (today or datetime.now()).date()
        totals: dict[str, tuple[int, int, int]] = {
            (end_date - timedelta(days=i)).isoformat(): (0, 0, 0)
            for i in range(days - 1, -1, -1)
        }
        rows = self._conn.execute(
            "SELECT day, count, pc_count, phone_count FROM reels_daily"
        ).fetchall()
        for r in rows:
            day_key = str(r["day"])[:10]
            if day_key in totals:
                pc = max(0, int(r["pc_count"]))
                phone = max(0, int(r["phone_count"]))
                total = max(pc + phone, max(0, int(r["count"])))
                totals[day_key] = (total, pc, phone)
        return [(d, vals[0], vals[1], vals[2]) for d, vals in totals.items()]

    def list_reels_daily(self, days: int = 7, today: datetime | None = None) -> list[tuple[str, int]]:
        """Return [(YYYY-MM-DD, total), ...] for the last ``days`` days ending today."""
        return [(d, tot) for d, tot, _pc, _ph in self.list_reels_daily_breakdown(days=days, today=today)]

    def list_all_reels_daily(self) -> list[dict[str, Any]]:
        rows = self._conn.execute(
            "SELECT day, count, updated_at, pc_count, phone_count FROM reels_daily ORDER BY day ASC"
        ).fetchall()
        return [
            {
                "day": str(r["day"]),
                "count": max(0, int(r["count"])),
                "pc_count": max(0, int(r["pc_count"])),
                "phone_count": max(0, int(r["phone_count"])),
                "updated_at": str(r["updated_at"]),
            }
            for r in rows
        ]

    def replace_all_data(
        self,
        reminders: list[dict[str, Any]],
        todos: list[dict[str, Any]],
        deadlines: list[dict[str, Any]],
        focus_sessions: list[dict[str, Any]],
        reels_daily: list[dict[str, Any]] | None = None,
    ) -> None:
        """Atomically replace reminders, tasks, deadlines, focus sessions, and optional Reels counts."""
        with self._conn:
            self._conn.execute("DELETE FROM reminders")
            self._conn.execute("DELETE FROM todos")
            self._conn.execute("DELETE FROM deadlines")
            self._conn.execute("DELETE FROM focus_sessions")
            if reels_daily is not None:
                self._conn.execute("DELETE FROM reels_daily")
            for r in reminders:
                rec = str(r.get("recurrence", "once")).strip().lower()
                if rec not in ("once", "daily", "weekly"):
                    rec = "once"
                self._conn.execute(
                    "INSERT INTO reminders (text, due_at, completed, recurrence, weekly_days) VALUES (?, ?, ?, ?, ?)",
                    (
                        str(r["text"]).strip(),
                        str(r["due_at"]).strip(),
                        1 if r.get("completed") else 0,
                        rec,
                        str(r.get("weekly_days", "")),
                    ),
                )
            for t in todos:
                self._conn.execute(
                    "INSERT INTO todos (text, completed, created_at) VALUES (?, ?, ?)",
                    (
                        str(t["text"]).strip(),
                        1 if t.get("completed") else 0,
                        str(t.get("created_at", "")),
                    ),
                )
            for d in deadlines:
                self._conn.execute(
                    "INSERT INTO deadlines (title, due_date, nudged_days, completed) VALUES (?, ?, ?, ?)",
                    (
                        str(d["title"]).strip(),
                        str(d["due_date"]).strip()[:10],
                        str(d.get("nudged_days", "")),
                        1 if d.get("completed") else 0,
                    ),
                )
            for f in focus_sessions:
                self._conn.execute(
                    "INSERT INTO focus_sessions (started_at, ended_at, minutes) VALUES (?, ?, ?)",
                    (
                        str(f.get("started_at", "")),
                        str(f.get("ended_at", "")),
                        max(1, int(f.get("minutes", 1))),
                    ),
                )
            if reels_daily is not None:
                for rd in reels_daily:
                    day_iso = str(rd.get("day", "")).strip()[:10]
                    if not day_iso:
                        continue
                    pc = max(0, int(rd.get("pc_count", 0)))
                    phone = max(0, int(rd.get("phone_count", 0)))
                    raw_cnt = max(0, int(rd.get("count", 0)))
                    if pc == 0 and phone == 0 and raw_cnt > 0:
                        phone = raw_cnt
                    total = pc + phone
                    self._conn.execute(
                        """
                        INSERT INTO reels_daily (day, count, updated_at, pc_count, phone_count)
                        VALUES (?, ?, ?, ?, ?)
                        ON CONFLICT(day) DO UPDATE SET
                            count = excluded.count,
                            updated_at = excluded.updated_at,
                            pc_count = excluded.pc_count,
                            phone_count = excluded.phone_count
                        """,
                        (
                            day_iso,
                            total,
                            str(rd.get("updated_at", "")),
                            pc,
                            phone,
                        ),
                    )
