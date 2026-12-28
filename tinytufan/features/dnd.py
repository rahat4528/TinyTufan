"""Do Not Disturb (manual + scheduled overnight/same-day quiet hours)."""

from __future__ import annotations

from datetime import datetime

from tinytufan.storage.database import AppSettings


def parse_hhmm(raw: str) -> int | None:
    """Parse 'HH:MM' into minutes since midnight (0..1439), or None if invalid."""
    clean = raw.strip()
    if ":" not in clean:
        return None
    parts = clean.split(":", 1)
    if len(parts) != 2:
        return None
    try:
        hour = int(parts[0])
        minute = int(parts[1])
    except ValueError:
        return None
    if not (0 <= hour <= 23 and 0 <= minute <= 59):
        return None
    return hour * 60 + minute


def is_in_quiet_window(now: datetime, start_hhmm: str, end_hhmm: str) -> bool:
    """Return True if ``now`` falls inside [start_hhmm, end_hhmm) (supports overnight)."""
    start = parse_hhmm(start_hhmm)
    end = parse_hhmm(end_hhmm)
    if start is None or end is None or start == end:
        return False
    cur = now.hour * 60 + now.minute
    if start < end:
        return start <= cur < end
    return cur >= start or cur < end


def is_dnd_active(settings: AppSettings, now: datetime | None = None) -> bool:
    """Return True when manual Do Not Disturb or scheduled quiet hours are active."""
    if settings.dnd_enabled:
        return True
    if settings.dnd_schedule_enabled:
        return is_in_quiet_window(now or datetime.now(), settings.dnd_start_hhmm, settings.dnd_end_hhmm)
    return False
