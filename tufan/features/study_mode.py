"""Dedicated Study Mode core controller and Windows external PDF reader focus guard.

Strictly separate from normal background monitoring: window enumeration and foreground
focus checks run ONLY while Study Mode is actively turned on by the user.
"""

from __future__ import annotations

import logging
import os
import shutil
import subprocess
import sys
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

import psutil

from tufan.storage.database import default_data_dir

logger = logging.getLogger("tufan.study_mode")

STANDALONE_PDF_PROCESSES: frozenset[str] = frozenset(
    {
        "acrobat.exe",
        "acrord32.exe",
        "sumatrapdf.exe",
        "foxitpdfreader.exe",
        "foxitreader.exe",
        "pdfxcview.exe",
        "pdfxedit.exe",
        "nitropro.exe",
        "nitropdf.exe",
        "okular.exe",
        "evince.exe",
    }
)

BROWSER_PROCESSES: frozenset[str] = frozenset(
    {
        "msedge.exe",
        "chrome.exe",
        "brave.exe",
        "chromium.exe",
        "firefox.exe",
        "opera.exe",
    }
)

APP_MODE_BROWSERS: tuple[str, ...] = ("msedge.exe", "chrome.exe", "brave.exe")


@dataclass(frozen=True)
class WindowCandidate:
    """A visible top-level window presented inside the Study Mode launcher."""

    hwnd: int
    pid: int
    process_name: str
    title: str
    is_standalone_pdf: bool
    is_browser: bool


@dataclass
class StudyTarget:
    """Active PDF reader target tracked by StudyModeController."""

    mode: str                    # "file" or "window"
    pdf_path: str = ""
    reader_exe: str = ""
    target_hwnd: int = 0
    target_pid: int = 0
    process_name: str = ""
    display_name: str = ""
    launched_app_mode: bool = False


@dataclass(frozen=True)
class GuardAction:
    """Decision returned by StudyModeController.evaluate_tick()."""

    kind: str                    # "none", "refocus", "reopen_pdf", "prompt_reattach"
    hwnd: int = 0
    reason: str = ""


class StudyWindowBackend(Protocol):
    """Platform abstraction allowing unit tests to run with fake windows."""

    def list_candidates(self, exclude_pid: int) -> list[WindowCandidate]: ...

    def is_window_valid(self, hwnd: int) -> bool: ...

    def get_foreground_window(self) -> tuple[int, int, str]: ...

    def find_window_for_pid(self, pid: int, process_name: str = "") -> int: ...

    def bring_to_front(self, hwnd: int) -> bool: ...


def _windows_candidate_reader_paths() -> list[Path]:
    pf = Path(os.environ.get("ProgramFiles", r"C:\Program Files"))
    pf86 = Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"))
    local = Path(os.environ.get("LOCALAPPDATA", ""))
    paths: list[Path] = [
        pf / "SumatraPDF" / "SumatraPDF.exe",
        local / "SumatraPDF" / "SumatraPDF.exe",
        pf / "Adobe" / "Acrobat DC" / "Acrobat" / "Acrobat.exe",
        pf86 / "Adobe" / "Acrobat Reader DC" / "Reader" / "AcroRd32.exe",
        pf / "Adobe" / "Acrobat Reader DC" / "Reader" / "AcroRd32.exe",
        pf / "Foxit Software" / "Foxit PDF Reader" / "FoxitPDFReader.exe",
        pf86 / "Foxit Software" / "Foxit PDF Reader" / "FoxitPDFReader.exe",
        pf86 / "Foxit Software" / "Foxit Reader" / "FoxitReader.exe",
        pf / "Tracker Software" / "PDF Editor" / "PDFXEdit.exe",
        pf / "Tracker Software" / "PDF Viewer" / "PDFXCview.exe",
    ]
    return paths


def find_standalone_pdf_readers() -> list[Path]:
    """Return installed standalone desktop PDF readers (never browsers)."""
    found: list[Path] = []
    seen: set[str] = set()
    for exe_name in ("SumatraPDF.exe", "Acrobat.exe", "AcroRd32.exe", "FoxitPDFReader.exe", "PDFXEdit.exe"):
        resolved = shutil.which(exe_name)
        if resolved:
            p = Path(resolved)
            key = str(p).lower()
            if p.is_file() and key not in seen:
                found.append(p)
                seen.add(key)
    if sys.platform == "win32":
        for p in _windows_candidate_reader_paths():
            key = str(p).lower()
            if p.is_file() and key not in seen:
                found.append(p)
                seen.add(key)
    return found


