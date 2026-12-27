"""Pure-Python logic for Tufan's three mini-games."""

from __future__ import annotations

import random
from dataclasses import dataclass
from enum import Enum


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
    outcome: str  # "low", "high", "correct", or "invalid"
    attempts: int
    message_en: str
    message_bn: str


class GuessMyNumber:
    """Classic 1..100 guessing game."""

    def __init__(
        self,
        low: int = 1,
        high: int = 100,
        rng: random.Random | None = None,
    ) -> None:
        self.low = low
        self.high = high
        self._rng = rng or random.Random()
        self.target = 0
        self.attempts = 0
        self.solved = False
        self.reset()

    def reset(self) -> None:
        self.target = self._rng.randint(self.low, self.high)
        self.attempts = 0
        self.solved = False

    def guess(self, value: int) -> GuessResult:
        if value < self.low or value > self.high:
            return GuessResult(
                "invalid", self.attempts,
                f"Pick a number from {self.low} to {self.high}.",
                f"{self.low} থেকে {self.high} এর মধ্যে একটি সংখ্যা বলো।",
            )
        self.attempts += 1
        if value < self.target:
            return GuessResult("low", self.attempts, "Higher!", "আরও বড় সংখ্যা!")
        if value > self.target:
            return GuessResult("high", self.attempts, "Lower!", "আরও ছোট সংখ্যা!")
        self.solved = True
        return GuessResult(
            "correct", self.attempts,
            f"Spot on! You got {self.target} in {self.attempts} tries.",
            f"দারুণ! {self.attempts} বারেই ধরে ফেললে।",
        )


class CatchMeGame:
    """Tracks catches and target count for the Catch Me hopping game."""

    def __init__(self, target_catches: int = 5) -> None:
        self.target_catches = max(1, target_catches)
        self.catches = 0
        self.active = False

    def start(self) -> None:
        self.catches = 0
        self.active = True

    def stop(self) -> None:
        self.active = False

    def record_catch(self) -> bool:
        """Record a click/catch on Tufan; returns True when the round is won."""
        if not self.active:
            return False
        self.catches += 1
        if self.catches >= self.target_catches:
            self.active = False
            return True
        return False
