"""Transparent, frameless, always-on-top window displaying Tufan."""

from __future__ import annotations

import time
from collections.abc import Callable

from PySide6.QtCore import QPoint, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QAction, QGuiApplication, QPainter
from PySide6.QtWidgets import QMenu, QWidget

from tinytufan.pet.animation import CatAnimator
from tinytufan.pet.cat_painter import CANVAS_HEIGHT, CANVAS_WIDTH, CatPainter
from tinytufan.pet.moods import Mood
from tinytufan.pet.physics import PetPhysics, ScreenRect
from tinytufan.pet.states import PetState


def collect_screen_rects() -> list[ScreenRect]:
    """Read available logical geometries for all connected monitors."""
    rects: list[ScreenRect] = []
    for screen in QGuiApplication.screens():
        avail = screen.availableGeometry()
        rects.append(
            ScreenRect(
                left=float(avail.left()),
                top=float(avail.top()),
                right=float(avail.left() + avail.width()),
                bottom=float(avail.top() + avail.height()),
            )
        )
    return rects


class PetWindow(QWidget):
    """Transparent frameless window hosting Tufan, physics, drag, and animations."""

    quit_requested = Signal()

    FRAME_INTERVAL_MS = 16  # ~60 FPS

    def __init__(
        self,
        animator: CatAnimator | None = None,
        painter: CatPainter | None = None,
        physics: PetPhysics | None = None,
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

        screens = collect_screen_rects()
        self._physics = physics or PetPhysics(
            width=float(CANVAS_WIDTH),
            height=float(CANVAS_HEIGHT),
            screens=screens,
        )
        self._dragging = False
        self._drag_offset = QPoint(0, 0)

        self._timer = QTimer(self)
        self._timer.setTimerType(Qt.TimerType.PreciseTimer)
        self._timer.setInterval(self.FRAME_INTERVAL_MS)
        self._timer.timeout.connect(self._on_tick)

        self._connect_screen_signals()
        self.place_default()

    @property
    def animator(self) -> CatAnimator:
        return self._animator

    @property
    def physics(self) -> PetPhysics:
        return self._physics

    def _connect_screen_signals(self) -> None:
        app = QGuiApplication.instance()
        if isinstance(app, QGuiApplication):
            app.screenAdded.connect(self._on_screens_changed)
            app.screenRemoved.connect(self._on_screens_changed)
            for screen in app.screens():
                self._watch_screen(screen)

    def _watch_screen(self, screen) -> None:
        screen.availableGeometryChanged.connect(self._on_screens_changed)
        screen.logicalDotsPerInchChanged.connect(self._on_screens_changed)

    def _on_screens_changed(self, *args) -> None:
        app = QGuiApplication.instance()
        if isinstance(app, QGuiApplication) and args:
            # Watch newly added screen if signal passed one.
            candidate = args[0]
            if hasattr(candidate, "availableGeometryChanged"):
                self._watch_screen(candidate)
        rects = collect_screen_rects()
        if rects:
            self._physics.set_screens(rects)
            self.move(int(round(self._physics.x)), int(round(self._physics.y)))

    def start_animation(self) -> None:
        """Begin the animation & physics loop."""
        self._last_tick = self._clock()
        if not self._timer.isActive():
            self._timer.start()

    def stop_animation(self) -> None:
        """Stop the animation & physics loop."""
        self._timer.stop()

    def place_default(self) -> None:
        """Position Tufan near the bottom-right corner above the primary taskbar."""
        screen = QGuiApplication.primaryScreen()
        if screen is None:
            return
        avail = screen.availableGeometry()
        x = float(avail.left() + avail.width() - self.width() - 36)
        y = float(avail.top() + avail.height() - self.height() + PetPhysics.FOOT_PADDING)
        self._physics.x = x
        self._physics.y = y
        self._physics.ensure_on_screen()
        self.move(int(round(self._physics.x)), int(round(self._physics.y)))

    def bring_to_front(self) -> None:
        """Ensure Tufan is visible, on top, and clamped onto an active monitor."""
        self._physics.set_screens(collect_screen_rects())
        self.move(int(round(self._physics.x)), int(round(self._physics.y)))
        self.show()
        self.raise_()

    def _on_tick(self) -> None:
        now = self._clock()
        dt = now - self._last_tick
        self._last_tick = now

        snap = self._physics.step(dt)
        self._animator.state = snap.state
        self._animator.mood = snap.mood
        if snap.impact_strength > 0.05:
            self._animator.trigger_squash(snap.impact_strength)

        self._frame = self._animator.advance(dt, rotation_deg=snap.rotation_deg)
        target_pos = QPoint(int(round(snap.x)), int(round(snap.y)))
        if self.pos() != target_pos:
            self.move(target_pos)
        self.update()

    def mousePressEvent(self, event) -> None:  # noqa: N802 (Qt override)
        if event.button() == Qt.MouseButton.LeftButton:
            self._dragging = True
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            self._drag_offset = event.globalPosition().toPoint() - self.pos()
            self._physics.start_drag(self._clock())
            self._animator.state = PetState.DRAGGED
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
            self.unsetCursor()
            self._physics.end_drag()
            self._animator.state = self._physics.state
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event) -> None:  # noqa: N802 (Qt override)
        if event.button() == Qt.MouseButton.LeftButton:
            self._dragging = False
            self.unsetCursor()
            click_x = event.position().x()
            direction = -1.0 if click_x > self.width() * 0.5 else 1.0
            if self._physics.trigger_double_click_tumble(direction=direction):
                self._animator.state = self._physics.state
                self._animator.mood = self._physics.mood
            event.accept()
            return
        super().mouseDoubleClickEvent(event)

    def paintEvent(self, event) -> None:  # noqa: N802 (Qt override)
        painter = QPainter(self)
        self._painter.paint(painter, QRectF(self.rect()), self._frame, self._animator.mood)
        painter.end()

    def build_context_menu(self) -> QMenu:
        """Build Tufan's right-click context menu."""
        menu = QMenu(self)

        if self._physics.mood == Mood.UPSET:
            sorry_action = QAction("Say sorry", menu)
            sorry_action.triggered.connect(self._on_apologize)
            menu.addAction(sorry_action)
            menu.addSeparator()

        drop_action = QAction("Drop to taskbar", menu)
        drop_action.triggered.connect(self._physics.drop_to_taskbar)
        menu.addAction(drop_action)

        menu.addSeparator()

        quit_action = QAction("Quit TinyTufan", menu)
        quit_action.triggered.connect(self.quit_requested.emit)
        menu.addAction(quit_action)
        return menu

    def _on_apologize(self) -> None:
        self._physics.apologize()
        self._animator.mood = self._physics.mood
        self.update()

    def contextMenuEvent(self, event) -> None:  # noqa: N802 (Qt override)
        menu = self.build_context_menu()
        menu.exec(event.globalPos())

    def closeEvent(self, event) -> None:  # noqa: N802 (Qt override)
        self.stop_animation()
        super().closeEvent(event)
