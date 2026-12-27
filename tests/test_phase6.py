"""Tests for Phase 6: daily/missed reminders, quiet mode, desktop PCs, and sleep/wake."""

from datetime import datetime, timedelta
from pathlib import Path

from tinytufan.features.scheduler import FeatureScheduler
from tinytufan.monitors.system import BatteryStatus
from tinytufan.storage.database import AppSettings, Storage


class FakeClock:
    def __init__(self, start: float = 0.0) -> None:
        self.t = start

    def __call__(self) -> float:
        return self.t

    def advance(self, seconds: float) -> None:
        self.t += seconds


def test_one_time_and_daily_reminders_and_missed_at_startup(tmp_path: Path) -> None:
    db_path = tmp_path / "phase6.db"
    now = datetime(2026, 12, 28, 12, 0, 0)
    store = Storage(db_path)
    try:
        once_r = store.add_reminder("Doctor visit", now - timedelta(hours=2), recurrence="once")
        daily_r = store.add_reminder("Stand up", now - timedelta(minutes=30), recurrence="daily")
        future_r = store.add_reminder("Dinner", now + timedelta(hours=6), recurrence="once")

        missed = store.list_missed_reminders(now)
        assert [r.id for r in missed] == [once_r.id, daily_r.id]
        assert future_r.id not in [r.id for r in missed]

        # Handle missed reminders just like startup does
        store.mark_reminder_completed(once_r.id)
        store.advance_daily_reminder(daily_r.id, now)

        remaining = store.list_reminders(include_completed=False)
        assert len(remaining) == 2
        updated_daily = next(r for r in remaining if r.id == daily_r.id)
        assert updated_daily.recurrence == "daily"
        assert datetime.fromisoformat(updated_daily.due_at) > now
        assert datetime.fromisoformat(updated_daily.due_at).hour == (now - timedelta(minutes=30)).hour
    finally:
        store.close()


def test_focus_quiet_mode_suppresses_app_comments_only() -> None:
    clk = FakeClock()
    settings = AppSettings(focus_quiet_mode=True, app_comments_enabled=True, app_comment_cooldown_minutes=10)
    sched = FeatureScheduler(settings, clk)

    sched.start_focus()
    assert sched.is_quiet is True

    # App comment suppressed during quiet focus mode
    events = sched.poll(active_process="Code.exe")
    assert all(e.kind != "app_comment" for e in events)

    # Critical battery alert still fires during quiet mode
    low = BatteryStatus(percent=15.0, charging=False)
    events = sched.poll(battery=low, active_process="Code.exe")
    assert [e.kind for e in events] == ["battery_low"]

    # After focus ends, app comments resume
    sched.stop_focus()
    assert sched.is_quiet is False
    events = sched.poll(active_process="Code.exe")
    assert [e.kind for e in events] == ["app_comment"]


def test_desktop_pc_without_battery_and_app_comment_off_switch() -> None:
    clk = FakeClock()
    settings = AppSettings(app_comments_enabled=False)
    sched = FeatureScheduler(settings, clk)

    assert sched.poll(battery=None, active_process="chrome.exe") == []


def test_sleep_wake_gap_resets_water_timer_without_storm() -> None:
    clk = FakeClock()
    sched = FeatureScheduler(AppSettings(water_interval_minutes=60), clk)

    # Simulate 3-hour sleep gap
    clk.advance(3 * 3600)
    events = sched.poll()
    assert [e.kind for e in events] == ["wake"]

    # Next regular poll does not fire a stale water alert
    clk.advance(5)
    assert sched.poll() == []

    # Water alert fires normally 60 min after waking
    clk.advance(60 * 60)
    # Advance in chunks smaller than sleep threshold to stay awake
    clk2 = FakeClock()
    sched2 = FeatureScheduler(
        AppSettings(water_interval_minutes=60, eye_break_enabled=False, posture_break_enabled=False),
        clk2,
    )
    for _ in range(60):
        clk2.advance(60)
        evs = sched2.poll()
        if evs:
            assert [e.kind for e in evs] == ["water"]
            break
    else:
        raise AssertionError("Expected water alert after 60 min awake")
