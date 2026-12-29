"""Tests for Daily Instagram Reels Counter, optional eye-tracking stare detector,
Cortana-inspired Startup Briefing, Study Mode health-break silence toggle, and P1 cleanup.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from PySide6.QtWidgets import QScrollArea

from tufan.app.hotkey import GlobalHotkeyManager
from tufan.features.reels import (
    build_reels_limit_line,
    build_reels_status_line,
    increment_and_check_limit,
)
from tufan.features.startup_briefing import (
    build_startup_briefing,
    consume_startup_briefing_mode,
    format_briefing_toast,
    send_windows_toast,
)
from tufan.monitors.eye_tracker import StareDetectorStateMachine, WebcamEyeTracker
from tufan.pet.occasions import TIME_GREETINGS
from tufan.storage.backup import BackupError, export_backup, restore_backup, validate_backup
from tufan.storage.database import AppSettings, Storage
from tufan.ui.pet_window import PetWindow
from tufan.ui.reels_dialog import ReelsDialog
from tufan.ui.settings_window import SettingsWindow
from tufan.ui.startup_briefing_dialog import StartupBriefingDialog


def test_reels_counter_midnight_rollover_limit_nudge_and_backup(tmp_path: Path) -> None:
    store = Storage(tmp_path / "reels.db")
    try:
        settings = AppSettings(reels_counter_enabled=True, reels_daily_limit=2)
        day1 = datetime(2026, 12, 28, 23, 50)
        day2 = datetime(2026, 12, 29, 0, 5)

        c1, nudge1 = increment_and_check_limit(store, settings, now=day1)
        assert (c1, nudge1) == (1, False)
        c2, nudge2 = increment_and_check_limit(store, settings, now=day1)
        assert (c2, nudge2) == (2, True)
        # Same day does not nudge again
        c3, nudge3 = increment_and_check_limit(store, settings, now=day1)
        assert (c3, nudge3) == (3, False)

        # Midnight rollover resets today's count and re-arms nudge cleanly
        assert store.get_reels_count(day2) == 0
        d2c1, d2n1 = increment_and_check_limit(store, settings, now=day2)
        assert (d2c1, d2n1) == (1, False)
        d2c2, d2n2 = increment_and_check_limit(store, settings, now=day2)
        assert (d2c2, d2n2) == (2, True)

        # Clamp >= 0 on decrement and check 7-day history
        assert store.adjust_reels_count(-10, now=day2) == 0
        assert store.adjust_reels_count(4, now=day2) == 4
        hist = store.list_reels_daily(days=7, today=day2)
        assert len(hist) == 7
        assert hist[-2] == ("2026-12-28", 3)
        assert hist[-1] == ("2026-12-29", 4)

        assert "4 / 2" in build_reels_status_line(4, 2).en
        assert "4" in build_reels_limit_line(4, 2).en

        # Backup includes reels_daily and restores cleanly without overwriting with secrets
        bk_path = export_backup(store, tmp_path / "bk.json", now=day2)
        store.reset_reels_count(day2, now=day2)
        assert store.get_reels_count(day2) == 0
        restore_backup(store, bk_path, safety_dir=tmp_path, now=day2)
        assert store.get_reels_count(day2) == 4

        # Invalid reels_daily entry rejected
        try:
            validate_backup(
                {
                    "format": "tufan-backup",
                    "version": 1,
                    "settings": {"azure_speech_region": "eastus"},
                    "reminders": [],
                    "todos": [],
                    "focus_sessions": [],
                    "reels_daily": [{"day": "2026-12-29", "count": "bad"}],
                }
            )
            assert False, "Expected BackupError for invalid reels_daily entry"
        except BackupError:
            pass
    finally:
        store.close()


def test_reels_dialog_and_menu_actions(qtbot, tmp_path: Path) -> None:
    store = Storage(tmp_path / "ui_reels.db")
    try:
        dlg = ReelsDialog(store, daily_limit=5, hotkey_hint="Ctrl+Alt+R")
        qtbot.addWidget(dlg)
        assert dlg._count_label.text() == "0"
        dlg._inc_btn.click()
        dlg._inc_btn.click()
        assert dlg._count_label.text() == "2"
        dlg._dec_btn.click()
        assert dlg._count_label.text() == "1"
        assert "1 / 5" in dlg._subtitle.text()

        win = PetWindow()
        qtbot.addWidget(win)
        prod_menu = next(
            a.menu() for a in win.build_context_menu().actions() if a.text() == "Productivity" and a.menu()
        )
        labels = [a.text() for a in prod_menu.actions() if not a.isSeparator()]
        assert "+1 Instagram Reel" in labels
        assert "Reels Counter..." in labels
    finally:
        store.close()


def test_stare_detector_state_machine_and_graceful_missing_opencv() -> None:
    det = StareDetectorStateMachine(threshold_seconds=60.0, reset_grace_seconds=3.0, cooldown_seconds=30.0)
    assert det.update(True, 0.0) is False
    assert det.update(True, 30.0) is False
    # Brief 2s blink / look-away does not reset timer
    assert det.update(False, 32.0) is False
    assert det.update(True, 32.5) is False
    assert det.update(True, 60.5) is True
    # Cooldown prevents immediate re-fire
    assert det.update(True, 65.0) is False
    # Looking away >= 3s resets timer
    assert det.update(False, 68.5) is False
    assert det.stare_elapsed == 0.0

    # Missing opencv fails gracefully with clear message
    with patch("tufan.monitors.eye_tracker.is_opencv_available", return_value=False):
        tracker = WebcamEyeTracker(threshold_seconds=60.0)
        ok, msg = tracker.start()
        assert ok is False
        assert "opencv-python" in msg


def test_startup_briefing_modes_toast_and_dialog(qtbot, tmp_path: Path) -> None:
    store = Storage(tmp_path / "brief.db")
    try:
        now = datetime(2026, 12, 29, 9, 0)
        store.add_reminder("Review Physics", "2026-12-29T10:00:00")
        store.add_todo("Finish lab report")
        store.add_deadline("Math Exam", "2026-12-31")
        store.record_focus_session(25, ended_at=now)
        store.adjust_reels_count(3, now=now)

        s_off = AppSettings(startup_briefing_mode="off")
        s_once = AppSettings(startup_briefing_mode="once")
        s_always = AppSettings(startup_briefing_mode="always")
        assert consume_startup_briefing_mode(s_off) == (False, False)
        assert consume_startup_briefing_mode(s_once) == (True, True)
        assert consume_startup_briefing_mode(s_always) == (True, False)

        data = build_startup_briefing(store, s_once, now=now, one_time=True)
        assert len(data.reminders_today) == 1
        assert len(data.open_todos) == 1
        assert len(data.upcoming_deadlines) == 1
        assert data.focus_minutes_today == 25
        assert data.reels_today == 3

        title, body = format_briefing_toast(data)
        assert title == "Tufan Startup Briefing"
        assert "1 reminder(s)" in body
        assert "One-time" in body

        # Toast passes untrusted text through env vars, never interpolated into script text
        captured: dict[str, object] = {}

        def fake_run(cmd, **kwargs):
            captured["cmd"] = cmd
            captured["env"] = kwargs["env"]
            return SimpleNamespace(returncode=0)

        evil_title = 'Math"; Remove-Item C:\\x #'
        assert send_windows_toast(evil_title, "Test msg", runner=fake_run) is True
        assert evil_title not in " ".join(captured["cmd"])
        assert captured["env"]["TUFAN_TOAST_TITLE"] == evil_title

        dlg = StartupBriefingDialog(data, language="en", dark_mode=False)
        qtbot.addWidget(dlg)
        assert dlg.windowTitle() == "Tufan Startup Briefing"
    finally:
        store.close()


def test_settings_persists_new_fields_keeps_5_tabs_and_rooster_greetings(qtbot, tmp_path: Path) -> None:
    # No cat "paws" left in morning greetings
    assert all("paw" not in line.en.lower() for line in TIME_GREETINGS["morning"])

    store = Storage(tmp_path / "new_settings.db")
    try:
        dlg = SettingsWindow(store, AppSettings())
        qtbot.addWidget(dlg)
        assert dlg._tabs.count() == 5
        for i in range(5):
            assert isinstance(dlg._tabs.widget(i), QScrollArea)

        dlg._briefing_mode.setCurrentIndex(dlg._briefing_mode.findData("once"))
        dlg._briefing_toast.setChecked(False)
        dlg._study_silence_health.setChecked(True)
        dlg._reels_limit.setValue(15)
        dlg._reels_hotkey_enabled.setChecked(True)
        dlg._reels_hotkey_combo.setText("Ctrl+Alt+J")
        from PySide6.QtWidgets import QMessageBox

        with patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.Yes):
            dlg._eye_tracking_enabled.setChecked(True)
        dlg._eye_stare_sec.setValue(90)
        dlg._on_save()

        loaded = store.load_settings()
        assert loaded.startup_briefing_mode == "once"
        assert loaded.startup_briefing_toast is False
        assert loaded.study_silence_health_breaks is True
        assert loaded.reels_daily_limit == 15
        assert loaded.reels_hotkey_enabled is True
        assert loaded.reels_hotkey_combo == "Ctrl+Alt+J"
        assert loaded.eye_tracking_enabled is True
        assert loaded.eye_stare_seconds == 90

        # Invalid startup_briefing_mode safely repaired
        store._conn.execute("UPDATE settings SET value='broken' WHERE key='startup_briefing_mode'")
        store._conn.commit()
        repaired = store.load_settings()
        assert repaired.startup_briefing_mode == "off"
        assert "startup_briefing_mode" in store.repaired_settings
    finally:
        store.close()


def test_secondary_hotkey_unregister_primary_isolation() -> None:
    mgr = GlobalHotkeyManager(on_triggered=lambda: None)
    mgr._registered = True
    mgr._current_spec = "Ctrl+Alt+T"
    mgr._secondary[mgr.REELS_HOTKEY_ID] = ("Ctrl+Alt+R", lambda: None)
    with patch.object(mgr, "_unregister_id") as mock_unreg:
        mgr.unregister_primary()
        mock_unreg.assert_called_once_with(mgr.HOTKEY_ID)
    assert mgr.is_registered is False
    assert mgr.REELS_HOTKEY_ID in mgr._secondary
