"""Real-recording rooster audio manager with crow variation, 20s spacing, and beak sync.

Strictly plays ONLY real user-provided or licensed WAV recordings placed inside
``rooster-sounds/`` (never generates AI, human, or cartoon imitations).
"""

from __future__ import annotations

import array
import math
import random
import sys
import tempfile
import wave
from pathlib import Path

from tinytufan.storage.database import default_data_dir
from tinytufan.voice.engine import scale_pcm_wav_volume


def resolve_rooster_sounds_dir() -> Path:
    """Locate rooster-sounds/ reliably from source, PyInstaller .exe, or %APPDATA%."""
    appdata_dir = default_data_dir() / "rooster-sounds"
    if appdata_dir.is_dir() and any(appdata_dir.glob("*.wav")):
        return appdata_dir
    if getattr(sys, "frozen", False):
        exe_dir = Path(sys.executable).resolve().parent / "rooster-sounds"
        if exe_dir.is_dir():
            return exe_dir
    repo_dir = Path(__file__).resolve().parents[2] / "rooster-sounds"
    if repo_dir.is_dir():
        return repo_dir
    return appdata_dir


def compute_wav_envelope(wav_path: Path, buckets: int = 28) -> tuple[float, list[float]]:
    """Return (duration_seconds, normalized_rms_envelope[0..1]) for syncing beak movement."""
    try:
        with wave.open(str(wav_path), "rb") as wf:
            frames = wf.getnframes()
            rate = max(1, wf.getframerate())
            channels = max(1, wf.getnchannels())
            sampwidth = wf.getsampwidth()
            duration = frames / float(rate)
            raw = wf.readframes(frames)
    except Exception:
        return 0.0, []

    if not raw or sampwidth != 2 or duration <= 0.0:
        return duration, []

    samples = array.array("h")
    samples.frombytes(raw)
    if channels > 1:
        samples = samples[::channels]
    n = len(samples)
    if n == 0:
        return duration, []

    step = max(1, n // max(1, buckets))
    rms_vals: list[float] = []
    for i in range(0, n, step):
        chunk = samples[i : i + step]
        mean_sq = sum(s * s for s in chunk) / max(1, len(chunk))
        rms_vals.append(math.sqrt(mean_sq))
    peak = max(rms_vals) if rms_vals else 1.0
    if peak <= 1e-6:
        return duration, [0.0 for _ in rms_vals]
    return duration, [min(1.0, v / peak) for v in rms_vals]


class RoosterSoundManager:
    """Discovers and plays real WAV recordings (`crow_*.wav`, `cluck_*.wav`, `alarm_*.wav`)."""

    MIN_CROW_INTERVAL_S = 20.0

    def __init__(
        self,
        sounds_dir: Path | str | None = None,
        rng: random.Random | None = None,
    ) -> None:
        self._dir = Path(sounds_dir) if sounds_dir is not None else resolve_rooster_sounds_dir()
        self._rng = rng or random.Random()
        self._last_crow_time = -self.MIN_CROW_INTERVAL_S
        self._last_played: dict[str, Path] = {}
        self._envelopes: dict[Path, tuple[float, list[float]]] = {}
        self._missing_notified: set[str] = set()

    def missing_notice_once(self, kind: str) -> str | None:
        """Return a one-time friendly notice listing exact missing WAV filenames, or None."""
        k = kind.strip().lower()
        if self.list_clips(k) or k in self._missing_notified:
            return None
        self._missing_notified.add(k)
        return (
            f"No real {k} WAV found. Add {k}_1.wav (e.g. crow_1..5.wav, cluck_1..2.wav, "
            f"alarm_1..2.wav) to: {self._dir}"
        )

    @property
    def sounds_dir(self) -> Path:
        return self._dir

    def list_clips(self, kind: str) -> list[Path]:
        """Return matching real WAV files for 'crow', 'cluck', or 'alarm'."""
        if not self._dir.is_dir():
            return []
        prefix = kind.strip().lower()
        return sorted(p for p in self._dir.glob(f"{prefix}*.wav") if p.is_file())

    @property
    def has_real_crow_recordings(self) -> bool:
        return bool(self.list_clips("crow"))

    def pick_clip(self, kind: str, now_s: float, force: bool = False) -> Path | None:
        """Choose a varied clip while respecting the 20s minimum crow interval."""
        k = kind.strip().lower()
        if not force and k == "crow" and (now_s - self._last_crow_time) < self.MIN_CROW_INTERVAL_S:
            return None
        clips = self.list_clips(k)
        if not clips:
            return None
        previous = self._last_played.get(k)
        pool = [c for c in clips if c != previous] if len(clips) > 1 and previous in clips else clips
        chosen = self._rng.choice(pool)
        self._last_played[k] = chosen
        if k == "crow":
            self._last_crow_time = now_s
        return chosen

    def get_envelope(self, wav_path: Path) -> tuple[float, list[float]]:
        if wav_path not in self._envelopes:
            self._envelopes[wav_path] = compute_wav_envelope(wav_path)
        return self._envelopes[wav_path]

    def sample_beak_open(self, wav_path: Path, elapsed_s: float) -> float | None:
        """Return normalized beak openness (0..1) at ``elapsed_s``, or None after clip ends."""
        duration, env = self.get_envelope(wav_path)
        if duration <= 0.0 or not env or elapsed_s >= duration:
            return None
        idx = min(len(env) - 1, max(0, int((elapsed_s / duration) * len(env))))
        return env[idx]

    def play_async(self, wav_path: Path, muted: bool = False, volume: int = 90) -> bool:
        """Play a real WAV clip asynchronously on Windows (respects mute and volume 0..100)."""
        vol = max(0, min(100, int(volume)))
        if muted or vol <= 0 or sys.platform != "win32" or not wav_path.is_file():
            return False
        play_path = wav_path
        if vol < 100:
            self.stop()
            try:
                scaled = scale_pcm_wav_volume(wav_path.read_bytes(), vol)
                tmp_path = Path(tempfile.gettempdir()) / "tinytufan_rooster_play.wav"
                tmp_path.write_bytes(scaled)
                play_path = tmp_path
            except Exception:
                play_path = wav_path
        try:
            import winsound

            winsound.PlaySound(
                str(play_path),
                winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT,
            )
            return True
        except Exception:
            return False

    def stop(self) -> None:
        if sys.platform == "win32":
            try:
                import winsound

                winsound.PlaySound(None, winsound.SND_PURGE)
            except Exception:
                pass
