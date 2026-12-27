"""Transparent, frameless, always-on-top window displaying Tufan."""

from __future__ import annotations

import time
from collections.abc import Callable

from PySide6.QtCore import QPoint, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QAction, QGuiApplication, QPainter
from PySide6.QtWidgets import QMenu, QWidget

from tinytufan.pet.animation import CatAnimator
from tinytufan.pet.cat_painter import CANVAS_HEIGHT, CANVAS_WIDTH, CatPainter


class PetWindow(QWidget):
    """Transparent frameless window hosting Tufan and driving smooth animation."""

    quit_requested = Signal()

    FRAME_INTERVAL_MS = 16  # ~60 FPS

    def __init__(
        self,
        animator: CatAnimator | None = None,
        painter: CatPainter | None = None,
        clock: Callable[[], float] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._animator = animator or CatAnimator()
        self._painter = painter or CatPainter()
        self._clock = clock or time.monotonic
        self._last_tick = self._clock()
        self._frame = self._animator.current_frame()

        self.setWindowTitle("TinyTufan")
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
        self.setFixedSize(CANVAS_WIDTH, CANVAS_HEIGHT)

        self._timer = QTimer(self)
        self._timer.setTimerType(Qt.TimerType.PreciseTimer)
        self._timer.setInterval(self.FRAME_INTERVAL_MS)
        self._timer.timeout.connect(self._on_tick)

        self.place_default()

    @property
    def animator(self) -> CatAnimator:
        return self._animator

    def start_animation(self) -> None:
        """Begin the animation loop."""
        self._last_tick = self._clock()
        if not self._timer.isActive():
            self._timer.start()

    def stop_animation(self) -> None:
        """Stop the animation loop."""
        self._timer.stop()

    def place_default(self) -> None:
        """Position Tufan near the bottom-right corner above the taskbar."""
        screen = QGuiApplication.primaryScreen()
        if screen is None:
            return
        avail = screen.availableGeometry()
        x = avail.right() - self.width() - 36
        y = avail.bottom() - self.height() - 12
        self.move(QPoint(max(avail.left(), x), max(avail.top(), y)))

    def bring_to_front(self) -> None:
        """Ensure Tufan is visible, on top, and on an active screen."""
        screen = QGuiApplication.primaryScreen()
        if screen is not None:
            avail = screen.availableGeometry()
            if not avail.intersects(self.frameGeometry()):
                self.place_default()
        self.show()
        self.raise_()

    def _on_tick(self) -> None:
        now = self._clock()
        dt = now - self._last_tick
        self._last_tick = now
        self._frame = self._animator.advance(dt)
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802 (Qt override)
        painter = QPainter(self)
        self._painter.paint(painter, QRectF(self.rect()), self._frame, self._animator.mood)
        painter.end()

    def contextMenuEvent(self, event) -> None:  # noqa: N802 (Qt override)
        menu = QMenu(self)
        quit_action = QAction("Quit TinyTufan", menu)
        quit_action.triggered.connect(self.quit_requested.emit)
        menu.addAction(quit_action)
        menu.exec(event.globalPos())

    def closeEvent(self, event) -> None:  # noqa: N802 (Qt override)
        self.stop_animation()
        super().closeEvent(event)
