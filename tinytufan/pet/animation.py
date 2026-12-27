"""Pure-Python animation controller for Tufan (deterministic with injected RNG/dt)."""

from __future__ import annotations

import math
import random
from dataclasses import dataclass

from tinytufan.pet.moods import Mood
from tinytufan.pet.states import PetState


@dataclass(frozen=True)
class AnimationFrame:
    """Computed pose values consumed by the cat renderer for a single frame."""

    breath_offset: float      # Vertical breathing displacement in logical px
    breath_scale_x: float     # Subtle horizontal chest expansion
    breath_scale_y: float     # Subtle vertical chest expansion
    blink_amount: float       # 0.0 (open) -> 1.0 (closed)
    tail_angle: float         # Primary tail swing angle in degrees
    tail_tip_curl: float      # Secondary tip wave offset in degrees
    leg_swing_left: float     # Left dangling leg swing angle in degrees
    leg_swing_right: float    # Right dangling leg swing angle in degrees
    ear_twitch_left: float    # Left ear twitch offset in degrees
    ear_twitch_right: float   # Right ear twitch offset in degrees
    rotation_deg: float = 0.0 # Whole-body rotation (drag tilt, tumble, dizzy wobble)
    squash_x: float = 1.0     # Horizontal bounce/landing squash factor
    squash_y: float = 1.0     # Vertical bounce/landing stretch factor
    held_amount: float = 0.0  # 0..1 smooth blend into held/dragged pose
    dizzy_amount: float = 0.0 # 0..1 smooth blend into dizzy stars/eyes
    dizzy_phase: float = 0.0  # Spinning phase for dizzy stars
    fall_amount: float = 0.0  # 0..1 smooth blend into falling/tumbling pose


