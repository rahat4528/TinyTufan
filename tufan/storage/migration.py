"""Safe copy-only migration from legacy %APPDATA%\\TinyTufan to %APPDATA%\\Tufan.

Never deletes the legacy folder so existing data always remains recoverable.
DPAPI-encrypted API keys remain decryptable on Windows because DPAPI binds keys
to the Windows user account, not the application name or description string.
"""

from __future__ import annotations

import logging
import os
import shutil
from pathlib import Path

LEGACY_APP_DIR_NAME = "TinyTufan"
LEGACY_HOME_DIR_NAME = ".tinytufan"
LEGACY_DB_NAME = "tinytufan.db"
LEGACY_LOG_NAME = "tinytufan.log"

logger = logging.getLogger("tufan.migration")


def legacy_data_dir() -> Path:
    """Return legacy %APPDATA%\\TinyTufan (or ~/.tinytufan if APPDATA unset)."""
    appdata = os.environ.get("APPDATA")
    if appdata:
        return Path(appdata) / LEGACY_APP_DIR_NAME
    return Path.home() / LEGACY_HOME_DIR_NAME


def migrate_legacy_data(
    new_dir: Path | None = None,
    old_dir: Path | None = None,
) -> bool:
    """Copy legacy user data into the new Tufan folder once (idempotent, non-destructive)."""
    from tufan.storage.database import default_data_dir

    target = new_dir if new_dir is not None else default_data_dir()
    source = old_dir if old_dir is not None else legacy_data_dir()

    if not source.is_dir():
        return False
    try:
        if source.resolve() == target.resolve():
            return False
    except OSError:
        return False

    new_db = target / "tufan.db"
    if new_db.exists():
        return False

    target.mkdir(parents=True, exist_ok=True)
    copied_any = False

    old_db = source / LEGACY_DB_NAME
    if old_db.is_file():
        shutil.copy2(old_db, new_db)
        copied_any = True
        for suffix in ("-wal", "-shm"):
            sidecar = source / (LEGACY_DB_NAME + suffix)
            if sidecar.is_file():
                shutil.copy2(sidecar, target / ("tufan.db" + suffix))

    for subdir in ("audio_cache", "rooster-sounds", "study_browser_profile"):
        src_sub = source / subdir
        if src_sub.is_dir():
            shutil.copytree(src_sub, target / subdir, dirs_exist_ok=True)
            copied_any = True

    photo = source / "rooster-photo.png"
    if photo.is_file() and not (target / "rooster-photo.png").exists():
        shutil.copy2(photo, target / "rooster-photo.png")
        copied_any = True

    for backup_file in source.glob("pre_restore_backup_*.json"):
        dest_file = target / backup_file.name
        if not dest_file.exists():
            shutil.copy2(backup_file, dest_file)
            copied_any = True

    old_log = source / LEGACY_LOG_NAME
    if old_log.is_file() and not (target / "tufan.log").exists():
        shutil.copy2(old_log, target / "tufan.log")

    if copied_any:
        logger.info("Migrated legacy user data from %s to %s (legacy copy kept).", source, target)
    return copied_any
