"""Unit tests for SQLite storage and bilingual dialogue helpers."""

from datetime import datetime
from pathlib import Path

import pytest

from tinytufan.pet.dialogue import (
    is_apology_text,
    pick_app_comment,
    select_display_text,
)
from tinytufan.storage.database import AppSettings, Storage


def test_settings_roundtrip_and_defaults(tmp_path: Path) -> None:
    store = Storage(tmp_path / "test.db")
    try:
        defaults = store.load_settings()
        assert defaults.focus_minutes == 25
        assert defaults.break_minutes == 5
        assert defaults.water_interval_minutes == 60
        assert defaults.battery_low_percent == 20
        assert defaults.battery_full_percent == 100
        assert defaults.start_with_windows is False
        assert defaults.azure_speech_key == ""

        custom = AppSettings(
            language="bn",
            voice_enabled=False,
            focus_minutes=50,
            azure_speech_region="southeastasia",
            start_with_windows=True,
        )
        store.save_settings(custom)
        loaded = store.load_settings()
        assert loaded.language == "bn"
        assert loaded.voice_enabled is False
        assert loaded.focus_minutes == 50
        assert loaded.azure_speech_region == "southeastasia"
        assert loaded.start_with_windows is True
    finally:
        store.close()


def test_reminders_crud(tmp_path: Path) -> None:
    store = Storage(tmp_path / "test.db")
    try:
        r1 = store.add_reminder("Stretch legs", datetime(2026, 12, 28, 12, 0))
        r2 = store.add_reminder("Call mom", datetime(2026, 12, 28, 10, 0))

        active = store.list_reminders()
        assert [r.id for r in active] == [r2.id, r1.id]

        store.mark_reminder_completed(r2.id)
        assert [r.id for r in store.list_reminders()] == [r1.id]
        assert len(store.list_reminders(include_completed=True)) == 2

        store.delete_reminder(r1.id)
        assert len(store.list_reminders(include_completed=True)) == 1

        with pytest.raises(ValueError):
            store.add_reminder("   ", datetime(2026, 12, 28, 14, 0))
    finally:
        store.close()


def test_apology_matching_english_and_bangla() -> None:
    assert is_apology_text("sorry") is True
    assert is_apology_text("  SORRY!  ") is True
    assert is_apology_text("I am sorry") is True
    assert is_apology_text("দুঃখিত") is True
    assert is_apology_text("আমি দুঃখিত") is True
    assert is_apology_text("hello") is False


def test_app_comments_never_leak_process_name() -> None:
    secret_name = "secret_project_editor.exe"
    line = pick_app_comment(secret_name)
    assert secret_name not in line.en
    assert secret_name not in line.bn

    code_line = pick_app_comment("Code.exe")
    assert "code.exe" not in code_line.bn.lower()
    assert select_display_text(code_line, "en") == code_line.en
    assert select_display_text(code_line, "bn") == code_line.bn
    assert "\n" in select_display_text(code_line, "both")
