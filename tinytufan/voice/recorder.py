"""Lightweight Windows push-to-talk WAV recorder using winmm (zero extra deps)."""

from __future__ import annotations

import ctypes
import os
import sys
import tempfile
from pathlib import Path


class RecorderError(RuntimeError):
    """Raised when push-to-talk microphone capture cannot start or complete."""


class PushToTalkRecorder:
    """Records short mono PCM WAV clips only while explicitly held/started by the user.

    Deletes the temporary WAV file immediately after reading its bytes so no audio
    is left behind on disk.
    """

    ALIAS = "tinytufan_ptt"

    def __init__(self) -> None:
        self._recording = False
        self._temp_path: Path | None = None

    @property
    def is_recording(self) -> bool:
        return self._recording

    def _mci(self, command: str) -> tuple[int, str]:
        if sys.platform != "win32":
            raise RecorderError("Push-to-talk recording requires Windows.")
        buf = ctypes.create_unicode_buffer(256)
        err = ctypes.windll.winmm.mciSendStringW(command, buf, len(buf), 0)
        return int(err), buf.value

    def _mci_error_text(self, code: int) -> str:
        if sys.platform != "win32":
            return "Unsupported platform"
        buf = ctypes.create_unicode_buffer(256)
        ctypes.windll.winmm.mciGetErrorStringW(code, buf, len(buf))
        return buf.value or f"MCI error {code}"

    def start(self) -> None:
        if self._recording:
            return
        self._cleanup_temp()
        err, _ = self._mci(f"open new type waveaudio alias {self.ALIAS}")
        if err != 0:
            raise RecorderError(f"Could not open microphone: {self._mci_error_text(err)}")
        self._mci(f"set {self.ALIAS} time format ms")
        self._mci(f"set {self.ALIAS} bitspersample 16 channels 1 samplespersec 16000")
        err, _ = self._mci(f"record {self.ALIAS}")
        if err != 0:
            self._mci(f"close {self.ALIAS}")
            raise RecorderError(f"Could not start recording: {self._mci_error_text(err)}")
        self._recording = True

    def stop(self) -> bytes:
        """Stop recording, read WAV bytes, close device, and delete temp file."""
        if not self._recording:
            return b""
        self._recording = False
        fd, raw_path = tempfile.mkstemp(prefix="tinytufan_ptt_", suffix=".wav")
        os.close(fd)
        self._temp_path = Path(raw_path)
        try:
            self._mci(f"stop {self.ALIAS}")
            escaped = str(self._temp_path).replace('"', "")
            err, _ = self._mci(f'save {self.ALIAS} "{escaped}"')
            self._mci(f"close {self.ALIAS}")
            if err != 0:
                raise RecorderError(f"Could not save recording: {self._mci_error_text(err)}")
            if not self._temp_path.exists():
                return b""
            return self._temp_path.read_bytes()
        finally:
            self._cleanup_temp()

    def cancel(self) -> None:
        """Abort any active recording and discard temporary audio."""
        if not self._recording:
            self._cleanup_temp()
            return
        self._recording = False
        try:
            self._mci(f"stop {self.ALIAS}")
            self._mci(f"close {self.ALIAS}")
        except Exception:
            pass
        self._cleanup_temp()

    def _cleanup_temp(self) -> None:
        if self._temp_path is not None:
            try:
                if self._temp_path.exists():
                    self._temp_path.unlink()
            except OSError:
                pass
            self._temp_path = None
