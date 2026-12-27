"""Non-blocking Windows SAPI (English male) + cached Azure Speech REST (Bangla) voice engine."""

from __future__ import annotations

import array
import io
import logging
import queue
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


def build_bangla_ssml(text: str, voice_name: str = BANGLA_VOICE_NAME) -> bytes:
    """Build UTF-8 SSML payload for Azure Speech TTS."""
    safe_text = escape(text)
    ssml = (
        "<speak version='1.0' xml:lang='bn-BD'>"
        f"<voice xml:lang='bn-BD' name='{escape(voice_name)}'>{safe_text}</voice>"
        "</speak>"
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


class AzureAuthError(RuntimeError):
    """Raised when Azure Speech rejects the user's API key or region (HTTP 401/403)."""


def synthesize_azure_bangla(
    text: str,
    api_key: str,
    region: str,
    timeout: float = 8.0,
) -> bytes | None:
    """Fetch WAV audio for Bangla text from Azure Speech REST API.

    Raises AzureAuthError on HTTP 401/403 so callers can report a clear message.
    Returns None on missing credentials or transient network/server errors.
    """
    key = api_key.strip()
    reg = region.strip().lower()
    if not key or not reg or not text.strip():
        return None

    url = f"https://{reg}.tts.speech.microsoft.com/cognitiveservices/v1"
    body = build_bangla_ssml(text)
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


def _speak_english_sapi(text: str, volume: int = 90) -> None:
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
        speaker.Rate = -1
        speaker.Volume = max(0, min(100, int(volume)))
        speaker.Speak(text)
    except Exception as exc:  # pragma: no cover - depends on host SAPI voices
        logger.warning("Windows SAPI speech failed: %s", exc)
    finally:
        pythoncom.CoUninitialize()


def _play_wav_bytes(wav_data: bytes, volume: int = 90) -> None:
    """Scale volume, write to temp WAV, play synchronously, then delete immediately."""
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
    """Threaded voice engine with FIFO queue, volume/mute, cache, and one-time error notices."""

    def __init__(
        self,
        settings: VoiceSettings | None = None,
        english_speaker: Callable[..., None] | None = None,
        bangla_synthesizer: Callable[[str, str, str], bytes | None] | None = None,
        wav_player: Callable[..., None] | None = None,
        cache: AudioCache | None = None,
        error_notifier: Callable[[str, str], None] | None = None,
    ) -> None:
        self._settings = settings or VoiceSettings()
        self._lock = threading.Lock()
        self._english_speaker = english_speaker or _speak_english_sapi
        self._bangla_synth = bangla_synthesizer or synthesize_azure_bangla
        self._wav_player = wav_player or _play_wav_bytes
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

    def update_settings(self, settings: VoiceSettings) -> None:
        with self._lock:
            self._settings = settings
            self._reported_errors.clear()

    def _notify_once(self, code: str, message: str) -> None:
        with self._lock:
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
                    self._english_speaker(text, cfg.volume)
                except TypeError:
                    self._english_speaker(text)
            elif lang == "bn":
                wav = self._cache.get(BANGLA_VOICE_NAME, text)
                if wav is None:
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
                    if wav:
                        self._cache.put(BANGLA_VOICE_NAME, text, wav)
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
