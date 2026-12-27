"""Non-blocking Windows SAPI (English male) + Azure Speech REST (Bangla) voice engine."""

from __future__ import annotations

import logging
import queue
import sys
import tempfile
import threading
import urllib.error
import urllib.request
from collections.abc import Callable, Iterable
from pathlib import Path
from xml.sax.saxutils import escape

from tinytufan.voice.base import BANGLA_VOICE_NAME, VoiceSettings, sanitize_bangla_text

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


def synthesize_azure_bangla(
    text: str,
    api_key: str,
    region: str,
    timeout: float = 8.0,
) -> bytes | None:
    """Fetch WAV audio for Bangla text from Azure Speech REST API.

    Only the sanitized Bangla text is transmitted; returns None on missing
    credentials or any network/API error so Tufan degrades silently.
    """
    key = api_key.strip()
    reg = region.strip()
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
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        logger.warning("Bangla TTS request failed: %s", exc)
    return None


def _speak_english_sapi(text: str) -> None:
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
        # Slightly deeper, calm pace for Tufan's manly charm
        speaker.Rate = -1
        speaker.Volume = 92
        speaker.Speak(text)
    except Exception as exc:  # pragma: no cover - depends on host SAPI voices
        logger.warning("Windows SAPI speech failed: %s", exc)
    finally:
        pythoncom.CoUninitialize()


def _play_wav_bytes(wav_data: bytes) -> None:
    """Write WAV bytes to a temp file, play synchronously, then delete immediately."""
    if sys.platform != "win32" or not wav_data:
        return
    import winsound

    tmp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
            tmp.write(wav_data)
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
    """Threaded voice engine keeping Qt animations completely smooth."""

    def __init__(
        self,
        settings: VoiceSettings | None = None,
        english_speaker: Callable[[str], None] | None = None,
        bangla_synthesizer: Callable[[str, str, str], bytes | None] | None = None,
        wav_player: Callable[[bytes], None] | None = None,
    ) -> None:
        self._settings = settings or VoiceSettings()
        self._lock = threading.Lock()
        self._english_speaker = english_speaker or _speak_english_sapi
        self._bangla_synth = bangla_synthesizer or synthesize_azure_bangla
        self._wav_player = wav_player or _play_wav_bytes

        self._queue: queue.Queue[tuple[str, str] | None] = queue.Queue()
        self._stop_event = threading.Event()
        self._worker = threading.Thread(target=self._run, name="TinyTufanVoice", daemon=True)
        self._worker.start()

    def update_settings(self, settings: VoiceSettings) -> None:
        with self._lock:
            self._settings = settings

    def speak(
        self,
        text: str,
        language: str,
        blocked_terms: Iterable[str] = (),
    ) -> None:
        with self._lock:
            cfg = self._settings
        if not cfg.voice_enabled:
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
            if not cfg.azure_speech_key.strip() or not cfg.azure_speech_region.strip():
                return
            clean = sanitize_bangla_text(clean, blocked_terms)
            if not clean:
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
            if not cfg.voice_enabled:
                continue
            if lang == "en":
                self._english_speaker(text)
            elif lang == "bn":
                wav = self._bangla_synth(
                    text,
                    cfg.azure_speech_key,
                    cfg.azure_speech_region,
                )
                if wav:
                    self._wav_player(wav)
