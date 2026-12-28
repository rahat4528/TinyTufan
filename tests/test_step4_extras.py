"""Tests for Step 4: daily summary, global hotkey parser, and bubble font size w/ long Bangla."""

from datetime import date, datetime

from PySide6.QtCore import QRect

from tinytufan.app.hotkey import MOD_ALT, MOD_CONTROL, MOD_SHIFT, parse_hotkey
from tinytufan.features.daily_summary import build_daily_summary, is_summary_due
from tinytufan.storage.database import AppSettings, Storage
from tinytufan.ui.settings_window import SettingsWindow
from tinytufan.ui.speech_bubble import SpeechBubble


def test_daily_summary_due_and_counts(tmp_path) -> None:
    storage = Storage(tmp_path / "tinytufan.db")
    try:
        s = AppSettings(daily_summary_enabled=True, daily_summary_time="20:00", last_summary_date="")
        assert is_summary_due(s, datetime(2026, 12, 29, 19, 59)) is False
        assert is_summary_due(s, datetime(2026, 12, 29, 20, 5)) is True
        s.last_summary_date = "2026-12-29"
        assert is_summary_due(s, datetime(2026, 12, 29, 21, 0)) is False
        s.daily_summary_enabled = False
        s.last_summary_date = ""
        assert is_summary_due(s, datetime(2026, 12, 29, 21, 0)) is False

        today = datetime(2026, 12, 29, 20, 0)
        storage.record_focus_session(25, ended_at=today)
        storage.record_focus_session(15, ended_at=today)
        t1 = storage.add_todo("Read chapter 3", created_at=today)
        t2 = storage.add_todo("Old task", created_at=datetime(2026, 12, 20, 10, 0))
        storage.set_todo_completed(t1.id, True, when=today)
        storage.set_todo_completed(t2.id, True, when=datetime(2026, 12, 20, 12, 0))

        line = build_daily_summary(storage, today=date(2026, 12, 29))
        assert "40 min focused" in line.en
        assert "1 task(s) completed" in line.en
        assert "৪০" in line.bn or "40" in line.bn
    finally:
        storage.close()


def test_parse_hotkey_variants() -> None:
    assert parse_hotkey("Ctrl+Alt+T") == (MOD_CONTROL | MOD_ALT, ord("T"))
    assert parse_hotkey("Ctrl+Shift+F9") == (MOD_CONTROL | MOD_SHIFT, 0x70 + 8)
    assert parse_hotkey("ctrl + alt + 5") == (MOD_CONTROL | MOD_ALT, ord("5"))
    assert parse_hotkey("T") is None
    assert parse_hotkey("Ctrl+Unknown") is None
    assert parse_hotkey("") is None


def test_bubble_font_size_and_long_bangla_clamping(qtbot, tmp_path) -> None:
    bubble = SpeechBubble(font_size=14)
    qtbot.addWidget(bubble)
    assert bubble.font_size == 14
    bubble.set_font_size(30)
    assert bubble.font_size == 18  # safely clamped

    long_bn = "আজকে অনেক সুন্দর একটা দিন! " * 25
    bubble.show_message(long_bn, QRect(100, 100, 180, 220), duration_ms=0)
    assert bubble.text.endswith("…")
    assert bubble.width() <= 400
    assert bubble.height() <= 900

    storage = Storage(tmp_path / "tinytufan.db")
    try:
        s = AppSettings(bubble_font_size=14, daily_summary_enabled=False, hotkey_combo="Ctrl+Shift+K")
        storage.save_settings(s)
        loaded = storage.load_settings()
        assert loaded.bubble_font_size == 14
        assert loaded.daily_summary_enabled is False
        assert loaded.hotkey_combo == "Ctrl+Shift+K"

        dlg = SettingsWindow(storage, loaded)
        collected = dlg._collect_settings()
        assert collected.bubble_font_size == 14
        assert collected.daily_summary_enabled is False
        assert collected.hotkey_combo == "Ctrl+Shift+K"
    finally:
        storage.close()
