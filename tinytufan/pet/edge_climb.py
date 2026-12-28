"""Optional screen-edge climbing controller (pure Python, deterministic)."""

from __future__ import annotations

from dataclasses import dataclass

from tinytufan.pet.physics import ScreenRect


@dataclass(frozen=True)
class EdgeClimbStep:
    """Result of advancing screen-edge climbing by one tick."""

    x: float
    y: float
    active: bool
    side: str = ""        # "", "left", or "right"
    tilt_deg: float = 0.0 # Gentle cling tilt while climbing


class EdgeClimber:
    """Clings to and climbs the left or right edge of the active monitor."""

    SNAP_DISTANCE = 22.0  # logical px from screen edge to begin climbing
    CLIMB_SPEED = 46.0    # logical px / s
    CLING_TILT = 14.0     # degrees leaning gently toward the screen edge

    def __init__(self) -> None:
        self._side: str | None = None
        self._direction = -1.0  # -1 = climb up, +1 = climb down
        self._screen_sig: tuple[float, float, float, float] | None = None

    @property
    def side(self) -> str | None:
        return self._side

    def detach(self) -> None:
        self._side = None
        self._screen_sig = None

    def step(
        self,
        dt: float,
        pet_x: float,
        pet_y: float,
        pet_w: float,
        pet_h: float,
        foot_padding: float,
        screen: ScreenRect,
    ) -> EdgeClimbStep:
        """Advance edge climbing when near the left/right monitor border."""
        sig = (screen.left, screen.top, screen.right, screen.bottom)
        if self._screen_sig is not None and self._screen_sig != sig:
            self.detach()
            return EdgeClimbStep(pet_x, pet_y, active=False)

        if self._side is None:
            left_gap = pet_x - screen.left
            right_gap = screen.right - (pet_x + pet_w)
            if left_gap <= self.SNAP_DISTANCE:
                self._side = "left"
                self._screen_sig = sig
                self._direction = -1.0
            elif right_gap <= self.SNAP_DISTANCE:
                self._side = "right"
                self._screen_sig = sig
                self._direction = -1.0
            else:
                return EdgeClimbStep(pet_x, pet_y, active=False)

        clamped_dt = max(0.0, min(0.1, dt))
        min_y = screen.top
        max_y = max(min_y, screen.bottom - pet_h + foot_padding)

        next_y = pet_y + self._direction * self.CLIMB_SPEED * clamped_dt
        if next_y <= min_y:
            next_y = min_y
            self._direction = 1.0
        elif next_y >= max_y:
            next_y = max_y
            self._direction = -1.0

        if self._side == "left":
            next_x = screen.left
            tilt = -self.CLING_TILT
        else:
            next_x = max(screen.left, screen.right - pet_w)
            tilt = self.CLING_TILT

        return EdgeClimbStep(
            x=next_x,
            y=next_y,
            active=True,
            side=self._side,
            tilt_deg=tilt,
        )
