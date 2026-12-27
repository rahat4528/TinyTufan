"""UI and rendering tests for PetWindow and TrayController."""

from PySide6.QtCore import Qt
from PySide6.QtGui import QImage, QPainter

from tinytufan.pet.animation import CatAnimator
from tinytufan.pet.cat_painter import CANVAS_HEIGHT, CANVAS_WIDTH, CatPainter
from tinytufan.pet.moods import Mood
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


def test_cat_painter_renders_all_moods_without_error() -> None:
    painter_obj = CatPainter()
    animator = CatAnimator()
    frame = animator.advance(0.25)

    for mood in Mood:
        img = QImage(CANVAS_WIDTH, CANVAS_HEIGHT, QImage.Format.Format_ARGB32)
        img.fill(Qt.GlobalColor.transparent)
        p = QPainter(img)
        painter_obj.paint(p, img.rect().toRectF(), frame, mood=mood)
        p.end()
        assert img.pixelColor(CANVAS_WIDTH // 2, 95).alpha() > 200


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
