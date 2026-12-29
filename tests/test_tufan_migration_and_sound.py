"""Tests for legacy TinyTufan -> Tufan migration, Test Sound, Mute, DND, and backup compat."""

from __future__ import annotations

import base64
import json
import sys
from pathlib import Path
from unittest.mock import patch

from tufan.features.scheduler import FeatureScheduler
from tufan.storage.backup import validate_backup
from tufan.storage.database import AppSettings, Storage
from tufan.storage.migration import migrate_legacy_data
from tufan.ui.pet_window import PetWindow
from tufan.ui.settings_window import SettingsWindow
from tufan.voice.animal_audio import RoosterSoundManager


def test_migrate_legacy_data_preserves_db_dpapi_keys_wavs_and_original(tmp_path: Path) -> None:
    old_dir = tmp_path / "TinyTufan"
    new_dir = tmp_path / "Tufan"
    old_dir.mkdir(parents=True)

    # Seed legacy DB with settings, reminder, and a DPAPI secret encrypted with legacy description
    old_db = old_dir / "tinytufan.db"
    store = Storage(old_db)
    try:
        secret = "legacy-azure-secret-123"
        if sys.platform == "win32":
            import win32crypt

            blob = win32crypt.CryptProtectData(secret.encode("utf-8"), "TinyTufan", None, None, None, 0)
            enc = "dpapi:" + base64.b64encode(blob).decode("ascii")
        else:
            enc = "plain:" + secret
        store.save_settings(AppSettings(language="bn", pet_scale=120))
        store._conn.execute(
            "INSERT OR REPLACE INTO settings (key, value) VALUES ('azure_speech_key', ?)", (enc,)
        )
        store._conn.commit()
        store.add_reminder("Read chapter 2", "2027-01-01T09:00:00")
    finally:
        store.close()

    (old_dir / "rooster-sounds").mkdir()
    (old_dir / "rooster-sounds" / "custom_crow.wav").write_bytes(b"RIFF")
    (old_dir / "rooster-photo.png").write_bytes(b"PNG")
    (old_dir / "pre_restore_backup_20261229.json").write_text("{}", encoding="utf-8")

    # First migration copies cleanly
    assert migrate_legacy_data(new_dir=new_dir, old_dir=old_dir) is True
    assert (new_dir / "tufan.db").is_file()
    assert (new_dir / "rooster-sounds" / "custom_crow.wav").is_file()
    assert (new_dir / "rooster-photo.png").is_file()
    assert (new_dir / "pre_restore_backup_20261229.json").is_file()
    # Legacy folder stays intact as backup
    assert old_db.is_file()

    # Second run is idempotent (no overwrite)
    assert migrate_legacy_data(new_dir=new_dir, old_dir=old_dir) is False

    # Verify migrated DB and legacy DPAPI key decrypt cleanly!
    migrated = Storage(new_dir / "tufan.db")
    try:
        s = migrated.load_settings()
        assert s.language == "bn"
        assert s.pet_scale == 120
        assert s.azure_speech_key == "legacy-azure-secret-123"
        assert len(migrated.list_reminders()) == 1
    finally:
        migrated.close()


