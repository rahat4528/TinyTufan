"""System monitors reading only battery status and the active app's process name."""

from __future__ import annotations

import sys
from dataclasses import dataclass

import psutil


@dataclass(frozen=True)
class BatteryStatus:
    percent: float
    charging: bool


def read_battery_status() -> BatteryStatus | None:
    """Return current battery level and charging flag, or None on desktops."""
    battery = psutil.sensors_battery()
    if battery is None:
        return None
    return BatteryStatus(percent=float(battery.percent), charging=bool(battery.power_plugged))


def read_active_process_name() -> str | None:
    """Return only the active foreground window's executable name (no title/file info)."""
    if sys.platform != "win32":
        return None
    try:
        import win32gui
        import win32process

        hwnd = win32gui.GetForegroundWindow()
        if not hwnd:
            return None
        _, pid = win32process.GetWindowThreadProcessId(hwnd)
        if not pid:
            return None
        return psutil.Process(pid).name()
    except (ImportError, psutil.Error, OSError):
        return None
