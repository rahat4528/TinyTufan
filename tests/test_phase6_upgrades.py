"""Tests for weekly reminders, snooze 5/10/30m, DB migrations, and app ignore list."""

from datetime import datetime, timedelta
import sqlite3
from pathlib import Path

from tinytufan.storage.database import Storage, parse_ignored_apps, parse_weekly_days


def test_weekly_reminder_advances_to_next_chosen_day(tmp_path: Path) -> None:
    store = Storage(tmp_path / "weekly.db")
    try:
        # Monday 2026-12-28 09:00
        mon = datetime(2026, 12, 28, 9, 0, 0)
        rem = store.add_reminder("Standup", mon, recurrence="weekly", weekly_days="mon,wed,fri")
        assert rem.recurrence == "weekly"
        assert rem.weekly_days == "mon,wed,fri"

        store.advance_weekly_reminder(rem.id, now=mon + timedelta(minutes=1))
        updated = store.list_reminders()[0]
        next_due = datetime.fromisoformat(updated.due_at)
        assert next_due.weekday() == 2  # Wednesday
        assert next_due.hour == 9 and next_due.minute == 0
    finally:
        store.close()


def test_snooze_reminder_5_10_30_minutes(tmp_path: Path) -> None:
    store = Storage(tmp_path / "snooze.db")
    try:
        base = datetime(2026, 12, 28, 12, 0, 0)
        rem = store.add_reminder("Take pills", base - timedelta(minutes=1))
        for mins in (5, 10, 30):
            store.snooze_reminder(rem.id, mins, now=base)
            got = store.list_reminders()[0]
            assert datetime.fromisoformat(got.due_at) == base + timedelta(minutes=mins)
    finally:
        store.close()


def test_old_database_migrates_preserving_existing_rows(tmp_path: Path) -> None:
    db_path = tmp_path / "old.db"
    conn = sqlite3.connect(str(db_path))
    conn.execute("CREATE TABLE settings (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
    conn.execute("INSERT INTO settings VALUES ('focus_minutes', '35')")
    conn.execute(
        "CREATE TABLE reminders (id INTEGER PRIMARY KEY AUTOINCREMENT, text TEXT NOT NULL, due_at TEXT NOT NULL, completed INTEGER NOT NULL DEFAULT 0)"
    )
    conn.execute("INSERT INTO reminders (text, due_at, completed) VALUES ('Old task', '2026-12-30T10:00:00', 0)")
    conn.commit()
    conn.close()

    store = Storage(db_path)
    try:
        assert store.load_settings().focus_minutes == 35
        rems = store.list_reminders()
        assert len(rems) == 1
        assert rems[0].text == "Old task"
        assert rems[0].recurrence == "once"
        assert rems[0].weekly_days == ""
    finally:
        store.close()


def test_parse_ignored_apps_and_weekly_days() -> None:
    assert parse_ignored_apps("Code.exe, notepad.exe\nCALC.EXE") == {"code.exe", "notepad.exe", "calc.exe"}
    assert parse_weekly_days("Mon, wed, fri") == {0, 2, 4}


def test_health_breaks_do_not_pile_up_and_wait_during_focus() -> None:
    from tinytufan.features.scheduler import FeatureScheduler
    from tinytufan.storage.database import AppSettings

    t = [0.0]
    cfg = AppSettings(
        water_enabled=True, water_interval_minutes=60,
        eye_break_enabled=True, eye_break_minutes=20,
        posture_break_enabled=True, posture_break_minutes=45,
        ignored_apps="notepad.exe, calc.exe",
    )
    sched = FeatureScheduler(cfg, clock=lambda: t[0])

    # During focus, health breaks wait
    sched.start_focus()
    fired_during_focus = []
    for _ in range(24):
        t[0] += 60.0
        fired_during_focus.extend(e.kind for e in sched.poll())
    assert all(k not in ("water", "eye_break", "posture_break") for k in fired_during_focus)

    # Stop focus: at most ONE health break fires per poll
    sched.stop_focus()
    t[0] += 60.0
    evs = sched.poll()
    health_evs = [e.kind for e in evs if e.kind in ("water", "eye_break", "posture_break")]
    assert len(health_evs) == 1

    # Next poll 1 min later does NOT pile up another health break
    t[0] += 60.0
    assert [e.kind for e in sched.poll() if e.kind in ("water", "eye_break", "posture_break")] == []

    # Ignored app produces no comment
    assert sched.poll(active_process="Notepad.exe") == []
    assert [e.kind for e in sched.poll(active_process="Code.exe")] == ["app_comment"]
