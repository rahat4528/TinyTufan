"""UI and rendering tests for PetWindow and TrayController."""

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QImage, QMouseEvent, QPainter

from tinytufan.pet.animation import CatAnimator
from tinytufan.pet.cat_painter import CANVAS_HEIGHT, CANVAS_WIDTH, CatPainter
from tinytufan.pet.moods import ALL_MOODS, Mood, MoodEngine
from tinytufan.pet.states import PetState
from tinytufan.ui.pet_window import PetWindow
from tinytufan.ui.tray import TrayController, build_tray_icon


def test_pet_window_flags_and_transparency(qtbot) -> None:
    window = PetWindow()
    qtbot.addWidget(window)

    flags = window.windowFlags()
    assert bool(flags & Qt.WindowType.FramelessWindowHint)
    assert bool(flags & Qt.WindowType.WindowStaysOnTopHint)
    assert window.testAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
    assert window.width() == CANVAS_WIDTH
    assert window.height() == CANVAS_HEIGHT


def test_pet_window_renders_non_empty_pixels(qtbot) -> None:
    window = PetWindow()
    qtbot.addWidget(window)

    pixmap = window.grab()
    image = pixmap.toImage().convertToFormat(QImage.Format.Format_ARGB32)
    assert not image.isNull()

    opaque_pixels = 0
    for y in range(0, image.height(), 4):
        for x in range(0, image.width(), 4):
            if image.pixelColor(x, y).alpha() > 20:
                opaque_pixels += 1
    assert opaque_pixels > 200


def test_cat_painter_renders_all_moods_and_poses_without_error() -> None:
    painter_obj = CatPainter()
    for state in (PetState.PERCHED, PetState.DRAGGED, PetState.TUMBLING, PetState.DIZZY):
        animator = CatAnimator(state=state)
        for _ in range(20):
            frame = animator.advance(0.05, rotation_deg=25.0 if state == PetState.TUMBLING else 0.0)
        for mood in Mood:
            img = QImage(CANVAS_WIDTH, CANVAS_HEIGHT, QImage.Format.Format_ARGB32)
            img.fill(Qt.GlobalColor.transparent)
            p = QPainter(img)
            painter_obj.paint(p, img.rect().toRectF(), frame, mood=mood)
            p.end()
            assert img.pixelColor(CANVAS_WIDTH // 2, 120).alpha() > 100


def test_double_click_tumbles_and_menu_offers_say_sorry(qtbot) -> None:
    window = PetWindow()
    qtbot.addWidget(window)

    event = QMouseEvent(
        QMouseEvent.Type.MouseButtonDblClick,
        QPointF(100.0, 100.0),
        QPointF(100.0, 100.0),
        Qt.MouseButton.LeftButton,
        Qt.MouseButton.LeftButton,
        Qt.KeyboardModifier.NoModifier,
    )
    window.mouseDoubleClickEvent(event)

    assert window.physics.state == PetState.TUMBLING
    assert window.physics.mood == Mood.UPSET

    menu = window.build_context_menu()
    labels = [a.text() for a in menu.actions() if not a.isSeparator()]
    assert "Say sorry" in labels

    sorry_action = next(a for a in menu.actions() if a.text() == "Say sorry")
    sorry_action.trigger()
    assert window.physics.mood == Mood.HAPPY


def test_tray_controller_has_show_and_quit_actions(qtbot) -> None:
    icon = build_tray_icon()
    assert not icon.isNull()

    tray = TrayController()
    labels = [a.text() for a in tray.menu.actions() if not a.isSeparator()]
    assert "Show Tufan" in labels
    assert "Quit TinyTufan" in labels

    with qtbot.waitSignal(tray.quit_requested, timeout=1000):
        quit_action = next(a for a in tray.menu.actions() if a.text() == "Quit TinyTufan")
        quit_action.trigger()


def test_mood_menu_lists_all_seven_moods_and_emits(qtbot) -> None:
    window = PetWindow()
    qtbot.addWidget(window)
    menu = window.build_context_menu()
    play_menu = next(a.menu() for a in menu.actions() if a.text() == "Play")
    moods_action = next(a for a in play_menu.actions() if a.text() == "Moods")
    mood_menu = moods_action.menu()
    labels = [a.text() for a in mood_menu.actions()]
    for mood in ALL_MOODS:
        assert mood.value.capitalize() in labels

    with qtbot.waitSignal(window.mood_selected, timeout=1000) as blocker:
        next(a for a in mood_menu.actions() if a.text() == "Sleepy").trigger()
    assert blocker.args == [Mood.SLEEPY]


def test_pet_window_starts_upset_when_persisted(qtbot) -> None:
    engine = MoodEngine(clock=lambda: 0.0, is_upset=True)
    window = PetWindow(mood_engine=engine)
    qtbot.addWidget(window)
    assert window.physics.mood == Mood.UPSET
    assert window.animator.mood == Mood.UPSET
    assert window.mood_engine.can_play_games is False
    window.accept_apology()
    assert window.mood_engine.is_upset is False
    assert window.mood_engine.can_play_games is True


def test_context_menu_contains_all_phase5_items(qtbot) -> None:
    window = PetWindow()
    qtbot.addWidget(window)
    window.mood_engine.trigger_upset()
    window.physics.mood = Mood.UPSET

    menu = window.build_context_menu()
    top_labels = [a.text() for a in menu.actions() if not a.isSeparator()]
    for top_req in ("Say sorry", "Play", "Productivity", "Settings", "Mute", "Hide", "Quit TinyTufan"):
        assert top_req in top_labels

    def _walk(m):
        out = []
        for a in m.actions():
            if not a.isSeparator():
                out.append(a.text())
                if a.menu() is not None:
                    out.extend(_walk(a.menu()))
        return out

    all_labels = _walk(menu)
    for required in ("Games", "Reminders", "Start Focus Timer", "Exams & Deadlines", "Language", "Do Not Disturb"):
        assert required in all_labels

    settings_menu = next(a.menu() for a in menu.actions() if a.text() == "Settings")
    lang_action = next(a for a in settings_menu.actions() if a.text() == "Language")
    lang_labels = [a.text() for a in lang_action.menu().actions()]
    assert lang_labels == ["English + Bangla", "English only", "Bangla only"]

    with qtbot.waitSignal(window.mute_toggled, timeout=1000) as blocker:
        next(a for a in menu.actions() if a.text() == "Mute").trigger()
    assert blocker.args == [True]
