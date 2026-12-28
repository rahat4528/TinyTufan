"""Optional miniature companion pet friend (toggleable, off by default)."""

from __future__ import annotations

import time
from collections.abc import Callable

from PySide6.QtCore import QPoint, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QAction, QPainter
from PySide6.QtWidgets import QMenu, QWidget

from tinytufan.pet.animation import CatAnimator
from tinytufan.pet.cat_painter import CANVAS_HEIGHT, CANVAS_WIDTH, CatPainter
from tinytufan.pet.moods import Mood
from tinytufan.pet.physics import PetPhysics
from tinytufan.pet.states import PetState
from tinytufan.ui.pet_window import collect_screen_rects


def pick_companion_skin(primary_skin: str) -> str:
    """Pick a distinct companion skin palette so both cats read clearly."""
    p = primary_skin.strip().lower()
    if p == "cloud":
        return "ginger"
    if p == "midnight":
        return "cloud"
    return "cloud"


class FriendPetWindow(QWidget):
    """A tiny draggable companion cat that gently strolls near Tufan."""

    hide_requested = Signal()

    FRAME_INTERVAL_MS = 24  # ~40 FPS (lightweight secondary animation)
    STROLL_SPEED = 24.0     # logical px / s

    def __init__(
        self,
        primary_skin: str = "ginger",
        primary_scale: int = 100,
        clock: Callable[[], float] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._animator = CatAnimator(mood=Mood.HAPPY)
        self._painter = CatPainter()
        self._clock = clock or time.monotonic
        self._last_tick = self._clock()
        self._frame = self._animator.current_frame()
        self._skin = pick_companion_skin(primary_skin)
        self._stroll_dir = -1.0
        self._dragging = False
        self._drag_offset = QPoint(0, 0)
        self._click_through = False

        self.setWindowTitle("TinyTufan Friend")
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)

        self._physics = PetPhysics(
            width=float(CANVAS_WIDTH),
            height=float(CANVAS_HEIGHT),
            screens=collect_screen_rects(),
        )
        self.set_primary_scale(primary_scale)

        self._timer = QTimer(self)
        self._timer.setInterval(self.FRAME_INTERVAL_MS)
        self._timer.timeout.connect(self._on_tick)

    @property
    def skin(self) -> str:
        return self._skin

    def set_primary_skin(self, primary_skin: str) -> None:
        self._skin = pick_companion_skin(primary_skin)
        self.update()

    def set_primary_scale(self, primary_scale: int) -> None:
        clamped = max(55, int(round(primary_scale * 0.72)))
        factor = clamped / 100.0
        w = int(round(CANVAS_WIDTH * factor))
        h = int(round(CANVAS_HEIGHT * factor))
        self.setFixedSize(w, h)
        self._physics.set_size(float(w), float(h), PetPhysics.FOOT_PADDING * factor)
        self.move(int(round(self._physics.x)), int(round(self._physics.y)))
        self.update()

    def set_click_through(self, enabled: bool) -> None:
        self._click_through = bool(enabled)
        was_visible = self.isVisible()
        flags = (
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        if self._click_through:
            flags |= Qt.WindowType.WindowTransparentForInput
        self.setWindowFlags(flags)
        if was_visible:
            self.show()

    def place_beside(self, x: float, y: float, primary_w: float, primary_h: float) -> None:
        self._physics.set_screens(collect_screen_rects())
        self._physics.x = x - self.width() - 10.0
        self._physics.y = y + primary_h - self.height()
        self._physics.ensure_on_screen()
        self.move(int(round(self._physics.x)), int(round(self._physics.y)))

    def start(self) -> None:
        self._last_tick = self._clock()
        self.show()
        if not self._timer.isActive():
            self._timer.start()

    def stop(self) -> None:
        self._timer.stop()
        self.hide()

    def _on_tick(self) -> None:
        now = self._clock()
        dt = max(0.0, min(0.1, now - self._last_tick))
        self._last_tick = now

        snap = self._physics.step(dt)
        if not self._dragging and snap.state == PetState.PERCHED:
            screens = self._physics.screens
            if screens:
                scr = screens[0]
                next_x = self._physics.x + self._stroll_dir * self.STROLL_SPEED * dt
                min_x = scr.left + 12.0
                max_x = max(min_x, scr.right - self.width() - 12.0)
                if next_x <= min_x:
                    next_x = min_x
                    self._stroll_dir = 1.0
                elif next_x >= max_x:
                    next_x = max_x
                    self._stroll_dir = -1.0
                self._physics.x = next_x
        self._animator.state = snap.state
        self._frame = self._animator.advance(dt, rotation_deg=snap.rotation_deg)
        target = QPoint(int(round(self._physics.x)), int(round(self._physics.y)))
        if self.pos() != target:
            self.move(target)
        self.update()

    def mousePressEvent(self, event) -> None:  # noqa: N802 (Qt override)
        if event.button() == Qt.MouseButton.LeftButton:
            self._dragging = True
            self._drag_offset = event.globalPosition().toPoint() - self.pos()
            self._physics.start_drag(self._clock())
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:  # noqa: N802 (Qt override)
        if self._dragging and (event.buttons() & Qt.MouseButton.LeftButton):
            target = event.globalPosition().toPoint() - self._drag_offset
            self._physics.move_drag(float(target.x()), float(target.y()), self._clock())
            self.move(int(round(self._physics.x)), int(round(self._physics.y)))
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802 (Qt override)
        if event.button() == Qt.MouseButton.LeftButton and self._dragging:
            self._dragging = False
            self._physics.end_drag()
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def paintEvent(self, event) -> None:  # noqa: N802 (Qt override)
        painter = QPainter(self)
        self._painter.paint(
            painter,
            QRectF(self.rect()),
            self._frame,
            Mood.HAPPY,
            skin_id=self._skin,
        )
        painter.end()

    def build_context_menu(self) -> QMenu:
        menu = QMenu(self)
        hide_act = QAction("Hide friend", menu)
        hide_act.triggered.connect(self.hide_requested.emit)
        menu.addAction(hide_act)
        return menu

    def contextMenuEvent(self, event) -> None:  # noqa: N802 (Qt override)
        self.build_context_menu().exec(event.globalPos())

    def closeEvent(self, event) -> None:  # noqa: N802 (Qt override)
        self._timer.stop()
        super().closeEvent(event)
