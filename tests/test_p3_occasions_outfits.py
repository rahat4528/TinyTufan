"""Tests for time-of-day greetings, optional festivals, and procedural outfits."""

from datetime import date, datetime

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QImage, QPainter

from tinytufan.pet.animation import CatAnimator
from tinytufan.pet.cat_painter import CANVAS_HEIGHT, CANVAS_WIDTH, CatPainter
from tinytufan.pet.moods import Mood
from tinytufan.pet.occasions import (
    detect_festival,
    greeting_mood_hint,
    pick_startup_greeting,
    time_period,
)
from tinytufan.pet.outfits import OUTFITS
from tinytufan.storage.database import AppSettings, Storage
from tinytufan.ui.pet_window import PetWindow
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


def test_all_outfits_render_cleanly() -> None:
    cp = CatPainter()
    frame = CatAnimator().advance(0.1)
    for oid in OUTFITS:
        img = QImage(CANVAS_WIDTH, CANVAS_HEIGHT, QImage.Format.Format_ARGB32)
        img.fill(Qt.GlobalColor.transparent)
        p = QPainter(img)
        cp.paint(p, QRectF(0, 0, CANVAS_WIDTH, CANVAS_HEIGHT), frame, Mood.CONTENT, outfit_id=oid)
        p.end()
        assert img.pixelColor(CANVAS_WIDTH // 2, 120).alpha() > 100


def test_greeting_mood_hints() -> None:
    assert greeting_mood_hint("new_year") == "celebrate"
    assert greeting_mood_hint("pohela_boishakh") == "celebrate"
    assert greeting_mood_hint("eid") == "celebrate"
    assert greeting_mood_hint("morning") == "perk_up"
    assert greeting_mood_hint("evening") == "cozy"
    assert greeting_mood_hint("night") == "drowsy"
    assert greeting_mood_hint("afternoon") == "neutral"


def test_outfit_menu_and_settings_persistence(qtbot, tmp_path) -> None:
    storage = Storage(tmp_path / "tinytufan.db")
    try:
        settings = AppSettings(outfit="wizard_hat", festivals_enabled=False, eid_date="2027-03-10")
        storage.save_settings(settings)
        loaded = storage.load_settings()
        assert loaded.outfit == "wizard_hat"
        assert loaded.festivals_enabled is False
        assert loaded.eid_date == "2027-03-10"

        win = PetWindow()
        qtbot.addWidget(win)
        win.set_outfit("scarf")
        menu = win.build_context_menu()
        play_menu = next(a.menu() for a in menu.actions() if a.text() == "Play")
        outfit_menus = [a.menu() for a in play_menu.actions() if a.text() == "Outfits"]
        assert len(outfit_menus) == 1
        checked = [a.text() for a in outfit_menus[0].actions() if a.isChecked()]
        assert checked == ["Winter Scarf"]

        dlg = SettingsWindow(storage, loaded)
        qtbot.addWidget(dlg)
        assert dlg._outfit.currentData() == "wizard_hat"
        assert dlg._festivals.isChecked() is False
        assert dlg._eid_date.text() == "2027-03-10"
        collected = dlg._collect_settings()
        assert collected.outfit == "wizard_hat"
        assert collected.festivals_enabled is False
        assert collected.eid_date == "2027-03-10"
    finally:
        storage.close()
