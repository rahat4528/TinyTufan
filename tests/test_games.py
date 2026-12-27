"""Unit tests for Rock Paper Scissors, Guess My Number, and Catch Me."""

import random

from tinytufan.games.logic import (
    CatchMeGame,
    GuessMyNumber,
    RockPaperScissors,
    RpsChoice,
)


def test_rock_paper_scissors_scores_properly() -> None:
    rps = RockPaperScissors(rng=random.Random(0))
    outcomes = {rps.play(c).outcome for c in (RpsChoice.ROCK, RpsChoice.PAPER, RpsChoice.SCISSORS)}
    assert outcomes.issubset({"win", "lose", "draw"})
    assert rps.player_score + rps.tufan_score + rps.draws == 3


def test_guess_my_number_hints_and_solves() -> None:
    game = GuessMyNumber(1, 10, rng=random.Random(42))
    assert game.guess(0).outcome == "invalid"
    if game.target > 1:
        assert game.guess(game.target - 1).outcome == "low"
    if game.target < 10:
        assert game.guess(game.target + 1).outcome == "high"
    win = game.guess(game.target)
    assert win.outcome == "correct"
    assert game.solved is True


def test_catch_me_finishes_on_target_count() -> None:
    game = CatchMeGame(target_catches=3)
    assert game.record_catch() is False
    game.start()
    assert game.record_catch() is False
    assert game.record_catch() is False
    assert game.record_catch() is True
    assert game.active is False
