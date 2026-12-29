"""Unit and UI tests for dedicated Study Mode (external PDF focus guard and UI locks)."""

from __future__ import annotations

from pathlib import Path

import pytest
from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QCloseEvent, QKeyEvent, QMouseEvent

from tufan.features.study_mode import (
    StudyModeController,
    WindowCandidate,
    build_launch_command,
    describe_preferred_reader,
    validate_pdf_file,
)
from tufan.pet.moods import Mood
from tufan.pet.states import PetState
from tufan.storage.database import AppSettings, Storage
from tufan.ui.pet_window import PetWindow
from tufan.ui.study_mode_ui import StudyBarWindow, StudyLauncherDialog, format_elapsed
from tufan.ui.tray import TrayController


class FakeWindowBackend:
    """In-memory StudyWindowBackend for deterministic focus-guard testing."""

    def __init__(self) -> None:
        self.candidates: list[WindowCandidate] = []
        self.valid_hwnds: set[int] = set()
        self.fg: tuple[int, int, str] = (0, 0, "")
        self.pid_to_hwnd: dict[int, int] = {}
        self.brought_to_front: list[int] = []

    def list_candidates(self, exclude_pid: int) -> list[WindowCandidate]:
        return [c for c in self.candidates if c.pid != exclude_pid]

    def is_window_valid(self, hwnd: int) -> bool:
        return hwnd in self.valid_hwnds

    def get_foreground_window(self) -> tuple[int, int, str]:
        return self.fg

    def find_window_for_pid(self, pid: int, process_name: str = "") -> int:
        hwnd = self.pid_to_hwnd.get(pid, 0)
        return hwnd if hwnd in self.valid_hwnds else 0

    def bring_to_front(self, hwnd: int) -> bool:
        if hwnd not in self.valid_hwnds:
            return False
        self.brought_to_front.append(hwnd)
        return True


def test_build_launch_command_prefers_standalone_then_tabless_browser(tmp_path: Path) -> None:
    pdf = tmp_path / "chapter1.pdf"
    pdf.write_bytes(b"%PDF-1.4\n")
    sumatra = tmp_path / "SumatraPDF.exe"
    sumatra.write_bytes(b"exe")
    edge = tmp_path / "msedge.exe"
    edge.write_bytes(b"exe")
    firefox = tmp_path / "firefox.exe"
    firefox.write_bytes(b"exe")

    # Prefers standalone PDF reader over browser
    cmd, proc, app_mode = build_launch_command(
        pdf,
        standalone_finder=lambda: [sumatra],
        browser_finder=lambda: edge,
    )
    assert cmd == [str(sumatra.resolve()), str(pdf.resolve())]
    assert proc == "sumatrapdf.exe"
    assert app_mode is False

    # Falls back to isolated tabless --app browser window when no standalone reader exists
    cmd_b, proc_b, app_mode_b = build_launch_command(
        pdf,
        standalone_finder=lambda: [],
        browser_finder=lambda: edge,
        profile_dir=tmp_path / "prof",
    )
    assert proc_b == "msedge.exe"
    assert app_mode_b is True
    assert any(a.startswith("--app=file:///") for a in cmd_b)
    assert "--new-window" in cmd_b
    assert any(a.startswith("--user-data-dir=") for a in cmd_b)

    # Rejects non-app-mode regular browser, non-PDF file, empty/corrupt PDF, and missing PDF
    with pytest.raises(RuntimeError, match="multi-tab browser"):
        build_launch_command(pdf, reader_exe=firefox)
    txt = tmp_path / "notes.txt"
    txt.write_text("hi", encoding="utf-8")
    with pytest.raises(ValueError, match=".pdf"):
        build_launch_command(txt, standalone_finder=lambda: [sumatra])
    corrupt = tmp_path / "corrupt.pdf"
    corrupt.write_bytes(b"NOT A REAL PDF FILE")
    with pytest.raises(ValueError, match="%PDF-"):
        validate_pdf_file(corrupt)
    with pytest.raises(FileNotFoundError):
        build_launch_command(tmp_path / "missing.pdf", standalone_finder=lambda: [sumatra])

    label, is_app = describe_preferred_reader(
        standalone_finder=lambda: [], browser_finder=lambda: edge
    )
    assert "msedge.exe" in label and is_app is True


