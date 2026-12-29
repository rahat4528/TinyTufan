"""Windows startup registry helper (off by default)."""

from __future__ import annotations

import sys
from pathlib import Path

RUN_KEY_PATH = r"Software\Microsoft\Windows\CurrentVersion\Run"
APP_VALUE_NAME = "Tufan"
LEGACY_VALUE_NAME = "TinyTufan"


def build_startup_command() -> str:
    """Return the command line to launch Tufan silently on login."""
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}"'
    python_dir = Path(sys.executable).parent
    pythonw = python_dir / "pythonw.exe"
    exe = str(pythonw if pythonw.exists() else Path(sys.executable))
    script = str((Path(__file__).resolve().parents[2] / "main.py"))
    return f'"{exe}" "{script}"'


def migrate_legacy_autostart() -> bool:
    """If the legacy 'TinyTufan' Run value exists, migrate it to 'Tufan'."""
    if sys.platform != "win32":
        return False
    try:
        import winreg

        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            RUN_KEY_PATH,
            0,
            winreg.KEY_READ | winreg.KEY_SET_VALUE,
        ) as key:
            try:
                winreg.QueryValueEx(key, LEGACY_VALUE_NAME)
            except FileNotFoundError:
                return False
            winreg.SetValueEx(
                key, APP_VALUE_NAME, 0, winreg.REG_SZ, build_startup_command()
            )
            winreg.DeleteValue(key, LEGACY_VALUE_NAME)
            return True
    except OSError:
        return False


def set_start_with_windows(enabled: bool) -> bool:
    """Enable or disable Tufan in HKCU\\...\\Run (cleaning up legacy name too)."""
    if sys.platform != "win32":
        return False
    try:
        import winreg

        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER, RUN_KEY_PATH, 0, winreg.KEY_SET_VALUE
        ) as key:
            if enabled:
                winreg.SetValueEx(
                    key, APP_VALUE_NAME, 0, winreg.REG_SZ, build_startup_command()
                )
                try:
                    winreg.DeleteValue(key, LEGACY_VALUE_NAME)
                except FileNotFoundError:
                    pass
            else:
                for val_name in (APP_VALUE_NAME, LEGACY_VALUE_NAME):
                    try:
                        winreg.DeleteValue(key, val_name)
                    except FileNotFoundError:
                        pass
        return True
    except OSError:
        return False
