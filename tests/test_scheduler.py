"""Unit tests for FeatureScheduler using fake clock, battery, and reminders."""

from datetime import datetime, timedelta

from tinytufan.features.scheduler import FeatureScheduler
from tinytufan.monitors.system import BatteryStatus
from tinytufan.storage.database import AppSettings, Reminder


class FakeClock:
    def __init__(self, start: float = 1000.0) -> None:
        self.t = start

    def __call__(self) -> float:
        return self.t

    def advance(self, seconds: float) -> None:
        self.t += seconds


def _advance_awake(clk: FakeClock, sched: FeatureScheduler, seconds: float) -> list:
    events = []
    remaining = seconds
    while remaining > 0:
        step = min(60.0, remaining)
        clk.advance(step)
        events.extend(sched.poll())
        remaining -= step
    return events


def test_focus_timer_and_break_transitions() -> None:
    clk = FakeClock()
    sched = FeatureScheduler(AppSettings(focus_minutes=25, break_minutes=5), clk)
    sched.start_focus()
    assert sched.focus_phase == "focus"

    events = _advance_awake(clk, sched, 25 * 60)
    assert [e.kind for e in events] == ["focus_done"]
    assert sched.focus_phase == "break"

    events = _advance_awake(clk, sched, 5 * 60)
    assert "break_done" in [e.kind for e in events]
    assert sched.focus_phase is None


def test_water_and_battery_alerts_fire_once_per_threshold() -> None:
    clk = FakeClock()
    sched = FeatureScheduler(AppSettings(water_interval_minutes=60), clk)

    # Low battery fires once while discharging
    low = BatteryStatus(percent=18.0, charging=False)
    assert [e.kind for e in sched.poll(battery=low)] == ["battery_low"]
    assert sched.poll(battery=low) == []

    # Full battery fires once while charging
    full = BatteryStatus(percent=100.0, charging=True)
    assert [e.kind for e in sched.poll(battery=full)] == ["battery_full"]
    assert sched.poll(battery=full) == []

    # Water alert fires after 60 min (disable eye/posture for isolated water test)
    sched._settings.eye_break_enabled = False
    sched._settings.posture_break_enabled = False
    events = _advance_awake(clk, sched, 60 * 60)
    assert [e.kind for e in events] == ["water"]


def test_app_comment_respects_10_minute_cooldown() -> None:
    clk = FakeClock()
    sched = FeatureScheduler(AppSettings(app_comment_cooldown_minutes=10), clk)

    first = sched.poll(active_process="Code.exe")
    assert [e.kind for e in first] == ["app_comment"]

    clk.advance(60)
    assert sched.poll(active_process="chrome.exe") == []

    _advance_awake(clk, sched, 10 * 60 - 60)
    later = sched.poll(active_process="chrome.exe")
    assert [e.kind for e in later] == ["app_comment"]


def test_due_reminders_emit_with_id() -> None:
    base = datetime(2026, 12, 28, 12, 0, 0)
    clk = FakeClock()
    sched = FeatureScheduler(AppSettings(), clk, now_fn=lambda: base)

    due = Reminder(id=1, text="Drink tea", due_at=(base - timedelta(minutes=1)).isoformat())
    future = Reminder(id=2, text="Later task", due_at=(base + timedelta(minutes=30)).isoformat())

    events = sched.poll(reminders=[due, future])
    assert len(events) == 1
    assert events[0].kind == "reminder"
    assert events[0].reminder_id == 1
