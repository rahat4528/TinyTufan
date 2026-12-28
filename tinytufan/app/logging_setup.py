"""Rotating error logging and global crash hooks under %APPDATA%\\TinyTufan\\tinytufan.log."""

from __future__ import annotations

import logging
import re
import sys
import threading
import traceback
from collections.abc import Callable
from logging.handlers import RotatingFileHandler
from pathlib import Path

from tinytufan.storage.database import default_data_dir

_SECRET_PATTERN = re.compile(
    r"(dpapi:[A-Za-z0-9+/=]+|Ocp-Apim-Subscription-Key['\"]?\s*[:=]\s*['\"]?[^\s'\"]+|x-goog-api-key['\"]?\s*[:=]\s*['\"]?[^\s'\"]+|AIza[0-9A-Za-z_-]{20,}|ghp_[A-Za-z0-9]+|github_pat_[A-Za-z0-9_]+|Bearer\s+[A-Za-z0-9._-]+)",
    re.IGNORECASE,
)


def redact_secrets(text: str) -> str:
    """Strip secret-like tokens from diagnostic tracebacks."""
    return _SECRET_PATTERN.sub("[REDACTED]", text)


def configure_logging(log_path: Path | None = None) -> Path:
    """Attach a rotating UTF-8 file logger for diagnostics (never logs secrets)."""
    target = log_path if log_path is not None else default_data_dir() / "tinytufan.log"
    target.parent.mkdir(parents=True, exist_ok=True)

    root = logging.getLogger("tinytufan")
    root.setLevel(logging.INFO)
    if not any(isinstance(h, RotatingFileHandler) for h in root.handlers):
        handler = RotatingFileHandler(
            str(target),
            maxBytes=512 * 1024,
            backupCount=2,
            encoding="utf-8",
        )
        handler.setFormatter(
            logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s")
        )
        root.addHandler(handler)
    return target


def install_crash_hooks(
    log_path: Path | None = None,
    on_error: Callable[[str, Path], None] | None = None,
) -> Path:
    """Install sys.excepthook and threading.excepthook so crashes are always logged."""
    target = configure_logging(log_path)
    logger = logging.getLogger("tinytufan.crash")

    def _log_exc(exc_type, exc_value, exc_tb, context: str) -> None:
        tb_text = "".join(traceback.format_exception(exc_type, exc_value, exc_tb))
        safe_tb = redact_secrets(tb_text)
        logger.critical("Unhandled exception (%s):\n%s", context, safe_tb)
        for handler in logging.getLogger("tinytufan").handlers:
            try:
                handler.flush()
            except OSError:
                pass
        if on_error is not None:
            summary = redact_secrets(f"{exc_type.__name__}: {exc_value}")
            try:
                on_error(summary, target)
            except Exception:
                pass

    def _sys_hook(exc_type, exc_value, exc_tb) -> None:
        if issubclass(exc_type, KeyboardInterrupt):
            sys.__excepthook__(exc_type, exc_value, exc_tb)
            return
        _log_exc(exc_type, exc_value, exc_tb, "main thread")

    def _thread_hook(args: threading.ExceptHookArgs) -> None:
        if args.exc_type is not None and issubclass(args.exc_type, SystemExit):
            return
        tname = args.thread.name if args.thread is not None else "unknown"
        _log_exc(args.exc_type, args.exc_value, args.exc_traceback, f"thread {tname}")

    sys.excepthook = _sys_hook
    threading.excepthook = _thread_hook
    return target
