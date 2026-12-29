"""Validated JSON backup and restore (excludes API keys and saves current data first)."""

from __future__ import annotations

import json
from dataclasses import asdict
from datetime import datetime
from pathlib import Path
from typing import Any

from tufan.storage.database import AppSettings, Storage
from tufan.voice.base import is_valid_azure_region

BACKUP_FORMAT = "tufan-backup"
LEGACY_BACKUP_FORMATS: frozenset[str] = frozenset({"tinytufan-backup"})
BACKUP_VERSION = 1
EXCLUDED_SECRET_KEYS: frozenset[str] = frozenset(
    {
        "azure_speech_key",
        "update_github_token",
        "gemini_api_key",
    }
)


class BackupError(RuntimeError):
    """Raised when a backup file cannot be read or fails schema validation."""


def build_backup_payload(storage: Storage, now: datetime | None = None) -> dict[str, Any]:
    """Build a JSON-serializable backup dictionary strictly excluding API keys/tokens."""
    settings_dict = asdict(storage.load_settings())
    for secret_key in EXCLUDED_SECRET_KEYS:
        settings_dict.pop(secret_key, None)

    return {
        "format": BACKUP_FORMAT,
        "version": BACKUP_VERSION,
        "exported_at": (now or datetime.now()).isoformat(timespec="seconds"),
        "settings": settings_dict,
        "reminders": [asdict(r) for r in storage.list_reminders(include_completed=True)],
        "todos": [asdict(t) for t in storage.list_todos(include_completed=True)],
        "deadlines": [asdict(d) for d in storage.list_deadlines(include_completed=True)],
        "focus_sessions": [asdict(f) for f in storage.list_focus_sessions()],
        "reels_daily": storage.list_all_reels_daily(),
    }


def export_backup(storage: Storage, target_path: Path | str, now: datetime | None = None) -> Path:
    """Write a validated JSON backup (no secrets) to ``target_path``."""
    out = Path(target_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    payload = build_backup_payload(storage, now=now)
    out.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return out


def validate_backup(raw: object) -> dict[str, Any]:
    """Strictly validate a parsed backup JSON structure before modifying SQLite."""
    if not isinstance(raw, dict):
        raise BackupError("Backup file must be a JSON object.")
    if raw.get("format") not in (BACKUP_FORMAT, *LEGACY_BACKUP_FORMATS):
        raise BackupError("Not a valid Tufan backup file (missing format header).")
    version = raw.get("version")
    if not isinstance(version, int) or version < 1 or version > BACKUP_VERSION:
        raise BackupError(f"Unsupported backup version: {version!r}.")

    settings = raw.get("settings")
    if not isinstance(settings, dict):
        raise BackupError("Backup 'settings' section must be an object.")
    reg = str(settings.get("azure_speech_region", "")).strip().lower()
    if not is_valid_azure_region(reg):
        raise BackupError("Backup contains an unknown or invalid azure_speech_region value.")

    for key in ("reminders", "todos", "focus_sessions"):
        if not isinstance(raw.get(key), list):
            raise BackupError(f"Backup '{key}' section must be a list.")

    deadlines = raw.get("deadlines", [])
    if not isinstance(deadlines, list):
        raise BackupError("Backup 'deadlines' section must be a list.")

    reels_daily = raw.get("reels_daily", [])
    if not isinstance(reels_daily, list):
        raise BackupError("Backup 'reels_daily' section must be a list.")

    for r in raw["reminders"]:
        if not isinstance(r, dict) or not str(r.get("text", "")).strip() or not str(r.get("due_at", "")).strip():
            raise BackupError("Backup contains an invalid reminder entry.")
    for t in raw["todos"]:
        if not isinstance(t, dict) or not str(t.get("text", "")).strip():
            raise BackupError("Backup contains an invalid task entry.")
    for d in deadlines:
        if not isinstance(d, dict) or not str(d.get("title", "")).strip() or not str(d.get("due_date", "")).strip():
            raise BackupError("Backup contains an invalid deadline entry.")
    for f in raw["focus_sessions"]:
        if not isinstance(f, dict) or not isinstance(f.get("minutes"), (int, float)):
            raise BackupError("Backup contains an invalid focus session entry.")
    for rd in reels_daily:
        if not isinstance(rd, dict) or not str(rd.get("day", "")).strip() or not isinstance(rd.get("count"), int):
            raise BackupError("Backup contains an invalid Reels daily entry.")

    return raw


def restore_backup(
    storage: Storage,
    backup_path: Path | str,
    safety_dir: Path | None = None,
    now: datetime | None = None,
) -> Path:
    """Validate ``backup_path``, auto-backup current data, then restore preserving API keys."""
    src = Path(backup_path)
    if not src.exists():
        raise BackupError("Selected backup file does not exist.")
    try:
        parsed = json.loads(src.read_text(encoding="utf-8"))
    except Exception as exc:
        raise BackupError(f"Could not parse backup JSON: {exc}") from exc

    data = validate_backup(parsed)

    # Save current data BEFORE making any changes
    stamp = (now or datetime.now()).strftime("%Y%m%d_%H%M%S")
    dest_dir = safety_dir if safety_dir is not None else storage.db_path.parent
    safety_path = dest_dir / f"pre_restore_backup_{stamp}.json"
    export_backup(storage, safety_path, now=now)

    # Preserve existing local API keys & tokens; never import secrets from backups
    current = storage.load_settings()
    merged = asdict(current)
    for k, v in data["settings"].items():
        if k in merged and k not in EXCLUDED_SECRET_KEYS:
            merged[k] = v
    restored_settings = AppSettings(**merged)
    storage.save_settings(restored_settings)

    storage.replace_all_data(
        reminders=data["reminders"],
        todos=data["todos"],
        deadlines=data.get("deadlines", []),
        focus_sessions=data["focus_sessions"],
        reels_daily=data["reels_daily"] if "reels_daily" in data else None,
    )
    return safety_path
