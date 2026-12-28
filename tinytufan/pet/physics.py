"""Pure-Python physics and multi-monitor bounds engine for Tufan."""

from __future__ import annotations

import math
from collections import deque
from dataclasses import dataclass

from tinytufan.pet.moods import Mood
from tinytufan.pet.states import PetState


@dataclass(frozen=True)
class ScreenRect:
    """Logical available geometry of a single monitor (excluding taskbar)."""

    left: float
    top: float
    right: float
    bottom: float

    @property
    def width(self) -> float:
        return max(0.0, self.right - self.left)

    @property
    def height(self) -> float:
        return max(0.0, self.bottom - self.top)

    @property
    def center_x(self) -> float:
        return (self.left + self.right) * 0.5

    @property
    def center_y(self) -> float:
        return (self.top + self.bottom) * 0.5

    def contains_point(self, x: float, y: float) -> bool:
        return self.left <= x <= self.right and self.top <= y <= self.bottom


@dataclass(frozen=True)
class PhysicsSnapshot:
    """Observable physics state for rendering and testing."""

    x: float
    y: float
    vx: float
    vy: float
    rotation_deg: float
    state: PetState
    mood: Mood
    impact_strength: float  # 0.0..1.0 impulse emitted on landing frame
    dizzy_progress: float   # 0.0..1.0 while in DIZZY
    recover_progress: float # 0.0..1.0 while in RECOVERING


def pick_screen_for_point(
    x: float, y: float, screens: list[ScreenRect]
) -> ScreenRect:
    """Return the monitor containing (x, y), or the nearest one if outside all."""
    if not screens:
        return ScreenRect(0.0, 0.0, 1920.0, 1040.0)

    for s in screens:
        if s.contains_point(x, y):
            return s

    def dist_sq(s: ScreenRect) -> float:
        cx = max(s.left, min(s.right, x))
        cy = max(s.top, min(s.bottom, y))
        return (x - cx) ** 2 + (y - cy) ** 2

    return min(screens, key=dist_sq)


def clamp_position_to_screens(
    x: float,
    y: float,
    width: float,
    height: float,
    screens: list[ScreenRect],
) -> tuple[float, float, ScreenRect]:
    """Clamp top-left window coordinates so Tufan stays fully inside a monitor."""
    center_x = x + width * 0.5
    center_y = y + height * 0.5
    screen = pick_screen_for_point(center_x, center_y, screens)

    max_x = max(screen.left, screen.right - width)
    max_y = max(screen.top, screen.bottom - height)
    clamped_x = max(screen.left, min(max_x, x))
    clamped_y = max(screen.top, min(max_y, y))
    return clamped_x, clamped_y, screen


