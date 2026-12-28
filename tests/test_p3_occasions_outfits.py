"""Tests for time-of-day greetings, optional festivals, and simple Settings tabs."""

from datetime import date, datetime

from tinytufan.pet.occasions import (
    detect_festival,
    greeting_mood_hint,
    pick_startup_greeting,
    time_period,
)
from tinytufan.storage.database import AppSettings, Storage
from tinytufan.ui.settings_window import SettingsWindow


def test_time_of_day_periods_and_greetings() -> None:
    assert time_period(datetime(2026, 12, 28, 8, 0)) == "morning"
    assert time_period(datetime(2026, 12, 28, 14, 0)) == "afternoon"
    assert time_period(datetime(2026, 12, 28, 19, 0)) == "evening"
    assert time_period(datetime(2026, 12, 28, 23, 0)) == "night"

    line, tag = pick_startup_greeting(datetime(2026, 12, 28, 8, 0))
    assert tag == "morning"
    assert line.en and line.bn


def test_optional_festivals_new_year_boishakh_and_eid() -> None:
    assert detect_festival(date(2027, 1, 1)) == "new_year"
    assert detect_festival(date(2027, 4, 14)) == "pohela_boishakh"
    assert detect_festival(date(2027, 3, 10), eid_date_iso="2027-03-10") == "eid"
    assert detect_festival(date(2027, 3, 11), eid_date_iso="2027-03-10") is None

    # Disabled festivals fall back to time-of-day greeting
    line, tag = pick_startup_greeting(datetime(2027, 1, 1, 9, 0), festivals_enabled=False)
    assert tag == "morning"
    assert line.en


def test_greeting_mood_hints() -> None:
    assert greeting_mood_hint("new_year") == "celebrate"
    assert greeting_mood_hint("pohela_boishakh") == "celebrate"
    assert greeting_mood_hint("eid") == "celebrate"
    assert greeting_mood_hint("morning") == "perk_up"
    assert greeting_mood_hint("evening") == "cozy"
    assert greeting_mood_hint("night") == "drowsy"
    assert greeting_mood_hint("afternoon") == "neutral"


def test_settings_festival_persistence_and_five_clean_tabs(qtbot, tmp_path) -> None:
    storage = Storage(tmp_path / "tinytufan.db")
    try:
        settings = AppSettings(festivals_enabled=False, eid_date="2027-03-10")
        storage.save_settings(settings)
        loaded = storage.load_settings()
        assert loaded.festivals_enabled is False
        assert loaded.eid_date == "2027-03-10"
        assert loaded.skin == "deshi_rooster"

        from PySide6.QtWidgets import QScrollArea

        dlg = SettingsWindow(storage, loaded)
        qtbot.addWidget(dlg)
        assert dlg._tabs.count() == 5
        labels = [dlg._tabs.tabText(i).replace("&&", "&") for i in range(5)]
        assert labels == ["General", "Sound", "Focus & Alerts", "Reminders", "Extras & Backup"]
        for i in range(5):
            assert isinstance(dlg._tabs.widget(i), QScrollArea), f"Tab {i} ({labels[i]}) is not scrollable!"
        assert dlg._festivals.isChecked() is False
        assert dlg._eid_date.text() == "2027-03-10"
        collected = dlg._collect_settings()
        assert collected.festivals_enabled is False
        assert collected.eid_date == "2027-03-10"
    finally:
        storage.close()
