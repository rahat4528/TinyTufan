"""Windows 10 Cortana-inspired local startup briefing (no deprecated Cortana APIs)."""

from __future__ import annotations

import os
import random
import subprocess
import sys
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime

from tufan.features.deadlines import days_remaining, format_countdown_label
from tufan.pet.dialogue import BilingualLine
from tufan.pet.occasions import pick_startup_greeting
from tufan.storage.database import AppSettings, Deadline, Reminder, Storage, TodoItem

_TOAST_PS_SCRIPT = r"""
$ErrorActionPreference = 'Stop'
$t = [System.Security.SecurityElement]::Escape($env:TUFAN_TOAST_TITLE)
$m = [System.Security.SecurityElement]::Escape($env:TUFAN_TOAST_MSG)
[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] | Out-Null
[Windows.Data.Xml.Dom.XmlDocument, Windows.Data.Xml.Dom.XmlDocument, ContentType = WindowsRuntime] | Out-Null
$xml = New-Object Windows.Data.Xml.Dom.XmlDocument
$xml.LoadXml("<toast><visual><binding template='ToastGeneric'><text>$t</text><text>$m</text></binding></visual></toast>")
$toast = [Windows.UI.Notifications.ToastNotification]::new($xml)
$appId = '{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}\WindowsPowerShell\v1.0\powershell.exe'
[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier($appId).Show($toast)
"""


@dataclass(frozen=True)
class StartupBriefingData:
    """Snapshot displayed in the Startup Briefing card and optional Windows toast."""

    greeting: BilingualLine
    tag: str
    reminders_today: list[Reminder]
    open_todos: list[TodoItem]
    upcoming_deadlines: list[tuple[Deadline, str]]
    focus_minutes_today: int
    reels_today: int
    one_time: bool = False


def consume_startup_briefing_mode(settings: AppSettings) -> tuple[bool, bool]:
    """Return (should_show_briefing, reset_mode_to_off_after)."""
    mode = str(settings.startup_briefing_mode).strip().lower()
    if mode == "once":
        return True, True
    if mode == "always":
        return True, False
    return False, False


def build_startup_briefing(
    storage: Storage,
    settings: AppSettings,
    now: datetime | None = None,
    rng: random.Random | None = None,
    one_time: bool = False,
) -> StartupBriefingData:
    """Gather greeting, today's/overdue reminders, open tasks, and upcoming deadlines."""
    dt = now or datetime.now()
    today = dt.date()
    today_iso = today.isoformat()

    greeting, tag = pick_startup_greeting(
        now=dt,
        festivals_enabled=settings.festivals_enabled,
        eid_date_iso=settings.eid_date,
        rng=rng,
    )

    reminders_today: list[Reminder] = []
    for rem in storage.list_reminders(include_completed=False):
        if rem.due_at[:10] <= today_iso:
            reminders_today.append(rem)

    open_todos = storage.list_todos(include_completed=False)[:8]

    upcoming_deadlines: list[tuple[Deadline, str]] = []
    for dl in storage.list_deadlines(include_completed=False):
        left = days_remaining(dl.due_date, today)
        if left is not None and left <= 7:
            upcoming_deadlines.append((dl, format_countdown_label(dl.due_date, today)))

    daily_focus = storage.focus_minutes_by_day(days=1, today=dt)
    focus_today = daily_focus[-1][1] if daily_focus else 0
    reels_today = storage.get_reels_count(today_iso)

    return StartupBriefingData(
        greeting=greeting,
        tag=tag,
        reminders_today=reminders_today,
        open_todos=open_todos,
        upcoming_deadlines=upcoming_deadlines,
        focus_minutes_today=focus_today,
        reels_today=reels_today,
        one_time=one_time,
    )


def format_briefing_toast(data: StartupBriefingData) -> tuple[str, str]:
    """Return a short Windows toast (title, message) summarizing the startup briefing."""
    title = "Tufan Startup Briefing"
    parts = [
        f"{len(data.reminders_today)} reminder(s)",
        f"{len(data.open_todos)} open task(s)",
    ]
    if data.upcoming_deadlines:
        parts.append(f"{len(data.upcoming_deadlines)} upcoming deadline(s)")
    msg = ", ".join(parts)
    if data.one_time:
        msg += " (One-time briefing turned off automatically.)"
    return title, msg


def send_windows_toast(
    title: str,
    message: str,
    runner: Callable[..., object] | None = None,
) -> bool:
    """Display a Windows toast notification without touching global notification settings.

    Passes text solely through environment variables so reminder titles can never
    inject PowerShell syntax.
    """
    if runner is None and sys.platform != "win32":
        return False
    env = dict(os.environ)
    env["TUFAN_TOAST_TITLE"] = str(title)[:120]
    env["TUFAN_TOAST_MSG"] = str(message)[:240]
    exec_fn = runner or subprocess.run
    try:
        kwargs: dict[str, object] = {
            "env": env,
            "timeout": 8,
            "capture_output": True,
            "check": False,
        }
        if runner is None and sys.platform == "win32":
            kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        res = exec_fn(
            [
                "powershell.exe",
                "-NoProfile",
                "-NonInteractive",
                "-WindowStyle",
                "Hidden",
                "-Command",
                _TOAST_PS_SCRIPT,
            ],
            **kwargs,
        )
        return getattr(res, "returncode", 1) == 0
    except Exception:
        return False
