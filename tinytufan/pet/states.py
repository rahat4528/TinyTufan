"""High-level behavior states for Tufan."""

from enum import Enum


class PetState(str, Enum):
    """Behavior states driving Tufan's animation and interactions."""

    PERCHED = "perched"
    IDLE = "idle"