def test_study_controller_refocus_blocks_browsers_and_reopens_closed_pdf(tmp_path: Path) -> None:
    pdf = tmp_path / "physics.pdf"
    pdf.write_bytes(b"%PDF-1.4\n")
    now = [100.0]
    backend = FakeWindowBackend()
    launched_pids = [500, 600]

    def fake_launcher(p: Path, r: Path | None) -> tuple[int, str, bool]:
        pid = launched_pids.pop(0)
        hwnd = pid * 10
        backend.valid_hwnds.add(hwnd)
        backend.pid_to_hwnd[pid] = hwnd
        return pid, "sumatrapdf.exe", False

    ctrl = StudyModeController(
        backend=backend,
        clock=lambda: now[0],
        launcher=fake_launcher,
        own_pid=999,
    )

    # Regular multi-tab browsers cannot be attached
    browser_cand = WindowCandidate(
        hwnd=77, pid=88, process_name="chrome.exe", title="YouTube", is_standalone_pdf=False, is_browser=True
    )
    with pytest.raises(ValueError, match="multi-tab browser"):
        ctrl.start_with_window(browser_cand)

    # Missing or corrupt PDF rejected inside StudyModeController without half-locking state
    bad_pdf = tmp_path / "bad.pdf"
    bad_pdf.write_bytes(b"garbage")
    with pytest.raises(ValueError, match="%PDF-"):
        ctrl.start_with_file(bad_pdf)
    assert ctrl.active is False
    with pytest.raises(FileNotFoundError):
        ctrl.start_with_file(tmp_path / "nonexistent.pdf")
    assert ctrl.active is False

    target = ctrl.start_with_file(pdf, duration_minutes=25)
    assert ctrl.active is True
    assert target.target_hwnd == 5000
    assert ctrl.remaining_seconds() == pytest.approx(25 * 60.0)

    # PDF itself or its own dialog (same PID) or Study Bar (own_pid) -> no steal
    backend.fg = (5000, 500, "sumatrapdf.exe")
    assert ctrl.evaluate_tick().kind == "none"
    backend.fg = (5001, 500, "sumatrapdf.exe")
    assert ctrl.evaluate_tick().kind == "none"
    backend.fg = (9001, 999, "python.exe")
    assert ctrl.evaluate_tick().kind == "none"

    # Switching to another app -> immediately refocuses PDF!
    backend.fg = (2222, 222, "discord.exe")
    act = ctrl.evaluate_tick()
    assert act.kind == "refocus" and act.hwnd == 5000 and act.reason == "discord.exe"
    assert ctrl.refocus_now() is True
    assert ctrl.refocus_count == 1
    assert backend.brought_to_front[-1] == 5000

    # Exit confirmation dialog allowed without fighting PDF
    ctrl.allow_own_dialog(True)
    assert ctrl.evaluate_tick().kind == "none"
    ctrl.allow_own_dialog(False)

    # Closing the PDF window after launch grace -> automatically reopens PDF!
    backend.valid_hwnds.discard(5000)
    now[0] += 10.0
    assert ctrl.evaluate_tick().kind == "reopen_pdf"
    assert ctrl.reopen_target_pdf() is True
    assert ctrl.reopen_count == 1
    assert ctrl.target is not None and ctrl.target.target_hwnd == 6000

    # Completed whole minutes returned cleanly on stop + duration countdown / extend
    now[0] += 125.0
    assert ctrl.poll_target_reached() is False
    now[0] += 25 * 60.0
    assert ctrl.poll_target_reached() is True
    assert ctrl.poll_target_reached() is False
    assert ctrl.can_extend_target() is True
    assert ctrl.extend_target_minutes(15) is True
    assert ctrl.remaining_seconds() == pytest.approx(15 * 60.0, abs=1.0)
    mins = ctrl.stop()
    assert mins == 27
    assert ctrl.active is False


