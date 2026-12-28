"""Voice interfaces, settings, and privacy sanitization for Bangla TTS."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Iterable, Protocol


BANGLA_VOICE_NAME = "bn-BD-PradeepNeural"


@dataclass(frozen=True)
class VoiceSettings:
    """Runtime voice settings passed to the speech engine."""

    voice_enabled: bool = True
    volume: int = 90                   # 0..100
    rate: int = -1                     # -5..+5 speed adjustment
    pitch: int = 0                     # -5..+5 pitch adjustment
    muted: bool = False
    english_voice_enabled: bool = True
    bangla_voice_enabled: bool = True
    azure_speech_key: str = ""
    azure_speech_region: str = ""


class SpeechEngine(Protocol):
    """Protocol implemented by both the real Windows/Azure engine and test fakes."""

    def speak(
        self,
        text: str,
        language: str,
        blocked_terms: Iterable[str] = (),
    ) -> None: ...

    def update_settings(self, settings: VoiceSettings) -> None: ...

    def stop(self) -> None: ...


def sanitize_bangla_text(text: str, blocked_terms: Iterable[str] = ()) -> str:
    """Ensure app/process/file names are never sent to the online Bangla TTS service."""
    result = text.strip()
    if not result:
        return ""
    # Remove any explicit blocked term (e.g., active process name or stem)
    for term in blocked_terms:
        clean = term.strip()
        if not clean:
            continue
        pattern = re.compile(re.escape(clean), re.IGNORECASE)
        result = pattern.sub("", result)
    # Strip Windows-style file paths, UNC paths, executables, and common document/code filenames
    result = re.sub(r"[A-Za-z]:\\[^\s]+", "", result)
    result = re.sub(r"\\\\[^\s]+", "", result)
    result = re.sub(
        r"\b[\w\-]+\.(?:exe|dll|bat|cmd|ps1|py|js|ts|pdf|docx?|xlsx?|pptx?|txt|md|json|db|sqlite)\b",
        "",
        result,
        flags=re.IGNORECASE,
    )
    return re.sub(r"\s{2,}", " ", result).strip()


_AZURE_REGION_RE = re.compile(r"^[a-z0-9]+$")
KNOWN_AZURE_REGIONS: frozenset[str] = frozenset(
    {
        "eastus", "eastus2", "westus", "westus2", "westus3",
        "centralus", "northcentralus", "southcentralus", "westcentralus",
        "canadacentral", "canadaeast", "brazilsouth", "mexicocentral",
        "northeurope", "westeurope", "uksouth", "ukwest",
        "francecentral", "francesouth", "germanywestcentral", "germanynorth",
        "norwayeast", "norwaywest", "swedencentral", "switzerlandnorth", "switzerlandwest",
        "italynorth", "polandcentral", "spaincentral",
        "eastasia", "southeastasia", "japaneast", "japanwest",
        "koreacentral", "koreasouth", "australiaeast", "australiasoutheast",
        "australiacentral", "centralindia", "southindia", "jioindiawest",
        "uaenorth", "uaecentral", "southafricanorth", "qatarcentral", "israelcentral",
    }
)


def is_valid_azure_region(region: str) -> bool:
    """Strictly validate Azure Speech region against KNOWN_AZURE_REGIONS (no host injection)."""
    clean = region.strip().lower()
    if not clean:
        return True
    return bool(_AZURE_REGION_RE.match(clean)) and clean in KNOWN_AZURE_REGIONS
