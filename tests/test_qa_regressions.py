"""QA regression and edge-case tests verifying every discovered bug fix."""

from __future__ import annotations

import threading
from pathlib import Path
from unittest.mock import patch
import urllib.error

import pytest
from PySide6.QtCore import QPointF, QRect, Qt
from PySide6.QtGui import QGuiApplication, QMouseEvent

from tinytufan.features.scheduler import FeatureScheduler
from tinytufan.games.logic import GuessMyNumber, RockPaperScissors, RpsChoice
from tinytufan.monitors.system import BatteryStatus
from tinytufan.pet.moods import Mood
from tinytufan.pet.physics import PetPhysics, ScreenRect
from tinytufan.pet.states import PetState
from tinytufan.storage.database import AppSettings, Storage
from tinytufan.ui.game_panels import CatchMeDialog, GuessNumberDialog, RpsDialog
from tinytufan.ui.pet_window import PetWindow
from tinytufan.ui.speech_bubble import SpeechBubble
from tinytufan.voice.base import VoiceSettings, sanitize_bangla_text
from tinytufan.voice.cache import AudioCache
from tinytufan.voice.engine import AzureAuthError, VoiceEngine, synthesize_azure_bangla
from tinytufan.games.logic import CatchMeGame


def _mouse_event(ev_type, pos: QPointF, buttons=Qt.MouseButton.LeftButton) -> QMouseEvent:
    return QMouseEvent(
        ev_type,
        pos,
        pos,
        Qt.MouseButton.LeftButton,
        buttons,
        Qt.KeyboardModifier.NoModifier,
    )


def test_real_qt_double_click_sequence_tumbles_from_perched(qtbot) -> None:
    """Regression: Qt always emits mousePressEvent right before mouseDoubleClickEvent."""
    win = PetWindow()
    qtbot.addWidget(win)
    assert win.physics.state == PetState.PERCHED

    pos = QPointF(100.0, 100.0)
    win.mousePressEvent(_mouse_event(QMouseEvent.Type.MouseButtonPress, pos))
    win.mouseReleaseEvent(_mouse_event(QMouseEvent.Type.MouseButtonRelease, pos, Qt.MouseButton.NoButton))
    win.mousePressEvent(_mouse_event(QMouseEvent.Type.MouseButtonPress, pos))
    win.mouseDoubleClickEvent(_mouse_event(QMouseEvent.Type.MouseButtonDblClick, pos))

    assert win.physics.state == PetState.TUMBLING
    assert win.physics.mood == Mood.UPSET
    assert win.mood_engine.is_upset is True


def test_double_click_while_dizzy_does_not_stick_in_dragged(qtbot) -> None:
    """Regression: disallowed double-click must restore prior state, never stick in DRAGGED."""
    win = PetWindow()
    qtbot.addWidget(win)
    win.physics.state = PetState.DIZZY

    pos = QPointF(100.0, 100.0)
    win.mousePressEvent(_mouse_event(QMouseEvent.Type.MouseButtonPress, pos))
    win.mouseDoubleClickEvent(_mouse_event(QMouseEvent.Type.MouseButtonDblClick, pos))

    assert win.physics.state == PetState.DIZZY
    assert win.physics.state != PetState.DRAGGED


def test_rapid_clicks_and_drags_stay_on_screen(qtbot) -> None:
    win = PetWindow()
    qtbot.addWidget(win)
    avail = QGuiApplication.primaryScreen().availableGeometry()

    for i in range(60):
        pos = QPointF(float(80 + (i % 5) * 10), float(90 + (i % 4) * 10))
        win.mousePressEvent(_mouse_event(QMouseEvent.Type.MouseButtonPress, pos))
        win.mouseMoveEvent(_mouse_event(QMouseEvent.Type.MouseMove, pos + QPointF(3.0, 2.0)))
        win.mouseReleaseEvent(_mouse_event(QMouseEvent.Type.MouseButtonRelease, pos, Qt.MouseButton.NoButton))

    assert win.x() >= avail.left()
    assert win.x() <= avail.right() - win.width() + 2


def test_corrupted_sqlite_database_recovers_cleanly(tmp_path: Path) -> None:
    db_path = tmp_path / "tinytufan.db"
    db_path.write_bytes(b"NOT A VALID SQLITE DATABASE AT ALL!!!")

    store = Storage(db_path)
    try:
        assert store.recovered_from_corruption is True
        assert db_path.with_suffix(".db.corrupt").exists()
        defaults = store.load_settings()
        assert defaults.focus_minutes == 25
        store.save_settings(AppSettings(focus_minutes=30))
        assert store.load_settings().focus_minutes == 30
    finally:
        store.close()


