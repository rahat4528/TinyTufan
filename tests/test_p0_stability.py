"""Regression tests for P0 stability fixes."""

from __future__ import annotations

import sys
from datetime import datetime, timedelta
from pathlib import Path

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QMouseEvent

from tinytufan.app.logging_setup import install_crash_hooks, redact_secrets
from tinytufan.features.scheduler import FeatureScheduler
from tinytufan.pet.moods import Mood
from tinytufan.pet.states import PetState
from tinytufan.storage.database import AppSettings
from tinytufan.ui.pet_window import PetWindow
from tinytufan.ui.snooze_dialog import SnoozeDialog


def _ev(ev_type, btns=Qt.MouseButton.LeftButton) -> QMouseEvent:
    p = QPointF(100.0, 100.0)
    return QMouseEvent(ev_type, p, p, Qt.MouseButton.LeftButton, btns, Qt.KeyboardModifier.NoModifier)


def test_double_click_during_catch_me_catches_without_tumbling(qtbot) -> None:
    win = PetWindow()
    qtbot.addWidget(win)
    win.set_catch_active(True)
    caught = []
    tumbled = []
    win.pet_clicked.connect(lambda: caught.append(1))
    win.tumble_upset_triggered.connect(lambda: tumbled.append(1))

    win.mousePressEvent(_ev(QMouseEvent.Type.MouseButtonPress))
    win.mouseReleaseEvent(_ev(QMouseEvent.Type.MouseButtonRelease, Qt.MouseButton.NoButton))
    win.mousePressEvent(_ev(QMouseEvent.Type.MouseButtonPress))
    win.mouseDoubleClickEvent(_ev(QMouseEvent.Type.MouseButtonDblClick))

    assert len(caught) >= 1
    assert tumbled == []
    assert win.physics.state != PetState.TUMBLING
    assert win.physics.mood != Mood.UPSET


def test_crash_hook_logs_traceback_and_redacts_secrets(tmp_path: Path) -> None:
    log_file = tmp_path / "crash.log"
    seen: list[str] = []
    old_hook = sys.excepthook
    try:
        install_crash_hooks(log_path=log_file, on_error=lambda s, _p: seen.append(s))
        try:
            raise RuntimeError("boom dpapi:SECRETBLOB123==")
        except RuntimeError:
            ei = sys.exc_info()
            sys.excepthook(ei[0], ei[1], ei[2])
    finally:
        sys.excepthook = old_hook

    assert seen and "[REDACTED]" in seen[0]
    assert "SECRETBLOB123" not in seen[0]
    assert "SECRETBLOB123" not in redact_secrets("dpapi:SECRETBLOB123==")
    assert log_file.exists()


def test_snooze_dialog_is_topmost_and_tracks_action(qtbot) -> None:
    dlg = SnoozeDialog("Stretch now")
    qtbot.addWidget(dlg)
    assert bool(dlg.windowFlags() & Qt.WindowType.WindowStaysOnTopHint)
    assert dlg.acted is False
    dlg._snooze(5)
    assert dlg.acted is True


def test_active_focus_timer_persists_across_restart() -> None:
    base = datetime(2026, 12, 28, 10, 0, 0)
    t = [0.0]
    sched1 = FeatureScheduler(
        AppSettings(focus_minutes=25),
        lambda: t[0],
        now_fn=lambda: base + timedelta(seconds=t[0]),
    )
    sched1.start_focus()
    t[0] += 300.0  # 5 min passed -> 20 min remaining
    phase, end_iso = sched1.export_focus_state()
    assert phase == "focus"
    assert end_iso

    # Simulate restart 5 minutes later
    later = base + timedelta(minutes=5)
    sched2 = FeatureScheduler(AppSettings(focus_minutes=25), lambda: 0.0, now_fn=lambda: later)
    assert sched2.restore_focus_state(phase, end_iso) is True
    assert sched2.focus_phase == "focus"
    assert 1190 <= sched2.remaining_focus_seconds() <= 1210

    # Expired saved session does not restore
    assert sched2.restore_focus_state("focus", (later - timedelta(minutes=1)).isoformat()) is False
