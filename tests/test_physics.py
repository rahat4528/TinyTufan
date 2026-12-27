"""Unit tests for Tufan's physics engine, state transitions, and multi-monitor bounds."""

from tinytufan.pet.moods import Mood
from tinytufan.pet.physics import (
    PetPhysics,
    ScreenRect,
    clamp_position_to_screens,
    pick_screen_for_point,
)
from tinytufan.pet.states import PetState


PRIMARY = ScreenRect(0.0, 0.0, 1920.0, 1040.0)
SECONDARY = ScreenRect(1920.0, 0.0, 3840.0, 1040.0)


def _step_for(physics: PetPhysics, seconds: float, dt: float = 1.0 / 60.0) -> list[PetState]:
    states: list[PetState] = []
    elapsed = 0.0
    while elapsed < seconds:
        snap = physics.step(dt)
        if not states or states[-1] != snap.state:
            states.append(snap.state)
        elapsed += dt
    return states


def test_gentle_drag_perches_where_placed() -> None:
    phys = PetPhysics(220, 260, [PRIMARY], start_x=400, start_y=200)
    phys.start_drag(0.0)
    assert phys.state == PetState.DRAGGED

    phys.move_drag(420, 210, 0.25)
    phys.move_drag(430, 215, 0.50)
    phys.end_drag()

    assert phys.state == PetState.PERCHED
    assert phys.x == 430
    assert phys.y == 215


def test_hard_fling_triggers_tumble_bounce_dizzy_and_recovery() -> None:
    phys = PetPhysics(220, 260, [PRIMARY], start_x=300, start_y=200)
    phys.start_drag(0.0)
    phys.move_drag(560, 160, 0.12)  # > 2000 px/s fling
    phys.end_drag()

    assert phys.state == PetState.TUMBLING
    seen = _step_for(phys, 6.0)

    assert PetState.BOUNCING in seen
    assert PetState.DIZZY in seen
    assert PetState.RECOVERING in seen
    assert phys.state == PetState.PERCHED
    assert phys.rotation_deg == 0.0


def test_double_click_while_perched_tumbles_and_stays_upset_until_apology() -> None:
    phys = PetPhysics(220, 260, [PRIMARY], start_x=700, start_y=240)
    assert phys.trigger_double_click_tumble(direction=1.0) is True
    assert phys.state == PetState.TUMBLING
    assert phys.mood == Mood.UPSET

    seen = _step_for(phys, 6.0)
    assert PetState.DIZZY in seen
    assert phys.state == PetState.PERCHED
    # Must stay upset after recovery until apologized to.
    assert phys.mood == Mood.UPSET

    assert phys.apologize() is True
    assert phys.mood == Mood.CONTENT


def test_double_click_ignored_while_not_perched() -> None:
    phys = PetPhysics(220, 260, [PRIMARY], start_x=500, start_y=200)
    phys.start_drag(0.0)
    assert phys.trigger_double_click_tumble() is False
    assert phys.state == PetState.DRAGGED


def test_drop_to_taskbar_falls_and_bounces_without_getting_lost() -> None:
    phys = PetPhysics(220, 260, [PRIMARY], start_x=600, start_y=120)
    phys.drop_to_taskbar()
    assert phys.state == PetState.FALLING

    seen = _step_for(phys, 5.0)
    assert PetState.BOUNCING in seen
    assert phys.state == PetState.PERCHED
    expected_floor = PRIMARY.bottom - phys.height + PetPhysics.FOOT_PADDING
    assert abs(phys.y - expected_floor) < 0.01


def test_multi_monitor_clamping_and_disconnect_recovery() -> None:
    screens = [PRIMARY, SECONDARY]
    picked = pick_screen_for_point(2500, 300, screens)
    assert picked == SECONDARY

    # Clamping far off-screen pulls back onto nearest monitor
    x, y, s = clamp_position_to_screens(9999, -500, 220, 260, screens)
    assert s == SECONDARY
    assert x <= SECONDARY.right - 220
    assert y >= SECONDARY.top

    # Place Tufan on secondary monitor, then unplug it
    phys = PetPhysics(220, 260, screens, start_x=2600, start_y=300)
    assert phys.x == 2600
    phys.set_screens([PRIMARY])
    assert PRIMARY.left <= phys.x <= PRIMARY.right - 220
    assert PRIMARY.top <= phys.y <= PRIMARY.bottom - 260 + PetPhysics.FOOT_PADDING


def test_wall_bounce_keeps_flung_pet_inside_virtual_bounds() -> None:
    phys = PetPhysics(220, 260, [PRIMARY, SECONDARY], start_x=100, start_y=200)
    phys.start_drag(0.0)
    phys.move_drag(0, 200, 0.05)  # Hard fling leftward into left wall
    phys.end_drag()

    for _ in range(360):
        snap = phys.step(1.0 / 60.0)
        assert snap.x >= PRIMARY.left - 0.01
        assert snap.x <= SECONDARY.right - phys.width + 0.01
        assert snap.y >= PRIMARY.top - 0.01