def test_migrate_legacy_data_backfills_missing_assets_when_db_exists(tmp_path: Path) -> None:
    old_dir = tmp_path / "TinyTufan"
    new_dir = tmp_path / "Tufan"
    old_dir.mkdir(parents=True)
    new_dir.mkdir(parents=True)

    # Pre-create distinct DB and one sound in target (simulating partial migration)
    old_store = Storage(old_dir / "tinytufan.db")
    old_store.save_settings(AppSettings(language="bn"))
    old_store.close()
    new_store = Storage(new_dir / "tufan.db")
    new_store.save_settings(AppSettings(language="en"))
    new_store.close()

    (old_dir / "rooster-sounds").mkdir()
    (old_dir / "rooster-sounds" / "custom_crow.wav").write_bytes(b"OLD_CUSTOM")
    (old_dir / "rooster-sounds" / "shared.wav").write_bytes(b"OLD_SHARED")
    (new_dir / "rooster-sounds").mkdir()
    (new_dir / "rooster-sounds" / "shared.wav").write_bytes(b"NEW_SHARED")
    (old_dir / "rooster-photo.png").write_bytes(b"OLD_PHOTO")

    # Backfills missing photo and custom WAV without overwriting existing DB or sound
    assert migrate_legacy_data(new_dir=new_dir, old_dir=old_dir) is True
    assert (new_dir / "rooster-photo.png").read_bytes() == b"OLD_PHOTO"
    assert (new_dir / "rooster-sounds" / "custom_crow.wav").read_bytes() == b"OLD_CUSTOM"
    assert (new_dir / "rooster-sounds" / "shared.wav").read_bytes() == b"NEW_SHARED"

    check_store = Storage(new_dir / "tufan.db")
    try:
        assert check_store.load_settings().language == "en"
    finally:
        check_store.close()

    # Subsequent calls return False and do not resurrect deleted files
    assert migrate_legacy_data(new_dir=new_dir, old_dir=old_dir) is False
    (new_dir / "rooster-photo.png").unlink()
    assert migrate_legacy_data(new_dir=new_dir, old_dir=old_dir) is False
    assert not (new_dir / "rooster-photo.png").exists()


def test_backup_accepts_legacy_tinytufan_format() -> None:
    payload = {
        "format": "tinytufan-backup",
        "version": 1,
        "settings": {"language": "en", "azure_speech_region": "eastus"},
        "reminders": [],
        "todos": [],
        "focus_sessions": [],
    }
    validated = validate_backup(json.loads(json.dumps(payload)))
    assert validated["format"] == "tinytufan-backup"


def test_test_sound_button_respects_mute_and_dnd(qtbot, tmp_path: Path) -> None:
    store = Storage(tmp_path / "tufan.db")
    try:
        dlg = SettingsWindow(store, AppSettings(dnd_enabled=False, voice_muted=False, voice_volume=70))
        qtbot.addWidget(dlg)

        played: list[tuple[bool, int]] = []
        dlg._sound_mgr = RoosterSoundManager(Path(__file__).resolve().parent.parent / "rooster-sounds")
        dlg._sound_mgr.play_async = lambda p, muted=False, volume=90: (played.append((muted, volume)), True)[1]  # type: ignore[method-assign]

        # Normal unmuted & DND off -> plays crow WAV at slider volume
        dlg._test_sound_btn.click()
        assert played == [(False, 70)]
        assert "Playing crow_" in dlg._test_sound_status.text()

        # Mute ON -> suppressed cleanly
        played.clear()
        dlg._voice_muted.setChecked(True)
        dlg._test_sound_btn.click()
        assert played == []
        assert "Muted" in dlg._test_sound_status.text()

        # DND ON -> suppressed cleanly even when unmuted
        dlg._voice_muted.setChecked(False)
        dlg._dnd_enabled.setChecked(True)
        dlg._test_sound_btn.click()
        assert played == []
        assert "Do Not Disturb" in dlg._test_sound_status.text()
    finally:
        store.close()


def test_pet_window_dnd_blocks_manual_crow_and_scheduler_ignores_both_exes(qtbot) -> None:
    win = PetWindow()
    qtbot.addWidget(win)
    win.set_dnd(True)
    with patch.object(win._rooster_sounds, "play_async") as mock_play:
        assert win.trigger_rooster_sound("crow", force=True) is None
        mock_play.assert_not_called()

    now = [1000.0]
    sched = FeatureScheduler(AppSettings(app_comments_enabled=True), clock=lambda: now[0])
    assert all(e.kind != "app_comment" for e in sched.poll(active_process="tufan.exe"))
    now[0] += 10.0
    assert all(e.kind != "app_comment" for e in sched.poll(active_process="tinytufan.exe"))
