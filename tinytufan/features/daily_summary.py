"""Daily summary of focus minutes and completed tasks (with off switch)."""

from __future__ import annotations

from datetime import date, datetime

from tinytufan.features.dnd import parse_hhmm
from tinytufan.pet.dialogue import BilingualLine
from tinytufan.storage.database import AppSettings, Storage


def is_summary_due(settings: AppSettings, now: datetime | None = None) -> bool:
    """Return True once per day when daily summary is enabled and past the target time."""
    if not settings.daily_summary_enabled:
        return False
    dt = now or datetime.now()
    today_iso = dt.date().isoformat()
    if settings.last_summary_date == today_iso:
        return False
    target = parse_hhmm(settings.daily_summary_time)
    if target is None:
        return False
    return (dt.hour * 60 + dt.minute) >= target


def build_daily_summary(storage: Storage, today: date | None = None) -> BilingualLine:
    """Build a concise bilingual summary of today's focus time and completed tasks."""
    d = today or date.today()
    day_iso = d.isoformat()
    focus_mins = sum(
        s.minutes for s in storage.list_focus_sessions() if s.ended_at.startswith(day_iso)
    )
    done_today = storage.count_todos_completed_on(day_iso)
    return BilingualLine(
        f"Daily Summary: {focus_mins} min focused, {done_today} task(s) completed today! Great job!",
        f"আজকের সারসংক্ষেপ: {focus_mins} মিনিট ফোকাস, {done_today}টি কাজ শেষ! দারুণ করেছো!",
    )
