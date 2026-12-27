"""Mood states for Tufan."""

from enum import Enum


class Mood(str, Enum):
    """Emotional moods affecting expression and posture."""

    CONTENT = "content"
    HAPPY = "happy"
    UPSET = "upset"
