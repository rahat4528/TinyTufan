"""Non-blocking Windows SAPI (English male) + cached Azure Speech REST (Bangla) voice engine."""

from __future__ import annotations

import array
import io
import logging
import queue
import re
import sys
import tempfile
import threading
import urllib.error
import urllib.request
import wave
from collections.abc import Callable, Iterable
from pathlib import Path
from xml.sax.saxutils import escape

from tinytufan.voice.base import BANGLA_VOICE_NAME, VoiceSettings, sanitize_bangla_text
from tinytufan.voice.cache import AudioCache

logger = logging.getLogger(__name__)

_MALE_VOICE_HINTS = ("david", "mark", "george", "richard", "james", "guy", "male")
_SVSF_PURGE_BEFORE_SPEAK = 2


class AzureAuthError(RuntimeError):
    """Raised when Azure Speech rejects the user's API key or region (HTTP 401/403)."""


def build_bangla_ssml(
    text: str,
    voice_name: str = BANGLA_VOICE_NAME,
    rate: int = 0,
    pitch: int = 0,
) -> bytes:
    """Build UTF-8 SSML payload for Azure Speech TTS with speed & pitch."""
    safe_text = escape(text)
    rate_pct = max(-30, min(30, int(rate) * 6))
    pitch_st = max(-6, min(6, int(pitch)))
    rate_str = f"{rate_pct:+d}%"
    pitch_str = f"{pitch_st:+d}st"
    ssml = (
        "<speak version='1.0' xml:lang='bn-BD'>"
        f"<voice xml:lang='bn-BD' name='{escape(voice_name)}'>"
        f"<prosody rate='{rate_str}' pitch='{pitch_str}'>{safe_text}</prosody>"
        "</voice></speak>"
    )
    return ssml.encode("utf-8")


def scale_pcm_wav_volume(wav_data: bytes, volume: int) -> bytes:
    """Scale 16-bit PCM WAV amplitude without requiring deprecated audioop."""
    vol = max(0, min(100, int(volume)))
    if vol >= 100 or not wav_data:
        return wav_data
    factor = vol / 100.0
    try:
        with wave.open(io.BytesIO(wav_data), "rb") as src:
            params = src.getparams()
            if params.sampwidth != 2:
                return wav_data
            frames = src.readframes(params.nframes)
        samples = array.array("h")
        samples.frombytes(frames)
        for idx, sample in enumerate(samples):
            samples[idx] = max(-32768, min(32767, int(sample * factor)))
        out = io.BytesIO()
        with wave.open(out, "wb") as dst:
            dst.setparams(params)
            dst.writeframes(samples.tobytes())
        return out.getvalue()
    except (wave.Error, EOFError, ValueError):
        return wav_data


_AZURE_REGION_RE = re.compile(r"^[a-z0-9]{2,32}$")


def is_valid_azure_region(region: str) -> bool:
    """Strictly validate Azure Speech region slug to prevent host/URL injection."""
    clean = region.strip().lower()
    return not clean or bool(_AZURE_REGION_RE.match(clean))