def _smoothstep(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return t * t * (3.0 - 2.0 * t)


def _damp(current: float, target: float, rate: float, dt: float) -> float:
    return current + (target - current) * (1.0 - math.exp(-rate * dt))


class CatAnimator:
    """Advances Tufan's animations smoothly across all behavior states.

    Designed with explicit ``dt`` stepping and an injectable ``random.Random``
    instance so unit tests can drive exact timelines without sleeping.
    """

    BLINK_DURATION = 0.16
    DOUBLE_BLINK_GAP = 0.12
    EAR_TWITCH_DURATION = 0.24

    def __init__(
        self,
        rng: random.Random | None = None,
        state: PetState = PetState.PERCHED,
        mood: Mood = Mood.CONTENT,
    ) -> None:
        self._rng = rng or random.Random()
        self.state = state
        self.mood = mood

        self._elapsed = 0.0
        self._blink_timer = 0.0
        self._next_blink_in = self._rng.uniform(2.2, 4.8)
        self._pending_double_blink = False
        self._blink_amount = 0.0

        self._twitch_side: str | None = None
        self._twitch_timer = 0.0
        self._next_twitch_in = self._rng.uniform(4.5, 9.0)

        # Smoothly blended state pose channels
        self._rotation_deg = 0.0
        self._held_amount = 0.0
        self._fall_amount = 0.0
        self._dizzy_amount = 0.0
        self._squash_x = 1.0
        self._squash_y = 1.0

    @property
    def elapsed(self) -> float:
        return self._elapsed

    def trigger_squash(self, strength: float) -> None:
        """Apply a juicy landing squash that springs smoothly back to (1, 1)."""
        s = max(0.0, min(1.0, strength))
        self._squash_x = 1.0 + 0.24 * s
        self._squash_y = 1.0 - 0.22 * s

    def advance(
        self,
        dt: float,
        rotation_deg: float | None = None,
    ) -> AnimationFrame:
        """Advance simulation by ``dt`` seconds (clamped for safety)."""
        if dt < 0.0:
            dt = 0.0
        elif dt > 0.1:
            dt = 0.1

        self._elapsed += dt
        if rotation_deg is not None:
            self._rotation_deg = rotation_deg

        # Smoothly blend state poses so every transition flows naturally.
        self._held_amount = _damp(
            self._held_amount, 1.0 if self.state == PetState.DRAGGED else 0.0, 14.0, dt
        )
        self._fall_amount = _damp(
            self._fall_amount,
            1.0 if self.state in (PetState.FALLING, PetState.TUMBLING) else 0.0,
            14.0,
            dt,
        )
        self._dizzy_amount = _damp(
            self._dizzy_amount, 1.0 if self.state == PetState.DIZZY else 0.0, 10.0, dt
        )

        # Spring squash/stretch smoothly back toward neutral
        target_sx = 1.0 - 0.06 * self._held_amount - 0.04 * self._fall_amount
        target_sy = 1.0 + 0.08 * self._held_amount + 0.05 * self._fall_amount
        self._squash_x = _damp(self._squash_x, target_sx, 11.0, dt)
        self._squash_y = _damp(self._squash_y, target_sy, 11.0, dt)

        self._update_blink(dt)
        left_twitch, right_twitch = self._update_ear_twitch(dt)
        return self._build_frame(left_twitch, right_twitch)

    def current_frame(self) -> AnimationFrame:
        """Return the current pose without advancing time."""
        left_twitch, right_twitch = self._current_ear_twitch()
        return self._build_frame(left_twitch, right_twitch)

    def _update_blink(self, dt: float) -> None:
        if self._blink_timer > 0.0:
            self._blink_timer -= dt
            progress = 1.0 - max(0.0, self._blink_timer) / self.BLINK_DURATION
            if progress < 0.45:
                self._blink_amount = _smoothstep(progress / 0.45)
            else:
                self._blink_amount = _smoothstep(1.0 - (progress - 0.45) / 0.55)
            if self._blink_timer <= 0.0:
                self._blink_amount = 0.0
                if self._pending_double_blink:
                    self._pending_double_blink = False
                    self._next_blink_in = self.DOUBLE_BLINK_GAP
                else:
                    self._next_blink_in = self._rng.uniform(2.4, 5.2)
            return

        self._next_blink_in -= dt
        if self._next_blink_in <= 0.0:
            self._blink_timer = self.BLINK_DURATION
            self._pending_double_blink = self._rng.random() < 0.22

    def _update_ear_twitch(self, dt: float) -> tuple[float, float]:
        if self._twitch_side is not None:
            self._twitch_timer -= dt
            if self._twitch_timer <= 0.0:
                self._twitch_side = None
                self._twitch_timer = 0.0
                self._next_twitch_in = self._rng.uniform(5.0, 10.5)
        else:
            self._next_twitch_in -= dt
            if self._next_twitch_in <= 0.0:
                self._twitch_side = self._rng.choice(("left", "right"))
                self._twitch_timer = self.EAR_TWITCH_DURATION
        return self._current_ear_twitch()

    def _current_ear_twitch(self) -> tuple[float, float]:
        if self._twitch_side is None or self._twitch_timer <= 0.0:
            return 0.0, 0.0
        progress = 1.0 - max(0.0, self._twitch_timer) / self.EAR_TWITCH_DURATION
        pulse = math.sin(progress * math.pi * 2.0) * (1.0 - progress) * 9.0
        if self._twitch_side == "left":
            return pulse, 0.0
        return 0.0, -pulse

    def _build_frame(self, left_twitch: float, right_twitch: float) -> AnimationFrame:
        t = self._elapsed

        # Breathing: gentle, calm ~0.36 Hz cycle
        breath_wave = math.sin(t * 2.25)
        breath_offset = breath_wave * 1.9
        breath_scale_x = 1.0 + breath_wave * 0.022
        breath_scale_y = 1.0 - breath_wave * 0.018

        # Tail: faster expressive wag while held or falling/tumbling
        tail_speed = 1.85 + 2.4 * self._fall_amount + 1.2 * self._held_amount
        tail_amp = 18.0 + 10.0 * self._fall_amount + 5.0 * self._held_amount
        tail_angle = math.sin(t * tail_speed) * tail_amp + math.sin(t * tail_speed * 2.0 + 0.6) * 4.5
        tail_tip_curl = math.sin(t * tail_speed - 1.1) * (16.0 + 8.0 * self._fall_amount)

        # Leg swinging: alternating pendulum while perched, kicking slightly when held/falling
        if self.state == PetState.PERCHED:
            swing_gain = 1.0
            swing_speed = 2.65
        elif self.state == PetState.DRAGGED:
            swing_gain = 1.35
            swing_speed = 4.2
        elif self.state in (PetState.FALLING, PetState.TUMBLING):
            swing_gain = 1.65
            swing_speed = 7.5
        elif self.state == PetState.DIZZY:
            swing_gain = 0.45
            swing_speed = 3.0
        else:
            swing_gain = 0.15
            swing_speed = 2.65

        leg_swing_left = math.sin(t * swing_speed) * 13.5 * swing_gain
        leg_swing_right = math.sin(t * swing_speed + math.pi) * 13.5 * swing_gain

        return AnimationFrame(
            breath_offset=breath_offset,
            breath_scale_x=breath_scale_x,
            breath_scale_y=breath_scale_y,
            blink_amount=self._blink_amount,
            tail_angle=tail_angle,
            tail_tip_curl=tail_tip_curl,
            leg_swing_left=leg_swing_left,
            leg_swing_right=leg_swing_right,
            ear_twitch_left=left_twitch,
            ear_twitch_right=right_twitch,
            rotation_deg=self._rotation_deg,
            squash_x=self._squash_x,
            squash_y=self._squash_y,
            held_amount=self._held_amount,
            dizzy_amount=self._dizzy_amount,
            dizzy_phase=t * 4.8,
            fall_amount=self._fall_amount,
        )
