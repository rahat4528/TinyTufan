"""Pure-Python logic for Tufan's three mini-games (RPS, Guess My Number, 30s Catch Me)."""

from __future__ import annotations

import math
import random
from dataclasses import dataclass
from enum import Enum

from tinytufan.pet.physics import ScreenRect


class RpsChoice(str, Enum):
    ROCK = "rock"
    PAPER = "paper"
    SCISSORS = "scissors"


@dataclass(frozen=True)
class RpsRound:
    player: RpsChoice
    tufan: RpsChoice
    outcome: str  # "win", "lose", or "draw"
    message_en: str
    message_bn: str


_BEATS = {
    RpsChoice.ROCK: RpsChoice.SCISSORS,
    RpsChoice.PAPER: RpsChoice.ROCK,
    RpsChoice.SCISSORS: RpsChoice.PAPER,
}


class RockPaperScissors:
    """Tracks score across rounds of Rock Paper Scissors against Tufan."""

    def __init__(self, rng: random.Random | None = None) -> None:
        self._rng = rng or random.Random()
        self.player_score = 0
        self.tufan_score = 0
        self.draws = 0

    def reset(self) -> None:
        self.player_score = 0
        self.tufan_score = 0
        self.draws = 0

    def play(self, player: RpsChoice) -> RpsRound:
        tufan = self._rng.choice(tuple(RpsChoice))
        if player == tufan:
            self.draws += 1
            return RpsRound(
                player, tufan, "draw",
                f"Tie! We both picked {tufan.value}.",
                "ড্র! দুজনেই একইটা দিলাম।",
            )
        if _BEATS[player] == tufan:
            self.player_score += 1
            return RpsRound(
                player, tufan, "win",
                f"You win! I picked {tufan.value}.",
                "তুমি জিতলে! আবার খেলো তো।",
            )
        self.tufan_score += 1
        return RpsRound(
            player, tufan, "lose",
            f"I win! My {tufan.value} beats your {player.value}.",
            "আমি জিতলাম! তুফানকে হারানো সহজ না।",
        )


@dataclass(frozen=True)
class GuessResult:
    outcome: str  # "low", "high", "correct", "lost", "invalid", or "finished"
    attempts: int
    attempts_left: int
    message_en: str
    message_bn: str


class GuessMyNumber:
    """Classic 1..100 guessing game with hints and attempt limit (win or lose)."""

    def __init__(
        self,
        low: int = 1,
        high: int = 100,
        max_attempts: int = 7,
        rng: random.Random | None = None,
    ) -> None:
        self.low = low
        self.high = high
        self.max_attempts = max(1, max_attempts)
        self._rng = rng or random.Random()
        self.target = 0
        self.attempts = 0
        self.solved = False
        self.lost = False
        self.reset()

    @property
    def attempts_left(self) -> int:
        return max(0, self.max_attempts - self.attempts)

    @property
    def finished(self) -> bool:
        return self.solved or self.lost

    def reset(self) -> None:
        self.target = self._rng.randint(self.low, self.high)
        self.attempts = 0
        self.solved = False
        self.lost = False

    def guess(self, value: int) -> GuessResult:
        if self.finished:
            return GuessResult(
                "finished", self.attempts, self.attempts_left,
                "Round over! Click New to play again.",
                "রাউন্ড শেষ! আবার খেলতে New চাপো।",
            )
        if value < self.low or value > self.high:
            return GuessResult(
                "invalid", self.attempts, self.attempts_left,
                f"Pick a number from {self.low} to {self.high}.",
                f"{self.low} থেকে {self.high} এর মধ্যে একটি সংখ্যা বলো।",
            )
        self.attempts += 1
        if value == self.target:
            self.solved = True
            return GuessResult(
                "correct", self.attempts, self.attempts_left,
                f"Spot on! You got {self.target} in {self.attempts} tries.",
                f"দারুণ! {self.attempts} বারেই ধরে ফেললে।",
            )
        if self.attempts >= self.max_attempts:
            self.lost = True
            return GuessResult(
                "lost", self.attempts, 0,
                f"Out of tries! My number was {self.target}.",
                f"চেষ্টা শেষ! আমার সংখ্যা ছিল {self.target}।",
            )
        if value < self.target:
            return GuessResult(
                "low", self.attempts, self.attempts_left,
                f"Higher! ({self.attempts_left} left)",
                f"আরও বড় সংখ্যা! ({self.attempts_left} বার বাকি)",
            )
        return GuessResult(
            "high", self.attempts, self.attempts_left,
            f"Lower! ({self.attempts_left} left)",
            f"আরও ছোট সংখ্যা! ({self.attempts_left} বার বাকি)",
        )


