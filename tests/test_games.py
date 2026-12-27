"""Unit tests for Rock Paper Scissors, Guess My Number, and 30-second Catch Me."""

import random

from tinytufan.games.logic import (
    CatchMeGame,
    GuessMyNumber,
    RockPaperScissors,
    RpsChoice,
    dodge_position,
)
from tinytufan.pet.physics import ScreenRect


def test_rock_paper_scissors_scores_and_resets() -> None:
    rps = RockPaperScissors(rng=random.Random(0))
    for c in (RpsChoice.ROCK, RpsChoice.PAPER, RpsChoice.SCISSORS):
        assert rps.play(c).outcome in {"win", "lose", "draw"}
    assert rps.player_score + rps.tufan_score + rps.draws == 3
    rps.reset()
    assert rps.player_score == 0
    assert rps.tufan_score == 0
    assert rps.draws == 0


def test_guess_my_number_win_and_lose_and_restart() -> None:
    game = GuessMyNumber(1, 10, max_attempts=3, rng=random.Random(42))
    assert game.guess(0).outcome == "invalid"
    assert game.attempts == 0

    wrong = 1 if game.target != 1 else 2
    assert game.guess(wrong).outcome in {"low", "high"}
    assert game.guess(wrong).outcome in {"low", "high"}
    lost = game.guess(wrong)
    assert lost.outcome == "lost"
    assert game.lost is True
    assert game.guess(game.target).outcome == "finished"

    # Restart and win
    game.reset()
    assert game.finished is False
    assert game.attempts_left == 3
    win = game.guess(game.target)
    assert win.outcome == "correct"
    assert game.solved is True


def test_catch_me_30s_win_lose_and_restart() -> None:
    game = CatchMeGame(target_catches=3, duration_seconds=30.0)
    assert game.record_catch() is False

    # Lose by timeout
    game.start()
    assert game.tick(29.0) is None
    assert game.active is True
    assert game.tick(2.0) == "lost"
    assert game.active is False
    assert game.outcome == "lost"

    # Restart and win
    game.start()
    assert game.time_left == 30.0
    assert game.record_catch() is False
    assert game.record_catch() is False
    assert game.record_catch() is True
    assert game.outcome == "won"
    assert game.active is False


def test_dodge_position_moves_away_and_stays_on_screen() -> None:
    screen = ScreenRect(0.0, 0.0, 1280.0, 720.0)
    # Far cursor does not trigger dodge
    assert dodge_position(100, 100, 220, 260, 1000, 600, screen) is None

    # Close cursor triggers dodge inside screen bounds
    pos = dodge_position(500, 300, 220, 260, 610, 430, screen, rng=random.Random(1))
    assert pos is not None
    nx, ny = pos
    assert screen.left <= nx <= screen.right - 220
    assert screen.top <= ny <= screen.bottom - 260
    assert (nx, ny) != (500, 300)

    # Corner-pinned pet jumps away while staying inside bounds
    corner = dodge_position(8, 8, 220, 260, 118, 138, screen, rng=random.Random(1))
    assert corner is not None
    cx, cy = corner
    assert screen.left <= cx <= screen.right - 220
    assert screen.top <= cy <= screen.bottom - 260