def synthesize_azure_bangla(
    text: str,
    api_key: str,
    region: str,
    timeout: float = 8.0,
    rate: int = 0,
    pitch: int = 0,
) -> bytes | None:
    """Fetch WAV audio for Bangla text from Azure Speech REST API."""
    key = api_key.strip()
    reg = region.strip().lower()
    if not key or not reg or not text.strip():
        return None
    if not _AZURE_REGION_RE.match(reg):
        logger.warning("Rejected invalid Azure Speech region format.")
        return None

    url = f"https://{reg}.tts.speech.microsoft.com/cognitiveservices/v1"
    body = build_bangla_ssml(text, rate=rate, pitch=pitch)
    req = urllib.request.Request(
        url,
        data=body,
        method="POST",
        headers={
            "Ocp-Apim-Subscription-Key": key,
            "Content-Type": "application/ssml+xml",
            "X-Microsoft-OutputFormat": "riff-16khz-16bit-mono-pcm",
            "User-Agent": "TinyTufan",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            if resp.status == 200:
                return resp.read()
    except urllib.error.HTTPError as exc:
        if exc.code in (401, 403):
            logger.warning("Bangla TTS rejected key/region (HTTP %s).", exc.code)
            raise AzureAuthError(f"HTTP {exc.code}") from exc
        logger.warning("Bangla TTS HTTP error: %s", exc.code)
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        logger.warning("Bangla TTS request failed: %s", exc)
    return None


def _purge_active_windows_audio() -> None:
    """Immediately stop active Windows WAV playback."""
    if sys.platform != "win32":
        return
    try:
        import winsound

        winsound.PlaySound(None, winsound.SND_PURGE)
    except Exception:
        pass


def _speak_english_sapi(text: str, volume: int = 90, rate: int = -1) -> None:
    """Speak English offline using Windows SAPI preferring a male voice."""
    if sys.platform != "win32":
        return
    try:
        import pythoncom
        import win32com.client
    except ImportError:
        logger.warning("pywin32 not available for English SAPI speech.")
        return

    pythoncom.CoInitialize()
    try:
        speaker = win32com.client.Dispatch("SAPI.SpVoice")
        voices = speaker.GetVoices()
        selected = None
        for idx in range(voices.Count):
            voice = voices.Item(idx)
            desc = str(voice.GetDescription()).lower()
            if any(hint in desc for hint in _MALE_VOICE_HINTS):
                selected = voice
                break
        if selected is not None:
            speaker.Voice = selected
        speaker.Rate = max(-5, min(5, int(rate)))
        speaker.Volume = max(0, min(100, int(volume)))
        speaker.Speak(text)
    except Exception as exc:  # pragma: no cover - depends on host SAPI voices
        logger.warning("Windows SAPI speech failed: %s", exc)
    finally:
        pythoncom.CoUninitialize()


def _play_wav_bytes(wav_data: bytes, volume: int = 90) -> None:
    """Scale volume, write to temp WAV, play, then delete immediately."""
    if sys.platform != "win32" or not wav_data or volume <= 0:
        return
    import winsound

    payload = scale_pcm_wav_volume(wav_data, volume)
    tmp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
            tmp.write(payload)
            tmp_path = Path(tmp.name)
        winsound.PlaySound(str(tmp_path), winsound.SND_FILENAME)
    except Exception as exc:  # pragma: no cover - depends on host audio device
        logger.warning("WAV playback failed: %s", exc)
    finally:
        if tmp_path is not None and tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass


class VoiceEngine:
    """Threaded voice engine with FIFO queue, volume/speed/pitch, immediate mute, cache, and one-time notices."""

    def __init__(
        self,
        settings: VoiceSettings | None = None,
        english_speaker: Callable[..., None] | None = None,
        bangla_synthesizer: Callable[..., bytes | None] | None = None,
        wav_player: Callable[..., None] | None = None,
        cache: AudioCache | None = None,
        error_notifier: Callable[[str, str], None] | None = None,
        audio_purger: Callable[[], None] | None = None,
    ) -> None:
        self._settings = settings or VoiceSettings()
        self._lock = threading.Lock()
        self._english_speaker = english_speaker or _speak_english_sapi
        self._bangla_synth = bangla_synthesizer or synthesize_azure_bangla
        self._wav_player = wav_player or _play_wav_bytes
        self._audio_purger = audio_purger or _purge_active_windows_audio
        self._cache = cache if cache is not None else AudioCache()
        self._error_notifier = error_notifier
        self._reported_errors: set[str] = set()

        self._queue: queue.Queue[tuple[str, str] | None] = queue.Queue()
        self._stop_event = threading.Event()
        self._worker = threading.Thread(target=self._run, name="TinyTufanVoice", daemon=True)
        self._worker.start()

    @property
    def cache(self) -> AudioCache:
        return self._cache

    @property
    def queue_size(self) -> int:
        return self._queue.qsize()

    def clear_queue_and_interrupt(self) -> None:
        """Immediately drain pending speech and purge active WAV playback."""
        while True:
            try:
                item = self._queue.get_nowait()
                if item is None:
                    self._queue.put(None)
                    break
            except queue.Empty:
                break
        self._audio_purger()

    def update_settings(self, settings: VoiceSettings) -> None:
        should_interrupt = False
        with self._lock:
            self._settings = settings
            self._reported_errors.clear()
            should_interrupt = (not settings.voice_enabled) or settings.muted or settings.volume <= 0
        if should_interrupt:
            self.clear_queue_and_interrupt()

    def _notify_once(self, code: str, message: str) -> None:
        with self._lock:
            if not self._settings.voice_enabled or self._settings.muted:
                return
            if code in self._reported_errors:
                return
            self._reported_errors.add(code)
            notifier = self._error_notifier
        if notifier is not None:
            notifier(code, message)

    def speak(
        self,
        text: str,
        language: str,
        blocked_terms: Iterable[str] = (),
    ) -> None:
        with self._lock:
            cfg = self._settings
        if not cfg.voice_enabled or cfg.muted or cfg.volume <= 0:
            return
        lang = language.lower()
        clean = text.strip()
        if not clean:
            return
        if lang == "en":
            if not cfg.english_voice_enabled:
                return
        elif lang == "bn":
            if not cfg.bangla_voice_enabled:
                return
            clean = sanitize_bangla_text(clean, blocked_terms)
            if not clean:
                return
            if not cfg.azure_speech_key.strip() or not cfg.azure_speech_region.strip():
                self._notify_once(
                    "missing_key",
                    "Bangla voice needs your Azure Speech key and region in Settings. Showing text only.",
                )
                return
        else:
            return
        self._queue.put((lang, clean))

    def stop(self) -> None:
        self._stop_event.set()
        self.clear_queue_and_interrupt()
        self._queue.put(None)
        if self._worker.is_alive():
            self._worker.join(timeout=1.5)

    def _run(self) -> None:
        while not self._stop_event.is_set():
            item = self._queue.get()
            if item is None:
                break
            lang, text = item
            with self._lock:
                cfg = self._settings
            if not cfg.voice_enabled or cfg.muted or cfg.volume <= 0:
                continue
            if lang == "en":
                try:
                    self._english_speaker(text, cfg.volume, cfg.rate)
                except TypeError:
                    try:
                        self._english_speaker(text, cfg.volume)
                    except TypeError:
                        self._english_speaker(text)
            elif lang == "bn":
                cache_key = f"{BANGLA_VOICE_NAME}:{cfg.rate}:{cfg.pitch}"
                wav = self._cache.get(cache_key, text)
                if wav is None:
                    try:
                        wav = self._bangla_synth(
                            text,
                            cfg.azure_speech_key,
                            cfg.azure_speech_region,
                            rate=cfg.rate,
                            pitch=cfg.pitch,
                        )
                    except TypeError:
                        try:
                            wav = self._bangla_synth(
                                text,
                                cfg.azure_speech_key,
                                cfg.azure_speech_region,
                            )
                        except AzureAuthError:
                            self._notify_once(
                                "auth_error",
                                "Azure rejected your Bangla speech key or region. Check Settings. Showing text only.",
                            )
                            continue
                    except AzureAuthError:
                        self._notify_once(
                            "auth_error",
                            "Azure rejected your Bangla speech key or region. Check Settings. Showing text only.",
                        )
                        continue
                    if wav:
                        self._cache.put(cache_key, text, wav)
                    else:
                        self._notify_once(
                            "network_error",
                            "Could not reach Azure Bangla voice right now. Showing text only.",
                        )
                        continue
                try:
                    self._wav_player(wav, cfg.volume)
                except TypeError:
                    self._wav_player(wav)
