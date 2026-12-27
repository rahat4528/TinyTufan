"""Tests for Phase 7A: size scaling and click-through mode (reversible from tray)."""

from PySide6.QtCore import Qt

from tinytufan.pet.cat_painter import CANVAS_HEIGHT, CANVAS_WIDTH
from tinytufan.pet.physics import PetPhysics
from tinytufan.ui.pet_window import PetWindow
from tinytufan.ui.tray import TrayController


def test_size_slider_scales_window_and_foot_padding_proportionally(qtbot) -> None:
    win = PetWindow()
    qtbot.addWidget(win)

    win.set_scale_percent(150)
    assert win.width() == int(round(CANVAS_WIDTH * 1.5))
    assert win.height() == int(round(CANVAS_HEIGHT * 1.5))
    assert abs(win.physics.foot_padding - PetPhysics.FOOT_PADDING * 1.5) < 0.01

    # Clamps extreme values safely
    win.set_scale_percent(10)
    assert win.scale_percent == 60
    win.set_scale_percent(500)
    assert win.scale_percent == 180


def test_click_through_mode_toggles_and_reversible_from_tray(qtbot) -> None:
    win = PetWindow()
    qtbot.addWidget(win)
    tray = TrayController()

    win.set_click_through(True)
    assert bool(win.windowFlags() & Qt.WindowType.WindowTransparentForInput)
    tray.set_click_through(True)
    assert tray._click_through_action.isChecked() is True

    with qtbot.waitSignal(tray.click_through_toggled, timeout=1000) as blocker:
        tray._click_through_action.trigger()
    assert blocker.args == [False]

    win.set_click_through(False)
    assert not bool(win.windowFlags() & Qt.WindowType.WindowTransparentForInput)


def test_skins_and_feed_pet_animations_render_cleanly() -> None:
    from PySide6.QtCore import QRectF
    from PySide6.QtGui import QImage, QPainter

    from tinytufan.pet.animation import CatAnimator
    from tinytufan.pet.cat_painter import CatPainter
    from tinytufan.pet.moods import Mood
    from tinytufan.pet.skins import SKINS

    painter_obj = CatPainter()
    for skin_id in SKINS:
        anim = CatAnimator(mood=Mood.HAPPY)
        anim.trigger_feed()
        anim.trigger_pet()
        frame = anim.advance(0.1)
        assert frame.feed_amount > 0.5
        assert frame.pet_amount > 0.5

        img = QImage(CANVAS_WIDTH, CANVAS_HEIGHT, QImage.Format.Format_ARGB32)
        img.fill(Qt.GlobalColor.transparent)
        p = QPainter(img)
        painter_obj.paint(p, QRectF(0, 0, CANVAS_WIDTH, CANVAS_HEIGHT), frame, Mood.HAPPY, skin_id=skin_id)
        p.end()
        assert img.pixelColor(CANVAS_WIDTH // 2, 120).alpha() > 100
