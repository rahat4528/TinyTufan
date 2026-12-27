"""UI tests for SpeechBubble and ApologyDialog."""

from PySide6.QtCore import QRect
from PySide6.QtGui import QGuiApplication

from tinytufan.ui.apology_dialog import ApologyDialog
from tinytufan.ui.speech_bubble import SpeechBubble


def test_speech_bubble_stays_within_screen_bounds(qtbot) -> None:
    bubble = SpeechBubble()
    qtbot.addWidget(bubble)

    avail = QGuiApplication.primaryScreen().availableGeometry()
    # Anchor right against the top-right corner of the screen
    anchor = QRect(avail.right() - 20, avail.top() + 5, 100, 100)
    bubble.show_message("Hello!\nহ্যালো, আমি তুফান!", anchor, duration_ms=0)

    geo = bubble.geometry()
    assert geo.left() >= avail.left()
    assert geo.right() <= avail.right()
    assert geo.top() >= avail.top()
    assert geo.bottom() <= avail.bottom()
    bubble.hide()


def test_apology_dialog_accepts_sorry_and_bangla(qtbot) -> None:
    dlg = ApologyDialog()
    qtbot.addWidget(dlg)

    dlg.input_edit.setText("nope")
    dlg._on_submit()
    assert dlg.result() == 0

    dlg.input_edit.setText("দুঃখিত")
    dlg._on_submit()
    assert dlg.result() == ApologyDialog.DialogCode.Accepted
