"""Tests for Step 5B: 20 min / 20 s screen-stare detection, idle fallback, camera indicator, and eye-break merge."""

from __future__ import annotations

from unittest.mock import patch

from tufan.features.scheduler import FeatureScheduler
from tufan.monitors.eye_tracker import IdleStareMonitor, StareDetectorStateMachine
from tufan.storage.database import AppSettings
from tufan.ui.camera_indicator import CameraIndicatorBar
from tufan.ui.settings_window import SettingsWindow


def test_default_20min_20s_reset_and_idle_fallback() -> None:
    st = StareDetectorStateMachine()
    assert st.threshold_seconds == 1200.0
    assert st.reset_grace_seconds == 20.0

    assert st.update(True, 0.0) is False
    assert st.update(True, 600.0) is False
    # 10 s look-away (< 20 s) does NOT reset
    assert st.update(False, 610.0) is False
    assert st.update(True, 615.0) is False
    assert st.update(True, 1200.0) is True
    # 25 s look-away (>= 20 s) DOES reset
    assert st.update(False, 1226.0) is False
    assert st.stare_elapsed == 0.0

    now = [0.0]
    idle = [0.0]
    mon = IdleStareMonitor(
        threshold_seconds=1200.0,
        reset_grace_seconds=20.0,
        idle_reader=lambda: idle[0],
        clock=lambda: now[0],
    )
    assert mon.poll()[0] is False
    now[0] = 1201.0
    idle[0] = 1.0
    assert mon.poll()[0] is True
    now[0] = 1230.0
    idle[0] = 25.0
    assert mon.poll()[0] is False

    # Watching a full-screen video without touching mouse/keyboard MUST NOT reset timer
    video_playing = [True]
    now2 = [0.0]
    mon_vid = IdleStareMonitor(
        threshold_seconds=1200.0,
        reset_grace_seconds=20.0,
        idle_reader=lambda: 900.0,  # 15 min without mouse/keyboard input
        video_playing_fn=lambda: video_playing[0],
        clock=lambda: now2[0],
    )
    assert mon_vid.poll()[0] is False
    now2[0] = 600.0
    assert mon_vid.poll()[0] is False
    now2[0] = 1201.0
    assert mon_vid.poll()[0] is True


def test_scheduler_notify_eye_break_sent_prevents_double_alerts() -> None:
    now = [0.0]
    sched = FeatureScheduler(
        AppSettings(water_enabled=False, posture_break_enabled=False, eye_break_enabled=True, eye_break_minutes=20),
        clock=lambda: now[0],
    )
    now[0] = 1190.0
    sched.notify_eye_break_sent()
    now[0] = 1210.0
    # Eye break must NOT fire right after stare alert merged with it
    assert all(e.kind != "eye_break" for e in sched.poll())


def test_camera_indicator_one_click_off_and_consent_prompt(qtbot, tmp_path) -> None:
    from PySide6.QtWidgets import QMessageBox

    from tufan.storage.database import Storage

    bar = CameraIndicatorBar(dark_mode=True)
    qtbot.addWidget(bar)
    with qtbot.waitSignal(bar.turn_off_requested, timeout=1000):
        from PySide6.QtWidgets import QPushButton

        bar.findChild(QPushButton).click()

    store = Storage(tmp_path / "consent.db")
    try:
        dlg = SettingsWindow(store, AppSettings(eye_tracking_enabled=False))
        qtbot.addWidget(dlg)
        # Declining consent keeps eye_tracking_enabled OFF
        with patch("tufan.ui.settings_window.is_opencv_available", return_value=False):
            dlg_nocam = SettingsWindow(store, AppSettings(eye_tracking_enabled=False))
            qtbot.addWidget(dlg_nocam)
            assert dlg_nocam._camera_mode_status.isEnabled() is False
            assert "Disabled" in dlg_nocam._camera_mode_status.text()
            assert "mouse/keyboard" in dlg_nocam._eye_tracking_enabled.text().lower()

        with patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.No):
            dlg._eye_tracking_enabled.setChecked(True)
        assert dlg._eye_tracking_enabled.isChecked() is False
        # Accepting consent turns it ON
        with patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.Yes):
            dlg._eye_tracking_enabled.setChecked(True)
        assert dlg._eye_tracking_enabled.isChecked() is True
    finally:
        store.close()


def test_pet_window_adaptive_idle_frame_interval(qtbot) -> None:
    from tufan.pet.moods import Mood
    from tufan.pet.states import PetState
    from tufan.ui.pet_window import PetWindow

    win = PetWindow()
    qtbot.addWidget(win)
    win._sync_frame_interval(PetState.PERCHED, Mood.CONTENT)
    assert win._timer.interval() == win.IDLE_FRAME_INTERVAL_MS
    win._sync_frame_interval(PetState.FALLING, Mood.CONTENT)
    assert win._timer.interval() == win.FRAME_INTERVAL_MS
    win._sync_frame_interval(PetState.PERCHED, Mood.SLEEPY)
    assert win._timer.interval() == win.CALM_FRAME_INTERVAL_MS
