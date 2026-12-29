"""Safe allowlisted Cortana-style assistant commands (offline-first, zero arbitrary exec)."""

from __future__ import annotations

import re
import urllib.parse
from dataclasses import dataclass
from datetime import datetime, timedelta

SAFE_APP_ALLOWLIST: dict[str, tuple[str, ...]] = {
    "notepad": ("notepad.exe",),
    "calc": ("calc.exe",),
    "calculator": ("calc.exe",),
    "paint": ("mspaint.exe",),
    "explorer": ("explorer.exe",),
    "files": ("explorer.exe",),
    "chrome": ("chrome.exe",),
    "edge": ("msedge.exe",),
    "settings": ("ms-settings:",),
}

_APP_ALIASES: dict[str, str] = {
    "windows settings": "settings",
    "file explorer": "explorer",
    "google chrome": "chrome",
    "microsoft edge": "edge",
}

_TIMER_RE = re.compile(
    r"(?:set\s+(?:a\s+)?)?timer\s+(?:for\s+)?(\d{1,3})\s*(s|sec|secs|second|seconds|m|min|mins|minute|minutes|h|hr|hrs|hour|hours)\b",
    re.IGNORECASE,
)
_REMIND_IN_RE = re.compile(
    r"remind\s+me\s+in\s+(\d{1,3})\s*(m|min|mins|minute|minutes|h|hr|hrs|hour|hours)\s+(?:to\s+)?(.+)",
    re.IGNORECASE,
)
_REMIND_TO_IN_RE = re.compile(
    r"remind\s+me\s+(?:to\s+)?(.+?)\s+in\s+(\d{1,3})\s*(m|min|mins|minute|minutes|h|hr|hrs|hour|hours)\b",
    re.IGNORECASE,
)
_SEARCH_RE = re.compile(r"^(?:search(?:\s+(?:the\s+)?web)?(?:\s+for)?|google|খোঁজো)\s+(.+)$", re.IGNORECASE)
_OPEN_RE = re.compile(r"^(?:open|launch|start)\s+(.+)$", re.IGNORECASE)


@dataclass(frozen=True)
class AssistantCommand:
    """Validated safe assistant command (no raw shell strings)."""

    kind: str                  # tell_time_date, read_tasks, read_reels, start_focus, stop_focus, dnd_on, dnd_off, open_app, search_web, set_timer, set_reminder, clear_done_todos, quit_app, open_blocked
    arg: str = ""
    seconds: int = 0
    needs_confirm: bool = False


def build_safe_search_url(query: str) -> str:
    """Return a strictly HTTPS Google search URL with encoded query."""
    return "https://www.google.com/search?q=" + urllib.parse.quote_plus(query.strip()[:200])


def _unit_to_seconds(amount: int, unit: str) -> int:
    u = unit.lower()
    if u.startswith("h"):
        return max(1, amount) * 3600
    if u.startswith("s"):
        return max(1, amount)
    return max(1, amount) * 60


def parse_local_command(text: str) -> AssistantCommand | None:
    """Parse English/Bangla natural commands strictly into allowlisted actions."""
    clean = text.strip()
    if not clean:
        return None
    low = clean.lower()

    # Destructive / exit commands ALWAYS require confirmation
    if any(k in low for k in ("clear completed tasks", "clear done tasks", "delete done tasks", "clear done")):
        return AssistantCommand("clear_done_todos", needs_confirm=True)
    if low in ("quit", "exit", "quit tufan", "close tufan", "বন্ধ করো"):
        return AssistantCommand("quit_app", needs_confirm=True)

    # Time & Date
    if any(k in low for k in ("what time", "current time", "what date", "today's date", "কয়টা", "সময়", "তারিখ")) or low in ("time", "date"):
        return AssistantCommand("tell_time_date")

    # Today's tasks & Reels count
    if any(k in low for k in ("my tasks", "today's tasks", "open tasks", "list tasks", "read tasks", "কাজের তালিকা", "আমার কাজ")):
        return AssistantCommand("read_tasks")
    if any(k in low for k in ("reels count", "how many reels", "instagram reels", "my reels", "রিলস")) or low == "reels":
        return AssistantCommand("read_reels")

    # Focus & Do Not Disturb
    if any(k in low for k in ("start focus", "focus mode on", "ফোকাস শুরু")):
        return AssistantCommand("start_focus")
    if any(k in low for k in ("stop focus", "end focus", "ফোকাস বন্ধ")):
        return AssistantCommand("stop_focus")
    if any(k in low for k in ("dnd on", "turn on dnd", "enable dnd", "do not disturb on", "enable do not disturb", "বিরক্ত করো না চালু")):
        return AssistantCommand("dnd_on")
    if any(k in low for k in ("dnd off", "turn off dnd", "disable dnd", "do not disturb off", "disable do not disturb", "বিরক্ত করো না বন্ধ")):
        return AssistantCommand("dnd_off")

    # Timer
    m_timer = _TIMER_RE.search(clean)
    if m_timer:
        secs = _unit_to_seconds(int(m_timer.group(1)), m_timer.group(2))
        return AssistantCommand("set_timer", arg=f"{m_timer.group(1)} {m_timer.group(2)}", seconds=secs)

    # Reminder
    m_rem1 = _REMIND_IN_RE.search(clean)
    if m_rem1:
        secs = _unit_to_seconds(int(m_rem1.group(1)), m_rem1.group(2))
        return AssistantCommand("set_reminder", arg=m_rem1.group(3).strip()[:160], seconds=secs)
    m_rem2 = _REMIND_TO_IN_RE.search(clean)
    if m_rem2:
        secs = _unit_to_seconds(int(m_rem2.group(2)), m_rem2.group(3))
        return AssistantCommand("set_reminder", arg=m_rem2.group(1).strip()[:160], seconds=secs)

    # Web search (strict HTTPS Google query)
    m_search = _SEARCH_RE.match(clean)
    if m_search:
        q = m_search.group(1).strip()
        if q:
            return AssistantCommand("search_web", arg=q[:200])

    # Open allowlisted app only (never runs arbitrary binaries or shell commands)
    m_open = _OPEN_RE.match(clean)
    if m_open:
        target = m_open.group(1).strip().lower()
        target = _APP_ALIASES.get(target, target)
        if target in SAFE_APP_ALLOWLIST:
            return AssistantCommand("open_app", arg=target)
        return AssistantCommand("open_blocked", arg=target[:60])

    return None


def reminder_due_iso(seconds_from_now: int, now: datetime | None = None) -> str:
    dt = (now or datetime.now()) + timedelta(seconds=max(1, int(seconds_from_now)))
    return dt.isoformat(timespec="seconds")
