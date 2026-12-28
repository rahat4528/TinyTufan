"""Tests for optional screen-edge climbing."""

from tinytufan.pet.edge_climb import EdgeClimber
from tinytufan.pet.physics import ScreenRect
from tinytufan.storage.database import AppSettings, Storage
from tinytufan.ui.pet_window import PetWindow
from tinytufan.ui.settings_window import SettingsWindow


def test_edge_climber_attaches_climbs_and_reverses_left_and_right() -> None:
    scr = ScreenRect(left=0.0, top=0.0, right=1000.0, bottom=600.0)
    climber = EdgeClimber()

    # Away from edges: stays inactive
    far = climber.step(0.1, 400.0, 200.0, 120.0, 160.0, 10.0, scr)
    assert far.active is False
    assert climber.side is None

    # Near left edge: snaps, climbs up, reverses at top
    up = climber.step(0.1, 8.0, 20.0, 120.0, 160.0, 10.0, scr)
    assert up.active is True
    assert up.side == "left"
    assert up.x == 0.0
    assert up.tilt_deg < 0.0

    for _ in range(15):
        up = climber.step(0.1, up.x, up.y, 120.0, 160.0, 10.0, scr)
    assert up.y >= 0.0
    # After bouncing off top edge, Y increases again
    assert up.y > 0.0

    # Monitor change detaches safely
    moved_scr = ScreenRect(left=0.0, top=0.0, right=800.0, bottom=500.0)
    detached = climber.step(0.1, up.x, up.y, 120.0, 160.0, 10.0, moved_scr)
    assert detached.active is False
    assert climber.side is None

    # Near right edge: snaps flush to right side
    right = climber.step(0.1, 670.0, 250.0, 120.0, 160.0, 10.0, moved_scr)
    assert right.active is True
    assert right.side == "right"
    assert right.x == 680.0
    assert right.tilt_deg > 0.0


def test_edge_climb_menu_and_settings_toggle(qtbot, tmp_path) -> None:
    storage = Storage(tmp_path / "tinytufan.db")
    try:
        s = AppSettings(edge_climb_enabled=True)
        storage.save_settings(s)
        loaded = storage.load_settings()
        assert loaded.edge_climb_enabled is True

        win = PetWindow()
        qtbot.addWidget(win)
        win.set_edge_climb(True)
        win.set_climb_tilt(14.0)
        menu = win.build_context_menu()
        settings_menu = next(a.menu() for a in menu.actions() if a.text() == "Settings")
        climb_actions = [a for a in settings_menu.actions() if a.text() == "Climb screen edges"]
        assert len(climb_actions) == 1
        assert climb_actions[0].isChecked() is True

        dlg = SettingsWindow(storage, loaded)
        qtbot.addWidget(dlg)
        assert dlg._edge_climb.isChecked() is True
        dlg._edge_climb.setChecked(False)
        assert dlg._collect_settings().edge_climb_enabled is False
    finally:
        storage.close()
