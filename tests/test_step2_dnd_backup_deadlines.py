"""Tests for Step 2: Do Not Disturb, Backup & Restore, and Exam/Deadline Countdown."""

import json
from datetime import date, datetime

import pytest

from tinytufan.features.deadlines import check_deadline_nudges, days_remaining, format_countdown_label
from tinytufan.features.dnd import is_dnd_active, is_in_quiet_window
from tinytufan.storage.backup import (
    EXCLUDED_SECRET_KEYS,
    BackupError,
    export_backup,
    restore_backup,
    validate_backup,
)
from tinytufan.storage.database import AppSettings, Storage
from tinytufan.ui.deadlines_dialog import DeadlinesDialog


def test_dnd_manual_and_scheduled_quiet_hours() -> None:
    s = AppSettings(dnd_enabled=False, dnd_schedule_enabled=True, dnd_start_hhmm="22:00", dnd_end_hhmm="07:00")
    assert is_in_quiet_window(datetime(2026, 12, 29, 23, 30), "22:00", "07:00") is True
    assert is_in_quiet_window(datetime(2026, 12, 29, 3, 15), "22:00", "07:00") is True
    assert is_in_quiet_window(datetime(2026, 12, 29, 12, 0), "22:00", "07:00") is False
    assert is_dnd_active(s, datetime(2026, 12, 29, 22, 5)) is True
    assert is_dnd_active(s, datetime(2026, 12, 29, 10, 0)) is False

    # Same-day window
    assert is_in_quiet_window(datetime(2026, 12, 29, 14, 0), "13:00", "15:00") is True
    assert is_in_quiet_window(datetime(2026, 12, 29, 16, 0), "13:00", "15:00") is False

    # Manual switch overrides schedule
    s_manual = AppSettings(dnd_enabled=True, dnd_schedule_enabled=False)
    assert is_dnd_active(s_manual, datetime(2026, 12, 29, 12, 0)) is True


def test_backup_excludes_keys_validates_and_saves_before_restore(tmp_path) -> None:
    db = tmp_path / "tinytufan.db"
    backup_file = tmp_path / "export.json"
    storage = Storage(db)
    try:
        storage.save_settings(
            AppSettings(
                language="bn",
                azure_speech_key="SECRET_AZURE_123",
                gemini_api_key="SECRET_GEMINI_456",
                update_github_token="SECRET_GH_789",
            )
        )
        storage.add_reminder("Drink tea", "2027-01-01T10:00:00")
        storage.add_todo("Finish homework")
        storage.add_deadline("Math Exam", "2027-01-05")
        storage.record_focus_session(25)

        export_backup(storage, backup_file)
        raw = json.loads(backup_file.read_text(encoding="utf-8"))
        for secret_key in EXCLUDED_SECRET_KEYS:
            assert secret_key not in raw["settings"]
        assert "SECRET_AZURE_123" not in backup_file.read_text(encoding="utf-8")
        assert "SECRET_GEMINI_456" not in backup_file.read_text(encoding="utf-8")
        assert "SECRET_GH_789" not in backup_file.read_text(encoding="utf-8")

        # Invalid backup file rejected safely
        bad = tmp_path / "bad.json"
        bad.write_text('{"format": "wrong"}', encoding="utf-8")
        with pytest.raises(BackupError):
            restore_backup(storage, bad)

        # Crafted Azure region host injection rejected safely
        evil = tmp_path / "evil.json"
        evil_payload = json.loads(backup_file.read_text(encoding="utf-8"))
        evil_payload["settings"]["azure_speech_region"] = "evil.example.com/x?y="
        evil.write_text(json.dumps(evil_payload), encoding="utf-8")
        with pytest.raises(BackupError, match="azure_speech_region"):
            restore_backup(storage, evil)

        # Mutate DB, then restore -> current data auto-saved AND local API keys preserved!
        storage.add_todo("New task before restore")
        safety = restore_backup(storage, backup_file, safety_dir=tmp_path)
        assert safety.exists()
        safety_data = json.loads(safety.read_text(encoding="utf-8"))
        assert len(safety_data["todos"]) == 2

        restored_s = storage.load_settings()
        assert restored_s.language == "bn"
        assert restored_s.azure_speech_key == "SECRET_AZURE_123"
        assert restored_s.gemini_api_key == "SECRET_GEMINI_456"
        assert restored_s.update_github_token == "SECRET_GH_789"
        assert len(storage.list_todos()) == 1
        assert len(storage.list_reminders()) == 1
        assert len(storage.list_deadlines()) == 1
        assert len(storage.list_focus_sessions()) == 1
    finally:
        storage.close()


def test_deadline_countdown_milestones_and_dialog(qtbot, tmp_path) -> None:
    storage = Storage(tmp_path / "tinytufan.db")
    try:
        today = date(2026, 12, 29)
        d7 = storage.add_deadline("Physics", "2027-01-05")
        d3 = storage.add_deadline("Chemistry", "2027-01-01")
        d1 = storage.add_deadline("Essay", "2026-12-30")
        d0 = storage.add_deadline("Demo", "2026-12-29")
        d5 = storage.add_deadline("Not milestone", "2027-01-03")

        assert days_remaining(d7.due_date, today) == 7
        assert format_countdown_label(d0.due_date, today) == "TODAY!"
        assert format_countdown_label(d1.due_date, today) == "1 day left"

        nudges = check_deadline_nudges(storage.list_deadlines(include_completed=False), today)
        titles = {d.title: left for d, left in nudges}
        assert titles == {"Physics": 7, "Chemistry": 3, "Essay": 1, "Demo": 0}
        assert d5.title not in titles

        # Mark nudged -> no duplicate nudge on same milestone
        storage.mark_deadline_nudged(d7.id, 7)
        nudges2 = check_deadline_nudges(storage.list_deadlines(include_completed=False), today)
        assert "Physics" not in {d.title for d, _ in nudges2}

        dlg = DeadlinesDialog(storage)
        qtbot.addWidget(dlg)
        assert dlg._list.count() == 5
        dlg._title_input.setText("Biology")
        dlg._on_add()
        assert dlg._list.count() == 6
    finally:
        storage.close()
