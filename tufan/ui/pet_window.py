"""Transparent, frameless, always-on-top window displaying Tufan."""

from __future__ import annotations

import time
from collections.abc import Callable

from PySide6.QtCore import QPoint, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QAction, QGuiApplication, QPainter
from PySide6.QtWidgets import QMenu, QWidget

from tufan.pet.moods import ALL_MOODS, Mood, MoodEngine
from tufan.pet.physics import PetPhysics, ScreenRect
from tufan.pet.rooster_animation import RoosterAnimator
from tufan.pet.rooster_painter import CANVAS_HEIGHT, CANVAS_WIDTH, RoosterPainter
from tufan.pet.states import PetState
from tufan.voice.animal_audio import RoosterSoundManager

ROOSTER_SKIN_ID = "deshi_rooster"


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
    dnd_toggled = Signal(bool)
    deadlines_requested = Signal()
    daily_summary_requested = Signal()
    click_through_toggled = Signal(bool)
    window_walking_toggled = Signal(bool)
    edge_climb_toggled = Signal(bool)
    second_pet_toggled = Signal(bool)
    skin_selected = Signal(str)
    feed_requested = Signal()
    pet_requested = Signal()
    ai_chat_requested = Signal()
    todo_requested = Signal()
    stats_requested = Signal()
    reels_requested = Signal()
    reels_increment_requested = Signal()
    hide_requested = Signal()
    game_requested = Signal(str)
    mood_selected = Signal(object)
    pet_clicked = Signal()
    study_mode_requested = Signal()
    study_exit_requested = Signal()
    study_refocus_requested = Signal()

    FRAME_INTERVAL_MS = 33        # ~30 FPS during drag, fall, bounce, tumble, crow, feed, pet, or hop
    IDLE_FRAME_INTERVAL_MS = 100  # 10 FPS when calmly perched idle (cuts idle CPU ~3x)
    CALM_FRAME_INTERVAL_MS = 160  # ~6 FPS in reduced motion, sleepy mood, or Study Mode

    def __init__(
        self,
        animator: RoosterAnimator | None = None,
        painter: RoosterPainter | None = None,
        physics: PetPhysics | None = None,
        mood_engine: MoodEngine | None = None,
        clock: Callable[[], float] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._animator = animator or RoosterAnimator()
        self._painter = painter or RoosterPainter()
        self._clock = clock or time.monotonic
        self._mood_engine = mood_engine or MoodEngine(clock=self._clock)
        self._last_tick = self._clock()
        self._frame = self._animator.current_frame()

        self.setWindowTitle("Tufan")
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
        self._volume = 90
        self._dnd = False
        self._scale_percent = 100
        self._click_through = False
        self._window_walking = False
        self._edge_climb = False
        self._second_pet = False
        self._climb_tilt_deg = 0.0
        self._catch_active = False
        self._study_mode = False
        self._hop_target: tuple[float, float] | None = None
        self._skin = ROOSTER_SKIN_ID
        self._rooster_sounds = RoosterSoundManager()
        self._rooster_crow_clip = None
        self._rooster_crow_started = 0.0

        self._timer = QTimer(self)
        self._timer.setInterval(self.FRAME_INTERVAL_MS)
        self._timer.timeout.connect(self._on_tick)

        self._connect_screen_signals()
        self.place_default()

    @property
    def animator(self) -> RoosterAnimator:
        return self._animator

    @property
    def _rooster_animator(self) -> RoosterAnimator:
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
        """Scale Tufan smoothly between 60% and 180% with proportional claw ledge."""
        clamped = max(60, min(180, int(percent)))
        self._scale_percent = clamped
        factor = clamped / 100.0
        new_w = int(round(CANVAS_WIDTH * factor))
        new_h = int(round(CANVAS_HEIGHT * factor))
        self.setFixedSize(new_w, new_h)
        self._physics.set_size(float(new_w), float(new_h), PetPhysics.FOOT_PADDING * factor)
        self.move(int(round(self._physics.x)), int(round(self._physics.y)))
        if self.isVisible():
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

    def set_edge_climb(self, enabled: bool) -> None:
        self._edge_climb = bool(enabled)
        if not self._edge_climb:
            self._climb_tilt_deg = 0.0

    def set_second_pet(self, enabled: bool) -> None:
        self._second_pet = bool(enabled)

    def set_climb_tilt(self, degrees: float) -> None:
        self._climb_tilt_deg = float(degrees)

    def set_catch_active(self, active: bool) -> None:
        """While Catch Me is active, double-clicks count as catches instead of tumbling."""
        self._catch_active = bool(active)

    def set_study_mode(self, enabled: bool) -> None:
        """Lock pet menu and double-click tumbling while dedicated Study Mode is active."""
        self._study_mode = bool(enabled)
        if self._study_mode:
            self._mood_engine.set_focus_active(True)
            self._physics.mood = Mood.FOCUSED
            self._animator.mood = Mood.FOCUSED
        else:
            self._mood_engine.set_focus_active(self._focus_active)
        if self.isVisible():
            self.update()

    def set_skin(self, skin_id: str) -> None:
        self._skin = ROOSTER_SKIN_ID
        if self.isVisible():
            self.update()

    def trigger_rooster_crow(self) -> bool:
        """Start a beak-synced manual crow immediately (bypasses automatic 20s gap)."""
        return self.trigger_rooster_sound("crow", force=True) is not None or self._skin == ROOSTER_SKIN_ID

    def trigger_rooster_sound(self, kind: str, force: bool = False) -> str | None:
        """Play a real rooster WAV ('crow', 'cluck', or 'alarm') and animate if applicable.

        Returns a one-time missing-files notice string if no real recording exists, else None.
        Never generates synthetic audio.
        """
        if self._skin != ROOSTER_SKIN_ID or self._dnd:
            return None
        k = kind.strip().lower()
        if k not in ("crow", "cluck", "alarm"):
            k = "cluck"
        now = self._clock()
        clip = self._rooster_sounds.pick_clip(k, now, force=force)
        if clip is not None:
            dur, _env = self._rooster_sounds.get_envelope(clip)
            self._rooster_sounds.play_async(clip, muted=self._muted, volume=self._volume)
            if k == "crow":
                self._rooster_crow_clip = clip
                self._rooster_crow_started = now
                self._animator.trigger_action("crow", duration=max(2.6, dur + 0.4))
            elif k == "alarm":
                self._animator.trigger_action("react", duration=max(1.8, dur + 0.2))
            return None

        if k == "crow":
            self._rooster_crow_clip = None
            self._animator.set_crow_beak_envelope(None)
            self._animator.trigger_action("crow", duration=3.2)
        elif k == "alarm":
            self._animator.trigger_action("react", duration=2.0)
        return self._rooster_sounds.missing_notice_once(k)

    def set_muted(self, muted: bool) -> None:
        self._muted = bool(muted)
        if self._muted:
            self._rooster_sounds.stop()

    def set_volume(self, volume: int) -> None:
        self._volume = max(0, min(100, int(volume)))

    def set_dnd(self, enabled: bool) -> None:
        self._dnd = bool(enabled)

    def set_reduced_motion(self, enabled: bool) -> None:
        self._animator.reduced_motion = bool(enabled)
        self._sync_frame_interval(self._physics.state, self._physics.mood)

    def _sync_frame_interval(self, state: PetState, mood: Mood) -> None:
        """Throttle repaints smoothly when idle-perched; stay at 30 FPS for active motion."""
        busy = (
            self._dragging
            or self._catch_active
            or self._hop_target is not None
            or self._rooster_crow_clip is not None
            or state != PetState.PERCHED
            or abs(self._climb_tilt_deg) > 0.01
            or mood in (Mood.EXCITED, Mood.DIZZY)
        )
        if self._animator.reduced_motion:
            target_ms = self.CALM_FRAME_INTERVAL_MS if not busy else 66
        elif busy:
            target_ms = self.FRAME_INTERVAL_MS
        elif self._study_mode or mood == Mood.SLEEPY:
            target_ms = self.CALM_FRAME_INTERVAL_MS
        else:
            target_ms = self.IDLE_FRAME_INTERVAL_MS
        if self._timer.interval() != target_ms:
            self._timer.setInterval(target_ms)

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
        y = float(avail.top() + avail.height() - self.height() + self._physics.foot_padding)
        self._physics.x = x
        self._physics.y = y
        self._physics.ensure_on_screen()
        self.move(int(round(self._physics.x)), int(round(self._physics.y)))

    def hop_to(self, x: float, y: float, smooth: bool = False) -> None:
        """Move Tufan to a safe clamped spot (instant or smooth eased hop for Catch Me)."""
        self._physics.state = PetState.PERCHED
        if smooth:
            saved_x, saved_y = self._physics.x, self._physics.y
            self._physics.x, self._physics.y = x, y
            self._physics.ensure_on_screen()
            self._hop_target = (self._physics.x, self._physics.y)
            self._physics.x, self._physics.y = saved_x, saved_y
            self._animator.trigger_squash(0.45)
        else:
            self._hop_target = None
            self._physics.x = x
            self._physics.y = y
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
            if self.isVisible():
                self.update()

    def _on_tick(self) -> None:
        now = self._clock()
        dt = now - self._last_tick
        self._last_tick = now

        snap = self._physics.step(dt)
        if self._hop_target is not None:
            tx, ty = self._hop_target
            alpha = min(1.0, max(0.22, dt * 14.0))
            nx = self._physics.x + (tx - self._physics.x) * alpha
            ny = self._physics.y + (ty - self._physics.y) * alpha
            if abs(tx - nx) < 1.5 and abs(ty - ny) < 1.5:
                nx, ny = tx, ty
                self._hop_target = None
            self._physics.x, self._physics.y = nx, ny
            snap = type(snap)(**{**snap.__dict__, "x": nx, "y": ny})
        active_mood = self._mood_engine.current_mood(snap.state)
        self._physics.mood = active_mood
        self._animator.state = snap.state
        self._animator.mood = active_mood
        if snap.impact_strength > 0.05:
            self._animator.trigger_squash(snap.impact_strength)

        rotation = snap.rotation_deg if abs(snap.rotation_deg) > 0.01 else self._climb_tilt_deg
        if self._rooster_crow_clip is not None:
            env_val = self._rooster_sounds.sample_beak_open(
                self._rooster_crow_clip, now - self._rooster_crow_started
            )
            self._animator.set_crow_beak_envelope(env_val)
            if env_val is None:
                self._rooster_crow_clip = None
        self._frame = self._animator.advance(dt, rotation_deg=rotation)
        self._sync_frame_interval(snap.state, active_mood)
        target_pos = QPoint(int(round(snap.x)), int(round(snap.y)))
        if self.pos() != target_pos:
            self.move(target_pos)
        if self.isVisible():
            self.update()

    def mousePressEvent(self, event) -> None:  # noqa: N802 (Qt override)
        if event.button() == Qt.MouseButton.LeftButton:
            if self._study_mode:
                event.accept()
                return
            self._dragging = True
            self._drag_moved = False
            self._climb_tilt_deg = 0.0
            self._state_before_press = self._physics.state
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            self._drag_offset = event.globalPosition().toPoint() - self.pos()
            self._physics.start_drag(self._clock())
            self._animator.state = PetState.DRAGGED
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:  # noqa: N802 (Qt override)
        if self._study_mode:
            event.accept()
            return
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
            # During Study Mode, ignore double-click tumbling so focus stays calm.
            if self._study_mode:
                self._physics.state = self._state_before_press
                self._animator.state = self._state_before_press
                event.accept()
                return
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
        self._painter.paint(painter, QRectF(self.rect()), self._frame)
        painter.end()

    def build_context_menu(self) -> QMenu:
        menu = QMenu(self)
        bn = self._language == "bn"

        def _t(en: str, bangla: str) -> str:
            return bangla if bn else en

        if self._study_mode:
            status_act = QAction(_t("Study Mode Active", "স্টাডি মোড চালু আছে"), menu)
            status_act.setEnabled(False)
            menu.addAction(status_act)
            refocus_act = QAction(_t("Bring PDF to Front", "PDF সামনে আনো"), menu)
            refocus_act.triggered.connect(self.study_refocus_requested.emit)
            menu.addAction(refocus_act)
            menu.addSeparator()
            exit_study_act = QAction(_t("Exit Study Mode...", "স্টাডি মোড বন্ধ করো..."), menu)
            exit_study_act.triggered.connect(self.study_exit_requested.emit)
            menu.addAction(exit_study_act)
            return menu

        if self._physics.mood == Mood.UPSET:
            sorry_action = QAction(_t("Say sorry", "সরি বলো"), menu)
            sorry_action.triggered.connect(self.accept_apology)
            menu.addAction(sorry_action)

            type_sorry = QAction(_t("Type apology...", "দুঃখিত লিখো..."), menu)
            type_sorry.triggered.connect(self.apology_dialog_requested.emit)
            menu.addAction(type_sorry)
            menu.addSeparator()

        # Quick 1-click rooster crow and Study Mode right at the top
        crow_act = QAction(_t("Crow now!", "মোরগের ডাক"), menu)
        crow_act.triggered.connect(lambda _=False: self.trigger_rooster_crow())
        menu.addAction(crow_act)

        study_act = QAction(_t("Start Study Mode...", "স্টাডি মোড শুরু..."), menu)
        study_act.triggered.connect(self.study_mode_requested.emit)
        menu.addAction(study_act)
        menu.addSeparator()

        # --- Play group ---
        play_menu = menu.addMenu(_t("Play", "খেলা ও মজা"))
        games_menu = play_menu.addMenu(_t("Games", "গেমস"))
        for key, label in (
            ("rps", _t("Rock Paper Scissors", "পাথর কাগজ কাঁচি")),
            ("guess", _t("Guess My Number", "সংখ্যা অনুমান")),
            ("catch", _t("Catch Me!", "আমাকে ধরো!")),
        ):
            act = QAction(label, games_menu)
            act.triggered.connect(lambda _=False, k=key: self.game_requested.emit(k))
            games_menu.addAction(act)

        feed_action = QAction(_t("Feed grain", "খাবার দাও"), play_menu)
        feed_action.triggered.connect(self.feed_requested.emit)
        play_menu.addAction(feed_action)

        pet_action = QAction(_t("Pet rooster", "আদর করো"), play_menu)
        pet_action.triggered.connect(self.pet_requested.emit)
        play_menu.addAction(pet_action)

        chat_action = QAction(_t("Chat / Voice Command", "চ্যাট / ভয়েস"), play_menu)
        chat_action.triggered.connect(self.ai_chat_requested.emit)
        play_menu.addAction(chat_action)

        play_menu.addSeparator()

        moods_menu = play_menu.addMenu(_t("Moods", "মুড"))
        for mood in ALL_MOODS:
            act = QAction(mood.value.capitalize(), moods_menu)
            act.triggered.connect(lambda _=False, m=mood: self.mood_selected.emit(m))
            moods_menu.addAction(act)

        # --- Productivity group ---
        prod_menu = menu.addMenu(_t("Productivity", "কাজ ও সময়"))
        focus_label = (
            _t("Stop Focus Timer", "ফোকাস টাইমার বন্ধ")
            if self._focus_active
            else _t("Start Focus Timer", "ফোকাস টাইমার শুরু")
        )
        focus_action = QAction(focus_label, prod_menu)
        focus_action.triggered.connect(self.focus_toggle_requested.emit)
        prod_menu.addAction(focus_action)

        reminders_action = QAction(_t("Reminders", "রিমাইন্ডার"), prod_menu)
        reminders_action.triggered.connect(self.reminders_requested.emit)
        prod_menu.addAction(reminders_action)

        todo_action = QAction(_t("To-Do List", "কাজের তালিকা"), prod_menu)
        todo_action.triggered.connect(self.todo_requested.emit)
        prod_menu.addAction(todo_action)

        deadlines_action = QAction(_t("Exams & Deadlines", "পরীক্ষা ও ডেডলাইন"), prod_menu)
        deadlines_action.triggered.connect(self.deadlines_requested.emit)
        prod_menu.addAction(deadlines_action)

        stats_action = QAction(_t("Focus Statistics", "ফোকাস পরিসংখ্যান"), prod_menu)
        stats_action.triggered.connect(self.stats_requested.emit)
        prod_menu.addAction(stats_action)

        summary_action = QAction(_t("Daily Summary", "আজকের সারসংক্ষেপ"), prod_menu)
        summary_action.triggered.connect(self.daily_summary_requested.emit)
        prod_menu.addAction(summary_action)

        prod_menu.addSeparator()

        reels_inc_action = QAction(_t("+1 Instagram Reel", "+১ ইনস্টাগ্রাম রিল"), prod_menu)
        reels_inc_action.triggered.connect(self.reels_increment_requested.emit)
        prod_menu.addAction(reels_inc_action)

        reels_action = QAction(_t("Reels Counter...", "রিলস কাউন্টার..."), prod_menu)
        reels_action.triggered.connect(self.reels_requested.emit)
        prod_menu.addAction(reels_action)

        # --- Settings group ---
        settings_menu = menu.addMenu(_t("Settings", "সেটিংস"))
        open_settings_action = QAction(_t("Open Settings...", "সেটিংস খোলো..."), settings_menu)
        open_settings_action.triggered.connect(self.settings_requested.emit)
        settings_menu.addAction(open_settings_action)

        lang_menu = settings_menu.addMenu(_t("Language", "ভাষা"))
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

        dnd_action = QAction(_t("Do Not Disturb", "বিরক্ত করো না"), settings_menu)
        dnd_action.setCheckable(True)
        dnd_action.setChecked(self._dnd)
        dnd_action.toggled.connect(self.dnd_toggled.emit)
        settings_menu.addAction(dnd_action)

        ct_action = QAction(_t("Click-through mode", "ক্লিক-থ্রু মোড"), settings_menu)
        ct_action.setCheckable(True)
        ct_action.setChecked(self._click_through)
        ct_action.toggled.connect(self.click_through_toggled.emit)
        settings_menu.addAction(ct_action)

        walk_action = QAction(_t("Walk on window tops", "উইন্ডোর উপরে হাঁটা"), settings_menu)
        walk_action.setCheckable(True)
        walk_action.setChecked(self._window_walking)
        walk_action.toggled.connect(self.window_walking_toggled.emit)
        settings_menu.addAction(walk_action)

        climb_action = QAction(_t("Climb screen edges", "স্ক্রিনের কিনারায় ওঠা"), settings_menu)
        climb_action.setCheckable(True)
        climb_action.setChecked(self._edge_climb)
        climb_action.toggled.connect(self.edge_climb_toggled.emit)
        settings_menu.addAction(climb_action)

        friend_action = QAction(_t("Second pet friend", "ছোট্ট মোরগ বন্ধু"), settings_menu)
        friend_action.setCheckable(True)
        friend_action.setChecked(self._second_pet)
        friend_action.toggled.connect(self.second_pet_toggled.emit)
        settings_menu.addAction(friend_action)

        settings_menu.addSeparator()
        drop_action = QAction(_t("Drop to taskbar", "টাস্কবারে নামাও"), settings_menu)
        drop_action.triggered.connect(self._physics.drop_to_taskbar)
        settings_menu.addAction(drop_action)

        # --- Always easy to reach at top level ---
        menu.addSeparator()

        mute_action = QAction(_t("Mute", "মিউট"), menu)
        mute_action.setCheckable(True)
        mute_action.setChecked(self._muted)
        mute_action.toggled.connect(self.mute_toggled.emit)
        menu.addAction(mute_action)

        hide_action = QAction(_t("Hide", "লুকাও"), menu)
        hide_action.triggered.connect(self.hide_requested.emit)
        menu.addAction(hide_action)

        quit_action = QAction(_t("Quit Tufan", "বন্ধ করো"), menu)
        quit_action.triggered.connect(self.quit_requested.emit)
        menu.addAction(quit_action)
        return menu

    def contextMenuEvent(self, event) -> None:  # noqa: N802 (Qt override)
        self.build_context_menu().exec(event.globalPos())

    def closeEvent(self, event) -> None:  # noqa: N802 (Qt override)
        self.stop_animation()
        super().closeEvent(event)