class PetPhysics:
    """Simulates dragging, flinging, gravity, taskbar bouncing, dizziness & recovery."""

    GRAVITY = 1950.0             # logical px / s^2
    AIR_DRAG_X = 1.4             # horizontal damping in air
    BOUNCE_RESTITUTION = 0.42    # vertical bounce retention
    BOUNCE_FRICTION_X = 0.68     # horizontal slowdown on bounce
    WALL_RESTITUTION = 0.55      # horizontal bounce off monitor edges
    FLING_SPEED_THRESHOLD = 680.0
    MAX_FLING_SPEED = 2100.0
    SETTLE_SPEED_Y = 165.0
    HARD_IMPACT_SPEED = 520.0
    TUMBLE_HOP_VY = -520.0
    TUMBLE_HOP_VX = 220.0
    DIZZY_DURATION = 2.2
    RECOVER_DURATION = 0.55
    BOUNCE_PAUSE = 0.14
    FOOT_PADDING = 14.0          # bottom transparent margin below paws in half-scale canvas

    def __init__(
        self,
        width: float,
        height: float,
        screens: list[ScreenRect] | None = None,
        start_x: float = 0.0,
        start_y: float = 0.0,
    ) -> None:
        self.width = width
        self.height = height
        self.foot_padding = self.FOOT_PADDING
        self._screens: list[ScreenRect] = list(screens) if screens else [
            ScreenRect(0.0, 0.0, 1920.0, 1040.0)
        ]

        self.x, self.y, _ = clamp_position_to_screens(
            start_x, start_y, self.width, self.height, self._screens
        )
        self.vx = 0.0
        self.vy = 0.0
        self.rotation_deg = 0.0
        self.angular_vel = 0.0

        self.state = PetState.PERCHED
        self.mood = Mood.CONTENT

        self._drag_samples: deque[tuple[float, float, float]] = deque(maxlen=8)
        self._bounce_count = 0
        self._needs_dizzy = False
        self._impact_strength = 0.0
        self._state_timer = 0.0
        self._tumble_dir = 1.0

    @property
    def screens(self) -> list[ScreenRect]:
        return list(self._screens)

    def set_screens(self, screens: list[ScreenRect]) -> None:
        """Update available monitors and immediately keep Tufan on screen."""
        if not screens:
            return
        self._screens = list(screens)
        self.ensure_on_screen()

    def ensure_on_screen(self) -> None:
        """Clamp position into an active monitor's available geometry (preserving paw ledge)."""
        center_x = self.x + self.width * 0.5
        center_y = self.y + self.height * 0.5
        screen = pick_screen_for_point(center_x, center_y, self._screens)
        max_x = max(screen.left, screen.right - self.width)
        floor_y = self._floor_y(screen)
        self.x = max(screen.left, min(max_x, self.x))
        self.y = max(screen.top, min(floor_y, self.y))
        if self.y >= floor_y and self.vy > 0.0:
            self.vy = 0.0

    def set_size(self, width: float, height: float, foot_padding: float | None = None) -> None:
        """Update Tufan's window dimensions proportionally and stay clamped on screen."""
        self.width = max(40.0, float(width))
        self.height = max(40.0, float(height))
        if foot_padding is not None:
            self.foot_padding = max(0.0, float(foot_padding))
        self.ensure_on_screen()

    def _floor_y(self, screen: ScreenRect) -> float:
        # Let paws rest right on top of the taskbar edge.
        return max(screen.top, screen.bottom - self.height + self.foot_padding)

    def _active_screen(self) -> ScreenRect:
        return pick_screen_for_point(
            self.x + self.width * 0.5,
            self.y + self.height * 0.5,
            self._screens,
        )

    def _virtual_bounds(self) -> tuple[float, float, float]:
        """Outer left, right, and top bounds across all connected screens."""
        left = min(s.left for s in self._screens)
        right = max(s.right for s in self._screens)
        top = min(s.top for s in self._screens)
        return left, right, top

    def start_drag(self, timestamp: float) -> None:
        """Begin dragging Tufan with the pointer."""
        self.state = PetState.DRAGGED
        self.vx = 0.0
        self.vy = 0.0
        self.angular_vel = 0.0
        self._bounce_count = 0
        self._needs_dizzy = False
        self._drag_samples.clear()
        self._drag_samples.append((self.x, self.y, timestamp))

    def move_drag(self, x: float, y: float, timestamp: float) -> None:
        """Move Tufan while dragged and record pointer velocity samples."""
        if self.state != PetState.DRAGGED:
            return
        self.x, self.y, _ = clamp_position_to_screens(
            x, y, self.width, self.height, self._screens
        )
        self._drag_samples.append((self.x, self.y, timestamp))
        self.vx, self.vy = self._estimate_drag_velocity()

    def end_drag(self) -> None:
        """Release Tufan: gentle placement perches; hard fling makes him tumble."""
        if self.state != PetState.DRAGGED:
            return
        vx, vy = self._estimate_drag_velocity()
        speed = math.hypot(vx, vy)
        self._drag_samples.clear()

        if speed >= self.FLING_SPEED_THRESHOLD:
            scale = min(1.0, self.MAX_FLING_SPEED / max(speed, 1e-6))
            self.vx = vx * scale
            self.vy = vy * scale
            self._tumble_dir = 1.0 if self.vx >= 0.0 else -1.0
            self.angular_vel = self._tumble_dir * max(420.0, min(900.0, speed * 0.55))
            self.state = PetState.TUMBLING
            self._bounce_count = 0
            self._needs_dizzy = True
        else:
            # Perch cleanly right where the user placed him.
            self.vx = 0.0
            self.vy = 0.0
            self.angular_vel = 0.0
            self.state = PetState.PERCHED
            self.ensure_on_screen()

    def trigger_double_click_tumble(
        self,
        direction: float = 1.0,
        allow_from_drag: bool = False,
    ) -> bool:
        """Double-clicking while perched makes Tufan tumble and get upset."""
        allowed = (PetState.PERCHED, PetState.DRAGGED) if allow_from_drag else (PetState.PERCHED,)
        if self.state not in allowed:
            return False
        self._drag_samples.clear()
        self._tumble_dir = 1.0 if direction >= 0.0 else -1.0
        self.vx = self._tumble_dir * self.TUMBLE_HOP_VX
        self.vy = self.TUMBLE_HOP_VY
        self.angular_vel = self._tumble_dir * 660.0
        self.state = PetState.TUMBLING
        self.mood = Mood.UPSET
        self._bounce_count = 0
        self._needs_dizzy = True
        return True

    def drop_to_taskbar(self) -> None:
        """Manually drop Tufan from a perch so he falls naturally to the taskbar."""
        if self.state in (PetState.FALLING, PetState.TUMBLING):
            return
        self.vx = 0.0
        self.vy = 60.0
        self.angular_vel = 0.0
        self._bounce_count = 0
        self._needs_dizzy = False
        self.state = PetState.FALLING

    def apologize(self) -> bool:
        """Accept apology and clear UPSET mood."""
        if self.mood == Mood.UPSET:
            self.mood = Mood.CONTENT
            return True
        return False

    def step(self, dt: float) -> PhysicsSnapshot:
        """Advance physics by ``dt`` seconds (clamped for stability)."""
        dt = max(0.0, min(0.05, dt))
        self._impact_strength = 0.0

        if self.state == PetState.DRAGGED:
            # Gentle pendulum tilt following drag speed
            target_rot = max(-18.0, min(18.0, -self.vx * 0.018))
            self.rotation_deg += (target_rot - self.rotation_deg) * (1.0 - math.exp(-10.0 * dt))

        elif self.state in (PetState.FALLING, PetState.TUMBLING):
            self._step_airborne(dt)

        elif self.state == PetState.BOUNCING:
            self._state_timer -= dt
            self.rotation_deg = self._lerp_angle_to_zero(self.rotation_deg, 10.0, dt)
            if self._state_timer <= 0.0:
                if self._needs_dizzy:
                    self.state = PetState.DIZZY
                    self._state_timer = self.DIZZY_DURATION
                else:
                    self.state = PetState.RECOVERING
                    self._state_timer = self.RECOVER_DURATION

        elif self.state == PetState.DIZZY:
            self._state_timer -= dt
            self.rotation_deg = math.sin(self._state_timer * 7.5) * 6.5
            if self._state_timer <= 0.0:
                self.state = PetState.RECOVERING
                self._state_timer = self.RECOVER_DURATION

        elif self.state == PetState.RECOVERING:
            self._state_timer -= dt
            self.rotation_deg = self._lerp_angle_to_zero(self.rotation_deg, 12.0, dt)
            if self._state_timer <= 0.0:
                self.rotation_deg = 0.0
                self.state = PetState.PERCHED

        else:  # PERCHED / IDLE
            self.rotation_deg = self._lerp_angle_to_zero(self.rotation_deg, 12.0, dt)

        dizzy_progress = 0.0
        if self.state == PetState.DIZZY:
            dizzy_progress = 1.0 - max(0.0, self._state_timer) / self.DIZZY_DURATION

        recover_progress = 0.0
        if self.state == PetState.RECOVERING:
            recover_progress = 1.0 - max(0.0, self._state_timer) / self.RECOVER_DURATION

        return PhysicsSnapshot(
            x=self.x,
            y=self.y,
            vx=self.vx,
            vy=self.vy,
            rotation_deg=self.rotation_deg,
            state=self.state,
            mood=self.mood,
            impact_strength=self._impact_strength,
            dizzy_progress=dizzy_progress,
            recover_progress=recover_progress,
        )

    def _step_airborne(self, dt: float) -> None:
        self.vy += self.GRAVITY * dt
        self.vx *= math.exp(-self.AIR_DRAG_X * dt)

        self.x += self.vx * dt
        self.y += self.vy * dt

        if self.state == PetState.TUMBLING:
            self.rotation_deg = (self.rotation_deg + self.angular_vel * dt) % 360.0
        else:
            target_rot = max(-14.0, min(14.0, self.vx * 0.02))
            self.rotation_deg += (target_rot - self.rotation_deg) * (1.0 - math.exp(-8.0 * dt))

        # Bounce off outer virtual screen walls so he can never fly off-screen.
        v_left, v_right, v_top = self._virtual_bounds()
        max_x = max(v_left, v_right - self.width)
        if self.x < v_left:
            self.x = v_left
            self.vx = abs(self.vx) * self.WALL_RESTITUTION
            self.angular_vel = -self.angular_vel * 0.7
        elif self.x > max_x:
            self.x = max_x
            self.vx = -abs(self.vx) * self.WALL_RESTITUTION
            self.angular_vel = -self.angular_vel * 0.7

        if self.y < v_top:
            self.y = v_top
            self.vy = abs(self.vy) * self.WALL_RESTITUTION

        # Floor collision against current monitor's taskbar edge.
        screen = self._active_screen()
        floor_y = self._floor_y(screen)
        if self.y >= floor_y:
            self.y = floor_y
            impact_vy = abs(self.vy)
            self._impact_strength = min(1.0, impact_vy / 1100.0)
            if impact_vy >= self.HARD_IMPACT_SPEED:
                self._needs_dizzy = True

            self._bounce_count += 1
            if impact_vy > self.SETTLE_SPEED_Y and self._bounce_count <= 3:
                self.vy = -impact_vy * self.BOUNCE_RESTITUTION
                self.vx *= self.BOUNCE_FRICTION_X
                self.angular_vel *= 0.45
                if self.state == PetState.TUMBLING and self._bounce_count >= 2:
                    self.state = PetState.FALLING
            else:
                self.vx = 0.0
                self.vy = 0.0
                self.angular_vel = 0.0
                self.state = PetState.BOUNCING
                self._state_timer = self.BOUNCE_PAUSE

        # Safety clamp across active screen bounds.
        if self.x < screen.left and len(self._screens) == 1:
            self.x = screen.left
        elif self.x > screen.right - self.width and len(self._screens) == 1:
            self.x = screen.right - self.width

    def _estimate_drag_velocity(self) -> tuple[float, float]:
        if len(self._drag_samples) < 2:
            return 0.0, 0.0
        x0, y0, t0 = self._drag_samples[0]
        x1, y1, t1 = self._drag_samples[-1]
        dt = t1 - t0
        if dt <= 0.005:
            return 0.0, 0.0
        return (x1 - x0) / dt, (y1 - y0) / dt

    @staticmethod
    def _lerp_angle_to_zero(angle: float, rate: float, dt: float) -> float:
        # Normalize to [-180, 180] so recovery rotates the shortest way upright.
        wrapped = (angle + 180.0) % 360.0 - 180.0
        return wrapped * math.exp(-rate * dt)
