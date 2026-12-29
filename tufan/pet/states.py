"""High-level behavior states for Tufan."""

from enum import Enum


class PetState(str, Enum):
    """Behavior states driving Tufan's physics, animation, and interactions."""

    PERCHED = "perched"
    DRAGGED = "dragged"
    FALLING = "falling"
    TUMBLING = "tumbling"
    BOUNCING = "bouncing"
    DIZZY = "dizzy"
    RECOVERING = "recovering"
    IDLE = "idle"