def test_study_controller_does_not_reprompt_when_extending_at_cap(qtbot, tmp_path: Path) -> None:
    from unittest.mock import patch

    from PySide6.QtWidgets import QMessageBox

    from tufan.ui.study_mode_ui import prompt_study_target_reached

    pdf = tmp_path / "cap.pdf"
    pdf.write_bytes(b"%PDF-1.4\n")
    now = [0.0]
    backend = FakeWindowBackend()
    backend.valid_hwnds.add(1000)
    backend.pid_to_hwnd[100] = 1000

    ctrl = StudyModeController(
        backend=backend,
        clock=lambda: now[0],
        launcher=lambda _p, _r: (100, "sumatrapdf.exe", False),
        own_pid=999,
    )
    ctrl.start_with_file(pdf, duration_minutes=StudyModeController.MAX_DURATION_MINUTES)
    now[0] += StudyModeController.MAX_DURATION_MINUTES * 60.0

    assert ctrl.poll_target_reached() is True
    assert ctrl.can_extend_target() is False
    assert ctrl.extend_target_minutes(15) is False
    # Must NOT re-arm poll_target_reached() at the 240-min cap
    assert ctrl.poll_target_reached() is False
    assert ctrl.remaining_seconds() == 0.0

    # Prompt omits '+15 min' button when can_extend=False
    added_buttons: list[str] = []
    orig_add = QMessageBox.addButton

    def spy_add(self, *args, **kwargs):
        if args and isinstance(args[0], str):
            added_buttons.append(args[0])
        return orig_add(self, *args, **kwargs)

    with patch.object(QMessageBox, "addButton", spy_add), patch.object(QMessageBox, "exec", return_value=0):
        choice = prompt_study_target_reached(None, 240, can_extend=False)
    assert "+15 min" not in added_buttons
    assert "Take a Break / Exit" in added_buttons
    assert "Keep Studying (no limit)" in added_buttons
    assert choice == "continue"


def test_study_controller_caps_reopen_loop_on_failing_reader(tmp_path: Path) -> None:
    pdf = tmp_path / "loop.pdf"
    pdf.write_bytes(b"%PDF-1.4\n")
    now = [0.0]
    backend = FakeWindowBackend()
    seq = [10, 20, 30, 40, 50]

    def fake_launch(p: Path, r: Path | None) -> tuple[int, str, bool]:
        pid = seq.pop(0)
        return pid, "sumatrapdf.exe", False

    ctrl = StudyModeController(backend=backend, clock=lambda: now[0], launcher=fake_launch, own_pid=999)
    ctrl.start_with_file(pdf)
    for expected in range(1, 4):
        now[0] += 10.0
        assert ctrl.evaluate_tick().kind == "reopen_pdf"
        assert ctrl.reopen_target_pdf() is True
        assert ctrl.reopen_count == expected
    now[0] += 10.0
    act = ctrl.evaluate_tick()
    assert act.kind == "prompt_reattach" and act.reason == "reopen_limit"


def test_study_controller_window_close_prompts_reattach_once() -> None:
    now = [10.0]
    backend = FakeWindowBackend()
    cand = WindowCandidate(
        hwnd=400, pid=40, process_name="acrobat.exe", title="Lecture.pdf", is_standalone_pdf=True, is_browser=False
    )
    backend.valid_hwnds.add(400)
    ctrl = StudyModeController(backend=backend, clock=lambda: now[0], own_pid=999)
    ctrl.start_with_window(cand)
    assert backend.brought_to_front == [400]

    # Window closed -> emits prompt_reattach once, does NOT auto-exit
    backend.valid_hwnds.discard(400)
    assert ctrl.evaluate_tick().kind == "prompt_reattach"
    assert ctrl.evaluate_tick().kind == "none"
    assert ctrl.active is True


def test_study_bar_unclosable_and_formats_elapsed(qtbot) -> None:
    assert format_elapsed(3665) == "01:01:05"
    bar = StudyBarWindow(dark_mode=True)
    qtbot.addWidget(bar)
    bar.set_target_name("Calculus_Notes_Long_Title_For_Testing.pdf")
    bar.set_elapsed(65, refocus_count=3)
    bar.show()

    assert bar._timer_label.text() == "00:01:05"
    assert "3" in bar._status_label.text()

    # X / Alt+F4 close event is ignored while locked
    close_ev = QCloseEvent()
    bar.closeEvent(close_ev)
    assert close_ev.isAccepted() is False
    assert "Exit Study Mode" in bar._status_label.text()

    # Escape key is ignored while locked
    esc_ev = QKeyEvent(QKeyEvent.Type.KeyPress, Qt.Key.Key_Escape, Qt.KeyboardModifier.NoModifier)
    bar.keyPressEvent(esc_ev)
    assert esc_ev.isAccepted() is False

    # Exit button emits exit_requested cleanly
    with qtbot.waitSignal(bar.exit_requested, timeout=1000):
        bar._exit_btn.click()

    bar.set_locked(False)
    unlock_close = QCloseEvent()
    bar.closeEvent(unlock_close)
    assert unlock_close.isAccepted() is True


