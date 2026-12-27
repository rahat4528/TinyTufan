"""Disk cache for synthesized Bangla TTS audio so repeated lines never re-fetch."""

from __future__ import annotations

import hashlib
from pathlib import Path

from tinytufan.storage.database import default_data_dir


def default_audio_cache_dir() -> Path:
    return default_data_dir() / "audio_cache"


class AudioCache:
    """Content-addressed WAV cache keyed by SHA-256 of (voice_name, text)."""

    def __init__(self, cache_dir: Path | str | None = None) -> None:
        self.cache_dir = Path(cache_dir) if cache_dir is not None else default_audio_cache_dir()
        self.cache_dir.mkdir(parents=True, exist_ok=True)

    def _path_for(self, voice_name: str, text: str) -> Path:
        digest = hashlib.sha256(f"{voice_name}\0{text.strip()}".encode("utf-8")).hexdigest()
        return self.cache_dir / f"{digest}.wav"

    def get(self, voice_name: str, text: str) -> bytes | None:
        path = self._path_for(voice_name, text)
        if not path.is_file():
            return None
        try:
            data = path.read_bytes()
            return data if data else None
        except OSError:
            return None

    def put(self, voice_name: str, text: str, wav_data: bytes) -> None:
        if not wav_data:
            return
        path = self._path_for(voice_name, text)
        try:
            path.write_bytes(wav_data)
        except OSError:
            pass

    def clear(self) -> int:
        """Delete all cached WAV files; returns count removed."""
        removed = 0
        for path in self.cache_dir.glob("*.wav"):
            try:
                path.unlink()
                removed += 1
            except OSError:
                pass
        return removed
