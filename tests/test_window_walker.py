"""Unit tests for geometry-only WindowWalker (window-top walking and close/move reaction)."""

from tinytufan.monitors.window_tops import WindowTop, WindowWalker
from tinytufan.pet.physics import ScreenRect


SCREEN = ScreenRect(0.0, 0.0, 1920.0, 1040.0)


def test_window_walker_snaps_walks_reverses_and_falls_when_closed() -> None:
    walker = WindowWalker()
    win = WindowTop(hwnd=42, left=200.0, top=400.0, right=700.0, bottom=900.0)

    # Start perched just above the window top
    step = walker.step(0.5, pet_x=400.0, pet_y=168.0, pet_w=220.0, pet_h=260.0, foot_padding=28.0, windows=[win], screen=SCREEN)
    assert step.active is True
    assert step.x > 400.0
    assert abs(step.y - (400.0 - 260.0 + 28.0)) < 0.01

    # Walk into right edge and bounce left
    step2 = walker.step(0.5, pet_x=480.0, pet_y=step.y, pet_w=220.0, pet_h=260.0, foot_padding=28.0, windows=[win], screen=SCREEN)
    assert step2.x <= 480.0

    # Window closes -> emits lost_window
    lost = walker.step(0.1, pet_x=step2.x, pet_y=step2.y, pet_w=220.0, pet_h=260.0, foot_padding=28.0, windows=[], screen=SCREEN)
    assert lost.active is False
    assert lost.event == "lost_window"


def test_window_walker_falls_when_window_moves_far_vertically() -> None:
    walker = WindowWalker()
    win = WindowTop(hwnd=9, left=200.0, top=400.0, right=800.0, bottom=900.0)
    walker.step(0.1, 400.0, 168.0, 220.0, 260.0, 28.0, [win], SCREEN)

    moved = WindowTop(hwnd=9, left=200.0, top=750.0, right=800.0, bottom=1020.0)
    res = walker.step(0.1, 400.0, 168.0, 220.0, 260.0, 28.0, [moved], SCREEN)
    assert res.active is False
    assert res.event == "lost_window"