def find_app_mode_browser() -> Path | None:
    """Return Edge/Chrome/Brave path for single-window tabless --app PDF fallback."""
    for exe_name in APP_MODE_BROWSERS:
        resolved = shutil.which(exe_name)
        if resolved and Path(resolved).is_file():
            return Path(resolved)
    if sys.platform == "win32":
        pf = Path(os.environ.get("ProgramFiles", r"C:\Program Files"))
        pf86 = Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"))
        local = Path(os.environ.get("LOCALAPPDATA", ""))
        for candidate in (
            pf86 / "Microsoft" / "Edge" / "Application" / "msedge.exe",
            pf / "Microsoft" / "Edge" / "Application" / "msedge.exe",
            pf / "Google" / "Chrome" / "Application" / "chrome.exe",
            pf86 / "Google" / "Chrome" / "Application" / "chrome.exe",
            local / "Google" / "Chrome" / "Application" / "chrome.exe",
            pf / "BraveSoftware" / "Brave-Browser" / "Application" / "brave.exe",
        ):
            if candidate.is_file():
                return candidate
    return None


def describe_preferred_reader(
    reader_exe: str | Path | None = None,
    standalone_finder: Callable[[], list[Path]] = find_standalone_pdf_readers,
    browser_finder: Callable[[], Path | None] = find_app_mode_browser,
) -> tuple[str, bool]:
    """Describe which reader will be used when launching a PDF file: (label, is_app_mode)."""
    if reader_exe:
        p = Path(reader_exe)
        if p.is_file():
            is_browser = p.name.lower() in APP_MODE_BROWSERS
            if is_browser:
                return f"{p.name} (tabless --app window)", True
            return p.name, False
    standalones = standalone_finder()
    if standalones:
        return standalones[0].name, False
    browser = browser_finder()
    if browser is not None:
        return f"{browser.name} (tabless --app window)", True
    return "No PDF reader found", False


def validate_pdf_file(pdf_path: Path) -> Path:
    """Verify PDF exists, uses .pdf extension, is non-empty, and carries a %PDF- header."""
    resolved = pdf_path.expanduser().resolve()
    if not resolved.is_file():
        raise FileNotFoundError(f"PDF file not found: {resolved}")
    if resolved.suffix.lower() != ".pdf":
        raise ValueError("Selected file must be a .pdf document.")
    try:
        with resolved.open("rb") as fh:
            head = fh.read(1024)
    except OSError as exc:
        raise ValueError(f"Could not read PDF file: {exc}") from exc
    if not head or b"%PDF-" not in head:
        raise ValueError("Selected file is not a valid PDF document (missing %PDF- header).")
    return resolved


def build_launch_command(
    pdf_path: Path,
    reader_exe: Path | None = None,
    standalone_finder: Callable[[], list[Path]] = find_standalone_pdf_readers,
    browser_finder: Callable[[], Path | None] = find_app_mode_browser,
    profile_dir: Path | None = None,
) -> tuple[list[str], str, bool]:
    """Build command to open a PDF cleanly in a standalone reader or tabless --app window."""
    resolved_pdf = validate_pdf_file(pdf_path)

    def _app_mode_cmd(browser_path: Path) -> tuple[list[str], str, bool]:
        prof = profile_dir or (default_data_dir() / "study_browser_profile")
        prof.mkdir(parents=True, exist_ok=True)
        return (
            [
                str(browser_path),
                "--new-window",
                f"--user-data-dir={prof}",
                "--no-first-run",
                f"--app={resolved_pdf.as_uri()}",
            ],
            browser_path.name.lower(),
            True,
        )

    if reader_exe is not None and str(reader_exe).strip():
        chosen = reader_exe.expanduser().resolve()
        if not chosen.is_file():
            raise FileNotFoundError(f"Selected PDF reader not found: {chosen}")
        name = chosen.name.lower()
        if name in APP_MODE_BROWSERS:
            return _app_mode_cmd(chosen)
        if name in BROWSER_PROCESSES:
            raise RuntimeError(
                f"{chosen.name} is a regular multi-tab browser without isolated --app mode support. "
                "Pick a standalone PDF reader (Acrobat, SumatraPDF, Foxit) or Edge/Chrome."
            )
        return ([str(chosen), str(resolved_pdf)], name, False)

    standalones = standalone_finder()
    if standalones:
        reader = standalones[0]
        return ([str(reader), str(resolved_pdf)], reader.name.lower(), False)

    browser = browser_finder()
    if browser is not None:
        return _app_mode_cmd(browser)

    raise RuntimeError(
        "No standalone PDF reader (Acrobat, SumatraPDF, Foxit, PDF-XChange) "
        "or app-mode browser (Edge/Chrome/Brave) was found."
    )


