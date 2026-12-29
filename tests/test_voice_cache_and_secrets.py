"""Tests for DPAPI secret storage and SHA-256 TTS audio cache."""

import logging
import sqlite3
import sys
from pathlib import Path
from unittest.mock import patch

from tinytufan.storage.database import AppSettings, Storage
from tinytufan.storage.secrets import (
    consume_plain_fallback_warning,
    is_secret_unprotected,
    protect_secret,
    unprotect_secret,
)
from tinytufan.ui.settings_window import SettingsWindow
from tinytufan.voice.cache import AudioCache


def test_secret_protection_roundtrip() -> None:
    secret = "my-azure-secret-key-12345"
    protected = protect_secret(secret)
    if sys.platform == "win32":
        assert protected.startswith("dpapi:")
        assert secret not in protected
        assert is_secret_unprotected(protected) is False
    else:
        assert protected == f"plain:{secret}"
        assert is_secret_unprotected(protected) is True
    assert unprotect_secret(protected) == secret
    assert protect_secret("") == ""
    assert unprotect_secret("") == ""


def test_plain_fallback_marks_value_and_warns_visibly(qtbot, tmp_path: Path, caplog) -> None:
    consume_plain_fallback_warning()
    with caplog.at_level(logging.WARNING, logger="tinytufan.secrets"):
        with patch("tinytufan.storage.secrets.sys.platform", "linux"):
            marked = protect_secret("fallback-key-999")
    assert marked == "plain:fallback-key-999"
    assert is_secret_unprotected(marked) is True
    assert unprotect_secret(marked) == "fallback-key-999"
    assert consume_plain_fallback_warning() is True
    assert consume_plain_fallback_warning() is False
    assert "plain:" in caplog.text

    db_path = tmp_path / "fallback.db"
    store = Storage(db_path)
    try:
        with patch("tinytufan.storage.secrets.sys.platform", "linux"):
            store.save_settings(AppSettings(azure_speech_key="fallback-key-999"))
        assert store.has_unprotected_secrets() is True
        dlg = SettingsWindow(store, store.load_settings())
        qtbot.addWidget(dlg)
        assert dlg._secret_warning.isHidden() is False
    finally:
        store.close()


def test_storage_encrypts_azure_key_at_rest(tmp_path: Path) -> None:
    db_path = tmp_path / "secure.db"
    store = Storage(db_path)
    try:
        store.save_settings(AppSettings(azure_speech_key="super-secret-value", voice_volume=65, voice_muted=True))
        loaded = store.load_settings()
        assert loaded.azure_speech_key == "super-secret-value"
        assert loaded.voice_volume == 65
        assert loaded.voice_muted is True
    finally:
        store.close()

    if sys.platform == "win32":
        conn = sqlite3.connect(str(db_path))
        raw = conn.execute("SELECT value FROM settings WHERE key='azure_speech_key'").fetchone()[0]
        conn.close()
        assert "super-secret-value" not in raw
        assert raw.startswith("dpapi:")


def test_audio_cache_stores_retrieves_and_clears(tmp_path: Path) -> None:
    cache = AudioCache(tmp_path / "cache")
    assert cache.get("bn-BD-PradeepNeural", "হ্যালো") is None
    cache.put("bn-BD-PradeepNeural", "হ্যালো", b"RIFF1234")
    assert cache.get("bn-BD-PradeepNeural", "হ্যালো") == b"RIFF1234"
    assert cache.get("other-voice", "হ্যালো") is None
    removed = cache.clear()
    assert removed == 1
    assert cache.get("bn-BD-PradeepNeural", "হ্যালো") is None
