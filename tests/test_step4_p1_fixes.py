"""Regression tests for Step 4 (DND AI gating, WAV volume scaling, non-clobbering notices)."""

from __future__ import annotations

import array
import io
import math
import struct
import sys
import wave
from pathlib import Path
from unittest.mock import patch

import tinytufan.app.bootstrap as bootstrap_mod
from tinytufan.features.dnd import is_dnd_active
from tinytufan.pet.dialogue import BilingualLine
from tinytufan.storage.database import AppSettings
from tinytufan.ui.pet_window import PetWindow
from tinytufan.ui.settings_window import SettingsWindow
from tinytufan.voice.animal_audio import RoosterSoundManager


def _make_tone_wav(amplitude: int = 16000, samples_count: int = 800) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(8000)
        pcm = array.array(
            "h",
            (int(amplitude * math.sin(2.0 * math.pi * 440.0 * i / 8000.0)) for i in range(samples_count)),
        )
        wf.writeframes(pcm.tobytes())
    return buf.getvalue()


def test_rooster_sound_manager_volume_scaling_and_source_integrity(tmp_path: Path) -> None:
    """RoosterSoundManager scales playback amplitude by volume without modifying source WAV."""
    wav_path = tmp_path / "crow_1.wav"
    original_bytes = _make_tone_wav(amplitude=16000)
    wav_path.write_bytes(original_bytes)

    mgr = RoosterSoundManager(tmp_path)
    assert mgr.has_real_crow_recordings is True

    # Mute and volume=0 suppress playback cleanly
    assert mgr.play_async(wav_path, muted=True, volume=90) is False
    assert mgr.play_async(wav_path, muted=False, volume=0) is False

    if sys.platform == "win32":
        played_paths: list[str] = []

        def fake_play_sound(sound_path: str | None, flags: int) -> None:
            if sound_path is not None:
                played_paths.append(sound_path)

        with patch("winsound.PlaySound", side_effect=fake_play_sound):
            assert mgr.play_async(wav_path, muted=False, volume=25) is True

        assert len(played_paths) == 1
        scaled_path = Path(played_paths[0])
        assert scaled_path != wav_path
        with wave.open(str(scaled_path), "rb") as wf:
            raw = wf.readframes(wf.getnframes())
        peak = max(abs(x) for (x,) in struct.iter_unpack("<h", raw))
        # Expect ~25% of 16000 (~4000)
        assert 3500 <= peak <= 4500
        # Original file stays byte-identical
        assert wav_path.read_bytes() == original_bytes


def test_pet_window_passes_volume_to_rooster_sound(qtbot, tmp_path: Path) -> None:
    """PetWindow.set_volume routes live volume into RoosterSoundManager.play_async."""
    wav_path = tmp_path / "crow_1.wav"
    wav_path.write_bytes(_make_tone_wav(amplitude=12000))

    win = PetWindow()
    qtbot.addWidget(win)
    win._rooster_sounds = RoosterSoundManager(tmp_path)
    win.set_volume(42)

    captured: list[tuple[bool, int]] = []

    def fake_play(path: Path, muted: bool = False, volume: int = 90) -> bool:
        captured.append((muted, volume))
        return True

    win._rooster_sounds.play_async = fake_play  # type: ignore[method-assign]
    notice = win.trigger_rooster_sound("crow")
    assert notice is None
    assert captured == [(False, 42)]


def test_missing_sound_notice_appends_without_clobbering_message(qtbot, tmp_path: Path) -> None:
    """When rooster-sounds/ has no WAVs, missing notice appends once without overwriting message."""
    win = PetWindow()
    qtbot.addWidget(win)
    win._rooster_sounds = RoosterSoundManager(tmp_path)

    shown: list[str] = []
    line = BilingualLine("Good morning! Time for water.", "সুপ্রভাত! পানি খাওয়ার সময় হয়েছে।")

    for _ in range(2):
        display_text = line.en
        missing_msg = win.trigger_rooster_sound("cluck")
        if missing_msg:
            display_text = f"{display_text}\n({missing_msg})"
        shown.append(display_text)

    assert shown[0].startswith("Good morning! Time for water.\n(No real cluck WAV found.")
    assert shown[1] == "Good morning! Time for water."


def test_ai_reply_respects_dnd_and_sound_tab_byo_label(qtbot, tmp_path: Path) -> None:
    """AI replies go through say() / DND gate and Sound tab clearly notes bring-your-own WAVs."""
    # Verify DND gate stops say()-style routing
    settings = AppSettings(dnd_enabled=True)
    called: list[str] = []

    def guarded_ai_reply(text: str) -> None:
        if is_dnd_active(settings):
            return
        called.append(text)

    guarded_ai_reply("Hello from Gemini!")
    assert called == []

    # Live check against bootstrap source: open_ai_chat uses say() instead of raw bubble/voice calls
    src = Path(bootstrap_mod.__file__).read_text(encoding="utf-8")
    start = src.index("def open_ai_chat()")
    end = src.index("def on_pet_clicked()")
    ai_block = src[start:end]
    assert "say(BilingualLine(text, text)" in ai_block
    assert "bubble.show_message" not in ai_block
    assert "voice.speak" not in ai_block

    # Sound tab clearly informs user about BYO WAVs when folder is empty
    from tinytufan.storage.database import Storage

    storage = Storage(tmp_path / "db.sqlite")
    try:
        dlg = SettingsWindow(storage, storage.load_settings())
        qtbot.addWidget(dlg)
        sound_tab = dlg._tabs.widget(1)
        labels_text = " ".join(lbl.text() for lbl in sound_tab.findChildren(type(dlg._volume_label)))
        assert "Real Rooster WAVs found:" in labels_text
        assert "No synthetic" in labels_text
    finally:
        storage.close()
