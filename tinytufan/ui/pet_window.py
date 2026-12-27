"""Transparent, frameless, always-on-top window displaying Tufan."""

from __future__ import annotations

import time
from collections.abc import Callable

from PySide6.QtCore import QPoint, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QAction, QGuiApplication, QPainter
from PySide6.QtWidgets import QMenu, QWidget

from tinytufan.pet.animation import CatAnimator
from tinytufan.pet.cat_painter import CANVAS_HEIGHT, CANVAS_WIDTH, CatPainter
from tinytufan.pet.moods import ALL_MOODS, Mood, MoodEngine
from tinytufan.pet.physics import PetPhysics, ScreenRect
from tinytufan.pet.skins import SKINS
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
    tumble_upset_triggered = Signal()
    apologized = Signal()
    apology_dialog_requested = Signal()
    reminders_requested = Signal()
    settings_requested = Signal()
    focus_toggle_requested = Signal()
    language_selected = Signal(str)
    mute_toggled = Signal(bool)
    click_through_toggled = Signal(bool)
    window_walking_toggled = Signal(bool)
    skin_selected = Signal(str)
    feed_requested = Signal()
    pet_requested = Signal()
    todo_requested = Signal()
    stats_requested = Signal()
    hide_requested = Signal()
    game_requested = Signal(str)
    mood_selected = Signal(object)
    pet_clicked = Signal()

    FRAME_INTERVAL_MS = 16  # ~60 FPS

    def __init__(
        self,
        animator: CatAnimator | None = None,
        painter: CatPainter | None = None,
        physics: PetPhysics | None = None,
        mood_engine: MoodEngine | None = None,
        clock: Callable[[], float] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._animator = animator or CatAnimator()
        self._painter = painter or CatPainter()
        self._clock = clock or time.monotonic
        self._mood_engine = mood_engine or MoodEngine(clock=self._clock)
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
        if self._mood_engine.is_upset:
            self._physics.mood = Mood.UPSET
            self._animator.mood = Mood.UPSET
        self._dragging = False
        self._drag_moved = False
        self._state_before_press = PetState.PERCHED
        self._drag_offset = QPoint(0, 0)
        self._focus_active = False
        self._language = "both"
        self._muted = False
        self._scale_percent = 100
        self._click_through = False
        self._window_walking = False
        self._catch_active = False
        self._skin = "ginger"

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

    @property
    def mood_engine(self) -> MoodEngine:
        return self._mood_engine

    def set_focus_active(self, active: bool) -> None:
        self._focus_active = active
        self._mood_engine.set_focus_active(active)

    def set_language(self, language: str) -> None:
        self._language = language

    @property
    def scale_percent(self) -> int:
        return self._scale_percent

    def set_scale_percent(self, percent: int) -> None:
        """Scale Tufan smoothly between 60% and 180% with proportional paw ledge."""
        clamped = max(60, min(180, int(percent)))
        self._scale_percent = clamped
        factor = clamped / 100.0
        new_w = int(round(CANVAS_WIDTH * factor))
        new_h = int(round(CANVAS_HEIGHT * factor))
        self.setFixedSize(new_w, new_h)
        self._physics.set_size(float(new_w), float(new_h), PetPhysics.FOOT_PADDING * factor)
        self.move(int(round(self._physics.x)), int(round(self._physics.y)))
        self.update()

    def set_click_through(self, enabled: bool) -> None:
        """Enable or disable click-through input transparency (reversible from tray)."""
        enabled = bool(enabled)
        self._click_through = enabled
        was_visible = self.isVisible()
        flags = (
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        if enabled:
            flags |= Qt.WindowType.WindowTransparentForInput
        self.setWindowFlags(flags)
        if was_visible:
            self.show()

    def set_window_walking(self, enabled: bool) -> None:
        self._window_walking = bool(enabled)

    def set_catch_active(self, active: bool) -> None:
        """While Catch Me is active, double-clicks count as catches instead of tumbling."""
        self._catch_active = bool(active)

    def set_skin(self, skin_id: str) -> None:
        self._skin = skin_id
        self.update()

    def set_muted(self, muted: bool) -> None:
        self._muted = bool(muted)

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
        if args:
            candidate = args[0]
            if hasattr(candidate, "availableGeometryChanged"):
                self._watch_screen(candidate)
        rects = collect_screen_rects()
        if rects:
            self._physics.set_screens(rects)
            self.move(int(round(self._physics.x)), int(round(self._physics.y)))

    def start_animation(self) -> None:
        self._last_tick = self._clock()
        if not self._timer.isActive():
            self._timer.start()

    def stop_animation(self) -> None:
        self._timer.stop()

    def place_default(self) -> None:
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

    def hop_to(self, x: float, y: float) -> None:
        """Move Tufan smoothly to a safe clamped spot (used by Catch Me)."""
        self._physics.x = x
        self._physics.y = y
        self._physics.state = PetState.PERCHED
        self._physics.ensure_on_screen()
        self._animator.trigger_squash(0.55)
        self.move(int(round(self._physics.x)), int(round(self._physics.y)))

    def bring_to_front(self) -> None:
        self._physics.set_screens(collect_screen_rects())
        self.move(int(round(self._physics.x)), int(round(self._physics.y)))
        self.show()
        self.raise_()

    def accept_apology(self) -> None:
        if self._physics.apologize() or self._mood_engine.is_upset:
            self._mood_engine.apologize()
            self._physics.mood = self._mood_engine.current_mood(self._physics.state)
            self._animator.mood = self._physics.mood
            self.apologized.emit()
            self.update()

    def _on_tick(self) -> None:
        now = self._clock()
        dt = now - self._last_tick
        self._last_tick = now

        snap = self._physics.step(dt)
        active_mood = self._mood_engine.current_mood(snap.state)
        self._physics.mood = active_mood
        self._animator.state = snap.state
        self._animator.mood = active_mood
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
            self._drag_moved = False
            self._state_before_press = self._physics.state
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            self._drag_offset = event.globalPosition().toPoint() - self.pos()
            self._physics.start_drag(self._clock())
            self._animator.state = PetState.DRAGGED
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:  # noqa: N802 (Qt override)
        if self._dragging and (event.buttons() & Qt.MouseButton.LeftButton):
            self._drag_moved = True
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
            if not self._drag_moved:
                self.pet_clicked.emit()
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event) -> None:  # noqa: N802 (Qt override)
        if event.button() == Qt.MouseButton.LeftButton:
            was_dragging = self._dragging
            self._dragging = False
            self.unsetCursor()
            # During Catch Me, rapid double-clicking counts as a catch, never a tumble!
            if self._catch_active:
                self._physics.state = self._state_before_press
                self._animator.state = self._state_before_press
                self.pet_clicked.emit()
                event.accept()
                return
            direction = -1.0 if event.position().x() > self.width() * 0.5 else 1.0
            # In Qt, mousePressEvent fires right before mouseDoubleClickEvent and sets DRAGGED.
            can_tumble = self._state_before_press == PetState.PERCHED
            if can_tumble and self._physics.trigger_double_click_tumble(
                direction=direction, allow_from_drag=True
            ):
                self._mood_engine.trigger_upset()
                self._animator.state = self._physics.state
                self._animator.mood = Mood.UPSET
                self.tumble_upset_triggered.emit()
            elif was_dragging:
                # Never leave Tufan stuck in DRAGGED if double-click wasn't allowed.
                self._physics.state = self._state_before_press
                self._animator.state = self._state_before_press
            event.accept()
            return
        super().mouseDoubleClickEvent(event)

    def paintEvent(self, event) -> None:  # noqa: N802 (Qt override)
        painter = QPainter(self)
        self._painter.paint(
            painter, QRectF(self.rect()), self._frame, self._animator.mood, skin_id=self._skin
        )
        painter.end()

    def build_context_menu(self) -> QMenu:
        menu = QMenu(self)

        if self._physics.mood == Mood.UPSET:
            sorry_action = QAction("Say sorry", menu)
            sorry_action.triggered.connect(self.accept_apology)
            menu.addAction(sorry_action)

            type_sorry = QAction("Type apology...", menu)
            type_sorry.triggered.connect(self.apology_dialog_requested.emit)
            menu.addAction(type_sorry)
            menu.addSeparator()

        games_menu = menu.addMenu("Games")
        for key, label in (
            ("rps", "Rock Paper Scissors"),
            ("guess", "Guess My Number"),
            ("catch", "Catch Me!"),
        ):
            act = QAction(label, games_menu)
            act.triggered.connect(lambda _=False, k=key: self.game_requested.emit(k))
            games_menu.addAction(act)

        feed_action = QAction("Feed treat", menu)
        feed_action.triggered.connect(self.feed_requested.emit)
        menu.addAction(feed_action)

        pet_action = QAction("Pet Tufan", menu)
        pet_action.triggered.connect(self.pet_requested.emit)
        menu.addAction(pet_action)

        skins_menu = menu.addMenu("Skins")
        for skin_id, skin in SKINS.items():
            act = QAction(skin.name, skins_menu)
            act.setCheckable(True)
            act.setChecked(self._skin == skin_id)
            act.triggered.connect(lambda _=False, s=skin_id: self.skin_selected.emit(s))
            skins_menu.addAction(act)

        moods_menu = menu.addMenu("Moods")
        for mood in ALL_MOODS:
            act = QAction(mood.value.capitalize(), moods_menu)
            act.triggered.connect(lambda _=False, m=mood: self.mood_selected.emit(m))
            moods_menu.addAction(act)

        reminders_action = QAction("Reminders", menu)
        reminders_action.triggered.connect(self.reminders_requested.emit)
        menu.addAction(reminders_action)

        todo_action = QAction("To-Do List", menu)
        todo_action.triggered.connect(self.todo_requested.emit)
        menu.addAction(todo_action)

        stats_action = QAction("Focus Statistics", menu)
        stats_action.triggered.connect(self.stats_requested.emit)
        menu.addAction(stats_action)

        focus_label = "Stop Focus Timer" if self._focus_active else "Start Focus Timer"
        focus_action = QAction(focus_label, menu)
        focus_action.triggered.connect(self.focus_toggle_requested.emit)
        menu.addAction(focus_action)

        settings_action = QAction("Settings", menu)
        settings_action.triggered.connect(self.settings_requested.emit)
        menu.addAction(settings_action)

        lang_menu = menu.addMenu("Language")
        for code, label in (
            ("both", "English + Bangla"),
            ("en", "English only"),
            ("bn", "Bangla only"),
        ):
            act = QAction(label, lang_menu)
            act.setCheckable(True)
            act.setChecked(self._language == code)
            act.triggered.connect(lambda _=False, c=code: self.language_selected.emit(c))
            lang_menu.addAction(act)

        mute_action = QAction("Mute", menu)
        mute_action.setCheckable(True)
        mute_action.setChecked(self._muted)
        mute_action.toggled.connect(self.mute_toggled.emit)
        menu.addAction(mute_action)

        ct_action = QAction("Click-through mode", menu)
        ct_action.setCheckable(True)
        ct_action.setChecked(self._click_through)
        ct_action.toggled.connect(self.click_through_toggled.emit)
        menu.addAction(ct_action)

        walk_action = QAction("Walk on window tops", menu)
        walk_action.setCheckable(True)
        walk_action.setChecked(self._window_walking)
        walk_action.toggled.connect(self.window_walking_toggled.emit)
        menu.addAction(walk_action)

        menu.addSeparator()

        hide_action = QAction("Hide", menu)
        hide_action.triggered.connect(self.hide_requested.emit)
        menu.addAction(hide_action)

        drop_action = QAction("Drop to taskbar", menu)
        drop_action.triggered.connect(self._physics.drop_to_taskbar)
        menu.addAction(drop_action)

        quit_action = QAction("Quit TinyTufan", menu)
        quit_action.triggered.connect(self.quit_requested.emit)
        menu.addAction(quit_action)
        return menu

    def contextMenuEvent(self, event) -> None:  # noqa: N802 (Qt override)
        self.build_context_menu().exec(event.globalPos())

    def closeEvent(self, event) -> None:  # noqa: N802 (Qt override)
        self.stop_animation()
        super().closeEvent(event)
