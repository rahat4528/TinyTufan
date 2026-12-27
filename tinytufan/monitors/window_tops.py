"""Geometry-only window-top monitor and walker (never reads window titles or screenshots)."""

from __future__ import annotations

import sys
from dataclasses import dataclass

from tinytufan.pet.physics import ScreenRect


@dataclass(frozen=True)
class WindowTop:
    """Visible top-level window rectangle (geometry only; no title or content)."""

    hwnd: int
    left: float
    top: float
    right: float
    bottom: float

    @property
    def width(self) -> float:
        return max(0.0, self.right - self.left)


def list_visible_window_tops(
    ignore_hwnd: int = 0,
    min_width: float = 240.0,
) -> list[WindowTop]:
    """Enumerate visible non-minimized top-level window rects without reading titles."""
    if sys.platform != "win32":
        return []
    try:
        import win32gui
    except ImportError:
        return []

    results: list[WindowTop] = []

    def _callback(hwnd: int, _extra: object) -> bool:
        if hwnd == ignore_hwnd:
            return True
        if not win32gui.IsWindowVisible(hwnd) or win32gui.IsIconic(hwnd):
            return True
        left, top, right, bottom = win32gui.GetWindowRect(hwnd)
        # Skip zero-size helper windows or windows anchored completely above the screen
        if (right - left) >= min_width and (bottom - top) >= 120 and top >= 40:
            results.append(WindowTop(hwnd=hwnd, left=float(left), top=float(top), right=float(right), bottom=float(bottom)))
        return True

    try:
        win32gui.EnumWindows(_callback, None)
    except Exception:
        return []
    return results


@dataclass(frozen=True)
class WalkStep:
    """Result of advancing the window-top walker by one tick."""

    x: float
    y: float
    active: bool
    event: str = ""  # "", "lost_window"


class WindowWalker:
    """Walks Tufan gently along a top-level window ledge and detects moves/closes."""

    WALK_SPEED = 42.0  # logical px / s

    def __init__(self) -> None:
        self._target_hwnd: int | None = None
        self._direction = 1.0

    @property
    def target_hwnd(self) -> int | None:
        return self._target_hwnd

    def detach(self) -> None:
        self._target_hwnd = None

    def find_ledge(
        self,
        pet_x: float,
        pet_y: float,
        pet_w: float,
        pet_h: float,
        foot_padding: float,
        windows: list[WindowTop],
        screen: ScreenRect,
    ) -> WindowTop | None:
        """Pick the closest visible window whose top edge fits under Tufan's paws."""
        foot_y = pet_y + pet_h - foot_padding
        center_x = pet_x + pet_w * 0.5
        best: WindowTop | None = None
        best_dist = 90.0
        for win in windows:
            if win.top < screen.top + 36.0 or win.top > screen.bottom - 40.0:
                continue
            if win.left <= center_x <= win.right:
                dist = abs(win.top - foot_y)
                if dist < best_dist:
                    best_dist = dist
                    best = win
        return best

    def step(
        self,
        dt: float,
        pet_x: float,
        pet_y: float,
        pet_w: float,
        pet_h: float,
        foot_padding: float,
        windows: list[WindowTop],
        screen: ScreenRect,
    ) -> WalkStep:
        """Advance window-top walking; emit 'lost_window' if the ledge closed or moved."""
        by_hwnd = {w.hwnd: w for w in windows}
        if self._target_hwnd is None:
            ledge = self.find_ledge(pet_x, pet_y, pet_w, pet_h, foot_padding, windows, screen)
            if ledge is None:
                return WalkStep(pet_x, pet_y, active=False)
            self._target_hwnd = ledge.hwnd

        ledge = by_hwnd.get(self._target_hwnd)
        if ledge is None:
            self._target_hwnd = None
            return WalkStep(pet_x, pet_y, active=False, event="lost_window")

        # Keep Tufan's paws snapped onto the ledge; fall if it jumped vertically too far.
        target_y = ledge.top - pet_h + foot_padding
        if abs(target_y - pet_y) > 95.0:
            self._target_hwnd = None
            return WalkStep(pet_x, pet_y, active=False, event="lost_window")

        min_x = max(screen.left, ledge.left)
        max_x = min(screen.right - pet_w, ledge.right - pet_w)
        if max_x <= min_x:
            return WalkStep(min_x, max(screen.top, target_y), active=True)

        next_x = pet_x + self._direction * self.WALK_SPEED * max(0.0, min(0.1, dt))
        if next_x <= min_x:
            next_x = min_x
            self._direction = 1.0
        elif next_x >= max_x:
            next_x = max_x
            self._direction = -1.0

        return WalkStep(next_x, max(screen.top, target_y), active=True)
