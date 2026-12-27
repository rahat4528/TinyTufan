"""Rotating error logging configured under %APPDATA%\\TinyTufan\\tinytufan.log."""

from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path

from tinytufan.storage.database import default_data_dir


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
