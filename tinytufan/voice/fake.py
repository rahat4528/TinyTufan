"""Fake voice engine for deterministic unit and UI testing."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from tinytufan.voice.base import VoiceSettings, sanitize_bangla_text


@dataclass(frozen=True)
class SpokenUtterance:
    text: str
    language: str


class FakeVoiceEngine:
    """Records spoken utterances without touching audio hardware or the network."""

    def __init__(self, settings: VoiceSettings | None = None) -> None:
        self.settings = settings or VoiceSettings()
        self.history: list[SpokenUtterance] = []
        self.stopped = False

    def update_settings(self, settings: VoiceSettings) -> None:
        self.settings = settings

    def speak(
        self,
        text: str,
        language: str,
        blocked_terms: Iterable[str] = (),
    ) -> None:
        if not self.settings.voice_enabled:
            return
        lang = language.lower()
        if lang == "en" and not self.settings.english_voice_enabled:
            return
        if lang == "bn":
            if not self.settings.bangla_voice_enabled:
                return
            text = sanitize_bangla_text(text, blocked_terms)
            if not text:
                return
        self.history.append(SpokenUtterance(text=text, language=lang))

    def stop(self) -> None:
        self.stopped = True