def test_study_launcher_dialog_lists_windows_and_validates(qtbot, tmp_path: Path) -> None:
    backend = FakeWindowBackend()
    backend.candidates = [
        WindowCandidate(
            hwnd=123,
            pid=456,
            process_name="sumatrapdf.exe",
            title="Biology.pdf",
            is_standalone_pdf=True,
            is_browser=False,
        )
    ]
    ctrl = StudyModeController(backend=backend, own_pid=999)
    dlg = StudyLauncherDialog(ctrl, last_pdf_path="", dark_mode=False)
    qtbot.addWidget(dlg)
    assert dlg._rb_window.isChecked() is True
    assert "Biology.pdf" in dlg._win_list.item(0).text()

    dlg._on_accept()
    assert dlg.selected_result is not None
    assert dlg.selected_result[0] == "window"
    assert dlg.selected_result[1].hwnd == 123

    # Settings roundtrip preserves study_last_pdf_path and study_reader_exe
    store = Storage(tmp_path / "study.db")
    try:
        store.save_settings(
            AppSettings(study_last_pdf_path=r"C:\Docs\notes.pdf", study_reader_exe=r"C:\Tools\SumatraPDF.exe")
        )
        loaded = store.load_settings()
        assert loaded.study_last_pdf_path == r"C:\Docs\notes.pdf"
        assert loaded.study_reader_exe == r"C:\Tools\SumatraPDF.exe"
    finally:
        store.close()


def test_pet_window_and_tray_lock_all_features_during_study_mode(qtbot) -> None:
    win = PetWindow()
    qtbot.addWidget(win)
    tray = TrayController()

    # Normal state exposes Study Mode entry without breaking existing labels
    normal_labels = [a.text() for a in win.build_context_menu().actions() if not a.isSeparator()]
    assert "Start Study Mode..." in normal_labels
    assert "Play" in normal_labels
    assert "Settings" in normal_labels

    # Enable Study Mode -> locks menu, mood, dragging, and double-click tumble
    win.set_study_mode(True)
    tray.set_study_mode(True)
    assert win.physics.mood == Mood.FOCUSED
    assert win.animator.mood == Mood.FOCUSED

    press = QMouseEvent(
        QMouseEvent.Type.MouseButtonPress,
        QPointF(30.0, 30.0),
        QPointF(100.0, 100.0),
        Qt.MouseButton.LeftButton,
        Qt.MouseButton.LeftButton,
        Qt.KeyboardModifier.NoModifier,
    )
    win.mousePressEvent(press)
    assert win.physics.state != PetState.DRAGGED

    dbl = QMouseEvent(
        QMouseEvent.Type.MouseButtonDblClick,
        QPointF(100.0, 100.0),
        QPointF(100.0, 100.0),
        Qt.MouseButton.LeftButton,
        Qt.MouseButton.LeftButton,
        Qt.KeyboardModifier.NoModifier,
    )
    win.mouseDoubleClickEvent(dbl)
    assert win.physics.state != PetState.TUMBLING

    study_labels = [a.text() for a in win.build_context_menu().actions() if not a.isSeparator()]
    assert study_labels == ["Study Mode Active", "Bring PDF to Front", "Exit Study Mode..."]

    for act in tray._lockable_actions:
        assert act.isEnabled() is False
    assert tray._study_action.text() == "Exit Study Mode..."
    assert tray._study_refocus_action.isVisible() is True

    # Disable Study Mode -> restores everything cleanly
    win.set_study_mode(False)
    tray.set_study_mode(False)
    restored_labels = [a.text() for a in win.build_context_menu().actions() if not a.isSeparator()]
    assert "Play" in restored_labels
    for act in tray._lockable_actions:
        assert act.isEnabled() is True
    assert tray._study_action.text() == "Start Study Mode..."
    assert tray._study_refocus_action.isVisible() is False
