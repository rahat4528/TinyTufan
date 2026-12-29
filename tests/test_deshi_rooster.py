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
    # Within 20s -> automatic crow blocked
    assert mgr.pick_clip("crow", now_s=25.0) is None
    # After 20s -> allowed and picks a different variation
    c2 = mgr.pick_clip("crow", now_s=31.0)
    assert c2 is not None and c2 != c1
    # Manual Crow now! (force=True) plays immediately even within the 20s gap
    c_manual = mgr.pick_clip("crow", now_s=35.0, force=True)
    assert c_manual is not None and c_manual != c2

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
    top_labels = [a.text() for a in menu.actions() if not a.isSeparator()]
    assert "Crow now!" in top_labels


def test_rooster_missing_notice_once_and_no_synthetic_audio(tmp_path) -> None:
    empty = tmp_path / "empty_sounds"
    empty.mkdir()
    mgr = RoosterSoundManager(empty)
    msg1 = mgr.missing_notice_once("crow")
    assert msg1 is not None and "crow_1.wav" in msg1 and "cluck_1..2.wav" in msg1
    # Shown only once per sound kind
    assert mgr.missing_notice_once("crow") is None
    assert mgr.pick_clip("crow", 100.0) is None


def test_rooster_full_app_features_integration(qtbot, tmp_path) -> None:
    """Verify rooster works with drag, fall, perch, moods, apology, games, reminders, focus, DND, size, reduced motion."""
    from datetime import datetime
    from PySide6.QtCore import QPointF
    from PySide6.QtGui import QMouseEvent
    from tinytufan.features.dnd import is_dnd_active
    from tinytufan.features.scheduler import FeatureScheduler
    from tinytufan.pet.moods import Mood
    from tinytufan.pet.states import PetState
    from tinytufan.storage.database import AppSettings, Storage

    storage = Storage(tmp_path / "tinytufan.db")
    t = [0.0]
    try:
        settings = AppSettings(skin=ROOSTER_SKIN_ID, focus_minutes=1, dnd_enabled=False)
        storage.save_settings(settings)
        win = PetWindow(clock=lambda: t[0])
        qtbot.addWidget(win)
        win.set_skin(ROOSTER_SKIN_ID)

        # Size slider (60..180%)
        win.set_scale_percent(140)
        assert win.scale_percent == 140
        assert win.width() > 120
        win.set_scale_percent(100)

        # Reduced motion propagates to rooster animator too
        win.set_reduced_motion(True)
        assert win._rooster_animator.reduced_motion is True
        win.set_reduced_motion(False)

        # Drag & perch
        press = QMouseEvent(QMouseEvent.Type.MouseButtonPress, QPointF(60, 60), QPointF(300, 300), Qt.MouseButton.LeftButton, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
        win.mousePressEvent(press)
        assert win.physics.state == PetState.DRAGGED
        move = QMouseEvent(QMouseEvent.Type.MouseMove, QPointF(60, 60), QPointF(340, 260), Qt.MouseButton.NoButton, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
        win.mouseMoveEvent(move)
        release = QMouseEvent(QMouseEvent.Type.MouseButtonRelease, QPointF(60, 60), QPointF(340, 260), Qt.MouseButton.LeftButton, Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier)
        win.mouseReleaseEvent(release)
        assert win.physics.state == PetState.PERCHED

        # Drop to taskbar (fall + landing)
        win.physics.drop_to_taskbar()
        assert win.physics.state == PetState.FALLING
        for _ in range(120):
            t[0] += 0.03
            win._on_tick()
        assert win.physics.state in (PetState.PERCHED, PetState.DIZZY, PetState.RECOVERING)

        # Moods, upset refuses games, apology restores games
        win.mood_engine.trigger_upset()
        win.physics.mood = Mood.UPSET
        assert win.mood_engine.can_play_games is False
        win.accept_apology()
        assert win.mood_engine.can_play_games is True
        assert win.mood_engine.is_upset is False

        # Focus timer, reminders, and DND
        sched = FeatureScheduler(settings=settings, clock=lambda: t[0], now_fn=lambda: datetime(2026, 12, 29, 10, 0))
        storage.add_reminder("Feed rooster", "2026-12-29T09:59:00")
        sched.start_focus()
        assert sched.focus_phase == "focus"
        t[0] += 61.0
        evs = sched.poll(reminders=storage.list_reminders(include_completed=False))
        kinds = {e.kind for e in evs}
        assert "focus_done" in kinds
        assert "reminder" in kinds

        settings.dnd_enabled = True
        assert is_dnd_active(settings) is True
        win.set_dnd(True)
        # Missing rooster WAV never triggers sound while DND is active (still no synthetic audio)
        assert win._rooster_sounds.list_clips("crow") == [] or win.trigger_rooster_sound("crow") is None
    finally:
        storage.close()
