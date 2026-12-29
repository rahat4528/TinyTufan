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
MIGRATION_MARKER_NAME = ".migrated_from_tinytufan"

logger = logging.getLogger("tufan.migration")


def _copy_missing_tree(src_dir: Path, dst_dir: Path) -> bool:
    """Copy files from src_dir to dst_dir only where destination files do not exist."""
    copied = False
    for src_path in src_dir.rglob("*"):
        if not src_path.is_file():
            continue
        dst_path = dst_dir / src_path.relative_to(src_dir)
        if dst_path.exists():
            continue
        dst_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src_path, dst_path)
        copied = True
    return copied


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
    """Copy legacy user data into the new Tufan folder once (idempotent, non-destructive).

    If tufan.db already exists without the completion marker (partial migration),
    the database and its WAL/SHM sidecars are left untouched while missing assets,
    custom sounds, backups, and logs are backfilled once.
    """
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

    marker = target / MIGRATION_MARKER_NAME
    if marker.exists():
        return False

    copied_any = False
    new_db = target / "tufan.db"

    old_db = source / LEGACY_DB_NAME
    if not new_db.exists() and old_db.is_file():
        target.mkdir(parents=True, exist_ok=True)
        shutil.copy2(old_db, new_db)
        copied_any = True
        for suffix in ("-wal", "-shm"):
            sidecar = source / (LEGACY_DB_NAME + suffix)
            dest_sidecar = target / ("tufan.db" + suffix)
            if sidecar.is_file() and not dest_sidecar.exists():
                shutil.copy2(sidecar, dest_sidecar)

    for subdir in ("audio_cache", "rooster-sounds", "study_browser_profile"):
        src_sub = source / subdir
        if src_sub.is_dir() and _copy_missing_tree(src_sub, target / subdir):
            copied_any = True

    photo = source / "rooster-photo.png"
    if photo.is_file() and not (target / "rooster-photo.png").exists():
        target.mkdir(parents=True, exist_ok=True)
        shutil.copy2(photo, target / "rooster-photo.png")
        copied_any = True

    for backup_file in source.glob("pre_restore_backup_*.json"):
        dest_file = target / backup_file.name
        if not dest_file.exists():
            target.mkdir(parents=True, exist_ok=True)
            shutil.copy2(backup_file, dest_file)
            copied_any = True

    old_log = source / LEGACY_LOG_NAME
    if old_log.is_file() and not (target / "tufan.log").exists():
        target.mkdir(parents=True, exist_ok=True)
        shutil.copy2(old_log, target / "tufan.log")
        copied_any = True

    if copied_any or new_db.exists():
        target.mkdir(parents=True, exist_ok=True)
        marker.write_text("1\n", encoding="utf-8")

    if copied_any:
        logger.info("Migrated legacy user data from %s to %s (legacy copy kept).", source, target)
    return copied_any