def default_pdf_launcher(pdf_path: Path, reader_exe: Path | None = None) -> tuple[int, str, bool]:
    """Launch a PDF reader process and return (pid, process_name, launched_app_mode)."""
    cmd, proc_name, app_mode = build_launch_command(pdf_path, reader_exe=reader_exe)
    proc = subprocess.Popen(cmd, close_fds=True)
    return int(proc.pid), proc_name, app_mode


def _safe_process_name(pid: int) -> str:
    if pid <= 0:
        return ""
    try:
        return psutil.Process(pid).name().lower()
    except (psutil.Error, OSError):
        return ""


class Win32WindowBackend:
    """Real Windows implementation using pywin32 (graceful no-op on non-Windows)."""

    def list_candidates(self, exclude_pid: int) -> list[WindowCandidate]:
        if sys.platform != "win32":
            return []
        try:
            import win32gui
            import win32process
        except ImportError:
            return []

        items: list[WindowCandidate] = []

        def _enum(hwnd: int, _extra: object) -> bool:
            if not win32gui.IsWindowVisible(hwnd):
                return True
            title = (win32gui.GetWindowText(hwnd) or "").strip()
            if not title:
                return True
            left, top, right, bottom = win32gui.GetWindowRect(hwnd)
            if (right - left) < 240 or (bottom - top) < 160:
                return True
            _, pid = win32process.GetWindowThreadProcessId(hwnd)
            if pid == exclude_pid:
                return True
            proc = _safe_process_name(pid)
            is_pdf = proc in STANDALONE_PDF_PROCESSES
            is_browser = proc in BROWSER_PROCESSES
            # Block regular multi-tab browser windows from being attached.
            if is_browser:
                return True
            if is_pdf or ".pdf" in title.lower() or "pdf" in title.lower():
                items.append(
                    WindowCandidate(
                        hwnd=int(hwnd),
                        pid=int(pid),
                        process_name=proc,
                        title=title,
                        is_standalone_pdf=is_pdf,
                        is_browser=False,
                    )
                )
            return True

        try:
            win32gui.EnumWindows(_enum, None)
        except Exception:
            return []

        items.sort(key=lambda c: (not c.is_standalone_pdf, c.title.lower()))
        return items

    def is_window_valid(self, hwnd: int) -> bool:
        if hwnd <= 0 or sys.platform != "win32":
            return False
        try:
            import win32gui

            return bool(win32gui.IsWindow(hwnd) and win32gui.IsWindowVisible(hwnd))
        except Exception:
            return False

    def get_foreground_window(self) -> tuple[int, int, str]:
        if sys.platform != "win32":
            return (0, 0, "")
        try:
            import win32gui
            import win32process

            hwnd = int(win32gui.GetForegroundWindow() or 0)
            if not hwnd:
                return (0, 0, "")
            _, pid = win32process.GetWindowThreadProcessId(hwnd)
            return (hwnd, int(pid), _safe_process_name(int(pid)))
        except Exception:
            return (0, 0, "")

    def find_window_for_pid(self, pid: int, process_name: str = "") -> int:
        if sys.platform != "win32":
            return 0
        try:
            import win32gui
            import win32process
        except ImportError:
            return 0

        matches_by_pid: list[tuple[int, int]] = []
        matches_by_name: list[tuple[int, int]] = []
        want_name = process_name.strip().lower()

        def _enum(hwnd: int, _extra: object) -> bool:
            if not win32gui.IsWindowVisible(hwnd):
                return True
            left, top, right, bottom = win32gui.GetWindowRect(hwnd)
            area = max(0, right - left) * max(0, bottom - top)
            if area < 240 * 160:
                return True
            _, wpid = win32process.GetWindowThreadProcessId(hwnd)
            if pid > 0 and int(wpid) == pid:
                matches_by_pid.append((area, int(hwnd)))
            elif want_name and want_name in STANDALONE_PDF_PROCESSES:
                if _safe_process_name(int(wpid)) == want_name:
                    matches_by_name.append((area, int(hwnd)))
            return True

        try:
            win32gui.EnumWindows(_enum, None)
        except Exception:
            return 0

        if matches_by_pid:
            matches_by_pid.sort(reverse=True)
            return matches_by_pid[0][1]
        if matches_by_name:
            matches_by_name.sort(reverse=True)
            return matches_by_name[0][1]
        return 0

    def bring_to_front(self, hwnd: int) -> bool:
        if hwnd <= 0 or sys.platform != "win32":
            return False
        try:
            import ctypes
            import win32con
            import win32gui
            import win32process

            if win32gui.IsIconic(hwnd):
                win32gui.ShowWindow(hwnd, win32con.SW_RESTORE)
            fg = win32gui.GetForegroundWindow()
            cur_tid = ctypes.windll.kernel32.GetCurrentThreadId()
            fg_tid = win32process.GetWindowThreadProcessId(fg)[0] if fg else 0
            attached = False
            try:
                if fg_tid and fg_tid != cur_tid:
                    attached = bool(ctypes.windll.user32.AttachThreadInput(cur_tid, fg_tid, True))
                win32gui.BringWindowToTop(hwnd)
                win32gui.SetForegroundWindow(hwnd)
                return True
            finally:
                if attached:
                    ctypes.windll.user32.AttachThreadInput(cur_tid, fg_tid, False)
        except Exception as exc:
            logger.debug("Could not refocus PDF window %s: %s", hwnd, type(exc).__name__)
            return False


