"""Injectable-clock scheduler for focus timer, coordinated health breaks, battery, reminders, todos, and app comments."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime

from tufan.monitors.system import BatteryStatus
from tufan.storage.database import AppSettings, Reminder, parse_ignored_apps


@dataclass(frozen=True)
class BehaviorEvent:
    """Event emitted by the scheduler toward the pet behavior controller."""

    kind: str       # focus_done, break_done, water, eye_break, posture_break, battery_low, battery_full, app_comment, reminder, todo_nudge, wake
    detail: str = ""
    reminder_id: int | None = None
    recurrence: str = "once"


class FeatureScheduler:
    """Drives periodic alerts, quiet mode, non-piling health breaks, sleep/wake recovery, and cooldowns."""

    SLEEP_GAP_SECONDS = 120.0            # Detect system sleep/hibernate if poll gap exceeds 2 min
    HEALTH_BREAK_MIN_GAP_SECONDS = 300.0 # At least 5 min between water / eye / posture alerts

    def __init__(
        self,
        settings: AppSettings,
        clock: Callable[[], float],
        now_fn: Callable[[], datetime] = datetime.now,
    ) -> None:
        self._settings = settings
        self._clock = clock
        self._now_fn = now_fn

        now = self._clock()
        self._last_poll = now
        self._last_water = now
        self._last_eye = now
        self._last_posture = now
        self._last_health_alert = now - self.HEALTH_BREAK_MIN_GAP_SECONDS
        self._last_todo_nudge = now
        self._last_app_comment = now - settings.app_comment_cooldown_minutes * 60.0
        self._last_seen_process: str | None = None

        self._low_battery_alerted = False
        self._full_battery_alerted = False

        # Focus timer state
        self.focus_phase: str | None = None  # None, "focus", or "break"
        self._focus_end: float = 0.0
        self.last_focus_minutes: int = settings.focus_minutes

    def update_settings(self, settings: AppSettings) -> None:
        self._settings = settings

    def notify_eye_break_sent(self) -> None:
        """Reset eye-break & health-alert gap so stare alerts never double with timed eye breaks."""
        now = self._clock()
        self._last_eye = now
        self._last_health_alert = now

    @property
    def is_quiet(self) -> bool:
        """True when focus quiet mode should suppress non-essential chatter."""
        return self.focus_phase == "focus" and self._settings.focus_quiet_mode

    def start_focus(self) -> None:
        self.focus_phase = "focus"
        self.last_focus_minutes = max(1, int(self._settings.focus_minutes))
        self._focus_end = self._clock() + self.last_focus_minutes * 60.0

    def stop_focus(self) -> None:
        self.focus_phase = None
        self._focus_end = 0.0

    def export_focus_state(self) -> tuple[str, str]:
        """Return (phase, end_iso) for persisting an active focus/break session."""
        if self.focus_phase is None:
            return "", ""
        from datetime import timedelta

        remaining = max(0.0, self._focus_end - self._clock())
        end_dt = self._now_fn() + timedelta(seconds=remaining)
        return self.focus_phase, end_dt.isoformat(timespec="seconds")

    def restore_focus_state(self, phase: str, end_iso: str) -> bool:
        """Restore a persisted active focus/break session if it still has time left."""
        clean_phase = phase.strip().lower()
        if clean_phase not in ("focus", "break") or not end_iso.strip():
            return False
        try:
            end_dt = datetime.fromisoformat(end_iso.strip())
        except ValueError:
            return False
        remaining = (end_dt - self._now_fn()).total_seconds()
        if remaining <= 0.0:
            self.focus_phase = None
            self._focus_end = 0.0
            return False
        self.focus_phase = clean_phase
        self._focus_end = self._clock() + remaining
        return True

    def remaining_focus_seconds(self) -> int:
        if self.focus_phase is None:
            return 0
        return max(0, int(round(self._focus_end - self._clock())))

    def poll(
        self,
        battery: BatteryStatus | None = None,
        active_process: str | None = None,
        reminders: list[Reminder] | None = None,
        open_todo_count: int = 0,
    ) -> list[BehaviorEvent]:
        """Evaluate all timers and system monitors, returning triggered events."""
        now = self._clock()
        gap = now - self._last_poll
        self._last_poll = now
        events: list[BehaviorEvent] = []

        # 0. Sleep / wake detection: avoid stale alert storms.
        woke_from_sleep = gap > self.SLEEP_GAP_SECONDS
        if woke_from_sleep:
            events.append(BehaviorEvent("wake"))
            self._last_water = now
            self._last_eye = now
            self._last_posture = now
            self._last_todo_nudge = now

        # 1. Focus / break timer
        if self.focus_phase is not None and now >= self._focus_end:
            if self.focus_phase == "focus":
                break_len = max(1, self._settings.break_minutes) * 60.0
                events.append(BehaviorEvent("focus_done", str(self.last_focus_minutes)))
                if woke_from_sleep and (now - self._focus_end) >= break_len:
                    self.focus_phase = None
                    self._focus_end = 0.0
                else:
                    self.focus_phase = "break"
                    self._focus_end = now + break_len
            else:
                events.append(BehaviorEvent("break_done"))
                self.focus_phase = None
                self._focus_end = 0.0

        # 2. Coordinated health breaks (water 60m, eye 20m, posture 45m)
        #    Wait during active focus and never pile up (at most one per poll + 5 min gap).
        focus_just_ended = any(e.kind == "focus_done" for e in events)
        if not woke_from_sleep and not focus_just_ended and self.focus_phase != "focus":
            if (now - self._last_health_alert) >= self.HEALTH_BREAK_MIN_GAP_SECONDS:
                candidates: list[tuple[str, float]] = []
                if self._settings.water_enabled:
                    water_iv = max(1, self._settings.water_interval_minutes) * 60.0
                    if now - self._last_water >= water_iv:
                        candidates.append(("water", (now - self._last_water) / water_iv))
                if self._settings.posture_break_enabled:
                    posture_iv = max(1, self._settings.posture_break_minutes) * 60.0
                    if now - self._last_posture >= posture_iv:
                        candidates.append(("posture_break", (now - self._last_posture) / posture_iv))
                if self._settings.eye_break_enabled:
                    eye_iv = max(1, self._settings.eye_break_minutes) * 60.0
                    if now - self._last_eye >= eye_iv:
                        candidates.append(("eye_break", (now - self._last_eye) / eye_iv))

                if candidates:
                    # Fire only the single most overdue break; push the others by 5 min so they don't pile up.
                    chosen = max(candidates, key=lambda c: c[1])[0]
                    self._last_health_alert = now
                    if chosen == "water":
                        self._last_water = now
                    elif chosen == "posture_break":
                        self._last_posture = now
                    elif chosen == "eye_break":
                        self._last_eye = now
                    events.append(BehaviorEvent(chosen))

        # 3. Battery alerts (safe when battery is None on desktop PCs)
        if battery is not None:
            if battery.percent <= self._settings.battery_low_percent and not battery.charging:
                if not self._low_battery_alerted:
                    self._low_battery_alerted = True
                    events.append(BehaviorEvent("battery_low", f"{int(battery.percent)}%"))
            elif battery.percent > self._settings.battery_low_percent + 5 or battery.charging:
                self._low_battery_alerted = False

            if battery.percent >= self._settings.battery_full_percent and battery.charging:
                if not self._full_battery_alerted:
                    self._full_battery_alerted = True
                    events.append(BehaviorEvent("battery_full", "100%"))
            elif not battery.charging or battery.percent < self._settings.battery_full_percent - 2:
                self._full_battery_alerted = False

        # 4. Active app comments (respects off switch, ignore list, cooldown, and focus quiet mode)
        if (
            self._settings.app_comments_enabled
            and not self.is_quiet
            and active_process
        ):
            clean_proc = active_process.strip().lower()
            ignored = parse_ignored_apps(self._settings.ignored_apps)
            cooldown = max(1, self._settings.app_comment_cooldown_minutes) * 60.0
            if (
                clean_proc
                and clean_proc not in ("tufan.exe", "tinytufan.exe")
                and clean_proc not in ignored
            ):
                if clean_proc != self._last_seen_process and (now - self._last_app_comment) >= cooldown:
                    self._last_seen_process = clean_proc
                    self._last_app_comment = now
                    events.append(BehaviorEvent("app_comment", active_process))

        # 5. Gentle to-do nudges (off switch, suppressed in quiet focus mode)
        if (
            self._settings.todo_nudges_enabled
            and not woke_from_sleep
            and not self.is_quiet
            and open_todo_count > 0
        ):
            nudge_iv = max(5, self._settings.todo_nudge_minutes) * 60.0
            if (now - self._last_todo_nudge) >= nudge_iv:
                self._last_todo_nudge = now
                events.append(BehaviorEvent("todo_nudge", str(open_todo_count)))

        # 6. Due SQLite reminders (one-time, daily, and weekly)
        if reminders:
            wall_now = self._now_fn()
            for reminder in reminders:
                if reminder.completed:
                    continue
                try:
                    due = datetime.fromisoformat(reminder.due_at)
                except ValueError:
                    continue
                if due <= wall_now:
                    events.append(
                        BehaviorEvent(
                            "reminder",
                            reminder.text,
                            reminder_id=reminder.id,
                            recurrence=reminder.recurrence,
                        )
                    )

        return events
