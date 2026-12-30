"""Entrypoint for run.bat, pythonw.exe, and PyInstaller builds."""

from __future__ import annotations

import os
import sys
import traceback
from pathlib import Path


def _report_fatal_startup_error(exc: BaseException) -> None:
    """Log startup errors and show a native Windows dialog when pythonw hides stderr."""
    tb = traceback.format_exc()
    log_path: Path | None = None
    try:
        appdata = os.environ.get("APPDATA")
        base = Path(appdata) / "Tufan" if appdata else Path.home() / ".tufan"
        base.mkdir(parents=True, exist_ok=True)
        log_path = base / "startup_error.log"
        log_path.write_text(tb, encoding="utf-8")
    except OSError:
        pass

    msg = f"Tufan failed to start:\n\n{type(exc).__name__}: {exc}"
    if log_path is not None:
        msg += f"\n\nDetails saved to:\n{log_path}"
    msg += "\n\nTip: run 'run.bat --debug' in a terminal to see full output."

    if sys.platform == "win32":
        try:
            import ctypes

            ctypes.windll.user32.MessageBoxW(None, msg, "Tufan Startup Error", 0x10)
            return
        except Exception:
            pass
    sys.stderr.write(msg + "\n")


def _run() -> int:
    if "--reels-native-host" in sys.argv[1:]:
        from tufan.features.reels_native_host import run_native_host

        return run_native_host()
    if "--register-reels-host" in sys.argv[1:]:
        from tufan.features.reels_native_host import register_default_chrome_native_host

        ok, _path = register_default_chrome_native_host()
        return 0 if ok else 1
    if "--unregister-reels-host" in sys.argv[1:]:
        from tufan.features.reels_native_host import unregister_chrome_native_host

        return 0 if unregister_chrome_native_host() else 1

    from tufan.app.bootstrap import main

    return main()


if __name__ == "__main__":
    try:
        raise SystemExit(_run())
    except SystemExit:
        raise
    except Exception as exc:
        _report_fatal_startup_error(exc)
        raise SystemExit(1)
