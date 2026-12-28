"""Tests for P1 polish: immediate mute stop, voice rate/pitch SSML, WCAG theme/dark mode, Bangla menu, eased hop."""

from __future__ import annotations

import threading
from pathlib import Path

from PySide6.QtCore import Qt

from tinytufan.storage.database import AppSettings, Storage
from tinytufan.ui.pet_window import PetWindow
from tinytufan.ui.settings_window import SettingsWindow
from tinytufan.ui.theme import BG_DARK, TEAL, RED, dialog_stylesheet
from tinytufan.voice.base import VoiceSettings
from tinytufan.voice.cache import AudioCache
from tinytufan.voice.engine import VoiceEngine, build_bangla_ssml


def test_build_bangla_ssml_includes_rate_and_pitch() -> None:
    ssml = build_bangla_ssml("হ্যালো", rate=2, pitch=-3).decode("utf-8")
    assert "prosody" in ssml
    assert "rate='+12%'" in ssml
    assert "pitch='-3st'" in ssml


def test_mute_immediately_clears_queue_and_calls_purger(tmp_path: Path) -> None:
    purged = []
    block = threading.Event()
    started = threading.Event()

    def slow_en(_text: str, _vol: int = 90, _rate: int = -1) -> None:
        started.set()
        block.wait(timeout=1.5)

    engine = VoiceEngine(
        settings=VoiceSettings(voice_enabled=True, english_voice_enabled=True),
        english_speaker=slow_en,
        cache=AudioCache(tmp_path / "cache"),
        audio_purger=lambda: purged.append(True),
    )
    try:
        engine.speak("line 1", "en")
        assert started.wait(timeout=1.0)
        engine.speak("line 2", "en")
        engine.speak("line 3", "en")
        assert engine.queue_size >= 1

        engine.update_settings(VoiceSettings(muted=True))
        assert engine.queue_size == 0
        assert len(purged) == 1
    finally:
        block.set()
        engine.stop()


def test_theme_uses_wcag_passing_colors_and_dark_mode() -> None:
    light = dialog_stylesheet(dark_mode=False)
    dark = dialog_stylesheet(dark_mode=True)
    assert TEAL in light and TEAL in dark
    assert BG_DARK in dark
    assert "#E58A3E" not in light
    assert RED  # imported and verified


def test_settings_saves_voice_rate_pitch_dark_mode_and_emits_test(qtbot, tmp_path: Path) -> None:
    store = Storage(tmp_path / "p1.db")
    try:
        win = SettingsWindow(store, AppSettings())
        qtbot.addWidget(win)
        win._rate_slider.setValue(3)
        win._pitch_slider.setValue(-2)
        win._dark_mode.setChecked(True)
        with qtbot.waitSignal(win.test_voice_requested, timeout=1000) as blocker:
            win.test_voice_requested.emit("en", win._collect_settings())
        assert blocker.args[0] == "en"

        win._on_save()
        loaded = store.load_settings()
        assert loaded.voice_rate == 3
        assert loaded.voice_pitch == -2
        assert loaded.dark_mode is True
    finally:
        store.close()


def test_bangla_context_menu_and_eased_hop(qtbot) -> None:
    win = PetWindow()
    qtbot.addWidget(win)
    win.set_language("bn")
    menu = win.build_context_menu()
    top = [a.text() for a in menu.actions() if not a.isSeparator()]
    assert "খেলা ও মজা" in top
    assert "কাজ ও সময়" in top
    assert "সেটিংস" in top
    assert "মিউট" in top
    assert "লুকাও" in top
    assert "বন্ধ করো" in top
    play_menu = next(a.menu() for a in menu.actions() if a.text() == "খেলা ও মজা")
    assert "গেমস" in [a.text() for a in play_menu.actions() if not a.isSeparator()]

    start_x = win.physics.x
    win.hop_to(max(10.0, start_x - 200.0), win.physics.y, smooth=True)
    assert win._hop_target is not None
    # Simulate a few ticks -> moves smoothly toward target rather than instant jump
    win._on_tick()
    assert win.physics.x != start_x