def dodge_position(
    pet_x: float,
    pet_y: float,
    pet_w: float,
    pet_h: float,
    cursor_x: float,
    cursor_y: float,
    screen: ScreenRect,
    trigger_radius: float = 150.0,
    dodge_step: float = 175.0,
    rng: random.Random | None = None,
) -> tuple[float, float] | None:
    """If the cursor is near Tufan, compute a safe new spot dodging away inside screen bounds."""
    cx = pet_x + pet_w * 0.5
    cy = pet_y + pet_h * 0.5
    dx = cx - cursor_x
    dy = cy - cursor_y
    dist = math.hypot(dx, dy)
    if dist >= trigger_radius:
        return None

    chooser = rng or random.Random()
    if dist < 1.0:
        angle = chooser.uniform(0.0, 2.0 * math.pi)
        dx, dy = math.cos(angle), math.sin(angle)
    else:
        dx /= dist
        dy /= dist

    # Add slight playful jitter so he doesn't get pinned straight into a corner.
    jitter = chooser.uniform(-0.45, 0.45)
    cos_j, sin_j = math.cos(jitter), math.sin(jitter)
    ndx = dx * cos_j - dy * sin_j
    ndy = dx * sin_j + dy * cos_j

    new_x = pet_x + ndx * dodge_step
    new_y = pet_y + ndy * dodge_step

    min_x = screen.left + 8.0
    max_x = max(min_x, screen.right - pet_w - 8.0)
    min_y = screen.top + 8.0
    max_y = max(min_y, screen.bottom - pet_h - 8.0)

    new_x = max(min_x, min(max_x, new_x))
    new_y = max(min_y, min(max_y, new_y))

    # If pinned in a corner right next to cursor, jump cleanly toward the opposite half.
    if math.hypot((new_x + pet_w * 0.5) - cursor_x, (new_y + pet_h * 0.5) - cursor_y) < 90.0:
        new_x = max_x if cursor_x < screen.center_x else min_x
        new_y = max_y if cursor_y < screen.center_y else min_y

    return new_x, new_y


class CatchMeGame:
    """30-second Catch Me game: reach target catches before time runs out."""

    def __init__(self, target_catches: int = 5, duration_seconds: float = 30.0) -> None:
        self.target_catches = max(1, target_catches)
        self.duration_seconds = max(5.0, float(duration_seconds))
        self.catches = 0
        self.time_left = self.duration_seconds
        self.active = False
        self.outcome: str | None = None  # None, "won", or "lost"

    def start(self) -> None:
        self.catches = 0
        self.time_left = self.duration_seconds
        self.active = True
        self.outcome = None

    def stop(self) -> None:
        self.active = False

    def tick(self, dt: float) -> str | None:
        """Advance timer by dt seconds; returns 'lost' if time expires."""
        if not self.active:
            return None
        self.time_left = max(0.0, self.time_left - max(0.0, dt))
        if self.time_left <= 0.0:
            self.active = False
            self.outcome = "lost"
            return "lost"
        return None

    def record_catch(self) -> bool:
        """Record a catch on Tufan; returns True when the player wins."""
        if not self.active:
            return False
        self.catches += 1
        if self.catches >= self.target_catches:
            self.active = False
            self.outcome = "won"
            return True
        return False
