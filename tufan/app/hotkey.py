"""Windows RegisterHotKey wrapper (no keyboard hook, safe unregister)."""

from __future__ import annotations

import ctypes
import ctypes.wintypes
import sys

from PySide6.QtCore import QAbstractNativeEventFilter, QObject, Signal

WM_HOTKEY = 0x0312
MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
MOD_SHIFT = 0x0004
MOD_WIN = 0x0008
MOD_NOREPEAT = 0x4000

_MOD_MAP = {
    "alt": MOD_ALT,
    "ctrl": MOD_CONTROL,
    "control": MOD_CONTROL,
    "shift": MOD_SHIFT,
    "win": MOD_WIN,
    "super": MOD_WIN,
}


def parse_hotkey(spec: str) -> tuple[int, int] | None:
    """Parse strings like 'Ctrl+Alt+T' into (modifiers, vk_code), or None if invalid."""
    parts = [p.strip() for p in spec.replace(" ", "").split("+") if p.strip()]
    if len(parts) < 2:
        return None
    mods = 0
    key_token = parts[-1].upper()
    for mod_tok in parts[:-1]:
        flag = _MOD_MAP.get(mod_tok.lower())
        if flag is None:
            return None
        mods |= flag
    if mods == 0:
        return None

    if len(key_token) == 1 and ("A" <= key_token <= "Z" or "0" <= key_token <= "9"):
        vk = ord(key_token)
    elif key_token.startswith("F") and key_token[1:].isdigit():
        num = int(key_token[1:])
        if not (1 <= num <= 12):
            return None
        vk = 0x70 + (num - 1)
    else:
        return None
    return mods, vk


class GlobalHotkeyManager(QAbstractNativeEventFilter):
    """Registers global shortcuts via RegisterHotKey (never installs a hook)."""

    HOTKEY_ID = 0x4F21
    REELS_HOTKEY_ID = 0x4F22

    def __init__(self, on_triggered, parent: QObject | None = None) -> None:
        super().__init__()
        self._on_triggered = on_triggered
        self._registered = False
        self._current_spec = ""
        self._secondary: dict[int, tuple[str, object]] = {}

    @property
    def is_registered(self) -> bool:
        return self._registered

    @property
    def current_spec(self) -> str:
        return self._current_spec

    def _register_id(self, hotkey_id: int, spec: str) -> tuple[bool, str]:
        clean = spec.strip()
        if not clean:
            return False, "Shortcut disabled."
        parsed = parse_hotkey(clean)
        if parsed is None:
            return False, f"Invalid shortcut '{clean}'. Try e.g. Ctrl+Alt+T."
        if sys.platform != "win32":
            return False, "Global shortcuts are only available on Windows."
        mods, vk = parsed
        ok = bool(
            ctypes.windll.user32.RegisterHotKey(
                None,
                hotkey_id,
                mods | MOD_NOREPEAT,
                vk,
            )
        )
        if not ok:
            return False, f"Shortcut '{clean}' is already in use by another app."
        return True, f"Registered {clean}"

    def _unregister_id(self, hotkey_id: int) -> None:
        if sys.platform == "win32":
            try:
                ctypes.windll.user32.UnregisterHotKey(None, hotkey_id)
            except Exception:
                pass

    def register(self, spec: str) -> tuple[bool, str]:
        """Unregister the main hotkey and register ``spec`` via Windows RegisterHotKey."""
        if self._registered:
            self._unregister_id(self.HOTKEY_ID)
        self._registered = False
        self._current_spec = ""
        ok, msg = self._register_id(self.HOTKEY_ID, spec)
        if ok:
            self._registered = True
            self._current_spec = spec.strip()
        return ok, msg

    def register_secondary(self, spec: str, callback, hotkey_id: int = REELS_HOTKEY_ID) -> tuple[bool, str]:
        """Register an optional secondary global shortcut (e.g. +1 Instagram Reel)."""
        self.unregister_secondary(hotkey_id)
        ok, msg = self._register_id(hotkey_id, spec)
        if ok:
            self._secondary[hotkey_id] = (spec.strip(), callback)
        return ok, msg

    def unregister_primary(self) -> None:
        """Unregister only the main show/hide shortcut, leaving secondary shortcuts intact."""
        if self._registered:
            self._unregister_id(self.HOTKEY_ID)
        self._registered = False
        self._current_spec = ""

    def unregister_secondary(self, hotkey_id: int = REELS_HOTKEY_ID) -> None:
        if hotkey_id in self._secondary:
            self._unregister_id(hotkey_id)
            self._secondary.pop(hotkey_id, None)

    def unregister(self) -> None:
        if self._registered:
            self._unregister_id(self.HOTKEY_ID)
        self._registered = False
        self._current_spec = ""
        for hid in list(self._secondary.keys()):
            self.unregister_secondary(hid)

    def nativeEventFilter(self, event_type, message):  # noqa: N802 (Qt override)
        if sys.platform == "win32" and event_type in (b"windows_generic_MSG", b"windows_dispatcher_MSG"):
            try:
                msg = ctypes.wintypes.MSG.from_address(int(message))
                if msg.message == WM_HOTKEY:
                    wid = int(msg.wParam)
                    if wid == self.HOTKEY_ID:
                        self._on_triggered()
                        return True, 0
                    entry = self._secondary.get(wid)
                    if entry is not None:
                        cb = entry[1]
                        if callable(cb):
                            cb()
                        return True, 0
            except Exception:
                pass
        return False, 0
