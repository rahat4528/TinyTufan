"""Injectable-clock scheduler for focus timer, water, battery, reminders, app comments & sleep/wake."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime

from tinytufan.monitors.system import BatteryStatus
from tinytufan.storage.database import AppSettings, Reminder


@dataclass(frozen=True)
class BehaviorEvent:
    """Event emitted by the scheduler toward the pet behavior controller."""

    kind: str       # "focus_done", "break_done", "water", "battery_low", "battery_full", "app_comment", "reminder", "wake"
    detail: str = ""
    reminder_id: int | None = None
    recurrence: str = "once"


class FeatureScheduler:
    """Drives periodic alerts, quiet mode, sleep/wake recovery, and cooldowns."""

    SLEEP_GAP_SECONDS = 120.0  # Detect system sleep/hibernate if poll gap exceeds 2 min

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
        self._last_app_comment = now - settings.app_comment_cooldown_minutes * 60.0
        self._last_seen_process: str | None = None

        self._low_battery_alerted = False
        self._full_battery_alerted = False

        # Focus timer state
        self.focus_phase: str | None = None  # None, "focus", or "break"
        self._focus_end: float = 0.0

    def update_settings(self, settings: AppSettings) -> None:
        self._settings = settings

    @property
    def is_quiet(self) -> bool:
        """True when focus quiet mode should suppress non-essential chatter."""
        return self.focus_phase == "focus" and self._settings.focus_quiet_mode

    def start_focus(self) -> None:
        self.focus_phase = "focus"
        self._focus_end = self._clock() + self._settings.focus_minutes * 60.0

    def stop_focus(self) -> None:
        self.focus_phase = None
        self._focus_end = 0.0

    def remaining_focus_seconds(self) -> int:
        if self.focus_phase is None:
            return 0
        return max(0, int(round(self._focus_end - self._clock())))

    def poll(
        self,
        battery: BatteryStatus | None = None,
        active_process: str | None = None,
        reminders: list[Reminder] | None = None,
    ) -> list[BehaviorEvent]:
        """Evaluate all timers and system monitors, returning triggered events."""
        now = self._clock()
        gap = now - self._last_poll
        self._last_poll = now
        events: list[BehaviorEvent] = []

        # 0. Sleep / wake detection: emit single wake event and avoid stale alert storms.
        woke_from_sleep = gap > self.SLEEP_GAP_SECONDS
        if woke_from_sleep:
            events.append(BehaviorEvent("wake"))
            # Reset water interval cleanly on wake so we don't fire back-to-back.
            self._last_water = now

        # 1. Focus / break timer
        if self.focus_phase is not None and now >= self._focus_end:
            if self.focus_phase == "focus":
                break_len = max(1, self._settings.break_minutes) * 60.0
                events.append(BehaviorEvent("focus_done"))
                if woke_from_sleep and (now - self._focus_end) >= break_len:
                    # Slept past both focus and break; finish cleanly instead of starting a stale break.
                    self.focus_phase = None
                    self._focus_end = 0.0
                else:
                    self.focus_phase = "break"
                    self._focus_end = now + break_len
            else:
                events.append(BehaviorEvent("break_done"))
                self.focus_phase = None
                self._focus_end = 0.0

        # 2. Water reminder
        water_interval = max(1, self._settings.water_interval_minutes) * 60.0
        if not woke_from_sleep and (now - self._last_water >= water_interval):
            self._last_water = now
            events.append(BehaviorEvent("water"))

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

        # 4. Active app comments (respects off switch, cooldown, and focus quiet mode)
        if (
            self._settings.app_comments_enabled
            and not self.is_quiet
            and active_process
        ):
            clean_proc = active_process.strip().lower()
            cooldown = max(1, self._settings.app_comment_cooldown_minutes) * 60.0
            if clean_proc and clean_proc != "tinytufan.exe":
                if clean_proc != self._last_seen_process and (now - self._last_app_comment) >= cooldown:
                    self._last_seen_process = clean_proc
                    self._last_app_comment = now
                    events.append(BehaviorEvent("app_comment", active_process))

        # 5. Due SQLite reminders (one-time and daily)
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
