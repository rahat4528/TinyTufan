"""Mood states and clear trigger engine for Tufan."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from enum import Enum

from tinytufan.pet.states import PetState


class Mood(str, Enum):
    """Emotional moods affecting face, animation, speech, and game availability."""

    CONTENT = "content"
    HAPPY = "happy"
    BORED = "bored"
    SLEEPY = "sleepy"
    EXCITED = "excited"
    FOCUSED = "focused"
    DIZZY = "dizzy"
    UPSET = "upset"


ALL_MOODS: tuple[Mood, ...] = (
    Mood.HAPPY,
    Mood.BORED,
    Mood.SLEEPY,
    Mood.EXCITED,
    Mood.FOCUSED,
    Mood.DIZZY,
    Mood.UPSET,
)


class MoodEngine:
    """Computes Tufan's mood from clear, testable triggers.

    Priority (highest to lowest):
      1. Upset (persisted across restarts until user apologizes)
      2. Dizzy (while physics state is DIZZY)
      3. Focused (while focus timer is active)
      4. Temporary reaction mood (HAPPY / EXCITED for a short duration)
      5. Idle / time triggers (SLEEPY after long idle or late night; BORED after medium idle)
      6. Baseline CONTENT
    """

    BORED_AFTER_SECONDS = 10 * 60.0     # 10 min idle (per final blueprint)
    SLEEPY_AFTER_SECONDS = 25 * 60.0    # 25 min long idle
    REACTION_DURATION = 18.0            # seconds for HAPPY / EXCITED pulse

    def __init__(
        self,
        clock: Callable[[], float],
        now_fn: Callable[[], datetime] = datetime.now,
        is_upset: bool = False,
    ) -> None:
        self._clock = clock
        self._now_fn = now_fn
        now = self._clock()

        self._upset = bool(is_upset)
        self._last_interaction = now
        self._focus_active = False
        self._reaction_mood: Mood | None = None
        self._reaction_until = 0.0
        self._manual_override: Mood | None = None

    @property
    def is_upset(self) -> bool:
        return self._upset

    @property
    def can_play_games(self) -> bool:
        """While upset, Tufan refuses games (but still delivers alerts)."""
        return not self._upset

    def record_interaction(self) -> None:
        """Reset idle timers when the user interacts with Tufan."""
        self._last_interaction = self._clock()
        self._manual_override = None

    def set_focus_active(self, active: bool) -> None:
        self._focus_active = bool(active)
        if active:
            self._manual_override = None

    def trigger_upset(self) -> None:
        """Set upset persistently until apologized to."""
        self._upset = True
        self._reaction_mood = None
        self._manual_override = None
        self._last_interaction = self._clock()

    def apologize(self) -> bool:
        """Clear persistent upset mood and react happily."""
        if not self._upset:
            return False
        self._upset = False
        self._manual_override = None
        self.trigger_happy(duration=20.0)
        return True

    def trigger_happy(self, duration: float = REACTION_DURATION) -> None:
        if self._upset:
            return
        self._manual_override = None
        self._reaction_mood = Mood.HAPPY
        self._reaction_until = self._clock() + max(1.0, duration)
        self._last_interaction = self._clock()

    def trigger_excited(self, duration: float = REACTION_DURATION) -> None:
        if self._upset:
            return
        self._manual_override = None
        self._reaction_mood = Mood.EXCITED
        self._reaction_until = self._clock() + max(1.0, duration)
        self._last_interaction = self._clock()

    def force_mood(self, mood: Mood) -> None:
        """Explicitly set a mood (used for manual testing / Mood menu)."""
        if mood == Mood.UPSET:
            self.trigger_upset()
            return
        self._upset = False
        self._manual_override = mood
        self._last_interaction = self._clock()

    def current_mood(self, pet_state: PetState = PetState.PERCHED) -> Mood:
        """Evaluate the active mood from current triggers."""
        if self._upset:
            return Mood.UPSET
        if pet_state == PetState.DIZZY:
            return Mood.DIZZY
        if self._manual_override is not None:
            return self._manual_override
        if self._focus_active:
            return Mood.FOCUSED

        now = self._clock()
        if self._reaction_mood is not None and now < self._reaction_until:
            return self._reaction_mood
        self._reaction_mood = None

        idle = now - self._last_interaction
        if idle >= self.SLEEPY_AFTER_SECONDS:
            return Mood.SLEEPY

        hour = self._now_fn().hour
        if (hour >= 23 or hour < 5) and idle >= 90.0:
            return Mood.SLEEPY

        if idle >= self.BORED_AFTER_SECONDS:
            return Mood.BORED

        return Mood.CONTENT