class StudyModeController:
    """State machine enforcing strict focus on an external PDF reader while active."""

    LAUNCH_GRACE_S = 6.0
    REOPEN_COOLDOWN_S = 3.0
    MAX_REOPENS_BEFORE_PROMPT = 3
    REOPEN_WINDOW_S = 60.0
    MAX_DURATION_MINUTES = 240

    def __init__(
        self,
        backend: StudyWindowBackend | None = None,
        clock: Callable[[], float] | None = None,
        launcher: Callable[[Path, Path | None], tuple[int, str, bool]] | None = None,
        own_pid: int | None = None,
    ) -> None:
        self._backend: StudyWindowBackend = backend or Win32WindowBackend()
        self._clock = clock or time.monotonic
        self._launcher = launcher or default_pdf_launcher
        self._own_pid = os.getpid() if own_pid is None else int(own_pid)

        self._active = False
        self._target: StudyTarget | None = None
        self._started_at = 0.0
        self._last_launch_at = 0.0
        self._allowing_dialog = False
        self._reattach_prompted = False
        self._reopen_times: list[float] = []
        self.target_duration_minutes = 0
        self._target_end_seconds = 0.0
        self._target_prompted = False
        self.refocus_count = 0
        self.reopen_count = 0

    @property
    def active(self) -> bool:
        return self._active

    @property
    def target(self) -> StudyTarget | None:
        return self._target

    def list_open_pdf_windows(self) -> list[WindowCandidate]:
        return self._backend.list_candidates(exclude_pid=self._own_pid)

    def start_with_file(
        self,
        pdf_path: str | Path,
        reader_exe: str | Path | None = None,
        duration_minutes: int = 0,
    ) -> StudyTarget:
        pdf = validate_pdf_file(Path(pdf_path))
        reader = Path(reader_exe).expanduser().resolve() if (reader_exe and str(reader_exe).strip()) else None
        pid, proc_name, app_mode = self._launcher(pdf, reader)
        now = self._clock()
        hwnd = self._backend.find_window_for_pid(pid, proc_name)
        target = StudyTarget(
            mode="file",
            pdf_path=str(pdf),
            reader_exe=str(reader) if reader else "",
            target_hwnd=hwnd,
            target_pid=pid,
            process_name=proc_name,
            display_name=pdf.name,
            launched_app_mode=app_mode,
        )
        self._target = target
        self._active = True
        self._started_at = now
        self._last_launch_at = now
        self._allowing_dialog = False
        self._reattach_prompted = False
        self._reopen_times = []
        self.target_duration_minutes = max(0, min(self.MAX_DURATION_MINUTES, int(duration_minutes)))
        self._target_end_seconds = float(self.target_duration_minutes * 60)
        self._target_prompted = False
        self.refocus_count = 0
        self.reopen_count = 0
        return target

    def start_with_window(
        self,
        candidate: WindowCandidate,
        duration_minutes: int = 0,
    ) -> StudyTarget:
        if candidate.is_browser:
            raise ValueError("Regular multi-tab browser windows are blocked in Study Mode.")
        now = self._clock()
        target = StudyTarget(
            mode="window",
            target_hwnd=candidate.hwnd,
            target_pid=candidate.pid,
            process_name=candidate.process_name,
            display_name=candidate.title or candidate.process_name,
        )
        self._target = target
        self._active = True
        self._started_at = now
        self._last_launch_at = now - self.LAUNCH_GRACE_S
        self._allowing_dialog = False
        self._reattach_prompted = False
        self._reopen_times = []
        self.target_duration_minutes = max(0, min(self.MAX_DURATION_MINUTES, int(duration_minutes)))
        self._target_end_seconds = float(self.target_duration_minutes * 60)
        self._target_prompted = False
        self.refocus_count = 0
        self.reopen_count = 0
        self._backend.bring_to_front(candidate.hwnd)
        return target

    def reattach_window(self, candidate: WindowCandidate) -> None:
        if not self._active or self._target is None:
            return
        if candidate.is_browser:
            raise ValueError("Regular multi-tab browser windows are blocked in Study Mode.")
        self._target.mode = "window"
        self._target.pdf_path = ""
        self._target.target_hwnd = candidate.hwnd
        self._target.target_pid = candidate.pid
        self._target.process_name = candidate.process_name
        self._target.display_name = candidate.title or candidate.process_name
        self._reattach_prompted = False
        self._backend.bring_to_front(candidate.hwnd)

    def switch_to_file(self, pdf_path: str | Path, reader_exe: str | Path | None = None) -> StudyTarget:
        """Replace active Study Mode target without resetting elapsed session time or duration."""
        elapsed = self.elapsed_seconds()
        prev_refocus = self.refocus_count
        prev_reopen = self.reopen_count
        prev_duration = self.target_duration_minutes
        prev_end_s = self._target_end_seconds
        prev_prompted = self._target_prompted
        target = self.start_with_file(pdf_path, reader_exe=reader_exe, duration_minutes=prev_duration)
        self._started_at = self._clock() - elapsed
        self.refocus_count = prev_refocus
        self.reopen_count = prev_reopen
        self._target_end_seconds = prev_end_s
        self._target_prompted = prev_prompted
        return target

    def allow_own_dialog(self, active: bool) -> None:
        """Temporarily allow Study Mode confirmation / reattach dialogs to keep focus."""
        self._allowing_dialog = bool(active)

    def reopen_target_pdf(self) -> bool:
        if not self._active or self._target is None or not self._target.pdf_path:
            return False
        pdf = Path(self._target.pdf_path)
        reader = Path(self._target.reader_exe) if self._target.reader_exe else None
        try:
            pid, proc_name, app_mode = self._launcher(pdf, reader)
        except Exception as exc:
            logger.warning("Failed to reopen PDF in Study Mode: %s", exc)
            return False
        now = self._clock()
        self._target.target_pid = pid
        self._target.process_name = proc_name
        self._target.launched_app_mode = app_mode
        self._target.target_hwnd = self._backend.find_window_for_pid(pid, proc_name)
        self._last_launch_at = now
        self._reopen_times.append(now)
        self.reopen_count += 1
        return True

    def refocus_now(self) -> bool:
        if not self._active or self._target is None:
            return False
        if not self._backend.is_window_valid(self._target.target_hwnd):
            found = self._backend.find_window_for_pid(self._target.target_pid, self._target.process_name)
            if found:
                self._target.target_hwnd = found
        if self._backend.is_window_valid(self._target.target_hwnd):
            ok = self._backend.bring_to_front(self._target.target_hwnd)
            if ok:
                self.refocus_count += 1
            return ok
        return False

    def evaluate_tick(self) -> GuardAction:
        if not self._active or self._target is None:
            return GuardAction("none")
        if self._allowing_dialog:
            return GuardAction("none")

        now = self._clock()
        t = self._target

        # Resolve or verify tracked window handle.
        if not self._backend.is_window_valid(t.target_hwnd):
            found = self._backend.find_window_for_pid(t.target_pid, t.process_name)
            if found:
                t.target_hwnd = found
                self._reattach_prompted = False
            elif (now - self._last_launch_at) < self.LAUNCH_GRACE_S:
                return GuardAction("none", reason="launching")
            elif t.pdf_path:
                if (now - self._last_launch_at) >= self.REOPEN_COOLDOWN_S:
                    self._reopen_times = [
                        ts for ts in self._reopen_times if (now - ts) <= self.REOPEN_WINDOW_S
                    ]
                    if len(self._reopen_times) >= self.MAX_REOPENS_BEFORE_PROMPT:
                        if not self._reattach_prompted:
                            self._reattach_prompted = True
                            return GuardAction("prompt_reattach", reason="reopen_limit")
                        return GuardAction("none", reason="waiting_reattach")
                    return GuardAction("reopen_pdf", reason="pdf_closed")
                return GuardAction("none", reason="reopen_cooldown")
            else:
                if not self._reattach_prompted:
                    self._reattach_prompted = True
                    return GuardAction("prompt_reattach", reason="window_closed")
                return GuardAction("none", reason="waiting_reattach")

        # Keep the PDF reader focused whenever any non-allowed app takes foreground.
        fg_hwnd, fg_pid, fg_proc = self._backend.get_foreground_window()
        if fg_hwnd == 0:
            return GuardAction("none")
        if fg_hwnd == t.target_hwnd:
            return GuardAction("none")
        if t.target_pid > 0 and fg_pid == t.target_pid:
            # Allow the PDF reader's own Print / Find / Open popups.
            return GuardAction("none")
        if fg_pid == self._own_pid:
            # Allow clicking "Exit Study Mode" or "Bring PDF to Front" on Tufan's Study Bar.
            return GuardAction("none")

        return GuardAction("refocus", hwnd=t.target_hwnd, reason=fg_proc)

    def elapsed_seconds(self) -> float:
        if not self._active:
            return 0.0
        return max(0.0, self._clock() - self._started_at)

    def elapsed_minutes_completed(self) -> int:
        return int(self.elapsed_seconds() // 60.0)

    def remaining_seconds(self) -> float | None:
        if not self._active or self._target_end_seconds <= 0.0:
            return None
        return max(0.0, self._target_end_seconds - self.elapsed_seconds())

    def poll_target_reached(self) -> bool:
        """Return True once when the configured countdown duration completes."""
        if not self._active or self._target_end_seconds <= 0.0 or self._target_prompted:
            return False
        if self.elapsed_seconds() >= self._target_end_seconds:
            self._target_prompted = True
            return True
        return False

    def can_extend_target(self) -> bool:
        """Return True when the active countdown can be extended below MAX_DURATION_MINUTES."""
        if not self._active:
            return False
        max_s = float(self.MAX_DURATION_MINUTES * 60)
        return max(self._target_end_seconds, self.elapsed_seconds()) < max_s

    def extend_target_minutes(self, extra_minutes: int = 15) -> bool:
        """Extend the active countdown up to MAX_DURATION_MINUTES.

        Returns False without re-arming the prompt if already at or past the cap,
        preventing an immediate re-prompt loop at 240 minutes.
        """
        if not self._active:
            return False
        max_s = float(self.MAX_DURATION_MINUTES * 60)
        base_s = max(self._target_end_seconds, self.elapsed_seconds())
        if base_s >= max_s:
            return False
        extra_s = float(max(1, int(extra_minutes)) * 60)
        self._target_end_seconds = min(max_s, base_s + extra_s)
        self.target_duration_minutes = int(round(self._target_end_seconds / 60.0))
        self._target_prompted = False
        return True

    def clear_target_duration(self) -> None:
        self.target_duration_minutes = 0
        self._target_end_seconds = 0.0
        self._target_prompted = False

    def stop(self) -> int:
        if not self._active:
            return 0
        mins = self.elapsed_minutes_completed()
        self._active = False
        self._target = None
        self._allowing_dialog = False
        self._reattach_prompted = False
        self._reopen_times = []
        self.target_duration_minutes = 0
        self._target_end_seconds = 0.0
        self._target_prompted = False
        return mins
