"""Tests for the optional Bangladeshi Deshi rooster character pack, animations, and audio sync."""

import math
import random
import struct
import wave
from pathlib import Path

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QImage, QPainter

from tinytufan.pet.rooster_animation import RoosterAnimator
from tinytufan.pet.rooster_painter import RoosterPainter
from tinytufan.ui.pet_window import ROOSTER_SKIN_ID, PetWindow
from tinytufan.voice.animal_audio import RoosterSoundManager, compute_wav_envelope


def _write_test_wav(path: Path, seconds: float = 0.5, rate: int = 8000) -> None:
    n = int(seconds * rate)
    frames = bytearray()
    for i in range(n):
        amp = int(12000 * math.sin(2.0 * math.pi * 440.0 * i / rate)) if i > n // 4 else 0
        frames += struct.pack("<h", amp)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(rate)
        wf.writeframes(bytes(frames))


def test_rooster_actions_blending_and_crow_beak() -> None:
    anim = RoosterAnimator(rng=random.Random(7))
    seen: set[str] = set()
    for _ in range(1000):
        fr = anim.advance(0.05)
        seen.add(fr.action)
    assert {"idle", "walk", "forage", "crow"}.issubset(seen)

    anim.trigger_action("crow", duration=3.0)
    mid_crow = None
    for _ in range(30):
        mid_crow = anim.advance(0.05)
    assert mid_crow is not None
    assert mid_crow.neck_stretch > 0.7
    assert mid_crow.chest_puff > 0.7
    assert mid_crow.beak_open > 0.2

    # Proximity reaction looks and hurries away
    assert anim.react_to_proximity(cursor_left_of_rooster=True) is False  # waits during crow
    anim.trigger_action("idle", duration=2.0)
    assert anim.react_to_proximity(cursor_left_of_rooster=True) is True
    assert anim.action == "react"


def test_rooster_sound_variations_20s_cooldown_and_envelope(tmp_path) -> None:
    for i in range(1, 4):
        _write_test_wav(tmp_path / f"crow_{i}.wav", seconds=0.4)
    _write_test_wav(tmp_path / "cluck_1.wav", seconds=0.2)
    _write_test_wav(tmp_path / "alarm_1.wav", seconds=0.2)

    mgr = RoosterSoundManager(tmp_path, rng=random.Random(42))
    assert mgr.has_real_crow_recordings is True
    assert len(mgr.list_clips("crow")) == 3
    assert len(mgr.list_clips("cluck")) == 1
    assert len(mgr.list_clips("alarm")) == 1

    c1 = mgr.pick_clip("crow", now_s=10.0)
    assert c1 is not None
    # Within 20s -> blocked
    assert mgr.pick_clip("crow", now_s=25.0) is None
    # After 20s -> allowed and picks a different variation
    c2 = mgr.pick_clip("crow", now_s=31.0)
    assert c2 is not None and c2 != c1

    dur, env = compute_wav_envelope(c1, buckets=10)
    assert 0.35 <= dur <= 0.45
    assert env[0] < 0.1  # leading silence
    assert max(env) >= 0.99  # normalized peak
    assert mgr.sample_beak_open(c1, 0.3) is not None
    assert mgr.sample_beak_open(c1, 1.0) is None


def test_rooster_renders_and_switches_in_pet_window(qtbot) -> None:
    rp = RoosterPainter()
    frame = RoosterAnimator().advance(0.2)
    img = QImage(180, 220, QImage.Format.Format_ARGB32)
    img.fill(Qt.GlobalColor.transparent)
    p = QPainter(img)
    rp.paint(p, QRectF(0, 0, 180, 220), frame)
    p.end()
    assert img.pixelColor(95, 130).alpha() > 150

    win = PetWindow()
    qtbot.addWidget(win)
    win.set_skin(ROOSTER_SKIN_ID)
    assert win.trigger_rooster_crow() is True
    menu = win.build_context_menu()
    play_menu = next(a.menu() for a in menu.actions() if a.text() == "Play")
    assert "Crow (Deshi Rooster)" in [a.text() for a in play_menu.actions() if not a.isSeparator()]
