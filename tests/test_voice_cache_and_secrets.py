"""Tests for DPAPI secret storage and SHA-256 TTS audio cache."""

import sqlite3
import sys
from pathlib import Path

from tinytufan.storage.database import AppSettings, Storage
from tinytufan.storage.secrets import protect_secret, unprotect_secret
from tinytufan.voice.cache import AudioCache


def test_secret_protection_roundtrip() -> None:
    secret = "my-azure-secret-key-12345"
    protected = protect_secret(secret)
    if sys.platform == "win32":
        assert protected.startswith("dpapi:")
        assert secret not in protected
    assert unprotect_secret(protected) == secret
    assert protect_secret("") == ""
    assert unprotect_secret("") == ""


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
