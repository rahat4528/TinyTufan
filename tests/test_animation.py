"""Unit tests for TinyTufan's Deshi rooster animation controller."""

import random

from tinytufan.pet.moods import Mood
from tinytufan.pet.rooster_animation import RoosterAnimator
from tinytufan.pet.states import PetState


def test_breathing_oscillates_smoothly() -> None:
    anim = RoosterAnimator(rng=random.Random(1), state=PetState.PERCHED)
    offsets = [anim.advance(0.1).breath for _ in range(40)]
    assert min(offsets) < -1.0
    assert max(offsets) > 1.0


def test_tail_and_legs_animate_when_perched() -> None:
    anim = RoosterAnimator(rng=random.Random(2), state=PetState.PERCHED)
    frames = [anim.advance(0.05) for _ in range(60)]
    tail_angles = [f.tail_sway for f in frames]
    left_legs = [f.leg_left_swing for f in frames]
    right_legs = [f.leg_right_swing for f in frames]

    assert max(tail_angles) - min(tail_angles) > 25.0
    assert max(left_legs) - min(left_legs) > 0.7
    # Left and right legs swing opposite to each other while perched
    assert any(l > 0.2 and r < -0.2 for l, r in zip(left_legs, right_legs))


def test_blink_closes_and_reopens() -> None:
    anim = RoosterAnimator(rng=random.Random(3))
    blink_values = [anim.advance(0.02).blink for _ in range(400)]
    assert max(blink_values) > 0.9
    assert min(blink_values) == 0.0


def test_dt_clamping_prevents_huge_jump() -> None:
    anim = RoosterAnimator(rng=random.Random(4))
    anim.advance(10.0)
    assert anim.elapsed == 0.1
    anim.advance(-5.0)
    assert anim.elapsed == 0.1


def test_leg_swing_reduces_when_not_perched() -> None:
    perched = RoosterAnimator(rng=random.Random(5), state=PetState.PERCHED)
    idle = RoosterAnimator(rng=random.Random(5), state=PetState.IDLE)
    p_max = max(abs(perched.advance(0.05).leg_left_swing) for _ in range(60))
    i_max = max(abs(idle.advance(0.05).leg_left_swing) for _ in range(60))
    assert p_max > i_max * 4.0


def test_rooster_feed_pet_and_mood_channels() -> None:
    anim = RoosterAnimator(rng=random.Random(6), state=PetState.PERCHED, mood=Mood.UPSET)
    anim.trigger_feed()
    fr_feed = anim.advance(0.05)
    assert fr_feed.feed_amount > 0.5
    assert fr_feed.mood == Mood.UPSET

    anim.mood = Mood.HAPPY
    anim.trigger_pet()
    fr_pet = anim.advance(0.05)
    assert fr_pet.pet_amount > 0.5
