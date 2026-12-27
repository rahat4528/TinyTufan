"""Unit tests for Tufan's animation controller."""

import random

from tinytufan.pet.animation import CatAnimator
from tinytufan.pet.states import PetState


def test_breathing_oscillates_smoothly() -> None:
    anim = CatAnimator(rng=random.Random(1), state=PetState.PERCHED)
    offsets = [anim.advance(0.1).breath_offset for _ in range(40)]
    assert min(offsets) < -1.0
    assert max(offsets) > 1.0


def test_tail_and_legs_animate_when_perched() -> None:
    anim = CatAnimator(rng=random.Random(2), state=PetState.PERCHED)
    frames = [anim.advance(0.05) for _ in range(60)]
    tail_angles = [f.tail_angle for f in frames]
    left_legs = [f.leg_swing_left for f in frames]
    right_legs = [f.leg_swing_right for f in frames]

    assert max(tail_angles) - min(tail_angles) > 25.0
    assert max(left_legs) - min(left_legs) > 20.0
    # Left and right legs swing opposite to each other
    assert any(l > 5.0 and r < -5.0 for l, r in zip(left_legs, right_legs))


def test_blink_closes_and_reopens() -> None:
    anim = CatAnimator(rng=random.Random(3))
    blink_values = [anim.advance(0.02).blink_amount for _ in range(400)]
    assert max(blink_values) > 0.9
    assert min(blink_values) == 0.0


def test_dt_clamping_prevents_huge_jump() -> None:
    anim = CatAnimator(rng=random.Random(4))
    anim.advance(10.0)
    assert anim.elapsed == 0.1
    anim.advance(-5.0)
    assert anim.elapsed == 0.1


def test_leg_swing_reduces_when_not_perched() -> None:
    perched = CatAnimator(rng=random.Random(5), state=PetState.PERCHED)
    idle = CatAnimator(rng=random.Random(5), state=PetState.IDLE)
    p_max = max(abs(perched.advance(0.05).leg_swing_left) for _ in range(60))
    i_max = max(abs(idle.advance(0.05).leg_swing_left) for _ in range(60))
    assert p_max > i_max * 4.0