def test_azure_http_401_raises_auth_error_and_notifies_once(tmp_path: Path) -> None:
    err = urllib.error.HTTPError(
        url="https://eastus.tts.speech.microsoft.com/cognitiveservices/v1",
        code=401,
        msg="Unauthorized",
        hdrs=None,  # type: ignore[arg-type]
        fp=None,
    )
    with patch("urllib.request.urlopen", side_effect=err):
        with pytest.raises(AzureAuthError):
            synthesize_azure_bangla("হ্যালো", "bad-key", "EASTUS")

    notices: list[str] = []
    done = threading.Event()
    calls = 0

    def rejecting_synth(text: str, key: str, region: str) -> bytes:
        nonlocal calls
        calls += 1
        if calls == 2:
            done.set()
        raise AzureAuthError("HTTP 401")

    engine = VoiceEngine(
        settings=VoiceSettings(azure_speech_key="bad", azure_speech_region="eastus"),
        bangla_synthesizer=rejecting_synth,
        cache=AudioCache(tmp_path / "cache"),
        error_notifier=lambda code, _msg: notices.append(code),
    )
    try:
        engine.speak("হ্যালো", "bn")
        engine.speak("আবার", "bn")
        assert done.wait(timeout=3.0)
    finally:
        engine.stop()

    assert notices == ["auth_error"]


def test_long_bangla_text_bubble_stays_within_screen(qtbot) -> None:
    bubble = SpeechBubble()
    qtbot.addWidget(bubble)
    avail = QGuiApplication.primaryScreen().availableGeometry()
    long_bn = ("হ্যালো বন্ধু, আমি তুফান! আজকের দিনটা খুব সুন্দর। " * 40).strip()

    bubble.show_message(long_bn, QRect(avail.right() - 40, avail.bottom() - 40, 120, 120), duration_ms=0)
    geo = bubble.geometry()
    assert len(bubble.text) <= 360
    assert bubble.text.endswith("…")
    assert geo.left() >= avail.left()
    assert geo.right() <= avail.right()
    assert geo.top() >= avail.top()
    assert geo.bottom() <= avail.bottom()
    bubble.hide()


def test_privacy_sanitizer_strips_paths_and_filenames() -> None:
    dirty = r"দেখো report.docx এবং C:\Secret\plan.pdf আর \\srv\share\notes.txt ও app.py ও tool.exe"
    clean = sanitize_bangla_text(dirty, blocked_terms=["SecretApp"])
    for forbidden in ("report.docx", "plan.pdf", "notes.txt", "app.py", "tool.exe", "C:\\"):
        assert forbidden not in clean
    assert "দেখো" in clean


def test_moved_taskbar_and_paw_ledge_preserved() -> None:
    # Taskbar on top (top=48, full bottom=1080)
    top_bar = ScreenRect(0.0, 48.0, 1920.0, 1080.0)
    phys = PetPhysics(220, 260, [top_bar], start_x=500, start_y=10.0)
    assert phys.y >= 48.0
    phys.drop_to_taskbar()
    for _ in range(300):
        phys.step(1.0 / 60.0)
    expected_floor = top_bar.bottom - phys.height + PetPhysics.FOOT_PADDING
    assert abs(phys.y - expected_floor) < 0.01
    # ensure_on_screen must preserve paw resting spot
    phys.ensure_on_screen()
    assert abs(phys.y - expected_floor) < 0.01

    # Taskbar on left (left=72)
    left_bar = ScreenRect(72.0, 0.0, 1920.0, 1080.0)
    phys_left = PetPhysics(220, 260, [left_bar], start_x=0.0, start_y=200.0)
    assert phys_left.x >= 72.0


def test_sleep_past_focus_and_break_ends_cleanly() -> None:
    t = [0.0]
    sched = FeatureScheduler(AppSettings(focus_minutes=25, break_minutes=5), clock=lambda: t[0])
    sched.start_focus()
    # Sleep 2 hours (past both focus and break)
    t[0] += 2 * 3600
    events = sched.poll()
    kinds = [e.kind for e in events]
    assert "wake" in kinds
    assert "focus_done" in kinds
    assert sched.focus_phase is None


def test_battery_exact_thresholds_and_discharging_100() -> None:
    t = [0.0]
    sched = FeatureScheduler(AppSettings(battery_low_percent=20, battery_full_percent=100), clock=lambda: t[0])
    # 100% NOT charging should NOT trigger battery_full
    assert sched.poll(battery=BatteryStatus(percent=100.0, charging=False)) == []
    # Exact 20% discharging triggers battery_low
    assert [e.kind for e in sched.poll(battery=BatteryStatus(percent=20.0, charging=False))] == ["battery_low"]
    # Exact 100% charging triggers battery_full
    assert [e.kind for e in sched.poll(battery=BatteryStatus(percent=100.0, charging=True))] == ["battery_full"]


def test_rps_covers_win_loss_draw_and_guess_boundaries() -> None:
    seen = set()
    for seed in range(30):
        import random
        rps = RockPaperScissors(rng=random.Random(seed))
        seen.add(rps.play(RpsChoice.ROCK).outcome)
    assert seen == {"win", "lose", "draw"}

    import random
    g = GuessMyNumber(1, 100, max_attempts=7, rng=random.Random(7))
    assert g.guess(0).outcome == "invalid"
    assert g.guess(101).outcome == "invalid"
    assert g.guess(1).outcome in {"low", "correct"}
    assert g.guess(100).outcome in {"high", "correct"}


def test_game_panels_close_safely_midway(qtbot) -> None:
    rps = RpsDialog()
    guess = GuessNumberDialog()
    catch = CatchMeDialog(CatchMeGame())
    for dlg in (rps, guess, catch):
        qtbot.addWidget(dlg)
        dlg.show()
        dlg.close()
        assert not dlg.isVisible()
